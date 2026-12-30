"""Garage directory, bookings, job cards, invoices and reviews."""

from datetime import date

from autocare_utils import InvoiceCalculator, InvoiceLine
from fastapi import APIRouter, Depends, HTTPException

from . import files, insights, pdfs, schemas
from .auth import current_user, require
from .notify import notify
from .repository import bookings, garages, jobs, records, reviews, vehicles

router = APIRouter(tags=["garage"])
owner = require("owner")
garage_user = require("garage")

CHANGED = "This was already changed. Refresh and try again."


# --- Directory and profile ----------------------------------------------------

@router.get("/garages")
def list_garages(user: dict = Depends(current_user)):
    result = []
    for garage in garages.all():
        if garage["approved"]:
            found = sorted(
                reviews.find("garage_id", garage["id"]), key=lambda r: r["created_at"], reverse=True
            )
            average = round(float(sum(r["rating"] for r in found)) / len(found), 1) if found else None
            result.append({**garage, "rating": average, "reviews": found})
    return sorted(result, key=lambda g: g["name"].casefold())


@router.get("/garage")
def my_garage(user: dict = Depends(garage_user)):
    garage = garages.get(user["id"])
    if not garage:
        raise HTTPException(404, "This garage was removed by an admin")
    return garage


@router.put("/garage")
def edit_garage(body: schemas.GarageProfile, garage: dict = Depends(my_garage)):
    return garages.update(garage["id"], body.item())


# --- Bookings -------------------------------------------------------------------

@router.get("/bookings")
def list_bookings(user: dict = Depends(current_user)):
    if user["role"] == "admin":
        raise HTTPException(403, "Admins don't have bookings")
    items = bookings.find(f"{user['role']}_id", user["id"])
    for item in items:
        if user["role"] == "owner" and item["status"] in ("Accepted", "Completed"):
            job = jobs.get(item["id"])
            item["job_status"] = job and job["status"]
            item["invoice"] = job and job.get("invoice")
            item["review"] = reviews.get(item["id"])
    return sorted(items, key=lambda b: (b["on"], b["time"]), reverse=True)


@router.post("/bookings", status_code=201)
def request_booking(body: schemas.Booking, user: dict = Depends(owner)):
    vehicle, garage = vehicles.get(body.vehicle_id), garages.get(body.garage_id)
    if not vehicle or vehicle["owner_id"] != user["id"]:
        raise HTTPException(404, "Vehicle not found")
    if not garage or not garage["approved"]:
        raise HTTPException(404, "Garage not found")
    _not_past(body.on)
    booking = bookings.create({
        **body.item(), "owner_id": user["id"], "status": "Requested",
        # Copied so the booking still reads correctly if a name changes later.
        "owner_name": user["name"], "garage_name": garage["name"],
        "vehicle_label": f"{vehicle['reg']} {vehicle['make']} {vehicle['model']}",
    })
    notify(garage["id"], "New booking request", _describe(booking))
    return booking


@router.post("/bookings/{booking_id}/action")
def act_on_booking(
    booking_id: str, body: schemas.BookingAction, user: dict = Depends(current_user)
):
    booking = bookings.get(booking_id)
    if not booking or user["id"] not in (booking["owner_id"], booking["garage_id"]):
        raise HTTPException(404, "Booking not found")
    allowed = {
        ("garage", "accept", "Requested"): "Accepted",
        ("garage", "reject", "Requested"): "Rejected",
        ("garage", "propose", "Requested"): "Proposed",
        ("owner", "accept", "Proposed"): "Accepted",
        ("owner", "cancel", "Requested"): "Cancelled",
        ("owner", "cancel", "Proposed"): "Cancelled",
        ("owner", "cancel", "Accepted"): "Cancelled",
    }
    old = booking["status"]
    new = allowed.get((user["role"], body.action, old))
    if not new:
        raise HTTPException(409, f"You can't {body.action} a booking that is {old.lower()}")
    if new == "Cancelled" and old == "Accepted":
        # Claiming the job first stops the garage starting work at the same moment.
        if not jobs.update(booking_id, {"status": "Cancelled"}, expect={"status": "Booked"}):
            raise HTTPException(409, "Work has already started, so contact the garage")
    changes = {"status": new}
    if new == "Proposed":
        _not_past(body.on)
        changes |= {"on": body.on.isoformat(), "time": body.time}
    booking = bookings.update(booking_id, changes, expect={"status": old})
    if not booking:
        raise HTTPException(409, CHANGED)
    if new == "Accepted":
        copied = ("owner_id", "owner_name", "garage_id", "vehicle_id", "vehicle_label", "type", "on")
        jobs.create(
            {**{k: booking[k] for k in copied}, "status": "Booked", "km": None, "work": "", "lines": []},
            id=booking_id,
        )
    other = booking["garage_id"] if user["role"] == "owner" else booking["owner_id"]
    notify(other, f"Booking {new.lower()}", _describe(booking))
    return booking


def _describe(booking: dict) -> str:
    return (
        f"{booking['type']} for {booking['vehicle_label']} at {booking['garage_name']}, "
        f"{booking['on']} {booking['time']}."
    )


def _not_past(day: date) -> None:
    if day < date.today():
        raise HTTPException(422, "Choose a date that isn't in the past")


# --- Job cards --------------------------------------------------------------------

