"""End-to-end API tests against simulated AWS."""

import json
from datetime import date, timedelta
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app import aws, config, demo, jobs, mail
from app.main import app
from app.notify import notify

PDF = b"%PDF-1.4 test"
TODAY = date.today()


def day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


class User:
    def __init__(self, client, response):
        assert response.status_code in (200, 201), response.text
        self.client, self.id = client, response.json()["user"]["id"]
        self.headers = {"Authorization": "Bearer " + response.json()["token"]}

    def __call__(self, method, path, expect=200, **kwargs):
        r = self.client.request(method, "/api" + path, headers=self.headers, **kwargs)
        assert r.status_code == expect, r.text
        return r.json() if r.content and "json" in r.headers.get("content-type", "") else r.content


def signup(client, role="owner", name="Test"):
    return User(client, client.post("/api/auth/signup", json={
        "name": name, "email": f"{uuid4()}@example.com", "password": "long-enough", "role": role}))


def login(client, email):
    return User(client, client.post("/api/auth/login", json={"email": email, "password": demo.PASSWORD}))


@pytest.fixture
def owner(client):
    return signup(client)


def add_car(user, **changes):
    car = {"reg": "a1", "make": "Ford", "model": "Focus", "year": 2019, "fuel": "petrol", **changes}
    return user("POST", "/vehicles", 201, json=car)["id"]


def test_accounts(client):
    body = {"name": "A", "email": f"{uuid4()}@example.com", "password": "long-enough", "role": "owner"}
    assert client.post("/api/auth/signup", json=body).status_code == 201
    again = {**body, "email": body["email"].upper()}
    assert client.post("/api/auth/signup", json=again).status_code == 409
    assert client.post("/api/auth/signup", json={**body, "role": "admin"}).status_code == 422
    assert client.post("/api/auth/login", json={"email": body["email"], "password": "x"}).status_code == 401
    assert client.get("/api/vehicles").status_code == 401
    assert client.get("/api/vehicles", headers={"Authorization": "Bearer bad"}).status_code == 401


def test_roles_are_enforced(client, owner):
    owner("GET", "/admin/overview", 403)
    owner("GET", "/jobs", 403)
    login(client, "garage@example.com")("GET", "/vehicles", 403)


def test_vehicle_crud_and_privacy(client, owner):
    car = add_car(owner)
    path = f"/vehicles/{car}"
    assert owner("GET", path)["reg"] == "A1"
    edit = {"reg": "B2", "make": "Ford", "model": "Focus", "year": 2019, "fuel": "petrol"}
    assert owner("PUT", path, json=edit)["reg"] == "B2"
    owner("PUT", path, 422, json={**edit, "vin": "TOO-SHORT"})
    stranger = signup(client)
    for method in ("GET", "DELETE"):
        stranger(method, path, 404)
    stranger("GET", path + "/services", 404)
    owner("DELETE", path, 204)
    owner("GET", path, 404)


@pytest.mark.parametrize("kind,body,change", [
    ("services", {"on": day(-1), "km": 10, "type": "Oil", "cost": 9.99}, {"cost": 12.5}),
    ("mileage", {"on": day(-1), "km": 10}, {"km": 20}),
    ("fuel", {"on": day(-1), "km": 10, "litres": 30.5, "cost": 50}, {"litres": 31}),
    ("expenses", {"on": day(-1), "category": "Tax", "amount": 100}, {"amount": 90.1}),
    ("documents", {"name": "NCT", "expires": day(5)}, {"name": "Tax"}),
])
def test_record_crud(client, owner, kind, body, change):
    car = add_car(owner)
    base = f"/vehicles/{car}/{kind}"
    item = owner("POST", base, 201, json=body)
    edited = owner("PUT", f"{base}/{item['id']}", json={**body, **change})
    assert {k: edited[k] for k in change} == change
    other_car = add_car(owner)
    owner("DELETE", f"/vehicles/{other_car}/{kind}/{item['id']}", 404)
    assert len(owner("GET", base)) == 1
    owner("DELETE", f"{base}/{item['id']}", 204)
    assert owner("GET", base) == []


def test_mileage_must_make_sense(owner):
    base = f"/vehicles/{add_car(owner)}"
    owner("POST", base + "/mileage", 201, json={"on": day(-10), "km": 1000})
    owner("POST", base + "/fuel", 422, json={"on": day(-5), "km": 900, "litres": 1, "cost": 1})
    owner("POST", base + "/mileage", 422, json={"on": day(1), "km": 2000})


