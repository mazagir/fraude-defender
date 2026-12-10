import logging
from typing import Optional
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import OAuth2PasswordBearer, APIKeyHeader
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.core.config import settings
from app.core.security import decodificar_token_acceso
from app.models.db import User

logger = logging.getLogger("agielshield.security")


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
    # Log parcial de la key (primeros 8 chars) sin exponer el valor completo
    logger.warning(f"[API_KEY_INVALIDA] Intento con clave no autorizada: {api_key[:8]}...")
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="API Key inválida o no autorizada."
    )


def obtener_autenticacion_dual(
    token: str = Depends(oauth2_scheme),
    api_key: str = Depends(verificar_api_key),
    db: Session = Depends(get_db)
) -> User:
    """
    Permite autenticación tanto por JWT como por API Key corporativa.
    Útil para endpoints que pueden ser consultados por integraciones automáticas.
    """
    # 1. Intentar validar por API Key primero (B2B/Scripts)
    if api_key:
        # Retornamos un usuario del sistema "B2B Client" o el primer admin/usuario del sistema
        b2b_user = db.query(User).filter(User.es_activo == True).first()
        if b2b_user:
            return b2b_user
        # Si no hay usuarios creados, creamos un mock de usuario temporal
        return User(id=0, nombre="B2B Integration Client", email="b2b@agielshield.internal", es_activo=True)
        
    # 2. Si no hay API Key, requerimos JWT
    return get_usuario_actual(token=token, db=db)

def verificar_admin(
    usuario: User = Depends(get_usuario_actual)
) -> User:
    """Verifica que el usuario sea administrador."""
    if usuario.rol not in ["admin", "super_admin"]:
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
