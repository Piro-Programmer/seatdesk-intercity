"""Security entry point. The implementation lives in app/core/security.py."""
from app.core.security import (create_access_token, get_current_user, hash_password,
                               require_roles, verify_password)

__all__ = ["hash_password", "verify_password", "create_access_token",
           "get_current_user", "require_roles"]
