import datetime as dt
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..crud import audit, crud_router
from ..db import get_db
from ..models import (CajaMenor, Convenio, Descuento, Documento, GastoCajaMenor,
                      Peticion, SolicitudPresupuestal, User)
from ..schemas import (CajaIn, ConvenioIn, DescuentoIn, GastoIn, PeticionIn, SolicitudIn)
from ..security import get_current_user, has_access, require

# ============ Release 1.0: Derechos de petición ============
def dias_habiles(inicio: dt.date, n: int) -> dt.date:
    """Suma n días hábiles (sin festivos; ajuste si se requiere calendario oficial)."""
    d = inicio
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def peticion_antes_crear(db, data):
    if not data.get("fecha_vencimiento"):
        data["fecha_vencimiento"] = dias_habiles(data["fecha_ingreso"], 15)


peticiones_seg = APIRouter(prefix="/peticiones", tags=["1.0 Derechos de petición"])


@peticiones_seg.get("/seguimiento")
def seguimiento(db: Session = Depends(get_db), user: User = Depends(require("peticiones"))):
    """Peticiones pendientes con días restantes (seguimiento semanal)."""
    hoy = dt.date.today()
    pend = db.scalars(select(Peticion).where(Peticion.estado != "respondida")
                      .order_by(Peticion.fecha_vencimiento)).all()
    return [{"id": p.id, "radicado": p.numero_radicado, "peticionario": p.peticionario,
             "asignado_a": p.asignado_a, "estado": p.estado, "vence": p.fecha_vencimiento,
             "dias_restantes": (p.fecha_vencimiento - hoy).days if p.fecha_vencimiento else None,
             "vencida": bool(p.fecha_vencimiento and p.fecha_vencimiento < hoy)} for p in pend]


peticiones = crud_router("/peticiones", "1.0 Derechos de petición", "peticiones", Peticion, PeticionIn,
                         filtros=("estado", "asignado_a"), antes_crear=peticion_antes_crear)

# ============ Release 2.0: Caja menor ============
ETAPAS = ["apertura", "compras", "relacion_gastos", "revision_juridica",
          "firma", "control_interno", "reintegro", "cierre"]

cajas_extra = crud_router("/cajas-menores", "2.0 Caja menor", "caja_menor", CajaMenor, CajaIn,
                          filtros=("estado", "vigencia"), extra_out={"estado": (str, ...)})
cajas_flujo = APIRouter(prefix="/cajas-menores", tags=["2.0 Caja menor"])


def _gastado(db, caja_id):
    return Decimal(db.scalar(select(func.coalesce(func.sum(GastoCajaMenor.valor), 0))
                             .where(GastoCajaMenor.caja_id == caja_id)))


def gasto_antes_crear(db, data):
    caja = db.get(CajaMenor, data["caja_id"])
    if not caja:
        raise HTTPException(404, "La caja menor no existe")
    if caja.estado == "cierre":
        raise HTTPException(409, "La caja menor está cerrada")
    if _gastado(db, caja.id) + data["valor"] > caja.valor_fondo:
        raise HTTPException(422, "El gasto excede el valor del fondo de la caja menor")


gastos = crud_router("/gastos-caja-menor", "2.0 Caja menor", "caja_menor", GastoCajaMenor, GastoIn,
                     filtros=("caja_id", "estado_revision"), antes_crear=gasto_antes_crear)


@cajas_flujo.get("/{caja_id}/resumen")
def caja_resumen(caja_id: int, db: Session = Depends(get_db), user: User = Depends(require("caja_menor"))):
    c = db.get(CajaMenor, caja_id)
    if not c:
        raise HTTPException(404, "No encontrada")
    g = _gastado(db, caja_id)
    return {"id": c.id, "vigencia": c.vigencia, "estado": c.estado, "fondo": c.valor_fondo,
            "gastado": g, "saldo": c.valor_fondo - g}


@cajas_flujo.post("/{caja_id}/avanzar")
def caja_avanzar(caja_id: int, db: Session = Depends(get_db), user: User = Depends(require("caja_menor", True))):
    c = db.get(CajaMenor, caja_id)
    if not c:
        raise HTTPException(404, "No encontrada")
    i = ETAPAS.index(c.estado)
    if i == len(ETAPAS) - 1:
        raise HTTPException(409, "La caja menor ya está cerrada")
    sig = ETAPAS[i + 1]
    if sig == "firma":
        n = db.scalar(select(func.count()).select_from(GastoCajaMenor)
                      .where(GastoCajaMenor.caja_id == c.id, GastoCajaMenor.estado_revision == "pendiente"))
        if n:
            raise HTTPException(409, f"Hay {n} gasto(s) pendientes de revisión jurídica")
    if sig == "cierre" and c.sobrante_consignado is None:
        raise HTTPException(409, "Registre el sobrante consignado antes del cierre")
    if sig == "cierre" and c.sobrante_consignado != c.valor_fondo - _gastado(db, c.id):
        raise HTTPException(409, "El sobrante consignado debe dejar el fondo en $0,00")
    anterior, c.estado, c.updated_by = c.estado, sig, user.username
    audit(db, user.username, "CAMBIO_ESTADO", "cajas_menores", c.id, f"{anterior} -> {sig}")
    db.commit()
    return {"id": c.id, "estado": c.estado}


