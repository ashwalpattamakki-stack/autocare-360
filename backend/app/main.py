"""The API. Run with: uvicorn app.main:app"""

import mimetypes
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import auth, aws, config, mail, routes_admin, routes_garage, routes_owner, schemas
from .repository import notifications


@asynccontextmanager
async def lifespan(_: FastAPI):
    if config.MOCK:
        aws.create_resources()
        from . import demo

        demo.load()
    yield


app = FastAPI(title="AutoCare 360", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"]
)
api = APIRouter(prefix="/api")


@api.get("/health")
def health():
    return {"status": "ok", "mock": config.MOCK}


@api.post("/auth/signup", status_code=201, tags=["account"])
def signup(body: schemas.Signup):
    user = auth.create_user(body.name, body.email, body.password, body.role)
    if user["role"] == "garage":
        mail.alert_admins("Garage waiting for approval", f"{user['name']} has signed up to AutoCare 360.")
    return auth.session(user)


@api.post("/auth/login", tags=["account"])
def login(body: schemas.Login):
    return auth.session(auth.authenticate(body.email, body.password))


@api.get("/notifications", tags=["account"])
def list_notifications(user: dict = Depends(auth.current_user)):
    items = notifications.find("user_id", user["id"])
    return sorted(items, key=lambda n: n["created_at"], reverse=True)[:50]


@api.post("/notifications/read", status_code=204, tags=["account"])
def mark_read(user: dict = Depends(auth.current_user)):
    for item in notifications.find("user_id", user["id"]):
        if not item["read"]:
            notifications.update(item["id"], {"read": True})


@api.get("/notifications/unread-count", tags=["account"])
def unread_count(user: dict = Depends(auth.current_user)):
    items = notifications.find("user_id", user["id"])
    unread = [n for n in items if not n["read"]]
    return {"count": len(unread)}


for module in (routes_owner, routes_garage, routes_admin):
    api.include_router(module.router)
app.include_router(api)

# The built website is served from the same address as the API, so no CORS is needed.
mimetypes.add_type("font/woff2", ".woff2")
_site = Path(os.getenv("SITE_DIR", Path(__file__).resolve().parents[2] / "frontend" / "out"))
if _site.is_dir():
    app.mount("/", StaticFiles(directory=_site, html=True))
