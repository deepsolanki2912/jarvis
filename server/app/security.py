
import hmac

from fastapi import Header, HTTPException, status

from .config import settings


def verify_token(provided: str, expected: str):
    if not expected or not hmac.compare_digest(
        provided,
        expected
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized"
        )


def require_admin(x_jarvis_token: str = Header(default="")):
    verify_token(x_jarvis_token, settings.ADMIN_TOKEN)


def require_mac(x_jarvis_token: str = Header(default="")):
    verify_token(x_jarvis_token, settings.MAC_TOKEN)