# ============ Release 3.0: Presupuesto y pagos ============
def descuento_antes_crear(db, data):
    o = db.get(SolicitudPresupuestal, data["orden_id"])
    if not o or o.tipo != "orden_pago":
        raise HTTPException(422, "orden_id debe corresponder a una solicitud de tipo orden_pago")


solicitudes = crud_router("/presupuesto/solicitudes", "3.0 Presupuesto y pagos", "presupuesto",
                          SolicitudPresupuestal, SolicitudIn, filtros=("tipo", "estado"))
descuentos = crud_router("/presupuesto/descuentos", "3.0 Presupuesto y pagos", "presupuesto",
                         Descuento, DescuentoIn, filtros=("orden_id", "tipo"),
                         antes_crear=descuento_antes_crear)

# ============ Release 4.0: Convenios ============
convenios_crud = crud_router("/convenios", "4.0 Convenios", "convenios", Convenio, ConvenioIn,
                             filtros=("estado", "nit"),
                             extra_out={"estado": (str, ...),
                                        "fecha_envio_contaduria": (dt.date | None, None),
                                        "fecha_liquidacion": (dt.date | None, None)})
convenios_flujo = APIRouter(prefix="/convenios", tags=["4.0 Convenios"])


@convenios_flujo.post("/{cid}/enviar-contaduria")
def enviar_contaduria(cid: int, db: Session = Depends(get_db), user: User = Depends(require("convenios", True))):
    c = db.get(Convenio, cid)
    if not c:
        raise HTTPException(404, "No encontrado")
    if c.estado != "registrado":
        raise HTTPException(409, f"Estado actual: {c.estado}")
    c.estado, c.fecha_envio_contaduria, c.updated_by = "enviado_contaduria", dt.date.today(), user.username
    audit(db, user.username, "CAMBIO_ESTADO", "convenios", c.id, "registrado -> enviado_contaduria")
    db.commit()
    return {"id": c.id, "estado": c.estado}


@convenios_flujo.post("/{cid}/liquidar")
def liquidar(cid: int, db: Session = Depends(get_db), user: User = Depends(require("convenios", True))):
    c = db.get(Convenio, cid)
    if not c:
        raise HTTPException(404, "No encontrado")
    if c.estado == "liquidado":
        raise HTTPException(409, "Ya está liquidado")
    acta = db.scalar(select(func.count()).select_from(Documento).where(
        Documento.entidad == "convenio", Documento.entidad_id == cid, Documento.tipo == "acta_liquidacion"))
    if not acta:
        raise HTTPException(409, "Adjunte el acta de liquidación (tipo 'acta_liquidacion') antes de liquidar")
    anterior = c.estado
    c.estado, c.fecha_liquidacion, c.updated_by = "liquidado", dt.date.today(), user.username
    audit(db, user.username, "CAMBIO_ESTADO", "convenios", c.id, f"{anterior} -> liquidado")
    db.commit()
    return {"id": c.id, "estado": c.estado}


# ============ Panel (CAR-20) ============
panel = APIRouter(prefix="/panel", tags=["Panel"])


def _por_estado(db, Model):
    return {e: n for e, n in db.execute(select(Model.estado, func.count()).group_by(Model.estado))}


@panel.get("/resumen")
def resumen(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    r = {}
    if has_access(user, "peticiones"):
        hoy = dt.date.today()
        r["peticiones"] = {
            "por_estado": _por_estado(db, Peticion),
            "vencidas": db.scalar(select(func.count()).select_from(Peticion).where(
                Peticion.estado != "respondida", Peticion.fecha_vencimiento < hoy))}
    if has_access(user, "caja_menor"):
        r["cajas_menores"] = _por_estado(db, CajaMenor)
        r["gastos_pendientes_revision"] = db.scalar(select(func.count()).select_from(GastoCajaMenor)
                                                    .where(GastoCajaMenor.estado_revision == "pendiente"))
    if has_access(user, "presupuesto"):
        r["presupuesto"] = _por_estado(db, SolicitudPresupuestal)
    if has_access(user, "convenios"):
        r["convenios"] = _por_estado(db, Convenio)
        r["convenios_valor_total"] = db.scalar(select(func.coalesce(func.sum(Convenio.valor_total), 0)))
    return r
