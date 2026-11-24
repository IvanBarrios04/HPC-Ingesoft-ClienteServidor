import os, secrets
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from .db import Base, SessionLocal, engine
from .models import User
from .routers import auth, documentos, procesos, reportes
from .security import hash_password


def seed_admin():
    with SessionLocal() as db:
        if db.query(User).count():
            return
        pwd = os.getenv("ADMIN_PASSWORD") or secrets.token_urlsafe(14) + "!aA1"
        db.add(User(username="admin", full_name="Administrador", role="admin",
                    password_hash=hash_password(pwd)))
        db.commit()
        if not os.getenv("ADMIN_PASSWORD"):
            print(f"\n>>> Usuario inicial: admin / {pwd}  (cámbiela de inmediato)\n")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    seed_admin()
    yield


app = FastAPI(title="Plataforma de Gestión del Despacho - Secretaría de Cultura de Pereira",
              version="1.0", lifespan=lifespan)

for r in (auth.router, procesos.peticiones_seg, procesos.peticiones, procesos.cajas_extra,
          procesos.cajas_flujo, procesos.gastos, procesos.solicitudes, procesos.descuentos,
          procesos.convenios_crud, procesos.convenios_flujo, procesos.panel,
          documentos.router, reportes.router):
    app.include_router(r)

PANEL = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Despacho Cultura</title><style>body{font-family:system-ui;max-width:760px;margin:2rem auto;padding:0 1rem}
input,button{padding:.5rem;margin:.2rem 0}.c{border:1px solid #ccc;border-radius:8px;padding:1rem;margin:.6rem 0}
pre{margin:0;white-space:pre-wrap}</style>
<h1>Despacho de la Secretaría de Cultura</h1>
<div id="l"><input id="u" placeholder="Usuario"><br><input id="p" type="password" placeholder="Clave"><br>
<button onclick="go()">Ingresar</button> <span id="m"></span></div><div id="d"></div>
<p><a href="/docs">Documentación de la API</a></p>
<script>async function go(){const f=new URLSearchParams({username:u.value,password:p.value});
const r=await fetch('/auth/login',{method:'POST',body:f});if(!r.ok){m.textContent='Credenciales incorrectas';return}
const t=(await r.json()).access_token;l.style.display='none';
const s=await (await fetch('/panel/resumen',{headers:{Authorization:'Bearer '+t}})).json();
d.innerHTML=Object.entries(s).map(([k,v])=>`<div class="c"><b>${k}</b><pre>${JSON.stringify(v,null,2)}</pre></div>`).join('')}</script></html>"""


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def inicio():
    return PANEL
