"""Demo notifications, so the bell has something to show right after seeding.

They are made by replaying the demo applications and offers through the same
functions the API uses (app/services/notifications.py). It runs only while the
notifications table is empty, so running the seed again adds nothing twice.
"""

from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models import Application, ApplicationStatus, Notification, Offer
from app.services.notifications import notify_application_submitted, notify_offer_made, notify_status_changed


def seed_notifications_demo() -> None:
    db = SessionLocal()
    try:
        if db.scalar(select(func.count()).select_from(Notification)):
            print("Notifications already exist; demo notifications skipped.")
            return
        for application in db.scalars(select(Application).order_by(Application.applied_at)):
            notify_application_submitted(db, application)
            if application.status not in (ApplicationStatus.APPLIED, ApplicationStatus.WITHDRAWN):
                notify_status_changed(db, application)
        for offer in db.scalars(select(Offer).order_by(Offer.offer_id)):
            notify_offer_made(db, offer)
        db.flush()
        # Leave only the newest few unread for each user, like a real inbox.
        for user_id in db.scalars(select(Notification.user_id).distinct()):
            ids = db.scalars(
                select(Notification.notification_id)
                .where(Notification.user_id == user_id)
                .order_by(Notification.notification_id.desc())
                .offset(3)
            )
            for notification_id in ids:
                db.get(Notification, notification_id).is_read = True
        db.commit()
        print("Demo notifications created.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_notifications_demo()