def test_dashboard(owner):
    car = add_car(owner)
    base = f"/vehicles/{car}"
    owner("POST", base + "/services", 201, json={"on": day(-500), "km": 1000, "type": "Full", "cost": 100})
    owner("POST", base + "/fuel", 201, json={"on": day(-20), "km": 2000, "litres": 40, "cost": 60})
    owner("POST", base + "/fuel", 201, json={"on": day(-10), "km": 2600, "litres": 40, "cost": 60.5})
    owner("POST", base + "/documents", 201, json={"name": "NCT", "expires": day(-1)})
    data = owner("GET", "/dashboard")
    vehicle = data["vehicles"][0]
    assert data["total"] == 220.5
    assert data["by_category"] == {"Fuel": 120.5, "Services": 100}
    assert vehicle["next_service"]["overdue"] and vehicle["health"]["score"] == 55
    assert vehicle["economy"]["km_per_litre"] == 15
    assert owner("GET", base + "/report").startswith(b"%PDF")


def test_files_and_receipts(owner):
    base = f"/vehicles/{add_car(owner)}"
    doc = owner("POST", base + "/documents", 201, json={"name": "NCT", "expires": day(5)})
    path = f"{base}/documents/{doc['id']}/file"
    owner("GET", path, 404)
    owner("POST", path, 415, files={"file": ("a.pdf", b"<html>")})
    owner("POST", path, files={"file": ("a.pdf", PDF)})
    assert owner("GET", path) == PDF

    owner("POST", base + "/receipts", 415, files={"file": ("a.png", b"no")})
    owner("POST", base + "/receipts", 201, files={"file": ("a.pdf", PDF)})
    [expense] = owner("GET", base + "/expenses")
    assert expense["status"] == "draft"
    assert owner("GET", f"{base}/expenses/{expense['id']}/file") == PDF
    body = {"on": day(0), "category": "Repairs", "amount": 72.5}
    assert owner("PUT", f"{base}/expenses/{expense['id']}", json=body)["status"] == "done"
    assert owner("GET", "/dashboard")["total"] == 72.5


def test_garage_signup_alerts_admins(client, monkeypatch):
    sent = []
    monkeypatch.setattr(aws.sns, "publish", lambda **message: sent.append(message))
    signup(client)
    assert sent == []
    signup(client, "garage", "Alert Garage")
    [message] = sent
    assert message["TopicArn"] == config.SNS_TOPIC and "Alert Garage" in message["Message"]


def test_emails_go_through_the_queue(owner):
    before = aws.ses.get_send_quota()["SentLast24Hours"]
    notify(owner.id, "Hello", "Test")
    assert aws.ses.get_send_quota()["SentLast24Hours"] == before + 1
    left = aws.sqs.get_queue_attributes(
        QueueUrl=aws.queue_url(), AttributeNames=["ApproximateNumberOfMessages"])
    assert left["Attributes"]["ApproximateNumberOfMessages"] == "0"


@pytest.mark.parametrize("code,retried", [("MessageRejected", False), ("Throttling", True)])
def test_only_temporary_email_errors_are_retried(monkeypatch, code, retried):
    def fail(**_):
        raise ClientError({"Error": {"Code": code, "Message": ""}}, "SendEmail")

    monkeypatch.setattr(aws.ses, "send_email", fail)
    event = {"Records": [{"body": json.dumps({"to": "a@example.com", "subject": "s", "body": "b"})}]}
    if retried:
        with pytest.raises(ClientError):
            mail.emails_handler(event)
    else:
        mail.emails_handler(event)


