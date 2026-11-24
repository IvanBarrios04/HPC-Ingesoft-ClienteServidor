# Plataforma de Gestión del Despacho – Secretaría de Cultura de Pereira

Implementación en Python (FastAPI + SQLAlchemy) del *Documento de Visión y Alcance*.
Es un sistema de **apoyo y trazabilidad**: no reemplaza SAIA, SIIF, Ventanilla Única, etc.
(solo guarda referencias, p. ej. `referencia_siif`).

## Ejecutar
    pip install -r requirements.txt
    export SECRET_KEY="una-clave-larga-aleatoria"
    export ADMIN_PASSWORD="Clave#Segura123"      # opcional; si no, se genera y se imprime
    export DATABASE_URL="postgresql+psycopg://user:pass@host/db"   # opcional (SQLite por defecto)
    uvicorn app.main:app --reload
    pytest

Abrir http://localhost:8000 (panel) y http://localhost:8000/docs (API interactiva).

## Releases ↔ características
| Release | Módulo | CAR |
|---|---|---|
| 1.0 | `/peticiones` (+ `/seguimiento`, vencimiento automático a 15 días hábiles) | 01-03, 17-19 |
| 2.0 | `/cajas-menores` (flujo `/avanzar`), `/gastos-caja-menor` | 04-06 |
| 3.0 | `/presupuesto/solicitudes`, `/presupuesto/descuentos`, reportes | 07-11, 15-16 |
| 4.0 | `/convenios` (`/enviar-contaduria`, `/liquidar`), `/panel/resumen` | 12-14, 20 |
| Transversal | `/auth`, `/auditoria`, `/documentos`, `/reportes/{entidad}?formato=xlsx|pdf` | 13, 15-18 |

## Reglas de negocio implementadas
- Caja menor: etapas apertura → compras → relación de gastos → revisión jurídica → firma → Control Interno → reintegro → cierre; gastos no pueden exceder el fondo; no se pasa a firma con gastos sin revisar; el cierre exige dejar el fondo en $0,00.
- Convenios: no se liquidan sin documento `acta_liquidacion` asociado.
- Roles y permisos por módulo (`app/security.py`), claves con PBKDF2-SHA256 y política de complejidad, JWT.
- Auditoría: logins exitosos/fallidos, creación/modificación (usuario, fecha, hora), exportaciones y descargas.

## Pendiente / a ajustar
- MFA, bloqueo por intentos fallidos, calendario de festivos, migraciones (Alembic), staging/despliegue y manuales (técnico, administración, usuario) aún no incluidos.
- Frontend: hoy hay un panel mínimo + Swagger; se puede añadir React sobre esta API.
