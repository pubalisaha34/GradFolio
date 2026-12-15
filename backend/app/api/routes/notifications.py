"""In-app notifications for the logged-in user (all four roles).

Access rule: every user sees and changes only their OWN notifications. The user comes
from the login token, so there is no user id in any of these paths; another user's
notification answers 404, as if it did not exist.

    GET    /notifications                 newest first (?unread_only=true, ?limit=, ?offset=)
    GET    /notifications/unread-count    the number on the bell
    POST   /notifications/{id}/read       mark one as read
    POST   /notifications/{id}/unread     mark one as unread again
    POST   /notifications/read-all        mark all as read
    DELETE /notifications/{id}            remove one
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Notification, User
from app.schemas.notification import MarkedRead, NotificationList, NotificationOut, UnreadCount

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _unread_count(db: Session, user: User) -> int:
    query = select(func.count()).select_from(Notification).where(
        Notification.user_id == user.user_id, Notification.is_read.is_(False)
    )
    return db.scalar(query) or 0


def _own(db: Session, user: User, notification_id: int) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return notification


@router.get("", response_model=NotificationList)
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationList:
    where = [Notification.user_id == user.user_id]
    if unread_only:
        where.append(Notification.is_read.is_(False))
    total = db.scalar(select(func.count()).select_from(Notification).where(*where)) or 0
    rows = db.scalars(
        select(Notification)
        .where(*where)
        .order_by(Notification.created_at.desc(), Notification.notification_id.desc())
        .limit(limit)
        .offset(offset)
    )
    return NotificationList(
        items=[NotificationOut.model_validate(n) for n in rows],
        unread_count=_unread_count(db, user),
        total=total,
    )


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UnreadCount:
    return UnreadCount(unread_count=_unread_count(db, user))


@router.post("/read-all", response_model=MarkedRead)
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> MarkedRead:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return MarkedRead(marked=result.rowcount or 0, unread_count=0)


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notification = _own(db, user, notification_id)
    notification.is_read = True
    db.commit()
    return notification


@router.post("/{notification_id}/unread", response_model=NotificationOut)
def mark_unread(notification_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notification = _own(db, user, notification_id)
    notification.is_read = False
    db.commit()
    return notification


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notification(
    notification_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    db.delete(_own(db, user, notification_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