def test_booking_to_review(client, owner):
    garage = login(client, "garage@example.com")
    car = add_car(owner)
    request = {"vehicle_id": car, "garage_id": garage.id, "on": day(3), "time": "10:00", "type": "Full service"}
    owner("POST", "/bookings", 422, json={**request, "on": day(-1)})
    job = owner("POST", "/bookings", 201, json=request)["id"]
    signup(client)("POST", f"/bookings/{job}/action", 404, json={"action": "cancel"})
    owner("POST", f"/bookings/{job}/action", 409, json={"action": "accept"})
    garage("POST", f"/bookings/{job}/action", 422, json={"action": "propose"})
    garage("POST", f"/bookings/{job}/action", json={"action": "propose", "on": day(4), "time": "11:30"})
    owner("POST", f"/bookings/{job}/action", json={"action": "accept"})
    owner("DELETE", f"/vehicles/{car}", 409)

    garage("POST", f"/jobs/{job}/status", 409, json={"status": "Ready"})
    garage("POST", f"/jobs/{job}/status", json={"status": "In Progress"})
    owner("POST", f"/bookings/{job}/action", 409, json={"action": "cancel"})
    garage("PUT", f"/jobs/{job}", json={"km": 5000, "work": "Changed <oil> & filter", "lines": [
        {"description": "Labour", "quantity": 1.5, "unit_price": 60, "vat_rate": 10},
        {"description": "Oil <5W>", "quantity": 1, "unit_price": 45.5, "vat_rate": 20}]})
    garage("POST", f"/jobs/{job}/invoice", 409)
    garage("POST", f"/jobs/{job}/status", json={"status": "Ready"})
    garage("POST", f"/jobs/{job}/status", 409, json={"status": "Collected"})
    invoice = garage("POST", f"/jobs/{job}/invoice", 201)["invoice"]
    assert (invoice["net"], invoice["vat"], invoice["total"]) == (135.5, 18.1, 153.6)
    garage("PUT", f"/jobs/{job}", 409, json={"km": 1})
    assert garage("PUT", f"/jobs/{job}/paid", json={"paid": True})["invoice"]["paid"]
    assert owner("GET", f"/jobs/{job}/invoice").startswith(b"%PDF")
    signup(client)("GET", f"/jobs/{job}/invoice", 404)

    owner("PUT", f"/bookings/{job}/review", 409, json={"rating": 5})
    garage("POST", f"/jobs/{job}/status", json={"status": "Collected"})
    [service] = owner("GET", f"/vehicles/{car}/services")
    assert (service["km"], service["cost"]) == (5000, 153.6)
    owner("PUT", f"/bookings/{job}/review", json={"rating": 2})
    owner("PUT", f"/bookings/{job}/review", json={"rating": 4, "comment": "Good"})
    [listed] = [g for g in owner("GET", "/garages") if g["id"] == garage.id]
    assert listed["rating"] == 4 and len(listed["reviews"]) == 1
    owner("DELETE", f"/bookings/{job}/review", 204)
    titles = [n["title"] for n in owner("GET", "/notifications")]
    assert "Your car is ready" in titles


def test_cancel_accepted_booking(client, owner):
    garage = login(client, "garage@example.com")
    job = owner("POST", "/bookings", 201, json={
        "vehicle_id": add_car(owner), "garage_id": garage.id, "on": day(3), "time": "10:00", "type": "Oil"})["id"]
    garage("POST", f"/bookings/{job}/action", json={"action": "accept"})
    owner("POST", f"/bookings/{job}/action", json={"action": "cancel"})
    garage("POST", f"/jobs/{job}/status", 409, json={"status": "In Progress"})
    assert job not in [j["id"] for j in garage("GET", "/jobs")]


def test_admin(client, owner):
    admin = login(client, "admin@example.com")
    garage = signup(client, "garage", "Fresh Garage")

    def listed():
        return garage.id in [g["id"] for g in owner("GET", "/garages")]

    assert not listed()
    admin("PUT", f"/admin/garages/{garage.id}/approval", json={"approved": True})
    assert listed()
    admin("DELETE", f"/admin/garages/{garage.id}", 204)
    assert not listed()

    model = f"M{uuid4().hex[:6]}"
    car = add_car(owner, model=model)
    head = "make,model,year_from,year_to,issue\n"
    bad = head + f"Ford,{model},2018,2020,Airbag\nFord,{model},2020,2018,Bad\n"
    admin("POST", "/admin/recalls/upload", 422, files={"file": ("r.csv", bad.encode())})
    assert owner("GET", f"/vehicles/{car}")["recalls"] == []
    good = head + f"FORD,{model.lower()},2018,2020,Airbag\n"
    assert admin("POST", "/admin/recalls/upload", 201, files={"file": ("r.csv", good.encode())}) == {
        "added": 1, "notified": 1}
    vehicle = owner("GET", f"/vehicles/{car}")
    assert vehicle["health"]["score"] == 70
    fixed = owner("POST", f"/vehicles/{car}/recalls/{vehicle['recalls'][0]['id']}/fixed")
    assert fixed["health"]["score"] == 100


def test_reminders_are_sent_once(owner):
    jobs.reminders_handler()
    base = f"/vehicles/{add_car(owner)}"
    owner("POST", base + "/documents", 201, json={"name": "NCT", "expires": day(10)})
    assert jobs.reminders_handler() == 1
    assert jobs.reminders_handler() == 0
    owner("POST", "/notifications/read", 204)
    assert all(n["read"] for n in owner("GET", "/notifications"))