def own_job(job_id: str, user: dict = Depends(garage_user)) -> dict:
    job = jobs.get(job_id)
    if not job or job["garage_id"] != user["id"]:
        raise HTTPException(404, "Job card not found")
    return job


@router.get("/jobs")
def list_jobs(user: dict = Depends(garage_user)):
    items = [j for j in jobs.find("garage_id", user["id"]) if j["status"] != "Cancelled"]
    return sorted(items, key=lambda j: j["on"], reverse=True)


@router.put("/jobs/{job_id}")
def edit_job(body: schemas.Job, job: dict = Depends(own_job)):
    if job.get("invoice"):
        raise HTTPException(409, "The invoice has been issued, so this job can't change")
    if job["status"] == "Cancelled":
        raise HTTPException(409, "This job was cancelled")
    if body.km is not None and vehicles.get(job["vehicle_id"]):
        _check_km(job, body.km)
    return jobs.update(job["id"], body.item())


def _check_km(job: dict, km: int) -> None:
    try:
        insights.check_odometer(job["vehicle_id"], {"on": date.today().isoformat(), "km": km})
    except ValueError:
        raise HTTPException(422, "This mileage is lower than one already recorded for the car")


@router.post("/jobs/{job_id}/status")
def move_job(body: schemas.JobStatus, job: dict = Depends(own_job)):
    previous = {"In Progress": "Booked", "Ready": "In Progress", "Collected": "Ready"}[body.status]
    if job["status"] != previous:
        raise HTTPException(409, f"A job must be {previous} before it is {body.status}")
    if body.status == "Collected":
        if not job.get("invoice") or job["km"] is None:
            raise HTTPException(409, "Record the mileage and issue the invoice first")
        _check_km(job, int(job["km"]))
    updated = jobs.update(job["id"], {"status": body.status}, expect={"status": previous})
    if not updated:
        raise HTTPException(409, CHANGED)
    if body.status == "Ready":
        notify(job["owner_id"], "Your car is ready", f"{job['vehicle_label']} can be collected.")
    if body.status == "Collected":
        _add_to_history(job)
        bookings.update(job["id"], {"status": "Completed"})
    return updated


def _add_to_history(job: dict) -> None:
    if vehicles.get(job["vehicle_id"]):
        # Reusing the job's id means a retry can't add the service twice.
        records["services"].create({
            "vehicle_id": job["vehicle_id"], "on": date.today().isoformat(), "km": job["km"],
            "type": job["type"], "garage": garages.get(job["garage_id"])["name"],
            "cost": job["invoice"]["total"], "checklist": [], "notes": job["work"],
        }, id=job["id"])


# --- Invoices -----------------------------------------------------------------------

@router.post("/jobs/{job_id}/invoice", status_code=201)
def issue_invoice(job: dict = Depends(own_job)):
    if job.get("invoice"):
        raise HTTPException(409, "An invoice has already been issued")
    if job["status"] != "Ready" or not job["lines"] or job["km"] is None:
        raise HTTPException(409, "Mark the job Ready, with its mileage and at least one line, first")
    totals = InvoiceCalculator().calculate([InvoiceLine(**line) for line in job["lines"]])
    number, issued = "INV-" + job["id"][:8].upper(), date.today().isoformat()
    key = f"invoices/{job['id']}.pdf"
    pdf = pdfs.invoice(
        job, garages.get(job["garage_id"]), number, issued, totals.net, totals.vat, totals.total
    )
    files.save(key, pdf, "application/pdf")
    updated = jobs.update(job["id"], {"file_key": key, "invoice": {
        "number": number, "issued": issued, "net": totals.net, "vat": totals.vat,
        "total": totals.total, "paid": False,
    }})
    notify(
        job["owner_id"], f"Invoice {number}",
        f"€{totals.total} for {job['vehicle_label']}. Open your bookings to download it.",
    )
    return updated


@router.put("/jobs/{job_id}/paid")
def mark_paid(body: schemas.Paid, job: dict = Depends(own_job)):
    if not job.get("invoice"):
        raise HTTPException(409, "There is no invoice yet")
    return jobs.update(job["id"], {"invoice": {**job["invoice"], "paid": body.paid}})


@router.get("/jobs/{job_id}/invoice")
def download_invoice(job_id: str, user: dict = Depends(current_user)):
    job = jobs.get(job_id)
    if not job or user["id"] not in (job["owner_id"], job["garage_id"]):
        raise HTTPException(404, "Invoice not found")
    return files.download(job.get("file_key"))


# --- Reviews ----------------------------------------------------------------------------

@router.put("/bookings/{booking_id}/review")
def save_review(booking_id: str, body: schemas.Review, user: dict = Depends(owner)):
    booking = bookings.get(booking_id)
    if not booking or booking["owner_id"] != user["id"]:
        raise HTTPException(404, "Booking not found")
    if booking["status"] != "Completed":
        raise HTTPException(409, "You can review a garage once the job is finished")
    author = {"garage_id": booking["garage_id"], "author": user["name"]}
    # One review per booking: create it, or update the one already there.
    return reviews.create({**body.item(), **author}, id=booking_id) or reviews.update(
        booking_id, body.item()
    )


@router.delete("/bookings/{booking_id}/review", status_code=204)
def delete_review(booking_id: str, user: dict = Depends(owner)):
    booking = bookings.get(booking_id)
    if not booking or booking["owner_id"] != user["id"]:
        raise HTTPException(404, "Booking not found")
    reviews.delete(booking_id)
