"""Passwords, login tokens and role checks."""

import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config
from .repository import garages, users

_bearer = HTTPBearer(auto_error=False)


def user_id_for(email: str) -> str:
    # Deriving the id from the email makes duplicate accounts impossible.
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "mailto:" + email.lower()))


def create_user(name: str, email: str, password: str, role: str) -> dict:
    user = users.create(
        {
            "name": name,
            "email": email.lower(),
            "role": role,
            "password_hash": bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
        },
        id=user_id_for(email),
    )
    if not user:
        raise HTTPException(409, "An account with this email already exists")
    if role == "garage":
        # A garage shares its user's id and stays hidden until an admin approves it.
        garages.create(
            {"name": name, "address": "", "services": "", "approved": False}, id=user["id"]
        )
    return user


def authenticate(email: str, password: str) -> dict:
    user = users.get(user_id_for(email))
    secret = password.encode()
    if not user or len(secret) > 72 or not bcrypt.checkpw(secret, user["password_hash"].encode()):
        raise HTTPException(401, "Wrong email or password")
    return user


def session(user: dict) -> dict:
    expires = datetime.now(UTC) + timedelta(hours=8)
    token = jwt.encode({"sub": user["id"], "exp": expires}, config.JWT_SECRET, "HS256")
    return {"token": token, "user": public(user)}


def public(user: dict) -> dict:
    return {k: user[k] for k in ("id", "name", "email", "role")}


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    try:
        claims = jwt.decode(credentials.credentials, config.JWT_SECRET, algorithms=["HS256"])
        user = users.get(claims["sub"])
    except (AttributeError, KeyError, jwt.InvalidTokenError):
        user = None
    if not user:
        raise HTTPException(401, "Please log in again")
    return user


def require(role: str):
    def check(user: dict = Depends(current_user)) -> dict:
        if user["role"] != role:
            raise HTTPException(403, f"Only a {role} account can do this")
        return user

    return check
