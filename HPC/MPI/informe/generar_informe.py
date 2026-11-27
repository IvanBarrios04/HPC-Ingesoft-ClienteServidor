# -*- coding: utf-8 -*-
"""
generar_informe.py - Caso de Estudio 3 (MPI en cluster).

Lee ../resultados_mpi.csv (barrido de run_benchmark.sh), calcula las métricas,
dibuja las gráficas en ./graficas y arma el informe PDF en la carpeta MPI con el
mismo formato del Caso de Estudio 2.

Uso:  python generar_informe.py
Requiere: pandas, numpy, matplotlib, reportlab.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageBreak, PageTemplate, Paragraph,
                                Preformatted, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
CSV = RAIZ / "resultados_mpi.csv"
GRAF = AQUI / "graficas"
SALIDA = RAIZ / "HPCG1-CE03-IsabelaVilladaOsorio-JuanJoseBautista-IvanAndresBarrios.pdf"
GRAF.mkdir(exist_ok=True)

INTEGRANTES = ["Isabela Villada Osorio", "Juan José Bautista", "Iván Andrés Barrios"]
TITULO = ("Caso de Estudio 3: Implementación con MPI y pruebas de desempeño "
          "en un cluster computacional para la multiplicación de matrices")

# =============================================================================
# 1. Datos y métricas
# =============================================================================
d = pd.read_csv(CSV)
SIZES = sorted(d.n.unique())
PROCS = sorted(d.procesos.unique())
PP = [p for p in PROCS if p > 1]

st = d.groupby(["n", "procesos"]).agg(
    media=("tiempo_total_s", "mean"), sd=("tiempo_total_s", "std"),
    med=("tiempo_total_s", "median"), calc_med=("tiempo_calculo_s", "median"),
    com_med=("tiempo_comunicacion_s", "median"), reps=("repeticion", "count"),
    sumas=("checksum", "nunique"))
assert (st.reps == 10).all(), "faltan repeticiones"
assert (d.groupby("n").checksum.nunique() == 1).all(), "checksum distinto"

T1 = {n: st.loc[(n, 1), "med"] for n in SIZES}


def med(n, p): return st.loc[(n, p), "med"]
def S(n, p): return T1[n] / med(n, p)
def E(n, p): return S(n, p) / p
def GF(n, p): return 2 * n ** 3 / med(n, p) / 1e9
def KF(n, p): return (1 / S(n, p) - 1 / p) / (1 - 1 / p)
def COM(n, p): return st.loc[(n, p), "com_med"]
def PCOM(n, p): return 100 * COM(n, p) / med(n, p)
def fila(n, p, r): return d[(d.n == n) & (d.procesos == p) & (d.repeticion == r)].iloc[0]
def mejor(n): return min(PROCS, key=lambda p: med(n, p))


def ft(x):
    """Formato de tiempos con cifras parecidas al CE02."""
    if x < 1:
        return f"{x:.4f}"
    if x < 10:
        return f"{x:.3f}"
    if x < 100:
        return f"{x:.2f}"
    return f"{x:.1f}"


def ft_sd(m, s):
    dec = len(ft(m).split(".")[1]) if "." in ft(m) else 0
    return f"{ft(m)} ± {s:.{dec}f}"


def f2(x): return f"{x:.2f}"


def miles(x): return f"{x:,}".replace(",", ".")


rel = 100 * st.sd / st.media
n_rel_bajo = int((rel < 3.5).sum())
ini, fin = pd.to_datetime(d.fecha.min()), pd.to_datetime(d.fecha.max())
dur_min = int(round((fin - ini).total_seconds() / 60))
dur_4000_1 = d[(d.n == 4000) & (d.procesos == 1)].tiempo_total_s.sum() / 60

# Ancho de banda efectivo con 2 procesos: B completa + mitad de A + mitad de C
def bw(n):
    bytes_ = 2 * n * n * 4
    return bytes_ / COM(n, 2)

# Casos atípicos (se citan en el texto)
at_500 = d[(d.n == 500) & (d.procesos == 1) & (d.repeticion.between(4, 7))].tiempo_total_s
normal_500 = d[(d.n == 500) & (d.procesos == 1) & (~d.repeticion.between(4, 8))].tiempo_total_s
r1000_2, r1000_4 = fila(1000, 2, 8), fila(1000, 4, 4)
com_1000_tip = d[(d.n == 1000) & (d.procesos.isin([2, 4]))].tiempo_comunicacion_s.median()
r4000 = fila(4000, 4, 4)
otros4000 = d[(d.n == 4000) & (d.procesos == 4) & (d.repeticion != 4)].tiempo_total_s

# Datos del Caso de Estudio 2 (OpenMP), tomados de su informe (promedios)
CE2 = {
    "A": {"T1": {500: 0.1231, 1000: 1.563, 2000: 20.96, 4000: 145.6},
          "mejor": {500: (0.03415, 4), 1000: (0.2384, 16), 2000: (3.456, 8), 4000: (50.58, 8)},
          "SE4": {500: (3.61, 0.90), 1000: (3.98, 1.00), 2000: (4.09, 1.02), 4000: (2.74, 0.69)}},
    "B": {"T1": {500: 0.06573, 1000: 0.7279, 2000: 10.87, 4000: 258.9},
          "mejor": {500: (0.02043, 4), 1000: (0.198, 8), 2000: (2.828, 4), 4000: (77.86, 4)},
          "SE4": {500: (3.22, 0.80), 1000: (3.61, 0.90), 2000: (3.84, 0.96), 4000: (3.33, 0.83)}},
}

for n in SIZES:
    print(f"N={n}: T1={T1[n]:.4f} " + " ".join(
        f"p{p}: S={S(n,p):.2f} E={E(n,p):.2f} KF={KF(n,p):.3f} com={PCOM(n,p):.2f}%"
        for p in PP))

# =============================================================================
# 2. Gráficas
# =============================================================================
COL = {500: "#2a78d6", 1000: "#eb6834", 2000: "#1baf7a", 4000: "#eda100"}
MARK = {500: "o", 1000: "s", 2000: "^", 4000: "D"}
GRIS, TINTA, TINTA2, BANDA = "#8a8984", "#0b0b0b", "#52514e", "#f1f0ec"

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "axes.labelcolor": TINTA2, "axes.titlecolor": TINTA, "xtick.color": TINTA2,
    "ytick.color": TINTA2, "legend.fontsize": 8.5, "legend.frameon": False,
    "savefig.dpi": 220, "savefig.bbox": "tight", "figure.facecolor": "white"})


def estilo(ax):
    ax.grid(True, color="#e3e2de", lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRIS)


def banda_ht(ax, texto=False, y=None):
    ax.axvspan(4, 8.35, color=BANDA, zorder=0, lw=0)
    if texto:
        ax.text(6, y, "2 procesos por\nnúcleo físico", ha="center", va="top",
                fontsize=7.5, color=TINTA2)


def linea(ax, n, xs, ys):
    ax.plot(xs, ys, marker=MARK[n], color=COL[n], lw=2, ms=6,
            markeredgecolor="white", markeredgewidth=1, label=f"N = {n}")


# Gráfica 5.3.1: tiempo, speedup, eficiencia
fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.3))
for n in SIZES:
    linea(axs[0], n, PROCS, [med(n, p) for p in PROCS])
    linea(axs[1], n, PROCS, [S(n, p) for p in PROCS])
    linea(axs[2], n, PROCS, [E(n, p) for p in PROCS])
axs[0].set_yscale("log")
axs[0].set_title("Tiempo mediano")
axs[0].set_ylabel("Tiempo (s)")
axs[1].plot([1, 8], [1, 8], ls="--", color=GRIS, lw=1.2, label="Ideal")
axs[1].set_title("Speedup")
axs[1].set_ylabel("Speedup")
axs[1].set_ylim(0, 8.5)
axs[2].axhline(1, ls="--", color=GRIS, lw=1.2)
axs[2].set_title("Eficiencia")
axs[2].set_ylabel("Eficiencia")
axs[2].set_ylim(0, 1.15)
for i, ax in enumerate(axs):
    estilo(ax)
    banda_ht(ax, texto=(i == 1), y=8.3)
    ax.set_xticks(PROCS)
    ax.set_xlim(0.6, 8.35)
    ax.set_xlabel("Procesos")
axs[1].legend(loc="upper left")
fig.tight_layout()
fig.savefig(GRAF / "g531_tiempo_speedup_eficiencia.png")
plt.close(fig)

# Gráfica 5.4.1: comunicación
fig, axs = plt.subplots(1, 2, figsize=(9.0, 3.2))
for n in SIZES:
    linea(axs[0], n, PP, [1000 * COM(n, p) for p in PP])
    linea(axs[1], n, PP, [PCOM(n, p) for p in PP])
axs[0].set_title("Tiempo de comunicación (mediana)")
axs[0].set_ylabel("Tiempo (ms)")
axs[1].set_title("Comunicación como % del tiempo total")
axs[1].set_ylabel("% del tiempo total")
for ax in axs:
    estilo(ax)
    ax.set_yscale("log")
    ax.set_xticks(PP)
    ax.set_xlim(1.6, 8.4)
    ax.set_xlabel("Procesos")
axs[1].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g} %"))
axs[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
axs[1].legend(loc="center right", bbox_to_anchor=(1.32, 0.5))
fig.tight_layout()
fig.savefig(GRAF / "g541_comunicacion.png")
plt.close(fig)

# Gráfica 5.5.1: Karp-Flatt
fig, ax = plt.subplots(figsize=(6.2, 3.1))
for n in SIZES:
    linea(ax, n, PP, [KF(n, p) for p in PP])
ax.axhline(0, color=GRIS, lw=1)
estilo(ax)
banda_ht(ax, texto=True, y=0.66)
ax.set_xticks(PP)
ax.set_xlim(1.6, 8.35)
ax.set_xlabel("Procesos")
ax.set_ylabel("Fracción serial e")
ax.legend(loc="upper left")
fig.tight_layout()
fig.savefig(GRAF / "g551_karp_flatt.png")
plt.close(fig)

# Gráfica 5.6.1: comparación con el Caso 2
SERIES = [("Cluster MPI (t3.micro)", "#2a78d6"), ("Máquina A, OpenMP", "#eb6834"),
          ("Máquina B, OpenMP", "#1baf7a")]
gf_seq = [[2 * n ** 3 / T1[n] / 1e9 for n in SIZES],
          [2 * n ** 3 / CE2["A"]["T1"][n] / 1e9 for n in SIZES],
          [2 * n ** 3 / CE2["B"]["T1"][n] / 1e9 for n in SIZES]]
ef4 = [[E(n, 4) for n in SIZES], [CE2["A"]["SE4"][n][1] for n in SIZES],
       [CE2["B"]["SE4"][n][1] for n in SIZES]]
fig, axs = plt.subplots(1, 2, figsize=(9.6, 3.2))
x = np.arange(len(SIZES))
w = 0.26
for ax, datos, tit, yl in ((axs[0], gf_seq, "Rendimiento con un núcleo", "GFLOPS"),
                           (axs[1], ef4, "Eficiencia con 4 procesos / 4 hilos", "Eficiencia")):
    for k, ((nom, c), vals) in enumerate(zip(SERIES, datos)):
        ax.bar(x + (k - 1) * w, vals, w, color=c, edgecolor="white", lw=1.5, label=nom)
    estilo(ax)
    ax.grid(axis="x", visible=False)
    ax.set_xticks(x, [f"N = {n}" for n in SIZES])
    ax.set_title(tit)
    ax.set_ylabel(yl)
axs[1].set_ylim(0, 1.15)
axs[1].axhline(1, ls="--", color=GRIS, lw=1)
axs[0].legend(loc="upper right")
fig.tight_layout()
fig.savefig(GRAF / "g561_comparacion_ce02.png")
plt.close(fig)

# =============================================================================
# 3. Estilos del PDF (mismo formato del CE02)
# =============================================================================
FN = Path(r"C:\Windows\Fonts")
for nombre, archivo in (("TNR", "times.ttf"), ("TNR-B", "timesbd.ttf"),
                        ("TNR-I", "timesi.ttf"), ("TNR-BI", "timesbi.ttf"),
                        ("Mono", "consola.ttf"), ("Mono-B", "consolab.ttf"),
                        ("Mono-I", "consolai.ttf"), ("Mono-BI", "consolaz.ttf")):
    pdfmetrics.registerFont(TTFont(nombre, str(FN / archivo)))
registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")
registerFontFamily("Mono", normal="Mono", bold="Mono-B", italic="Mono-I", boldItalic="Mono-BI")

sBody = ParagraphStyle("body", fontName="TNR", fontSize=11, leading=15.5,
                       alignment=TA_JUSTIFY, spaceAfter=6)
sBullet = ParagraphStyle("bullet", parent=sBody, leftIndent=16, bulletIndent=4, spaceAfter=3)
sRef = ParagraphStyle("ref", parent=sBullet, alignment=TA_LEFT)
sH1 = ParagraphStyle("h1", fontName="TNR-B", fontSize=13.5, leading=17, spaceBefore=12,
                     spaceAfter=6, keepWithNext=1)
sH2 = ParagraphStyle("h2", fontName="TNR-B", fontSize=12, leading=15, spaceBefore=8,
                     spaceAfter=5, keepWithNext=1)
sH3 = ParagraphStyle("h3", fontName="TNR-BI", fontSize=11.5, leading=14.5, spaceBefore=6,
                     spaceAfter=4, keepWithNext=1)
sCap = ParagraphStyle("cap", fontName="TNR-I", fontSize=10.5, leading=13.5,
                      alignment=TA_CENTER, spaceBefore=6, spaceAfter=5, keepWithNext=1)
sCell = ParagraphStyle("cell", fontName="TNR", fontSize=9.5, leading=11.5, alignment=TA_CENTER)
sCellL = ParagraphStyle("cellL", parent=sCell, alignment=TA_LEFT)
sCellH = ParagraphStyle("cellH", parent=sCell, fontName="TNR-B")
sCode = ParagraphStyle("code", fontName="Mono", fontSize=8.6, leading=10.8,
                       leftIndent=6, spaceBefore=4, spaceAfter=8)
sCodeA = ParagraphStyle("codeA", parent=sCode, fontSize=7.9, leading=9.6, leftIndent=0)
sCover = ParagraphStyle("cover", fontName="TNR-B", fontSize=12.5, leading=16, alignment=TA_CENTER)

W = letter[0] - 2 * 2.7 * cm   # ancho útil


def P(t): return Paragraph(t, sBody)
def B(t): return Paragraph(t, sBullet, bulletText="•")
def C(t): return f'<font face="Mono" size="9.6">{t}</font>'
def H3(t): return Paragraph(t, sH3)


def _h(t, estilo_, nivel):
    p = Paragraph(t, estilo_)
    p.toc_level = nivel
    p.toc_key = f"sec{_h.k}"
    _h.k += 1
    return p


_h.k = 0
def H1(t): return _h(t, sH1, 0)
def H2(t): return _h(t, sH2, 1)


def codigo(texto, estilo_=sCode, max_len=None):
    if max_len:
        return Preformatted(texto, estilo_, maxLineLength=max_len, newLineChars="    ")
    return Preformatted(texto, estilo_)


def tabla(caption, filas, anchos, izq=(), cab=1):
    """Tabla con rejilla fina, encabezado en negrita y leyenda en cursiva arriba."""
    data = []
    for i, f in enumerate(filas):
        r = []
        for j, v in enumerate(f):
            if isinstance(v, str):
                est = sCellH if i < cab else (sCellL if j in izq else sCell)
                v = Paragraph(v, est)
            r.append(v)
        data.append(r)
    t = Table(data, colWidths=[a * W for a in anchos], repeatRows=cab)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return KeepTogether([Paragraph(caption, sCap), t, Spacer(1, 6)])


def grafica(caption, archivo, ancho=1.0):
    img = Image(str(GRAF / archivo))
    w = ancho * W
    img.drawHeight = w * img.imageHeight / img.imageWidth
    img.drawWidth = w
    return KeepTogether([Paragraph(caption, sCap), img, Spacer(1, 8)])


class Informe(BaseDocTemplate):
    def __init__(self, archivo):
        super().__init__(str(archivo), pagesize=letter, leftMargin=2.7 * cm,
                         rightMargin=2.7 * cm, topMargin=2.4 * cm, bottomMargin=2.4 * cm,
                         title="HPCG1-CE03 MPI y pruebas de desempeño en cluster",
                         author=", ".join(INTEGRANTES),
                         subject="High Performance Computing - Caso de Estudio 3")
        marco = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate(id="p", frames=[marco], onPage=self.pie)])

    @staticmethod
    def pie(canv, doc):
        canv.saveState()
        canv.setFont("TNR", 10)
        canv.drawCentredString(letter[0] / 2, 1.35 * cm, str(doc.page))
        canv.restoreState()

    def afterFlowable(self, fl):
        nivel = getattr(fl, "toc_level", None)
        if nivel is None:
            return
        texto = fl.getPlainText()
        self.canv.bookmarkPage(fl.toc_key)
        self.canv.addOutlineEntry(texto, fl.toc_key, level=nivel, closed=False)
        self.notify("TOCEntry", (nivel, texto, self.page, fl.toc_key))


# =============================================================================
# 4. Contenido
# =============================================================================
s = []

# ---- Portada ----
s += [Spacer(1, 1.0 * cm), Paragraph(TITULO, sCover), Spacer(1, 3.2 * cm)]
s += [Paragraph("<br/>".join(INTEGRANTES), sCover), Spacer(1, 3.0 * cm)]
s += [Paragraph("Asignatura: High Performance Computing (HPC)", sCover), Spacer(1, 3.0 * cm)]
s += [Paragraph("Ingeniería de Sistemas y Computación", sCover), Spacer(1, 3.0 * cm)]
s += [Paragraph("Universidad Tecnológica de Pereira", sCover), Spacer(1, 3.0 * cm)]
s += [Paragraph("2026", sCover), PageBreak()]

# ---- Índice ----
toc = TableOfContents()
toc.dotsMinLevel = 1
toc.levelStyles = [
    ParagraphStyle("toc0", fontName="TNR-B", fontSize=10, leading=13, spaceBefore=8),
    ParagraphStyle("toc1", fontName="TNR", fontSize=9.5, leading=12.5, leftIndent=16, spaceBefore=1),
]
toc.tableStyle = TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                             ("TOPPADDING", (0, 0), (-1, -1), 1),
                             ("BOTTOMPADDING", (0, 0), (-1, -1), 1)])
s += [toc, PageBreak()]

# ---- 1. Resumen ----
s.append(H1("1. Resumen"))
s.append(P(
    "Este trabajo continúa los casos de estudio 1 y 2 sobre la multiplicación de matrices "
    "cuadradas de enteros y pasa del modelo de memoria compartida (OpenMP) al de memoria "
    "distribuida con MPI. Se programó en C una versión que reparte bloques de filas de A entre "
    "los procesos, envía B completa a todos y reúne los bloques de C en el proceso 0 mediante "
    "las operaciones colectivas MPI_Bcast, MPI_Scatterv y MPI_Gatherv. Las pruebas se hicieron "
    "en un cluster de cuatro nodos (un nodo maestro que también calcula y tres nodos de cómputo) "
    "construido con instancias t3.micro de Amazon EC2 en AWS Academy Learner Lab, con MPICH 4.3.2. "
    f"Se evaluaron {len(SIZES)} tamaños de matriz (N = {SIZES[0]} a {SIZES[-1]}) con 1, 2, 4 y 8 "
    f"procesos y 10 repeticiones por configuración ({len(d)} ejecuciones), con un script que guarda "
    "cada ejecución y permite reanudar el barrido si el laboratorio se apaga."))
s.append(P(
    "El resultado fue idéntico en todas las configuraciones. Con 4 procesos, uno por nodo, el "
    f"speedup fue de {f2(S(2000,4))}x (N = 2000) y {f2(S(4000,4))}x (N = 4000), con eficiencia "
    "cercana a 1, y la comunicación representó menos del 1 % del tiempo para N ≥ 2000. Con 8 "
    "procesos (dos por nodo, que comparten un mismo núcleo físico mediante hyper-threading) el "
    f"tiempo no mejoró de forma apreciable y con N = 1000 fue {med(1000,8)/med(1000,4):.1f} veces "
    f"mayor que con 4. El mejor tiempo para N = 4000 fue {ft(med(4000,mejor(4000)))} s con "
    f"{mejor(4000)} procesos, frente a {ft(T1[4000])} s en un solo nodo. Frente a OpenMP en un "
    "portátil, MPI escaló con mayor eficiencia, aunque cada nodo t3.micro es más lento que esos "
    "procesadores con matrices grandes."))

# ---- 2. Marco conceptual ----
s.append(H1("2. Marco conceptual"))
s.append(H2("2.1 Memoria distribuida y paso de mensajes (MPI)"))
s.append(P(
    "En un sistema de memoria distribuida cada procesador tiene su propia memoria y no puede leer "
    "directamente la de los demás: los datos que necesita otro procesador se le envían de forma "
    "explícita a través de una red. MPI (Message Passing Interface) es el estándar de facto para "
    "programar estos sistemas. Define una biblioteca de funciones para C y Fortran con la que un "
    "conjunto de procesos, identificados por su rango (<i>rank</i>) dentro de un comunicador, "
    "intercambian mensajes. Se usa normalmente el modelo SPMD (un solo programa, varios datos): "
    "todos los procesos ejecutan el mismo programa y su comportamiento cambia según su rango. A "
    "diferencia de OpenMP, donde los hilos comparten A, B y C, en MPI cada proceso tiene su propia "
    "copia de los datos que necesita y el programador decide qué se envía y cuándo."))
s.append(H2("2.2 Cluster computacional"))
s.append(P(
    "Un cluster es un conjunto de computadores independientes (nodos) conectados por una red local "
    "que trabajan como un único recurso de cómputo. Lo habitual es tener un nodo maestro "
    "(<i>head</i>), desde donde se lanzan los trabajos, y varios nodos de cómputo (<i>worker "
    "nodes</i>). Para que MPI pueda iniciar procesos en otros nodos se requiere acceso SSH sin "
    "contraseña entre ellos, resolución de nombres y que el ejecutable esté en la misma ruta en "
    "todos los nodos. MPICH es una implementación de MPI; su lanzador Hydra "
    f"({C('mpiexec')}) inicia los procesos en los nodos indicados con {C('-hosts')} y, si no se "
    "indica otra cosa, los asigna en orden circular (<i>round-robin</i>), un proceso por nodo en "
    "cada vuelta."))
s.append(H2("2.3 Operaciones colectivas de MPI"))
s.append(P(
    "Las operaciones colectivas involucran a todos los procesos de un comunicador. En este trabajo "
    f"se usan: {C('MPI_Bcast')}, que copia un búfer del proceso raíz en todos los demás; "
    f"{C('MPI_Scatterv')}, que divide un búfer del raíz en bloques y envía uno a cada proceso; "
    f"{C('MPI_Gatherv')}, la operación inversa, que reúne en el raíz un bloque de cada proceso; "
    f"{C('MPI_Reduce')}, que combina un valor de cada proceso con una operación (aquí, el máximo); y "
    f"{C('MPI_Barrier')}, que sincroniza a todos los procesos. Las variantes terminadas en «v» "
    "permiten bloques de distinto tamaño, necesarias cuando N no es múltiplo del número de "
    f"procesos. El tiempo se mide con {C('MPI_Wtime')}, un reloj de pared de alta resolución."))
s.append(H2("2.4 Ley de Amdahl, costo de comunicación y métrica de Karp-Flatt"))
s.append(P(
    "La ley de Amdahl limita el speedup por la fracción secuencial del programa. En memoria "
    "distribuida se suma el costo de la comunicación: el tiempo con p procesos puede modelarse "
    "como T<sub>p</sub> ≈ T<sub>cálculo</sub> / p + T<sub>comunicación</sub>, y la comunicación no "
    "disminuye al aumentar p (en general crece). En la multiplicación de matrices el cálculo crece "
    "como N³ y los datos que se transmiten como N², de modo que la proporción de comunicación "
    "disminuye al crecer N. La métrica de Karp-Flatt, e = (1/S − 1/p) / (1 − 1/p), estima "
    "experimentalmente la fracción serial a partir del speedup S medido con p procesos: si e se "
    "mantiene constante, el límite es una parte realmente serial; si crece con p, hay sobrecostos "
    "(comunicación, desbalance de carga o recursos compartidos)."))

# ---- 3. Planteamiento ----
s.append(H1("3. Planteamiento del problema"))
s.append(H2("3.1 Multiplicación de matrices"))
s.append(P(
    "Sean A y B dos matrices cuadradas de dimensión N · N, su producto C = A · B se define como "
    "C<sub>ij</sub> = Σ<sub>k=1..N</sub> A<sub>ik</sub> · B<sub>kj</sub>: cada elemento es el "
    "producto punto entre la fila i de A y la columna j de B. Se usa el algoritmo tradicional con "
    "tres bucles anidados, el mismo de los casos anteriores:"))
s.append(codigo(
    "para i desde 0 hasta N-1:\n"
    "  para j desde 0 hasta N-1:\n"
    "    C[i][j] = 0\n"
    "    para k desde 0 hasta N-1:\n"
    "      C[i][j] = C[i][j] + A[i][k] * B[k][j]"))
s.append(P(
    "La complejidad temporal es O(N³). En esta versión las matrices se almacenan como arreglos "
    "planos de N · N enteros de 32 bits en orden por filas (el elemento (i, j) está en la posición "
    "i · N + j), lo que permite enviar un bloque de filas contiguas con una sola llamada de MPI. "
    "Los valores se generan al azar en el intervalo [0, 471] con semilla fija (42), como en el "
    f"caso 2, y la suma de cada producto se acumula en {C('long long')}."))
s.append(H2("3.2 Objetivos del experimento"))
s.append(P(
    "El experimento tiene tres partes: (1) implementar la multiplicación de matrices con MPI sobre "
    "el modelo de memoria distribuida; (2) ejecutar pruebas de desempeño en un cluster "
    "computacional con al menos tres nodos de cómputo, variando el tamaño de las matrices y el "
    "número de procesos; y (3) analizar el tiempo, el speedup, la eficiencia, el rendimiento y el "
    "costo de la comunicación frente al cálculo, y comparar con los resultados de OpenMP del "
    "caso 2."))
s.append(H2("3.3 Métricas de evaluación"))
s += [
    B("Tiempo total: tiempo de pared medido con MPI_Wtime en el proceso 0, desde justo después "
      "de una barrera (MPI_Barrier) hasta que termina MPI_Gatherv. Incluye la distribución de los "
      "datos, el cálculo y la recolección del resultado, pero no la generación de las matrices ni "
      "la verificación. Se hicieron 10 repeticiones por configuración y se reportan el promedio, la "
      "desviación estándar muestral y la mediana."),
    B("Tiempo de cálculo: el mayor tiempo del producto local entre todos los procesos (MPI_Reduce "
      "con MPI_MAX), porque el proceso más lento determina cuándo termina el cálculo."),
    B("Tiempo de comunicación: tiempo total menos tiempo de cálculo. Incluye la transferencia de "
      "datos y las esperas por desbalance entre procesos."),
    B("Speedup: S = T<sub>1</sub> / T<sub>p</sub>, donde T<sub>1</sub> es el tiempo del mismo "
      "programa con un proceso. Eficiencia: E = S / p."),
    B("GFLOPS: 2N³ / (T · 10<super>9</super>). Como las matrices son enteras, son en rigor "
      "giga-operaciones por segundo, igual que en el caso 2."),
    B("Karp-Flatt: e = (1/S − 1/p) / (1 − 1/p), definida en la sección 2.4."),
]
s.append(P(
    "Como algunas configuraciones tuvieron repeticiones atípicas (sección 5.2), el speedup, la "
    "eficiencia, los GFLOPS y la métrica de Karp-Flatt se calculan con la <b>mediana</b> del "
    "tiempo total de las 10 repeticiones, que no se ve afectada por un valor aislado."))
s.append(H2("3.4 Entorno de pruebas"))
s.append(P(
    "Las pruebas se ejecutaron en un cluster de cuatro máquinas virtuales de Amazon EC2 creadas en "
    "AWS Academy Learner Lab (región us-east-1, zona us-east-1a). Los cuatro nodos son idénticos: "
    "head es el nodo maestro, desde donde se lanzan los trabajos, y además ejecuta procesos de "
    "cálculo; wn1, wn2 y wn3 son nodos de cómputo. Las configuraciones con 4 y 8 procesos usan "
    "los cuatro nodos."))
s.append(tabla("Tabla 3.4.1: Especificaciones técnicas de cada nodo del cluster", [
    ["Característica", "Cada nodo (head, wn1, wn2, wn3)"],
    ["Instancia", "Amazon EC2 t3.micro (AWS Academy Learner Lab, us-east-1a)"],
    ["Procesador", "Intel Xeon Platinum 8259CL @ 2.50 GHz"],
    ["Arquitectura / hipervisor", "x86_64 / KVM (máquina virtual)"],
    ["Núcleos / hilos", "2 vCPU: 1 núcleo físico con 2 hilos de hardware (hyper-threading)"],
    ["Caché L1d / L2 / L3", "32 KiB / 1 MiB / 35.8 MiB (L3 compartida con el servidor físico)"],
    ["RAM", "908 MiB (≈ 600 MiB disponibles con el sistema en reposo)"],
    ["Créditos de CPU", "Modo Unlimited (sin limitación a la línea base)"],
    ["Sistema operativo / kernel", "Ubuntu 26.04.1 LTS / Linux 7.0.0-1017-aws"],
    ["Compilador", "gcc 15.2.0; mpicc -O2"],
    ["MPI", "MPICH 4.3.2 (lanzador Hydra, dispositivo ch4:ucx)"],
    ["Red", "VPC privada 172.31.0.0/16; latencia mínima 0.23 ms entre nodos"],
    ["Gobernador de CPU", "No expuesto (máquina virtual)"],
], [0.32, 0.68], izq=(0,)))
s.append(tabla("Tabla 3.4.2: Nodos del cluster", [
    ["Nodo", "IP privada", "Función"],
    ["head", "172.31.0.50", "Nodo maestro: compila, lanza los trabajos, guarda los resultados y calcula"],
    ["wn1", "172.31.0.51", "Nodo de cómputo"],
    ["wn2", "172.31.0.52", "Nodo de cómputo"],
    ["wn3", "172.31.0.53", "Nodo de cómputo"],
], [0.16, 0.2, 0.64]))
s.append(P(
    "Cada t3.micro ofrece 2 vCPU que corresponden a un núcleo físico con dos hilos de hardware, de "
    "modo que el cluster suma 4 núcleos físicos y 8 procesadores lógicos. Con 8 procesos hay dos "
    "por núcleo, que comparten sus unidades de ejecución y sus cachés L1 y L2. Las instancias t3 "
    "son de rendimiento ampliable (<i>burstable</i>): en modo estándar acumulan créditos y, al "
    "agotarlos, se limitan a una fracción de la CPU (10 % por vCPU en t3.micro). Para que esa "
    "limitación no alterara las mediciones se activó el modo Unlimited en las cuatro instancias. "
    "La latencia medida con ping desde head fue de 0.23 ms como mínimo, con promedios entre 0.28 y "
    "2.8 ms y picos aislados de hasta 24 ms, propios de una red compartida."))
mem_rows = [["Tamaño (N)", "Operaciones (N³)", "Una matriz (MiB)", "Proceso 0: A+B+C (MiB)",
             "Otro proceso, p = 4 (MiB)"]]
for n in (500, 1000, 2000, 4000, 8000):
    m = n * n * 4 / 2 ** 20
    otro = m * (1 + 2 / 4)
    nota = " (no ejecutado)" if n == 8000 else ""
    mem_rows.append([f"{n}{nota}", miles(n ** 3), f"{m:.1f}", f"{3*m:.1f}", f"{otro:.1f}"])
s.append(tabla("Tabla 3.4.3: Complejidad y memoria por proceso para los tamaños de matriz", mem_rows,
               [0.2, 0.22, 0.17, 0.21, 0.2]))
s.append(P(
    "El proceso 0 guarda A, B y C completas; cada uno de los demás guarda B completa y su bloque de "
    "filas de A y de C. N = 8000, el tamaño mayor del caso 2, no se ejecutó: el proceso 0 "
    "necesitaría 732 MiB, más que los ≈ 600 MiB libres de cada nodo, y por la tendencia observada un "
    "solo proceso tardaría del orden de 70 minutos por repetición."))

# ---- 4. Desarrollo ----
s.append(H1("4. Desarrollo"))
s.append(H2("4.1 Construcción del cluster en AWS"))
s.append(P(
    "El cluster se construyó siguiendo una guía de configuración de un cluster computacional "
    "(ver referencias), adaptada a la versión actual de la consola de AWS y de Ubuntu:"))
s += [
    B("Se creó una instancia (head) con Ubuntu Server 26.04 LTS, se instalaron gcc y MPICH 4.3.2 y "
      "se crearon dos usuarios: cladmin, para administración (con sudo), y cluser, que ejecuta los "
      "programas MPI (sin privilegios)."),
    B("Se registraron los nombres head, wn1, wn2 y wn3 con sus IP privadas fijas en /etc/hosts, y "
      "se generó una llave SSH (ed25519) para cluser, compartida por todos los nodos, de modo que "
      "cluser entra sin contraseña entre cualquier par de nodos."),
    B("Con head configurado se creó una imagen (AMI) y a partir de ella las instancias wn1, wn2 y "
      "wn3, a las que solo hubo que cambiar el nombre de host."),
    B("Un grupo de seguridad permite SSH desde la IP del equipo de trabajo y todo el tráfico entre "
      "los nodos dentro de la red privada 172.31.0.0/16."),
    B(f"La prueba {C('mpiexec -n 8 -hosts head,wn1,wn2,wn3 hostname')} confirmó que MPI lanza "
      "procesos en los cuatro nodos."),
]
s.append(P(
    "No hay sistema de archivos compartido: el programa se compiló en head y el ejecutable se copió "
    f"con {C('scp')} a la misma ruta ({C('/home/cluser/mpi_matmul')}) en los demás nodos. Las "
    "sesiones del laboratorio duran 4 horas; al terminar, las instancias se detienen y sus IP "
    "públicas cambian (las privadas se conservan). Esta restricción motivó el diseño del script "
    "de pruebas reanudable de la sección 4.3."))

s.append(H2("4.2 Implementación con MPI"))
s.append(H3("4.2.1 Estrategia de descomposición"))
s.append(P(
    "Se reparte la matriz C por bloques de filas: cada proceso calcula un bloque de filas "
    "contiguas de C, para lo cual necesita las mismas filas de A y la matriz B completa. Con N "
    "filas y p procesos, cada proceso recibe N / p filas (división entera) y los primeros N mod p "
    "procesos una fila más, de modo que la diferencia entre procesos es como máximo de una fila. "
    "El cálculo de cada bloque es independiente y no requiere comunicación durante el producto: "
    "la comunicación se concentra al principio (distribuir A y B) y al final (reunir C). En cada "
    "ejecución se envía B completa a cada proceso (N² enteros) y las fracciones (p − 1) / p de A y "
    "de C, es decir, un volumen del orden de p · N² frente a 2N³ operaciones. El programa sigue "
    "estos pasos:"))
s += [
    B("El proceso 0 genera A y B con la semilla 42 y reserva C."),
    B(f"{C('MPI_Bcast')} envía B a todos los procesos."),
    B(f"{C('MPI_Scatterv')} envía a cada proceso su bloque de filas de A; el proceso 0 conserva el "
      f"suyo en su lugar ({C('MPI_IN_PLACE')}), sin copiarlo."),
    B("Cada proceso multiplica su bloque con el mismo núcleo i-j-k del caso 2."),
    B(f"{C('MPI_Gatherv')} reúne los bloques de C en el proceso 0, también con {C('MPI_IN_PLACE')}."),
    B(f"{C('MPI_Reduce')} obtiene el mayor tiempo de cálculo; el proceso 0 calcula la suma de todos "
      "los elementos de C (checksum) e imprime una línea CSV con los resultados."),
]
s.append(H3("4.2.2 Funciones MPI utilizadas"))
s.append(tabla("Tabla 4.2.1: Funciones MPI del programa mpi_matmul.c", [
    ["Función", "Uso en el programa", "Datos por proceso"],
    ["MPI_Init / MPI_Finalize", "Inicio y fin del entorno MPI", "—"],
    ["MPI_Comm_rank / MPI_Comm_size", "Rango del proceso y número de procesos", "—"],
    ["MPI_Get_processor_name, MPI_Gather", "Registrar en qué nodo quedó cada proceso", "Un nombre"],
    ["MPI_Barrier", "Sincronizar a todos antes de iniciar la medición", "—"],
    ["MPI_Bcast", "Enviar B completa a todos los procesos", "N² enteros"],
    ["MPI_Scatterv", "Repartir los bloques de filas de A", "≈ N²/p enteros"],
    ["MPI_Gatherv", "Reunir los bloques de filas de C en el proceso 0", "≈ N²/p enteros"],
    ["MPI_Reduce (MPI_MAX)", "Tiempo de cálculo del proceso más lento", "Un double"],
    ["MPI_Wtime", "Reloj de pared para medir los tiempos", "—"],
    ["MPI_Abort", "Terminar todos los procesos si falta memoria", "—"],
], [0.36, 0.44, 0.2], izq=(0, 1)))
s.append(KeepTogether([P(
    "El núcleo del programa es el siguiente (se omiten la generación de matrices y el cálculo de "
    f"los tamaños de bloque {C('counts')} y desplazamientos {C('displs')}, en número de enteros):"),
    codigo(
    "MPI_Barrier(MPI_COMM_WORLD);\n"
    "double t0 = MPI_Wtime();\n"
    "MPI_Bcast(B, n * n, MPI_INT, 0, MPI_COMM_WORLD);            /* B a todos */\n"
    "if (rank == 0)                                              /* filas de A */\n"
    "  MPI_Scatterv(A, counts, displs, MPI_INT,\n"
    "               MPI_IN_PLACE, counts[0], MPI_INT, 0, MPI_COMM_WORLD);\n"
    "else\n"
    "  MPI_Scatterv(NULL, counts, displs, MPI_INT,\n"
    "               A_loc, counts[rank], MPI_INT, 0, MPI_COMM_WORLD);\n"
    "\n"
    "double tc0 = MPI_Wtime();                                   /* producto local */\n"
    "for (int i = 0; i < my_rows; i++)\n"
    "  for (int j = 0; j < n; j++) {\n"
    "    long long sum = 0;\n"
    "    for (int k = 0; k < n; k++)\n"
    "      sum += (long long)a[(size_t)i * n + k] * B[(size_t)k * n + j];\n"
    "    c[(size_t)i * n + j] = (int)sum;\n"
    "  }\n"
    "double t_calc = MPI_Wtime() - tc0;\n"
    "\n"
    "if (rank == 0)                                              /* bloques de C */\n"
    "  MPI_Gatherv(MPI_IN_PLACE, counts[0], MPI_INT,\n"
    "              C, counts, displs, MPI_INT, 0, MPI_COMM_WORLD);\n"
    "else\n"
    "  MPI_Gatherv(C_loc, counts[rank], MPI_INT,\n"
    "              NULL, counts, displs, MPI_INT, 0, MPI_COMM_WORLD);\n"
    "double t_total = MPI_Wtime() - t0;\n"
    "MPI_Reduce(&t_calc, &t_calc_max, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);")]))
s.append(P(
    f"En el proceso 0, {C('a')} y {C('c')} apuntan al inicio de A y C, porque su bloque es el "
    "primero; en los demás apuntan a los búferes locales del tamaño de su bloque. El código "
    "completo está en el Anexo A."))
s.append(H3("4.2.3 Medición y verificación"))
s.append(P(
    "Una ejecución del programa corresponde a una repetición. Al terminar, el proceso 0 imprime "
    "una línea con N, número de procesos, repetición, tiempo total, tiempo de cálculo, tiempo de "
    "comunicación y checksum, y por la salida de errores registra en qué nodo quedó cada proceso. "
    "El checksum es la suma de todos los elementos de C; como las matrices son siempre las mismas, "
    "debe ser igual para cualquier número de procesos con el mismo N. Se compila y ejecuta con:"))
s.append(codigo(
    "mpicc -O2 -Wall -o mpi_matmul mpi_matmul.c\n"
    "mpiexec -n 4 -hosts head,wn1,wn2,wn3 ./mpi_matmul 2000 1      # N = 2000, repetición 1"))

s.append(H2("4.3 Procedimiento de pruebas"))
s.append(P(
    f"El script {C('run_benchmark.sh')} ejecuta el barrido: N = 500, 1000, 2000 y 4000; "
    f"p = 1, 2, 4 y 8; y 10 repeticiones, en total {len(d)} ejecuciones. Cada ejecución es un "
    f"{C('mpiexec')} independiente con {C('-hosts head,wn1,wn2,wn3')}, así que Hydra ubica los "
    "procesos en orden circular (Tabla 4.3.1): con 4 procesos hay uno por nodo y con 8, dos por "
    "nodo, uno en cada hilo de hardware. Con 1 y 2 procesos solo participan head y wn1."))
s.append(tabla("Tabla 4.3.1: Ubicación de los procesos (rango@nodo) registrada en reparto_mpi.log", [
    ["Procesos", "Ubicación", "Nodos usados"],
    ["1", "0@head", "1"],
    ["2", "0@head 1@wn1", "2"],
    ["4", "0@head 1@wn1 2@wn2 3@wn3", "4"],
    ["8", "0@head 1@wn1 2@wn2 3@wn3 4@head 5@wn1 6@wn2 7@wn3", "4 (2 procesos por nodo)"],
], [0.14, 0.6, 0.26]))
s.append(P(
    "Como el laboratorio se apaga a las 4 horas, el script se diseñó para que el barrido pueda "
    "interrumpirse y continuar después sin perder resultados:"))
s += [
    B("Cada ejecución terminada se agrega de inmediato como una línea de resultados_mpi.csv (N, "
      "procesos, repetición, tiempos, checksum y fecha)."),
    B("Antes de empezar, el script cuenta las combinaciones (N, procesos, repetición) que ya están "
      "en el CSV y ejecuta solo las que faltan. Una ejecución interrumpida no queda guardada y se "
      "repite."),
    B("Verifica por SSH que el ejecutable exista en todos los nodos y, si mpiexec falla, se detiene "
      "con un mensaje que indica volver a correrlo."),
    B(f"Se lanza con {C('nohup')} en segundo plano, de modo que sigue corriendo aunque se cierre la "
      f"sesión SSH; con {C('--estado')} solo informa cuántas ejecuciones faltan."),
]
s.append(codigo(
    "./run_benchmark.sh --estado                      # cuántas ejecuciones faltan\n"
    "nohup ./run_benchmark.sh > progreso.log 2>&1 &   # corre lo que falta en segundo plano\n"
    "tail -f progreso.log                             # seguir el avance"))
s.append(P(
    f"El barrido completo se ejecutó el {ini.day} de noviembre de {ini.year} entre las "
    f"{ini:%H:%M} y las {fin:%H:%M} (UTC), unas {dur_min // 60} horas y {dur_min % 60} minutos "
    "dentro de una misma sesión del laboratorio, por lo que no fue necesario reanudarlo. Las 10 "
    f"ejecuciones de un proceso con N = 4000 ocuparon {dur_4000_1:.0f} minutos de ese tiempo. El "
    "script completo está en el Anexo B."))

# ---- 5. Resultados ----
s.append(H1("5. Resultados"))
s.append(H2("5.1 Verificación del resultado"))
chk_rows = [["N", "Checksum (suma de los elementos de C)", "Ejecuciones", "¿Iguales?"]]
for n in SIZES:
    sub = d[d.n == n]
    chk_rows.append([str(n), str(sub.checksum.iloc[0]), str(len(sub)),
                     "Sí" if sub.checksum.nunique() == 1 else "No"])
s.append(tabla("Tabla 5.1.1: Checksum por tamaño en las ejecuciones con 1, 2, 4 y 8 procesos",
               chk_rows, [0.14, 0.46, 0.2, 0.2]))
s.append(P(
    "Para cada N, las 40 ejecuciones (4 números de procesos por 10 repeticiones) produjeron "
    "exactamente la misma suma, por lo que la versión distribuida calcula el mismo producto que la "
    "de un proceso. El registro de ubicación confirma la distribución de la Tabla 4.3.1 en las "
    f"{len(d)} ejecuciones. El valor de C<sub>ij</sub> no desborda un entero de 32 bits: su máximo "
    "posible con N = 4000 es 471² · 4000 ≈ 8.9 · 10<super>8</super>."))

s.append(H2("5.2 Tiempos de ejecución"))
t_rows = [["N"] + [f"{p} proceso{'s' if p > 1 else ''} (s)" for p in PROCS]]
for n in SIZES:
    t_rows.append([str(n)] + [
        f"{ft_sd(st.loc[(n,p),'media'], st.loc[(n,p),'sd'])}<br/>({ft(med(n,p))})" for p in PROCS])
s.append(tabla("Tabla 5.2.1: Tiempo total promedio ± desviación estándar y, entre paréntesis, "
               "mediana de 10 repeticiones", t_rows, [0.12, 0.22, 0.22, 0.22, 0.22]))
s.append(P(
    f"Con un proceso el tiempo mediano pasa de {ft(T1[500])} s (N = 500) a {ft(T1[4000])} s "
    f"(N = 4000). La desviación relativa es menor que 3.5 % en {n_rel_bajo} de las 16 "
    "configuraciones, incluidas todas las de N = 2000. Las mayores se deben a repeticiones "
    f"aisladas: con N = 500 y un proceso, las repeticiones 4 a 7 tardaron entre {at_500.min():.2f} "
    f"y {at_500.max():.2f} s, frente a ≈ {normal_500.median():.3f} s de las demás; con N = 1000, una "
    f"repetición con 2 procesos y otra con 4 tuvieron {r1000_2.tiempo_comunicacion_s:.2f} s y "
    f"{r1000_4.tiempo_comunicacion_s:.2f} s de comunicación, frente a ≈ {com_1000_tip:.3f} s "
    f"habituales; y con N = 4000 y 4 procesos la repetición 4 tardó {r4000.tiempo_total_s:.1f} s, de "
    f"los que {r4000.tiempo_comunicacion_s:.1f} s fueron de comunicación, mientras que las otras "
    f"nueve tardaron entre {otros4000.min():.1f} y {otros4000.max():.1f} s. En ese último caso el "
    f"promedio ({ft(st.loc[(4000,4),'media'])} s) no representa el comportamiento típico y la mediana "
    f"({ft(med(4000,4))} s) sí; por eso las métricas siguientes usan la mediana."))

s.append(H2("5.3 Speedup, eficiencia y rendimiento"))
se_rows = [["N"] + [f"{p} procesos S / E" for p in PP] + ["GFLOPS máx. (procesos)"]]
for n in SIZES:
    b = mejor(n)
    se_rows.append([str(n)] + [f"{f2(S(n,p))} / {f2(E(n,p))}" for p in PP] +
                   [f"{GF(n,b):.2f} ({b})"])
s.append(tabla("Tabla 5.3.1: Speedup (S) y eficiencia (E) calculados con la mediana del tiempo total",
               se_rows, [0.12, 0.2, 0.2, 0.2, 0.28]))
s.append(grafica("Gráfica 5.3.1: Tiempo mediano (escala logarítmica), speedup y eficiencia frente al "
                 "número de procesos. La franja gris marca la zona con dos procesos por núcleo físico",
                 "g531_tiempo_speedup_eficiencia.png"))
e124 = [E(n, p) for n in SIZES if n >= 1000 for p in (2, 4)]
s.append(P(
    "Con 2 y 4 procesos (uno por nodo) el escalamiento es casi ideal para N ≥ 1000: la eficiencia "
    f"está entre {min(e124):.2f} y {max(e124):.2f}. Para N = 4000 el speedup es {f2(S(4000,2))} con "
    f"2 procesos y {f2(S(4000,4))} con 4, y para N = 2000, {f2(S(2000,2))} y {f2(S(2000,4))}. Para "
    f"N = 500 la eficiencia con 4 procesos baja a {f2(E(500,4))} porque la comunicación pesa más "
    "frente a un cálculo que dura milisegundos (sección 5.4)."))
s.append(P(
    "Con 8 procesos el speedup prácticamente no mejora respecto a 4: es "
    f"{f2(S(500,8))}x, {f2(S(1000,8))}x, {f2(S(2000,8))}x y {f2(S(4000,8))}x para N = 500, 1000, "
    f"2000 y 4000, con eficiencias de {f2(E(500,8))} a {f2(E(4000,8))}. Solo con N = 4000 el tiempo "
    f"baja ligeramente ({ft(med(4000,8))} s frente a {ft(med(4000,4))} s, un "
    f"{100*(1-med(4000,8)/med(4000,4)):.0f} %); con N = 2000 sube un "
    f"{100*(med(2000,8)/med(2000,4)-1):.0f} % y con N = 1000 se multiplica por "
    f"{med(1000,8)/med(1000,4):.1f}. Este caso se analiza en la sección 6.3."))
gf1 = {n: GF(n, 1) for n in SIZES}
s.append(P(
    f"El rendimiento máximo fue de {GF(500,mejor(500)):.2f} GFLOPS (N = 500) y "
    f"{GF(1000,mejor(1000)):.2f} GFLOPS (N = 1000) con 4 procesos, y baja a "
    f"{GF(2000,mejor(2000)):.2f} y {GF(4000,mejor(4000)):.2f} GFLOPS para N = 2000 y 4000. Con un "
    f"proceso pasa de {gf1[500]:.2f} y {gf1[1000]:.2f} GFLOPS (N = 500 y 1000) a {gf1[2000]:.2f} y "
    f"{gf1[4000]:.2f} GFLOPS (N = 2000 y 4000): el tiempo secuencial se multiplica por "
    f"{T1[2000]/T1[1000]:.1f} al pasar de N = 1000 a N = 2000, aunque el trabajo solo se multiplica "
    "por 8."))

s.append(H2("5.4 Comunicación frente a cálculo"))
c_rows = [["N"] + [f"{p} procesos: ms (% del total)" for p in PP]]
for n in SIZES:
    c_rows.append([str(n)] + [f"{1000*COM(n,p):.1f} ({PCOM(n,p):.2f} %)" for p in PP])
s.append(tabla("Tabla 5.4.1: Tiempo de comunicación (mediana) y su porcentaje del tiempo total "
               "mediano", c_rows, [0.13, 0.29, 0.29, 0.29]))
s.append(grafica("Gráfica 5.4.1: Tiempo de comunicación y porcentaje del tiempo total, en escala "
                 "logarítmica", "g541_comunicacion.png"))
pc = {n: [PCOM(n, p) for p in PP] for n in SIZES}
s.append(P(
    "La comunicación crece con N y con el número de procesos, pero mucho más despacio que el "
    f"cálculo. Para N = 500 representa entre el {min(pc[500]):.0f} y el {max(pc[500]):.0f} % del "
    f"tiempo; para N = 1000, entre el {min(pc[1000]):.1f} y el {max(pc[1000]):.1f} %; y para N = 2000 "
    f"y 4000, como máximo el {max(pc[2000]+pc[4000]):.1f} %. Con 2 procesos y N = 4000 se transmiten "
    f"128 MB (B completa, la mitad de A y la mitad de C) en {COM(4000,2):.3f} s, es decir, "
    f"{bw(4000)/1e9:.2f} GB/s ≈ {8*bw(4000)/1e9:.1f} Gbit/s; con N = 2000 se obtiene un valor "
    f"similar ({8*bw(2000)/1e9:.1f} Gbit/s). Esa cifra coincide con el ancho de banda de red máximo "
    "que AWS indica para una t3.micro (hasta 5 Gbit/s), así que en las matrices grandes la red "
    "trabaja a su capacidad máxima, pero el tiempo que consume es pequeño frente al cálculo."))

s.append(H2("5.5 Métrica de Karp-Flatt"))
k_rows = [["N"] + [f"{p} procesos" for p in PP]]
for n in SIZES:
    k_rows.append([str(n)] + [f"{KF(n,p):.3f}".replace("-0.000", "0.000") for p in PP])
s.append(tabla("Tabla 5.5.1: Métrica de Karp-Flatt por tamaño y número de procesos", k_rows,
               [0.16, 0.28, 0.28, 0.28]))
s.append(grafica("Gráfica 5.5.1: Fracción serial equivalente (Karp-Flatt) en función del número de "
                 "procesos", "g551_karp_flatt.png", ancho=0.72))
kf24 = [KF(n, p) for n in SIZES if n >= 1000 for p in (2, 4)]
kf8 = [KF(n, 8) for n in (2000, 4000)]
s.append(P(
    f"Con 2 y 4 procesos e está entre {min(kf24):.3f} y {max(kf24):.3f} para N ≥ 1000, es decir, "
    f"la fracción serial es prácticamente nula; para N = 500 es {KF(500,2):.3f} y {KF(500,4):.3f}, "
    "por el peso de la comunicación. Con 8 procesos sube a "
    f"{min(kf8):.2f}–{max(kf8):.2f} para N ≥ 2000 y a {KF(1000,8):.2f} para N = 1000. Ese aumento "
    "no se debe a código serial (el programa no tiene más parte secuencial con 8 procesos que con "
    "4) sino a que, a partir del quinto proceso, cada uno comparte núcleo físico con otro."))

s.append(H2("5.6 Comparación con OpenMP (caso de estudio 2)"))
s.append(P(
    "La comparación es orientativa: las máquinas son distintas y las mediciones no son idénticas. "
    "En el caso 2 se midió solo el producto (sin comunicación) con matrices int** y se reportó el "
    "promedio; aquí el tiempo incluye la comunicación, las matrices son planas y se usa la mediana. "
    "La máquina A es un portátil con Intel Core i5-1240P y la máquina B uno con Intel Core "
    "i5-1135G7."))
cmp_rows = [["N", "T<sub>1</sub> cluster (s)", "T<sub>1</sub> A (s)", "T<sub>1</sub> B (s)",
             "Mejor cluster (s, p)", "Mejor A (s, hilos)", "Mejor B (s, hilos)"]]
for n in SIZES:
    b = mejor(n)
    ma, mb = CE2["A"]["mejor"][n], CE2["B"]["mejor"][n]
    cmp_rows.append([str(n), ft(T1[n]), ft(CE2["A"]["T1"][n]), ft(CE2["B"]["T1"][n]),
                     f"{ft(med(n,b))} ({b})", f"{ft(ma[0])} ({ma[1]})", f"{ft(mb[0])} ({mb[1]})"])
s.append(tabla("Tabla 5.6.1: Tiempo secuencial y mejor tiempo: cluster con MPI frente a las máquinas "
               "A y B con OpenMP", cmp_rows, [0.08, 0.14, 0.13, 0.13, 0.18, 0.17, 0.17]))
se4_rows = [["N", "Cluster MPI, 4 procesos S / E", "Máquina A, 4 hilos S / E",
             "Máquina B, 4 hilos S / E"]]
for n in SIZES:
    a4, b4 = CE2["A"]["SE4"][n], CE2["B"]["SE4"][n]
    se4_rows.append([str(n), f"{f2(S(n,4))} / {f2(E(n,4))}", f"{a4[0]:.2f} / {a4[1]:.2f}",
                     f"{b4[0]:.2f} / {b4[1]:.2f}"])
s.append(tabla("Tabla 5.6.2: Speedup y eficiencia con 4 trabajadores (4 procesos MPI o 4 hilos "
               "OpenMP)", se4_rows, [0.1, 0.3, 0.3, 0.3]))
s.append(grafica("Gráfica 5.6.1: Rendimiento con un núcleo y eficiencia con 4 trabajadores: cluster "
                 "con MPI frente a las máquinas A y B con OpenMP", "g561_comparacion_ce02.png"))
s.append(P(
    "Con un núcleo, el nodo t3.micro es comparable a los portátiles para N ≤ 1000 "
    f"(T<sub>1</sub> = {ft(T1[1000])} s con N = 1000, frente a {ft(CE2['A']['T1'][1000])} s en A y "
    f"{ft(CE2['B']['T1'][1000])} s en B), pero mucho más lento para N ≥ 2000: {ft(T1[2000])} s "
    f"frente a {ft(CE2['A']['T1'][2000])} y {ft(CE2['B']['T1'][2000])} s con N = 2000, y "
    f"{ft(T1[4000])} s frente a {ft(CE2['A']['T1'][4000])} y {ft(CE2['B']['T1'][4000])} s con "
    "N = 4000."))
s.append(P(
    "En escalabilidad, el cluster tiene la mejor eficiencia con 4 trabajadores en los tamaños "
    f"grandes: con N = 4000, {f2(E(4000,4))} frente a {CE2['A']['SE4'][4000][1]:.2f} en A y "
    f"{CE2['B']['SE4'][4000][1]:.2f} en B. En memoria compartida los 4 hilos compiten por la caché "
    "de último nivel y el ancho de banda de memoria de un único procesador; en el cluster cada "
    "proceso tiene un nodo propio, con su caché, su memoria y su TLB, y solo comparte la red, que "
    "se usa al principio y al final. En tiempo absoluto, en cambio, el cluster no supera a los "
    f"portátiles: su mejor tiempo con N = 4000 fue {ft(med(4000,mejor(4000)))} s, frente a "
    f"{ft(CE2['A']['mejor'][4000][0])} s en A y {ft(CE2['B']['mejor'][4000][0])} s en B, porque "
    "parte de un rendimiento por núcleo mucho menor con matrices grandes."))

# ---- 6. Análisis y conclusiones ----
s.append(H1("6. Análisis y conclusiones"))
s.append(H2("6.1 Escalabilidad del programa MPI"))
s.append(P(
    "El programa escala casi linealmente hasta un proceso por nodo, que en este cluster coincide "
    f"con el número de núcleos físicos (4): para N ≥ 1000 la eficiencia con 2 y 4 procesos es de "
    f"{min(e124):.2f} a {max(e124):.2f} y la métrica de Karp-Flatt es cercana a cero. Hay tres "
    "razones: la descomposición por filas no tiene dependencias entre procesos durante el cálculo, "
    "el reparto de filas está balanceado (diferencia máxima de una fila) y cada proceso dispone de "
    "los recursos completos de su nodo (caché, memoria y TLB), de modo que no compite con los "
    "demás. El único recurso compartido es la red, y su uso crece como N² mientras el cálculo crece "
    "como N³."))
s.append(H2("6.2 Costo de la comunicación"))
s.append(P(
    f"Para matrices pequeñas la comunicación es el sobrecosto dominante (hasta {max(pc[500]):.0f} % "
    f"del tiempo con N = 500), lo que limita la eficiencia a {f2(E(500,4))} con 4 procesos. Para "
    "N ≥ 2000 es despreciable, aunque la red trabaja a su capacidad máxima (≈ 5 Gbit/s). Conviene "
    "notar que la comunicación pesa poco en parte porque el cálculo es lento: si el núcleo local "
    "fuera 10 veces más rápido (por ejemplo, transponiendo B o multiplicando por bloques), con "
    f"N = 4000 y 4 procesos la comunicación pasaría del {PCOM(4000,4):.1f} % a cerca del "
    f"{100*COM(4000,4)/(st.loc[(4000,4),'calc_med']/10+COM(4000,4)):.0f} % del tiempo. Además, "
    "el envío de B completa a cada proceso hace que la memoria y el volumen de comunicación crezcan "
    "con p; con muchos más nodos convendría una descomposición en bloques 2D, como el algoritmo "
    "SUMMA, en la que cada proceso solo recibe partes de A y de B."))
s.append(H2("6.3 Hyper-threading y jerarquía de memoria"))
c4, c8 = st.loc[(1000, 4), "calc_med"], st.loc[(1000, 8), "calc_med"]
s.append(P(
    "Con 8 procesos hay dos por núcleo físico. Para N ≥ 2000 el tiempo cambia poco "
    f"(−{100*(1-med(4000,8)/med(4000,4)):.0f} % con N = 4000 y "
    f"+{100*(med(2000,8)/med(2000,4)-1):.0f} % con N = 2000): los dos hilos de hardware comparten "
    "las mismas unidades de ejecución y cachés, y el programa no gana capacidad de cálculo. El caso "
    f"llamativo es N = 1000, donde el tiempo de cálculo pasa de {c4:.3f} s con 4 procesos (250 "
    f"filas cada uno) a {c8:.3f} s con 8 (125 filas cada uno): cada proceso hace la mitad del "
    f"trabajo en {c8/c4:.1f} veces más tiempo. Las desviaciones de esas configuraciones son "
    "pequeñas, así que se trata de un efecto sistemático y no de ruido."))
s.append(P(
    "Una explicación consistente con los datos es la TLB, la caché de traducciones de direcciones. "
    "El producto recorre B por columnas: con N = 1000 cada columna ocupa ≈ 977 páginas de 4 KiB y "
    "con N = 2000, 2000 páginas (una por fila). La TLB de segundo nivel de un núcleo de esta "
    "microarquitectura (Cascade Lake) tiene 1536 entradas, compartidas por sus dos hilos. Un "
    "proceso con N = 1000 cabe en ella; dos procesos en el mismo núcleo, cada uno con su propia "
    "copia de B, necesitan ≈ 1950 entradas y no caben. El mismo límite explicaría el salto del "
    f"tiempo secuencial entre N = 1000 y N = 2000 ({T1[2000]/T1[1000]:.1f} veces más tiempo para 8 "
    "veces más trabajo) y que, a partir de N = 2000, el segundo proceso por núcleo ya no empeore "
    "tanto la situación. En una máquina virtual cada fallo de TLB es además más costoso, porque la "
    "traducción recorre las tablas de páginas del sistema invitado y del hipervisor. No se midieron "
    "contadores de hardware en el cluster, por lo que esta explicación es una hipótesis que habría "
    "que confirmar con perf (eventos dTLB) en una instancia que los exponga. En cualquier caso, "
    "como en el caso 2, el límite práctico de procesos es el número de núcleos físicos."))
s.append(H2("6.4 Variabilidad de las mediciones"))
s.append(P(
    "Las máquinas virtuales de la nube comparten el servidor físico y la red con otros usuarios. "
    "Esto se refleja en las repeticiones atípicas de la sección 5.2: cuatro repeticiones lentas al "
    "inicio del barrido (N = 500 con un proceso) y tres retrasos aislados de comunicación, el mayor "
    f"de {r4000.tiempo_comunicacion_s:.0f} s con N = 4000 y 4 procesos. Ese retraso es casi igual a la "
    "duración del cálculo, lo que sugiere que algún proceso recibió sus datos tarde y empezó a "
    "calcular cuando los demás ya habían terminado; con los datos registrados no se pudo "
    "determinar si la causa fue la red o el manejo interno de los mensajes. Fuera de esos casos la "
    "dispersión es baja, y el uso de la mediana evita que un valor aislado altere el speedup. "
    "Ejecutar las repeticiones intercaladas, en lugar de seguidas, ayudaría a separar estos efectos."))
s.append(H2("6.5 Conclusiones"))
s += [
    B("La implementación MPI con descomposición por bloques de filas y operaciones colectivas "
      "(MPI_Bcast, MPI_Scatterv y MPI_Gatherv) produce el mismo resultado que la versión de un "
      f"proceso para todos los tamaños y números de procesos (checksum idéntico en las {len(d)} "
      "ejecuciones)."),
    B("En el cluster de 4 nodos el programa escala casi linealmente hasta un proceso por nodo: "
      f"speedup de {f2(S(2000,4))}x y {f2(S(4000,4))}x con 4 procesos para N = 2000 y 4000 "
      "(eficiencia ≈ 1) y fracción serial de Karp-Flatt cercana a cero."),
    B("La comunicación crece como N² y el cálculo como N³: pesa entre el "
      f"{min(pc[500]):.0f} y el {max(pc[500]):.0f} % del tiempo con N = 500 y menos del 1 % con "
      "N ≥ 2000. La red alcanzó ≈ 5 Gbit/s, el máximo de la instancia."),
    B("Más procesos que núcleos físicos no ayuda: con 8 procesos (dos por núcleo) el speedup se "
      f"queda en ≈ {S(4000,8):.1f} para N = 4000 y empeora con N = 1000 y 2000. Como en el caso 2, el "
      "límite práctico es el número de núcleos físicos."),
    B("Frente a OpenMP, MPI escala mejor (eficiencia "
      f"{f2(E(4000,4))} con 4 trabajadores y N = 4000, frente a {CE2['A']['SE4'][4000][1]:.2f} y "
      f"{CE2['B']['SE4'][4000][1]:.2f}) porque cada proceso tiene su propio nodo, pero el "
      "rendimiento por núcleo de las t3.micro con matrices grandes es bajo y el tiempo absoluto "
      "sigue siendo mayor que el de los portátiles."),
    B("El script reanudable, que guarda cada ejecución y retoma solo las que faltan, permitió "
      f"ejecutar un barrido de {dur_min // 60} h {dur_min % 60} min sin riesgo de perder resultados "
      "por el límite de 4 horas del laboratorio."),
    B("Trabajo futuro: mejorar la localidad del núcleo local (transponer B o multiplicar por "
      "bloques), usar una descomposición 2D como SUMMA para no replicar B en todos los procesos, "
      "medir los contadores de hardware para confirmar el efecto de la TLB, y probar con más nodos "
      "o con instancias de más memoria para incluir N = 8000."),
]

# ---- 7. Referencias ----
s.append(H1("7. Referencias"))
for ref in [
    "Message Passing Interface Forum. MPI: A Message-Passing Interface Standard, versión 4.1 (2023). "
    "https://www.mpi-forum.org/docs/",
    "MPICH: High-Performance Portable MPI. https://www.mpich.org/",
    "Gropp, W., Lusk, E. y Skjellum, A. (2014). Using MPI: Portable Parallel Programming with the "
    "Message-Passing Interface (3.ª ed.). MIT Press.",
    "Lawrence Livermore National Laboratory. Introduction to Parallel Computing Tutorial. "
    "https://hpc.llnl.gov/documentation/tutorials/introduction-parallel-computing-tutorial",
    "Amazon Web Services. Amazon EC2 T3 Instances. https://aws.amazon.com/ec2/instance-types/t3/",
    "Configuración de cluster computacional (2019) [video]. YouTube. https://youtu.be/Ls2rtHtGxCA",
    "Van de Geijn, R. A. y Watts, J. (1997). SUMMA: Scalable universal matrix multiplication "
    "algorithm. Concurrency: Practice and Experience, 9(4), 255–274.",
    "Drepper, U. (2007). What Every Programmer Should Know About Memory.",
    "Karp, A. H. y Flatt, H. P. (1990). Measuring parallel processor performance. Communications of "
    "the ACM, 33(5), 539–543.",
    "Amdahl, G. M. (1967). Validity of the single processor approach to achieving large scale "
    "computing capabilities. AFIPS Spring Joint Computer Conference, 483–485.",
    "Villada Osorio, I., Bautista, J. J. y Barrios, I. A. (2026). Caso de Estudio 2: Perfilado, "
    "benchmark y concurrencia con OpenMP en la multiplicación de matrices. Universidad "
    "Tecnológica de Pereira.",
]:
    s.append(Paragraph(ref, sRef, bulletText="•"))

# ---- Anexos ----
s.append(PageBreak())
s.append(H1("Anexo A. Código fuente de mpi_matmul.c"))
s.append(codigo((RAIZ / "mpi_matmul.c").read_text(encoding="utf-8").rstrip(), sCodeA, max_len=100))
s.append(PageBreak())
s.append(H1("Anexo B. Script de pruebas run_benchmark.sh"))
s.append(codigo((RAIZ / "run_benchmark.sh").read_text(encoding="utf-8").rstrip(), sCodeA, max_len=100))

doc = Informe(SALIDA)
doc.multiBuild(s)
print("PDF:", SALIDA)
