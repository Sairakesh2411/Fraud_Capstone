from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from fraudcapstone.config import Settings, get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


@dataclass(frozen=True)
class Principal:
    actor_id: str
    role: str


ApiKeyDep = Annotated[str | None, Security(api_key_header)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def authenticate(api_key: ApiKeyDep, settings: SettingsDep) -> Principal:
    mapping = {
        settings.customer_api_key: Principal("CUST-1024", "customer"),
        settings.analyst_api_key: Principal("analyst-demo", "analyst"),
        settings.admin_api_key: Principal("admin-demo", "admin"),
    }
    principal = mapping.get(api_key or "")
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="valid X-API-Key is required",
        )
    return principal


AuthenticatedPrincipal = Annotated[Principal, Depends(authenticate)]


def require_roles(*roles: str):
    def checker(principal: AuthenticatedPrincipal) -> Principal:
        if principal.role not in roles and principal.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"requires one of roles: {', '.join(roles)}",
            )
        return principal

    return checker
