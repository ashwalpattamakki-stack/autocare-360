"""Garage approval, recalls and system totals."""

import csv
import io

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import ValidationError

from . import insights, schemas
from .auth import require
from .jobs import notify_recall
from .notify import notify
from .repository import bookings, garages, recalls, users, vehicles

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require("admin"))])

MAX_CSV_BYTES = 1024 * 1024


@router.get("/overview")
def overview():
    return {
        "users": len(users.all()), "vehicles": len(vehicles.all()), "bookings": len(bookings.all()),
        "garages": sorted(garages.all(), key=lambda g: (g["approved"], g["name"].casefold())),
        "recalls": sorted(recalls.all(), key=lambda r: r["created_at"], reverse=True),
    }


@router.put("/garages/{garage_id}")
def edit_garage(garage_id: str, body: schemas.GarageProfile):
    return _found(garages.update(garage_id, body.item()))


@router.put("/garages/{garage_id}/approval")
def approve_garage(garage_id: str, body: schemas.Approval):
    garage = _found(garages.update(garage_id, {"approved": body.approved}))
    if body.approved:
        notify(garage_id, "Your garage is approved", "Car owners can now book with you.")
    return garage


@router.delete("/garages/{garage_id}", status_code=204)
def delete_garage(garage_id: str):
    if bookings.find("garage_id", garage_id):
        raise HTTPException(409, "This garage has bookings. Remove its approval instead.")
    garages.delete(garage_id)


def _found(garage: dict | None) -> dict:
    if not garage:
        raise HTTPException(404, "Garage not found")
    return garage


@router.post("/recalls", status_code=201)
def add_recall(body: schemas.Recall):
    return {"added": 1, "notified": _publish([body])}


@router.post("/recalls/upload", status_code=201)
def upload_recalls(file: UploadFile):
    """CSV columns: make, model, year_from, year_to, issue. All rows are checked first."""
    content = file.file.read(MAX_CSV_BYTES + 1)
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(413, "The file is larger than 1 MB")
    line = 1
    try:
        rows = []
        for line, row in enumerate(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))), 2):
            rows.append(schemas.Recall.model_validate(row))
    except (UnicodeDecodeError, csv.Error, ValidationError, TypeError):
        raise HTTPException(
            422, f"Problem at line {line}. Columns: make, model, year_from, year_to, issue"
        )
    if not rows:
        raise HTTPException(422, "The file has no recalls")
    return {"added": len(rows), "notified": _publish(rows)}


def _publish(rows: list[schemas.Recall]) -> int:
    every_vehicle, notified = vehicles.all(), 0
    for row in rows:
        recall = recalls.create(row.item())
        for vehicle in every_vehicle:
            if insights.recall_matches(recall, vehicle):
                notified += notify_recall(vehicle, recall)
    return notified


@router.delete("/recalls/{recall_id}", status_code=204)
def delete_recall(recall_id: str):
    recalls.delete(recall_id)
