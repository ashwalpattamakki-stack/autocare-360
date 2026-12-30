"""Vehicles, their records, and the owner dashboard."""

from datetime import date

from autocare_utils import CostAnalyzer
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, UploadFile

from . import config, files, insights, jobs, pdfs, schemas
from .auth import require
from .repository import bookings, recalls, records, vehicles

router = APIRouter(tags=["owner"])
owner = require("owner")


def own_vehicle(vehicle_id: str, user: dict = Depends(owner)) -> dict:
    vehicle = vehicles.get(vehicle_id)
    # The same answer either way, so ids of other people's cars aren't revealed.
    if not vehicle or vehicle["owner_id"] != user["id"]:
        raise HTTPException(404, "Vehicle not found")
    return vehicle


@router.get("/dashboard")
def dashboard(user: dict = Depends(owner)):
    every_recall = recalls.all()
    cars, spending = [], []
    for vehicle in vehicles.find("owner_id", user["id"]):
        data = insights.load(vehicle["id"])
        cars.append(insights.summarise(vehicle, data, every_recall))
        spending += insights.expenses(data)
    costs = CostAnalyzer(spending)
    return {
        "vehicles": sorted(cars, key=lambda c: c["created_at"]),
        "total": costs.total,
        "by_month": costs.by_month(),
        "by_category": costs.by_category(),
    }


# --- Vehicles ---------------------------------------------------------------

@router.get("/vehicles")
def list_vehicles(user: dict = Depends(owner)):
    return sorted(vehicles.find("owner_id", user["id"]), key=lambda v: v["created_at"])


@router.post("/vehicles", status_code=201)
def add_vehicle(body: schemas.Vehicle, user: dict = Depends(owner)):
    return vehicles.create({**body.item(), "owner_id": user["id"], "recalls_fixed": []})


@router.get("/vehicles/{vehicle_id}")
def get_vehicle(vehicle: dict = Depends(own_vehicle)):
    return insights.summary(vehicle)


@router.put("/vehicles/{vehicle_id}")
def edit_vehicle(body: schemas.Vehicle, vehicle: dict = Depends(own_vehicle)):
    return vehicles.update(vehicle["id"], body.item())


@router.delete("/vehicles/{vehicle_id}", status_code=204)
def delete_vehicle(vehicle: dict = Depends(own_vehicle)):
    active = ("Requested", "Proposed", "Accepted")
    if any(b["status"] in active for b in bookings.find("vehicle_id", vehicle["id"])):
        raise HTTPException(409, "This car has an active booking. Cancel or finish it first.")
    for kind, items in insights.load(vehicle["id"]).items():
        for item in items:
            files.delete(item.get("file_key"))
            records[kind].delete(item["id"])
    vehicles.delete(vehicle["id"])


@router.post("/vehicles/{vehicle_id}/recalls/{recall_id}/fixed")
def recall_fixed(recall_id: str, vehicle: dict = Depends(own_vehicle)):
    fixed = {*vehicle.get("recalls_fixed", []), recall_id}
    vehicles.update(vehicle["id"], {"recalls_fixed": sorted(fixed)})
    return insights.summary(vehicles.get(vehicle["id"]))


@router.get("/vehicles/{vehicle_id}/report")
def history_report(vehicle: dict = Depends(own_vehicle)):
    services = records["services"].find("vehicle_id", vehicle["id"])
    return Response(pdfs.history(vehicle, services), media_type="application/pdf")


# --- Files (declared before the general record routes) -----------------------

@router.post("/vehicles/{vehicle_id}/receipts", status_code=202)
def upload_receipt(
    file: UploadFile, background: BackgroundTasks, vehicle: dict = Depends(own_vehicle)
):
    """Store the receipt, then let the queue worker fill in the details."""
    expense = records["expenses"].create({
        "vehicle_id": vehicle["id"], "on": date.today().isoformat(), "category": "Other",
        "amount": 0, "notes": "", "status": "processing",
    })
    try:
        key = files.save_upload(file, f"receipts/{vehicle['id']}/{expense['id']}")
    except HTTPException:
        records["expenses"].delete(expense["id"])
        raise
    expense = records["expenses"].update(expense["id"], {"file_key": key})
    jobs.queue_receipt(expense["id"], key)
    if config.MOCK:
        background.add_task(jobs.drain_queue)
    return expense


def _record(kind: str, record_id: str, vehicle: dict) -> dict:
    record = records[kind].get(record_id)
    if not record or record["vehicle_id"] != vehicle["id"]:
        raise HTTPException(404, "Record not found")
    return record


@router.post("/vehicles/{vehicle_id}/documents/{record_id}/file")
def upload_document(record_id: str, file: UploadFile, vehicle: dict = Depends(own_vehicle)):
    document = _record("documents", record_id, vehicle)
    key = files.save_upload(file, f"documents/{vehicle['id']}/{record_id}")
    if document.get("file_key") != key:
        files.delete(document.get("file_key"))
    return records["documents"].update(record_id, {"file_key": key})


def _add_file_download(kind: str) -> None:
    @router.get(f"/vehicles/{{vehicle_id}}/{kind}/{{record_id}}/file", name=f"download_{kind}")
    def download(record_id: str, vehicle: dict = Depends(own_vehicle)):
        return files.download(_record(kind, record_id, vehicle).get("file_key"))


# --- CRUD for each kind of record -------------------------------------------

def _add_crud(kind: str, model: type[schemas.Body]) -> None:
    repo, path = records[kind], f"/vehicles/{{vehicle_id}}/{kind}"

    def check(vehicle: dict, item: dict, record_id: str | None = None) -> None:
        if kind in insights.ODOMETER_KINDS:
            if item["on"] > date.today().isoformat():
                raise HTTPException(422, "The date can't be in the future")
            try:
                insights.check_odometer(vehicle["id"], item, record_id)
            except ValueError:
                raise HTTPException(
                    422, "This mileage doesn't fit the car's other readings. Check the date and km."
                )

    @router.get(path, name=f"list_{kind}")
    def list_records(vehicle: dict = Depends(own_vehicle)):
        items = repo.find("vehicle_id", vehicle["id"])
        return sorted(items, key=lambda r: (r.get("on") or r["expires"], r["created_at"]), reverse=True)

    @router.post(path, status_code=201, name=f"add_{kind}")
    def add(body: model, vehicle: dict = Depends(own_vehicle)):
        item = body.item()
        check(vehicle, item)
        return repo.create({**item, "vehicle_id": vehicle["id"]})

    @router.put(path + "/{record_id}", name=f"edit_{kind}")
    def edit(record_id: str, body: model, vehicle: dict = Depends(own_vehicle)):
        _record(kind, record_id, vehicle)
        item = body.item()
        check(vehicle, item, record_id)
        if kind == "expenses":
            item["status"] = "done"  # the owner has checked any scanned values
        return repo.update(record_id, item)

    @router.delete(path + "/{record_id}", status_code=204, name=f"delete_{kind}")
    def remove(record_id: str, vehicle: dict = Depends(own_vehicle)):
        record = _record(kind, record_id, vehicle)
        files.delete(record.get("file_key"))
        repo.delete(record_id)


for _kind, _model in {
    "services": schemas.Service, "mileage": schemas.Mileage, "fuel": schemas.Fuel,
    "expenses": schemas.Expense, "documents": schemas.Document,
}.items():
    _add_crud(_kind, _model)
_add_file_download("documents")
_add_file_download("expenses")
