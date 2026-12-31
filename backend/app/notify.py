"""In-app notifications, each also queued as an email."""

from .mail import queue_email
from .repository import notifications, users


def notify(user_id: str, title: str, body: str, key: str | None = None) -> bool:
    """Notify a user. With a key, the same message is only ever sent once."""
    if not notifications.create(
        {"user_id": user_id, "title": title, "body": body, "read": False}, id=key
    ):
        return False
    user = users.get(user_id)
    if user:
        queue_email(user["email"], title, body)
    return True
