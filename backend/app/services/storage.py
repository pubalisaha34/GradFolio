"""File storage for uploaded resumes (DFD step 3.2).

The rest of the code only ever calls three functions on a storage object:

    storage.save(key, data)   # store bytes under a name ("key")
    storage.load(key)         # get the bytes back
    storage.delete(key)       # remove them

Two storage classes implement these, so the code does not care where files live:

- `LocalStorage`  keeps files in a folder on disk. Good for development and tests.
- `MinioStorage`  keeps files in MinIO, an S3-compatible object store. Docker Compose
  starts MinIO for you. The same class works with AWS S3 by changing the endpoint.

Which one is used is decided by the STORAGE_BACKEND setting (see app/core/config.py).
The database only stores the key (`resumes.file_key`), never the PDF itself.
"""

import io
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class Storage(Protocol):
    """What every storage class must provide."""

    def save(self, key: str, data: bytes, content_type: str = "application/pdf") -> None: ...

    def load(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...


class LocalStorage:
    """Store each file as a normal file below `root`, e.g. storage/resumes/12/v1.pdf."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        # Safety check: a key such as "../../etc/passwd" must not escape the folder.
        if not path.is_relative_to(self.root.resolve()):
            raise ValueError(f"Invalid storage key: {key}")
        return path

    def save(self, key: str, data: bytes, content_type: str = "application/pdf") -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def load(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


class MinioStorage:
    """Store files in a MinIO (or S3) bucket. The bucket is created if it does not exist."""

    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket: str, secure: bool) -> None:
        # Imported here so the `minio` package is only needed when this backend is used.
        from minio import Minio

        self.client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)
        self.bucket = bucket
        self._bucket_checked = False

    def _ensure_bucket(self) -> None:
        if not self._bucket_checked:
            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
            self._bucket_checked = True

    def save(self, key: str, data: bytes, content_type: str = "application/pdf") -> None:
        self._ensure_bucket()
        self.client.put_object(self.bucket, key, io.BytesIO(data), length=len(data), content_type=content_type)

    def load(self, key: str) -> bytes:
        response = self.client.get_object(self.bucket, key)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def delete(self, key: str) -> None:
        self.client.remove_object(self.bucket, key)


@lru_cache
def get_storage() -> Storage:
    """The storage chosen in the settings. Used as a FastAPI dependency, so tests can swap it."""
    settings = get_settings()
    if settings.storage_backend == "minio":
        return MinioStorage(
            settings.minio_endpoint,
            settings.minio_access_key,
            settings.minio_secret_key,
            settings.minio_bucket,
            settings.minio_secure,
        )
    if settings.storage_backend == "local":
        return LocalStorage(settings.local_storage_dir)
    raise ValueError(f"Unknown STORAGE_BACKEND: {settings.storage_backend!r} (use 'local' or 'minio')")
