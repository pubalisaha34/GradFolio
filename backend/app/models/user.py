"""User accounts and notifications (ER Part A)."""

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import Role
from app.models.types import str_enum

if TYPE_CHECKING:
    from app.models.company import RecruiterProfile
    from app.models.student import StudentProfile


class User(TimestampMixin, Base):
    """Login data common to every role.

    Role-specific data lives in a separate profile table (StudentProfile or
    RecruiterProfile), so this table has no empty, role-only columns.
    """

    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(str_enum(Role))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # 1 : 1 profiles (only the one matching the role will exist)
    student_profile: Mapped["StudentProfile | None"] = relationship(back_populates="user", uselist=False)
    recruiter_profile: Mapped["RecruiterProfile | None"] = relationship(back_populates="user", uselist=False)
    # 1 : N
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user", cascade="all, delete-orphan")

    @property
    def display_name(self) -> str:
        """The person's name if their profile has one, otherwise their email."""
        profile = self.student_profile or self.recruiter_profile
        return profile.full_name if profile else self.email


class Notification(TimestampMixin, Base):
    """An in-app message for one user (the bell in the app shell).

    Created by app/services/notifications.py when something happens that the user
    should know about. `type` says which event it was (see NotificationType) and
    `link` is the page in the web app that the notification opens.
    """

    __tablename__ = "notifications"
    # The bell asks "how many unread notifications does this user have?" on every page.
    __table_args__ = (Index("ix_notifications_user_id_is_read", "user_id", "is_read"),)

    notification_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(50))  # a NotificationType value, e.g. "shortlisted"
    title: Mapped[str | None] = mapped_column(String(200))  # short headline, e.g. "You were shortlisted"
    message: Mapped[str] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(300))  # web app path, e.g. "/student/applications"
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped[User] = relationship(back_populates="notifications")
