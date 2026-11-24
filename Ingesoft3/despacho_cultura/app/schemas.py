import datetime as dt
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class S(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PeticionIn(S):
    fecha_ingreso: dt.date
    numero_radicado: str = Field(min_length=1, max_length=50)
    peticionario: str = Field(min_length=1, max_length=200)
    solicitud: str = Field(min_length=1)
    asignado_a: Optional[str] = None
    fecha_vencimiento: Optional[dt.date] = None  # si se omite: 15 días hábiles
    fecha_respuesta: Optional[dt.date] = None
    estado: Literal["recibida", "distribuida", "en_tramite", "respondida"] = "recibida"


class CajaIn(S):
    vigencia: int = Field(ge=2000, le=2100)
    resolucion: Optional[str] = None
    valor_fondo: Decimal = Field(gt=0)
    sobrante_consignado: Optional[Decimal] = Field(default=None, ge=0)


class GastoIn(S):
    caja_id: int
    fecha: dt.date
    concepto: str = Field(min_length=1, max_length=300)
    valor: Decimal = Field(gt=0)
    numero_recibo: Optional[str] = None
    autorizado_por: Optional[str] = None
    estado_revision: Literal["pendiente", "aprobado", "rechazado"] = "pendiente"
    observacion_revision: Optional[str] = None


class SolicitudIn(S):
    tipo: Literal["certificado_disponibilidad", "compromiso", "orden_pago",
                  "informe_ejecucion", "modificacion_presupuestal"]
    numero: Optional[str] = None
    descripcion: str = Field(min_length=1)
    valor: Optional[Decimal] = Field(default=None, ge=0)
    fecha: dt.date
    estado: Literal["solicitada", "aprobada", "rechazada", "tramitada"] = "solicitada"
    referencia_siif: Optional[str] = None


class DescuentoIn(S):
    orden_id: int
    tipo: Literal["retencion_fuente", "sobretasa_deporte", "estampilla_procultura",
                  "industria_comercio", "estampilla_prodesarrollo"]
    valor: Decimal = Field(gt=0)


class ConvenioIn(S):
    numero: str = Field(min_length=1, max_length=50)
    fecha_inicio: dt.date
    nit: str = Field(min_length=5, max_length=30)
    entidad: str = Field(min_length=1, max_length=200)
    valor_total: Decimal = Field(gt=0)
    secretaria_responsable: str = "Secretaría de Cultura"


class UsuarioIn(S):
    username: str = Field(min_length=3, max_length=80)
    full_name: str
    role: str
    password: str


class UsuarioOut(S):
    id: int
    username: str
    full_name: str
    role: str
    activo: bool


class DocumentoOut(S):
    id: int
    entidad: str
    entidad_id: int
    tipo: str
    nombre_original: str
    subido_por: str
    subido_en: dt.datetime
