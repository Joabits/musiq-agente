"""Endpoints de cuentas: registro, ingreso y usuario actual.

Para activarlos, en la app de FastAPI:
    from api.auth.rutas import router as auth_router
    app.include_router(auth_router)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth.dependencias import usuario_actual
from api.auth.esquemas import Login, Registro, Token, UsuarioPublico
from api.auth.seguridad import HORAS_DE_SESION, crear_token, hashear_contrasena, verificar_contrasena
from api.db.conexion import obtener_sesion
from api.db.modelos import Usuario

router = APIRouter(prefix="/api/auth", tags=["Cuentas"])

# Hash de una contraseña cualquiera para comparar cuando el correo no existe.
# Así el login tarda lo mismo exista o no la cuenta, y no se puede averiguar
# qué correos están registrados midiendo el tiempo de respuesta.
_HASH_FALSO = hashear_contrasena("contrasena-que-no-existe")


def _respuesta_con_token(usuario: Usuario) -> Token:
    return Token(
        access_token=crear_token(usuario.id),
        expira_en_horas=HORAS_DE_SESION,
        usuario=UsuarioPublico.model_validate(usuario),
    )


@router.post("/registro", response_model=Token, status_code=status.HTTP_201_CREATED)
def registrar(datos: Registro, db: Session = Depends(obtener_sesion)):
    """Crea la cuenta y devuelve el token, para entrar sin un segundo paso."""
    usuario = Usuario(
        nombre=datos.nombre,
        correo=datos.correo,
        contrasena_hash=hashear_contrasena(datos.contrasena),
    )
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError:
        # La restricción UNIQUE del correo también cubre dos registros simultáneos.
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe una cuenta con ese correo")
    db.refresh(usuario)
    return _respuesta_con_token(usuario)


@router.post("/login", response_model=Token)
def ingresar(datos: Login, db: Session = Depends(obtener_sesion)):
    usuario = db.scalar(select(Usuario).where(Usuario.correo == datos.correo))
    hash_a_comparar = usuario.contrasena_hash if usuario else _HASH_FALSO
    if not verificar_contrasena(datos.contrasena, hash_a_comparar) or usuario is None:
        # Mismo mensaje en los dos casos para no revelar si el correo existe.
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Correo o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _respuesta_con_token(usuario)


@router.get("/yo", response_model=UsuarioPublico)
def quien_soy(usuario: Usuario = Depends(usuario_actual)):
    """El frontend lo usa al abrir la página para saber si el token sigue vigente."""
    return usuario
