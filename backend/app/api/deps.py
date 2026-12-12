import logging
from dataclasses import dataclass
from typing import Optional
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import OAuth2PasswordBearer, APIKeyHeader
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.core.config import settings
from app.core.security import decodificar_token_acceso
from app.models.db import User

logger = logging.getLogger("agielshield.security")

ROLES_ADMIN = {"admin", "super_admin"}


@dataclass(frozen=True)
class Principal:
    """Identidad autenticada para endpoints con autenticación dual.

    Las API Keys ya no se hacen pasar por el primer usuario de la base de datos:
    son un principal de servicio con id 0 y rol ``service``. Así una clave B2B no
    hereda reputación, propiedad de reportes ni privilegios de un humano.
    """

    id: int
    email: str
    rol: str
    es_activo: bool = True
    is_service_account: bool = False

    @property
    def es_admin(self) -> bool:
        return self.rol in ROLES_ADMIN

    @classmethod
    def desde_usuario(cls, usuario: User) -> "Principal":
        return cls(
            id=usuario.id,
            email=usuario.email,
            rol=usuario.rol or "analista",
            es_activo=bool(usuario.es_activo),
        )


# JWT scheme definition
# El tokenUrl apunta al endpoint de login versionado
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

# API Key scheme definition
api_key_header = APIKeyHeader(name="X-API-KEY", auto_error=False)

def get_db():
    """Generador de sesión de base de datos."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_usuario_actual(
    token: str = Security(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    """Valida el token JWT y retorna el usuario autenticado."""
    credenciales_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No autorizado. Inicia sesión para continuar.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credenciales_exception

    try:
        payload = decodificar_token_acceso(token)
        email: str = payload.get("sub")
        if email is None:
            logger.warning("[TOKEN_INVALIDO] JWT sin campo 'sub'.")
            raise credenciales_exception
    except ValueError as exc:
        logger.warning(f"[TOKEN_INVALIDO] Error al decodificar JWT: {exc}")
        raise credenciales_exception

    usuario = db.query(User).filter(User.email == email).first()
    if usuario is None:
        logger.warning(f"[TOKEN_INVALIDO] Usuario del JWT no encontrado en DB: {email}")
        raise credenciales_exception
    if not usuario.es_activo:
        logger.warning(f"[ACCESO_BLOQUEADO] Usuario inactivo intentó usar JWT: {email}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario inactivo. Contacta a un administrador.",
        )
    return usuario


def get_usuario_opcional(
    token: str = Security(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Permite endpoints públicos que se enriquecen si hay sesión válida.

    Sin token retorna None. Con token inválido/expirado responde 401 para no
    ocultar problemas de autenticación.
    """
    if not token:
        return None
    return get_usuario_actual(token=token, db=db)


def verificar_api_key(api_key: str = Security(api_key_header)) -> Optional[str]:
    """Verifica si la API Key proporcionada es válida."""
    if not api_key:
        return None
    if api_key in settings.API_KEYS:
        return api_key
    # No registrar ni siquiera un prefijo de la clave: los logs pueden acabar en
    # agregadores de terceros y un prefijo reduce el espacio de búsqueda.
    logger.warning("[API_KEY_INVALIDA] Intento con una clave no autorizada.")
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="API Key inválida o no autorizada."
    )


def obtener_autenticacion_dual(
    token: str = Depends(oauth2_scheme),
    api_key: str = Depends(verificar_api_key),
    db: Session = Depends(get_db)
) -> Principal:
    """
    Permite autenticación tanto por JWT como por API Key corporativa.

    - JWT: se resuelve al usuario real y conserva su rol y propiedad.
    - API Key: principal de servicio sin id de usuario ni privilegios de admin.
    """
    if api_key:
        return Principal(
            id=0,
            email="service:api-key",
            rol="service",
            es_activo=True,
            is_service_account=True,
        )

    return Principal.desde_usuario(get_usuario_actual(token=token, db=db))

def verificar_admin(
    usuario: User = Depends(get_usuario_actual)
) -> User:
    """Verifica que el usuario sea administrador."""
    if usuario.rol not in ROLES_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso denegado. Se requiere rol de administrador."
        )
    return usuario


def verificar_super_admin(
    usuario: User = Depends(get_usuario_actual)
) -> User:
    """Verifica que el usuario sea SUPER_ADMIN. Solo la cuenta maestra."""
    if usuario.rol != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso denegado. Se requiere rol SUPER_ADMIN."
        )
    return usuario
