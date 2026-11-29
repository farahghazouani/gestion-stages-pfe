import hmac
import os

import jwt
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

bearer = HTTPBearer()


def current_user(cred: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    try:
        return jwt.decode(cred.credentials, os.environ["JWT_SECRET"], algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Token invalide ou expiré")


def require_role(*roles: str):
    def checker(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Accès interdit pour ce rôle")
        return user
    return checker


def require_service_key(x_service_key: str = Header()) -> None:
    """Protège les routes /internal/... (appels service à service).
    compare_digest évite les attaques par mesure du temps de réponse."""
    if not hmac.compare_digest(x_service_key, os.environ["SERVICE_KEY"]):
        raise HTTPException(403, "Clé de service invalide")
