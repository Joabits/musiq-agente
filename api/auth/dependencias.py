"""Dependencias de FastAPI para saber quién hace la petición.

El frontend manda el token en la cabecera:  Authorization: Bearer <token>

- usuario_actual: el endpoint exige cuenta (historial, responder "¿Era esta?").
- usuario_opcional: el endpoint funciona sin cuenta, pero si hay token se usa
  (la predicción: buscar no necesita cuenta, pero si hay sesión se guarda en
  el historial).
"""

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from api.auth.seguridad import leer_token
from api.db.conexion import obtener_sesion
from api.db.modelos import Usuario

# auto_error=False: si no hay cabecera devolvemos nuestro propio mensaje.
_bearer = HTTPBearer(auto_error=False)


def _no_autorizado(detalle: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detalle,
        headers={"WWW-Authenticate": "Bearer"},
    )


def usuario_opcional(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(obtener_sesion),
) -> Usuario | None:
    if credenciales is None:
        return None
    try:
        usuario_id = leer_token(credenciales.credentials)
    except jwt.ExpiredSignatureError:
        raise _no_autorizado("La sesión venció, vuelve a ingresar")
    except jwt.InvalidTokenError:
        raise _no_autorizado("Token inválido")
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        # El token es válido pero la cuenta ya no existe.
        raise _no_autorizado("Token inválido")
    return usuario


def usuario_actual(usuario: Usuario | None = Depends(usuario_opcional)) -> Usuario:
    if usuario is None:
        raise _no_autorizado("Necesitas ingresar para hacer esto")
    return usuario
