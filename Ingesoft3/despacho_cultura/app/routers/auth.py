from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..crud import audit
from ..db import get_db
from ..models import AuditLog, User
from ..schemas import UsuarioIn, UsuarioOut
from ..security import (ROLES, crear_token, get_current_user, hash_password,
                        validar_clave, verify_password)

router = APIRouter(tags=["Autenticación y auditoría"])


@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter_by(username=form.username, activo=True).first()
    if not user or not verify_password(form.password, user.password_hash):
        audit(db, form.username, "LOGIN_FALLIDO")
        db.commit()
        raise HTTPException(401, "Credenciales incorrectas")
    audit(db, user.username, "LOGIN_EXITOSO")
    db.commit()
    return {"access_token": crear_token(user), "token_type": "bearer", "role": user.role}


@router.get("/auth/yo", response_model=UsuarioOut)
def yo(user: User = Depends(get_current_user)):
    return user


class CambioClave(BaseModel):
    actual: str
    nueva: str


@router.post("/auth/cambiar-clave")
def cambiar_clave(body: CambioClave, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.actual, user.password_hash):
        raise HTTPException(401, "Clave actual incorrecta")
    validar_clave(body.nueva)
    user.password_hash = hash_password(body.nueva)
    audit(db, user.username, "CAMBIO_CLAVE")
    db.commit()
    return {"ok": True}


@router.post("/auth/usuarios", response_model=UsuarioOut, status_code=201)
def crear_usuario(body: UsuarioIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(403, "Solo el administrador puede crear usuarios")
    if body.role not in ROLES:
        raise HTTPException(422, f"Rol inválido. Opciones: {sorted(ROLES)}")
    validar_clave(body.password)
    if db.query(User).filter_by(username=body.username).first():
        raise HTTPException(409, "El usuario ya existe")
    u = User(username=body.username, full_name=body.full_name, role=body.role,
             password_hash=hash_password(body.password))
    db.add(u)
    db.flush()
    audit(db, user.username, "CREAR", "usuarios", u.id, f"{u.username} ({u.role})")
    db.commit()
    return u


@router.get("/auth/usuarios", response_model=list[UsuarioOut])
def listar_usuarios(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(403, "Solo el administrador")
    return db.scalars(select(User).order_by(User.id)).all()


@router.get("/auditoria")
def ver_auditoria(usuario: str | None = None, entidad: str | None = None, limit: int = 200,
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role not in ("admin", "secretario"):
        raise HTTPException(403, "Sin permiso")
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 1000))
    if usuario:
        q = q.where(AuditLog.usuario == usuario)
    if entidad:
        q = q.where(AuditLog.entidad == entidad)
    return [{"ts": a.ts, "usuario": a.usuario, "accion": a.accion, "entidad": a.entidad,
             "entidad_id": a.entidad_id, "detalle": a.detalle} for a in db.scalars(q)]
