"""Background work. In AWS both handlers run as Lambda functions.

receipts_handler   triggered by SQS, reads a receipt with Textract
reminders_handler  triggered daily by EventBridge
"""

import json
import logging
import re
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from botocore.exceptions import ClientError

from . import aws, config, insights
from .notify import notify
from .repository import recalls, records, vehicles

log = logging.getLogger(__name__)


# --- Receipts -------------------------------------------------------------

def queue_receipt(expense_id: str, key: str) -> None:
    aws.sqs.send_message(
        QueueUrl=aws.queue_url(), MessageBody=json.dumps({"expense_id": expense_id, "key": key})
    )


def drain_queue() -> None:
    """Mock mode only: do what the SQS trigger does in AWS."""
    url = aws.queue_url()
    while messages := aws.sqs.receive_message(QueueUrl=url).get("Messages"):
        receipts_handler({"Records": [{"body": m["Body"]} for m in messages]})
        for message in messages:
            aws.sqs.delete_message(QueueUrl=url, ReceiptHandle=message["ReceiptHandle"])


def receipts_handler(event: dict, context=None) -> None:
    for record in event["Records"]:
        message = json.loads(record["body"])
        try:
            found = _read_receipt(message["key"])
        except ClientError:
            log.exception("Textract could not read a receipt")
            found = {}
        # "check" asks the owner to confirm, since OCR can be wrong.
        status = "check" if "amount" in found else "failed"
        records["expenses"].update(
            message["expense_id"], {**found, "status": status}, expect={"status": "processing"}
        )


def _read_receipt(key: str) -> dict:
    if config.MOCK:
        return {"amount": Decimal("89.50"), "notes": "Sample result (mock mode)"}
    response = aws.textract.analyze_expense(
        Document={"S3Object": {"Bucket": config.S3_BUCKET, "Name": key}}
    )
    return parse_receipt(response)


def parse_receipt(response: dict) -> dict:
    fields = {}
    for document in response["ExpenseDocuments"]:
        for field in document["SummaryFields"]:
            fields.setdefault(field["Type"]["Text"], field.get("ValueDetection", {}).get("Text", ""))
    found = {}
    if match := re.search(r"\d+[.,]\d{2}(?!\d)", re.sub(r"[,.\s](?=\d{3})", "", fields.get("TOTAL", ""))):
        try:
            found["amount"] = Decimal(match[0].replace(",", "."))
        except InvalidOperation:
            pass
    # Day comes first, as on Irish and UK receipts.
    for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d %b %Y"):
        try:
            found["on"] = datetime.strptime(
                fields.get("INVOICE_RECEIPT_DATE", ""), pattern
            ).date().isoformat()
            break
        except ValueError:
            continue
    if vendor := fields.get("VENDOR_NAME"):
        found["notes"] = " ".join(vendor.split())[:100]
    return found


# --- Daily reminders --------------------------------------------------------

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
