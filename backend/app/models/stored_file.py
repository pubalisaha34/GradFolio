"""Uploaded files kept inside PostgreSQL (STORAGE_BACKEND=database).

Free hosting services (such as Render's free plan) wipe their disk whenever the app
restarts or goes to sleep, so resume PDFs saved as normal files would disappear.
With STORAGE_BACKEND=database each PDF is stored in this table instead, next to the
rest of the data, so it survives restarts. See app/services/storage.py.
"""

from datetime import datetime

from sqlalchemy import DateTime, LargeBinary, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StoredFile(Base):
    __tablename__ = "stored_files"

    # The storage key, e.g. "resumes/12/v1-ab12cd34.pdf" (the same as resumes.file_key).
    file_key: Mapped[str] = mapped_column(String(300), primary_key=True)
    content_type: Mapped[str] = mapped_column(String(100), default="application/pdf")
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
