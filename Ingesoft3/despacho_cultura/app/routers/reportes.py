import io
from decimal import Decimal
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..crud import audit
from ..db import get_db
from ..models import (CajaMenor, Convenio, Descuento, GastoCajaMenor, Peticion,
                      SolicitudPresupuestal, User)
from ..security import get_current_user, has_access

ENTIDADES = {
    "peticiones": (Peticion, "peticiones"), "cajas-menores": (CajaMenor, "caja_menor"),
    "gastos-caja-menor": (GastoCajaMenor, "caja_menor"),
    "solicitudes-presupuestales": (SolicitudPresupuestal, "presupuesto"),
    "descuentos": (Descuento, "presupuesto"), "convenios": (Convenio, "convenios"),
}
OCULTAS = {"created_at", "created_by", "updated_at", "updated_by"}
router = APIRouter(prefix="/reportes", tags=["Reportes"])


def _v(x):
    if isinstance(x, Decimal):
        return float(x)
    return x


@router.get("/{entidad}")
def reporte(entidad: Literal[tuple(ENTIDADES)], formato: Literal["xlsx", "pdf"] = "xlsx",
            db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    Model, modulo = ENTIDADES[entidad]
    if not has_access(user, modulo):
        raise HTTPException(403, "Sin permiso")
    cols = [c.name for c in Model.__table__.columns if c.name not in OCULTAS]
    filas = [[_v(getattr(r, c)) for c in cols] for r in db.scalars(select(Model).order_by(Model.id))]
    buf = io.BytesIO()
    if formato == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = entidad[:31]
        ws.append(cols)
        for f in filas:
            ws.append(f)
        wb.save(buf)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        st = getSampleStyleSheet()
        tabla = Table([cols] + [["" if v is None else str(v)[:40] for v in f] for f in filas], repeatRows=1)
        tabla.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 6),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                                   ("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]))
        SimpleDocTemplate(buf, pagesize=landscape(A4)).build(
            [Paragraph(f"Reporte: {entidad}", st["Title"]), tabla])
        media = "application/pdf"
    audit(db, user.username, "EXPORTAR", entidad, None, formato)
    db.commit()
    buf.seek(0)
    return StreamingResponse(buf, media_type=media,
                             headers={"Content-Disposition": f'attachment; filename="{entidad}.{formato}"'})
