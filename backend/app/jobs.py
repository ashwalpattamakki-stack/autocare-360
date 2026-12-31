"""Daily reminders. In AWS, EventBridge runs reminders_handler as a Lambda function."""

import uuid
from datetime import date

from . import insights
from .notify import notify
from .repository import recalls, vehicles


def reminders_handler(event=None, context=None) -> int:
    """Send any reminders that are due. Returns how many were sent."""
    sent = 0
    every_recall = recalls.all()
    for vehicle in vehicles.all():
        data = insights.load(vehicle["id"])
        for document in data["documents"]:
            sent += _remind(vehicle, document["name"], "expires", document["expires"], (30, 14, 7, 1))
        service = insights.next_service(vehicle, data)
        if service:
            sent += _remind(vehicle, "Service", "is due", service["date"], (14, 1), service["overdue"])
        for recall in insights.open_recalls(vehicle, every_recall):
            sent += notify_recall(vehicle, recall)
    return sent


def _remind(
    vehicle: dict, name: str, verb: str, due: str, stages: tuple[int, ...], overdue: bool = False
) -> bool:
    days = (date.fromisoformat(due) - date.today()).days
    if overdue or days < 0:
        stage, title = "late", f"{name} is overdue for {vehicle['reg']}"
    else:
        stage = min((s for s in stages if days <= s), default=None)
        if stage is None:
            return False
        title = f"{name} {verb} soon for {vehicle['reg']}"
    # A predicted service date moves daily, so only the month goes in its key.
    period = due[:7] if name == "Service" else due
    key = _key("reminder", vehicle["id"], name, period, str(stage))
    return notify(vehicle["owner_id"], title, f"{name} date: {due}.", key)


def notify_recall(vehicle: dict, recall: dict) -> bool:
    return notify(
        vehicle["owner_id"],
        f"Safety recall for {vehicle['reg']}",
        f"{recall['make']} {recall['model']}: {recall['issue']}. Contact a dealer.",
        _key("recall", vehicle["id"], recall["id"]),
    )


def _key(*parts: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "|".join(parts)))
