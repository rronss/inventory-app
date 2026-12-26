from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import ADMIN, Item, User

ALGORITHM = "HS256"
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], password_hash.encode())


def create_token(user_id: int, version: int = 0) -> str:
    """`version` is the account's token_version when the token is made."""
    settings = get_settings()
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.TOKEN_MINUTES)
    claims = {"sub": str(user_id), "ver": version, "exp": expires}
    return jwt.encode(claims, settings.SECRET_KEY, algorithm=ALGORITHM)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    unauthorized = HTTPException(401, "Not signed in", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        payload = jwt.decode(credentials.credentials, get_settings().SECRET_KEY, algorithms=[ALGORITHM])
        user = db.get(User, int(payload["sub"]))
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized from None
    if user is None or not user.is_active:
        raise unauthorized
    # A password change raises the account's version, which ends every token made before it.
    # Tokens from before versions carry none: they count as 0, so that upgrade signed nobody out.
    if payload.get("ver", 0) != user.token_version:
        raise unauthorized
    return user


def require_permission(field: str, action: str):
    """For things a staff account can be switched off from. Admins always pass."""

    def check(user: User = Depends(current_user)) -> User:
        if user.role != ADMIN and not getattr(user, field):
            raise HTTPException(403, f"You don't have permission to {action}")
        return user

    return check


may_add_items = require_permission("can_add_items", "add items")
may_move_stock = require_permission("can_move_stock", "change stock")
may_edit_items = require_permission("can_edit_items", "edit items")


def check_hands_on(item: Item, user: User) -> None:
    """An account limited to its own items may change only what it added."""
    if user.role != ADMIN and user.own_items_only and item.creator_id != user.id:
        raise HTTPException(403, "You can change only the items you added")


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != ADMIN:
        raise HTTPException(403, "Admins only")
    return user
