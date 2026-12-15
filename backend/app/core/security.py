"""Password hashing and JWT helpers.

* Passwords are never stored. We store a bcrypt hash (salted, deliberately slow).
* After login the API issues a signed JWT that carries the user id and role.
  The frontend sends it back in the `Authorization: Bearer <token>` header.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(plain_password: str) -> str:
    """Return a bcrypt hash of the password (the salt is stored inside the hash)."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Check a typed password against a stored hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user_id: int, role: str) -> str:
    """Create a signed JWT for the given user.

    Payload fields:
      sub  - the user id (as a string, as the JWT standard expects)
      role - the user's role, so the frontend can pick the right dashboard
      exp  - expiry time; after this the token is rejected
    """
    settings = get_settings()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "role": role, "exp": expires_at}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Verify the signature and expiry of a token and return its payload.

    Raises `jwt.InvalidTokenError` (or a subclass) if the token is invalid.
    """
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
