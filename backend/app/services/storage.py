"""File storage for uploaded resumes (DFD step 3.2).

The rest of the code only ever calls three functions on a storage object:

    storage.save(key, data)   # store bytes under a name ("key")
    storage.load(key)         # get the bytes back
    storage.delete(key)       # remove them

Two storage classes implement these, so the code does not care where files live:

- `LocalStorage`  keeps files in a folder on disk. Good for development and tests.
- `MinioStorage`  keeps files in MinIO, an S3-compatible object store (optional in
  Docker Compose). The same class works with AWS S3 by changing the endpoint.
  When STORAGE_BACKEND is "minio", it is wrapped in `FallbackStorage`, so uploads
  still work on local disk if MinIO is not running.
- `DatabaseStorage` keeps files in the `stored_files` table in PostgreSQL. Used for
  online hosting (see DEPLOY.md), where the server's disk is wiped on every restart.

Which one is used is decided by the STORAGE_BACKEND setting (see app/core/config.py).
The database only stores the key (`resumes.file_key`), never the PDF itself.
"""

import io
import logging
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings

log = logging.getLogger(__name__)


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
        import urllib3
        from minio import Minio

        # Short time-outs and one retry, so an unreachable MinIO fails fast and
        # FallbackStorage can switch to local disk without the student waiting.
        http_client = urllib3.PoolManager(
            timeout=urllib3.Timeout(connect=3, read=30),
            retries=urllib3.Retry(total=1, backoff_factor=0.2, status_forcelist=[500, 502, 503, 504]),
        )
        self.client = Minio(
            endpoint, access_key=access_key, secret_key=secret_key, secure=secure, http_client=http_client
        )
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


class FallbackStorage:
    """Use MinIO, but keep working on local disk whenever MinIO cannot be reached.

    Uploads must never fail just because the file server is down or was not started,
    so every save that MinIO refuses goes to the local folder instead (with a warning
    in the backend log). Loading looks in MinIO first, then in the local folder.
    """

    def __init__(self, primary: Storage, backup: LocalStorage) -> None:
        self.primary = primary
        self.backup = backup

    def save(self, key: str, data: bytes, content_type: str = "application/pdf") -> None:
        try:
            self.primary.save(key, data, content_type)
        except Exception as error:  # connection refused, unknown host, timeout, ...
            log.warning("MinIO unavailable (%s); saving %s on local disk instead", error, key)
            self.backup.save(key, data, content_type)

    def load(self, key: str) -> bytes:
        try:
            return self.primary.load(key)
        except Exception:
            return self.backup.load(key)

    def delete(self, key: str) -> None:
        for storage in (self.primary, self.backup):
            try:
                storage.delete(key)
            except Exception:
                pass


class DatabaseStorage:
    """Store each file as a row of the `stored_files` table (app/models/stored_file.py).

    Free hosting plans give the app a disk that is wiped whenever it restarts or sleeps,
    but the database is kept, so the PDFs are kept there. Resumes are at most a few MB
    (MAX_RESUME_SIZE_MB), which PostgreSQL handles without trouble.
    """

    def __init__(self, session_factory=None) -> None:
        if session_factory is None:
            from app.db.session import SessionLocal

            session_factory = SessionLocal
        self.session_factory = session_factory

    def save(self, key: str, data: bytes, content_type: str = "application/pdf") -> None:
        from app.models.stored_file import StoredFile

        with self.session_factory() as db:
            db.merge(StoredFile(file_key=key, data=data, content_type=content_type))
            db.commit()

    def load(self, key: str) -> bytes:
        from app.models.stored_file import StoredFile

        with self.session_factory() as db:
            row = db.get(StoredFile, key)
            if row is None:
                raise FileNotFoundError(key)
            return row.data

    def delete(self, key: str) -> None:
        from app.models.stored_file import StoredFile

        with self.session_factory() as db:
            row = db.get(StoredFile, key)
            if row is not None:
                db.delete(row)
                db.commit()


@lru_cache
def get_storage() -> Storage:
    """The storage chosen in the settings. Used as a FastAPI dependency, so tests can swap it."""
    settings = get_settings()
    if settings.storage_backend == "minio":
        minio = MinioStorage(
            settings.minio_endpoint,
            settings.minio_access_key,
            settings.minio_secret_key,
            settings.minio_bucket,
            settings.minio_secure,
        )
        return FallbackStorage(minio, LocalStorage(settings.local_storage_dir))
    if settings.storage_backend == "local":
        return LocalStorage(settings.local_storage_dir)
    if settings.storage_backend == "database":
        return DatabaseStorage()
    raise ValueError(f"Unknown STORAGE_BACKEND: {settings.storage_backend!r} (use 'local', 'minio' or 'database')")
