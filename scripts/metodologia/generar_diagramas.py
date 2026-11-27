"""Genera los diagramas de la metodología de selección de tácticas.

- Diagramas de flujo de decisión horizontales (general + casos 1–5).
- Diagramas de secuencia (casos 1–5).

Salida:
  scripts/metodologia/render/<nombre>.html   (HTML autocontenido con SVG inline)
  scripts/metodologia/figuras/<nombre>.png   (captura con chrome-headless-shell, si existe)

Uso:  python3 scripts/metodologia/generar_diagramas.py
"""
import glob
import os
import subprocess
from html import escape

AQUI = os.path.dirname(os.path.abspath(__file__))

# Tokens del estilo (diagram-design, piel por defecto)
PAPER, INK, MUTED, SOFT = "#f5f5f5", "#2d3142", "#4f5d75", "#5a6580"
ACCENT, ACCENT_TINT, LINK = "#bf4520", "rgba(191,69,32,0.08)", "#2e5aa8"
SANS, MONO, SERIF = "'Geist', sans-serif", "'Geist Mono', monospace", "'Instrument Serif', serif"


def t(x, y, s, size=12, weight=None, fam=SANS, fill=INK, anchor="middle", extra=""):
    w = f' font-weight="{weight}"' if weight else ""
    return (f'<text x="{x:.0f}" y="{y:.0f}" fill="{fill}" font-size="{size}"{w} font-family="{fam}" '
            f'text-anchor="{anchor}"{extra}>{escape(s)}</text>')


def r4(v):
    return int((v + 3) // 4 * 4)


def ancho_caja(nombre, sub=None, tag=None, minimo=144):
    return max(minimo, r4(max(len(nombre) * 7.2, len(sub or "") * 5.6, len(tag or "") * 5.4 + 24) + 32))


class Base:
    def __init__(self, slug, eyebrow, titulo, desc):
        self.slug, self.eyebrow, self.titulo, self.desc = slug, eyebrow, titulo, desc
        self.fondo, self.flechas, self.etiquetas, self.nodos, self.notas = [], [], [], [], []
        self.tipos = set()

    # ---------- primitivas ----------
    def linea(self, x1, y1, x2, y2, color=MUTED, flecha="arrow", dash=None, sw=1.2):
        mk = f' marker-end="url(#{flecha})"' if flecha else ""
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.flechas.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{color}" stroke-width="{sw}"{da}{mk}/>')

    def camino(self, d, flecha="arrow", color=MUTED):
        mk = f' marker-end="url(#{flecha})"' if flecha else ""
        self.flechas.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.2"{mk}/>')

    def etiqueta(self, cx, cy, s, color=MUTED, anchor="middle"):
        """Etiqueta de flecha con máscara opaca. cy = centro vertical de la máscara."""
        w = r4(len(s) * 5.6 + 12)
        x0 = cx - w / 2 if anchor == "middle" else cx
        tx = cx if anchor == "middle" else cx + 6
        self.etiquetas.append(
            f'<rect x="{x0:.0f}" y="{cy - 6:.0f}" width="{w}" height="12" rx="2" fill="{PAPER}"/>'
            + t(tx, cy + 3, s, 8, fam=MONO, fill=color, anchor=anchor, extra=' letter-spacing="0.08em"'))

    def ovalo(self, x, y, w, h, nombre, sub=None, focal=False):
        self.tipos.add("ovalo")
        fill, st = (ACCENT_TINT, ACCENT) if focal else ("rgba(45,49,66,0.03)", "rgba(45,49,66,0.30)")
        cx, cy = x + w / 2, y + h / 2
        s = [f'<rect x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" fill="{PAPER}" rx="20"/>',
             f'<rect x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" rx="20" fill="{fill}" stroke="{st}" stroke-width="1"/>']
        if sub:
            s += [t(cx, cy - 2, nombre, 12, 600), t(cx, cy + 13, sub, 9, fam=MONO, fill=MUTED)]
        else:
            s += [t(cx, cy + 4, nombre, 12, 600)]
        self.nodos.append("\n".join(s))

    def caja(self, x, y, w, h, nombre, sub=None, tag=None, tipo="paso"):
        """tipo: paso | tactica | focal | fuera | externo"""
        self.tipos.add(tipo)
        fill, st, dash = "#ffffff", INK, ""
        if tipo == "focal":
            fill, st = ACCENT_TINT, ACCENT
        elif tipo == "fuera":
            fill, st, dash = "rgba(45,49,66,0.02)", "rgba(45,49,66,0.45)", ' stroke-dasharray="4,3"'
        elif tipo == "externo":
            fill, st = "rgba(45,49,66,0.03)", "rgba(45,49,66,0.30)"
        s = [f'<rect x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" fill="{PAPER}"/>',
             f'<rect x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{st}" stroke-width="1"{dash}/>']
        cx = x + w / 2
        if tag:
            tw = r4(len(tag) * 5.4 + 12)
            tc = ACCENT if tipo == "focal" else MUTED
            s += [f'<rect x="{x + 8:.0f}" y="{y + 8:.0f}" width="{tw}" height="12" rx="2" fill="none" stroke="{tc}" stroke-opacity="0.5" stroke-width="0.8"/>',
                  t(x + 14, y + 17, tag, 7, 500, MONO, tc, "start", ' letter-spacing="0.14em"'),
                  t(cx, y + h - 24, nombre, 12, 600),
                  t(cx, y + h - 9, sub or "", 9, fam=MONO, fill=MUTED)]
        elif sub:
            s += [t(cx, y + h / 2 - 2, nombre, 12, 600), t(cx, y + h / 2 + 13, sub, 9, fam=MONO, fill=MUTED)]
        else:
            s += [t(cx, y + h / 2 + 4, nombre, 12, 600)]
        self.nodos.append("\n".join(s))

    def nota(self, cx, y_primera, lineas):
        """Anotación editorial (cursiva serif) centrada en cx."""
        for i, s in enumerate(lineas):
            self.notas.append(t(cx, y_primera + i * 18, s, 14, fam=SERIF, fill=MUTED, extra=' font-style="italic"'))

    # ---------- leyenda y documento ----------
    LEYENDA = []

    def _leyenda(self, y, ancho):
        s = [f'<line x1="32" y1="{y - 8}" x2="{ancho - 32}" y2="{y - 8}" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>',
             t(32, y + 6, "LEYENDA", 8, fam=MONO, fill=MUTED, anchor="start", extra=' letter-spacing="0.18em"')]
        x = 32
        for clave, texto, forma in self.LEYENDA:
            if clave in self.tipos:
                s += [forma(x, y), t(x + 36, y + 26, texto, 9, fill=MUTED, anchor="start")]
                x += 36 + r4(len(texto) * 5.2) + 28
        return "\n".join(s)

    def html(self, ancho, alto_contenido):
        ly = alto_contenido + 40
        h = ly + 48
        svg = f"""<svg viewBox="0 0 {ancho} {h}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="{self.slug}-title {self.slug}-desc" style="min-width:{ancho}px">
<title id="{self.slug}-title">{escape(self.titulo)}</title>
<desc id="{self.slug}-desc">{escape(self.desc)}</desc>
<defs>
<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="0.9" fill="rgba(45,49,66,0.10)"/></pattern>
<marker id="arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{MUTED}"/></marker>
<marker id="arrow-accent" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{ACCENT}"/></marker>
<marker id="arrow-link" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{LINK}"/></marker>
<marker id="arrow-open" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polyline points="0 0, 8 3, 0 6" fill="none" stroke="{MUTED}" stroke-width="1.2"/></marker>
</defs>
<rect width="100%" height="100%" fill="{PAPER}"/>
<rect width="100%" height="100%" fill="url(#dots)" opacity="0.55"/>
<!-- fondo: fragmentos y líneas de vida -->
{chr(10).join(self.fondo)}
<!-- flechas (detrás de los nodos) -->
{chr(10).join(self.flechas)}
<!-- etiquetas de flechas -->
{chr(10).join(self.etiquetas)}
<!-- nodos -->
{chr(10).join(self.nodos)}
<!-- anotaciones -->
{chr(10).join(self.notas)}
<!-- leyenda -->
{self._leyenda(ly, ancho)}
</svg>"""
        doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{escape(self.titulo)}</title>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Geist:wght@400;500;600&family=Geist+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: 'Geist', system-ui, sans-serif; background: {PAPER}; color: {INK}; padding: 32px; }}
.frame {{ max-width: {ancho}px; margin: 0 auto; }}
.diagram-container {{ width: 100%; overflow-x: auto; }}
.eyebrow {{ font-family: 'Geist Mono', ui-monospace, monospace; font-size: 0.66rem; font-weight: 500; letter-spacing: 0.18em; text-transform: uppercase; color: {MUTED}; margin-bottom: 0.5rem; }}
h1 {{ font-family: 'Instrument Serif', serif; font-size: 2rem; font-weight: 400; letter-spacing: -0.02em; line-height: 1.15; margin-bottom: 1rem; }}
svg {{ width: 100%; display: block; }}
@media print {{ .diagram-container {{ overflow-x: visible; }} svg {{ min-width: 0 !important; }} }}
</style>
</head>
<body>
<div class="frame">
<p class="eyebrow">{escape(self.eyebrow)}</p>
<h1>{escape(self.titulo)}</h1>
<div class="diagram-container">
{svg}
</div>
</div>
</body>
</html>
"""
        return doc, ancho, h


# ======================================================================
# Diagrama de flujo horizontal
# ======================================================================
HW, HH = 88, 52        # medio ancho / medio alto del rombo
GAP = 40               # separación horizontal entre elementos del eje


class Flujo(Base):
    LEYENDA = [
        ("ovalo", "Inicio / fin", lambda x, y: f'<rect x="{x}" y="{y + 16}" width="24" height="12" rx="6" fill="rgba(45,49,66,0.03)" stroke="rgba(45,49,66,0.30)"/>'),
        ("paso", "Paso", lambda x, y: f'<rect x="{x}" y="{y + 16}" width="24" height="12" rx="2" fill="#ffffff" stroke="{INK}"/>'),
        ("rombo", "Decisión", lambda x, y: f'<polygon points="{x},{y + 22} {x + 12},{y + 16} {x + 24},{y + 22} {x + 12},{y + 28}" fill="#ffffff" stroke="{INK}"/>'),
        ("tactica", "Táctica", lambda x, y: f'<rect x="{x}" y="{y + 16}" width="24" height="12" rx="2" fill="#ffffff" stroke="{INK}"/><rect x="{x + 3}" y="{y + 19}" width="8" height="3" fill="{MUTED}"/>'),
        ("focal", "Clave del caso", lambda x, y: f'<rect x="{x}" y="{y + 16}" width="24" height="12" rx="2" fill="{ACCENT_TINT}" stroke="{ACCENT}"/>'),
        ("fuera", "Fuera del esquema / recomendado", lambda x, y: f'<rect x="{x}" y="{y + 16}" width="24" height="12" rx="2" fill="none" stroke="rgba(45,49,66,0.45)" stroke-dasharray="4,3"/>'),
        ("punto", "Unión de ramas", lambda x, y: f'<circle cx="{x + 12}" cy="{y + 22}" r="4" fill="{INK}"/>'),
    ]

    def __init__(self, slug, eyebrow, titulo, desc, con_notas=False):
        super().__init__(slug, eyebrow, titulo, desc)
        self.SY = 136 if con_notas else 88   # eje horizontal
        self.T = self.SY + HH + 40           # borde superior de la fila de tácticas
        self.x = 32                          # borde derecho del último elemento
        self.pend = None
        self.centros = []                    # (cx, borde inferior) de cada elemento del eje
        self.fondo_y = self.SY + 40          # borde inferior del contenido

    def _conectar(self):
        if self.centros:
            x1, x2 = self.x, self.x + GAP
            self.linea(x1, self.SY, x2, self.SY)
            if self.pend:
                self.etiqueta((x1 + x2) / 2, self.SY - 14, self.pend)
                self.pend = None
            self.x = x2

    def _abajo(self, cx, y_fin, etiqueta):
        self.linea(cx, self.SY + HH, cx, y_fin)
        self.etiqueta(cx + 8, (self.SY + HH + y_fin) / 2, etiqueta, anchor="start")

    def _union(self, desde_x, caja_der, mx):
        """Desde el borde derecho de una caja inferior hasta el punto de unión en el eje."""
        yc = self.T + 32
        self.camino(f"M{caja_der:.0f},{yc} H{mx - 8:.0f} Q{mx:.0f},{yc} {mx:.0f},{yc - 8} V{self.SY + 4}", flecha=None)
        self.tipos.add("punto")
        self.nodos.append(f'<circle cx="{mx:.0f}" cy="{self.SY}" r="4" fill="{INK}"/>')
        self.fondo_y = max(self.fondo_y, self.T + 64)

    def rombo(self, cx, l1, l2):
        self.tipos.add("rombo")
        sy = self.SY
        self.nodos.append("\n".join([
            f'<polygon points="{cx:.0f},{sy - HH} {cx + HW:.0f},{sy} {cx:.0f},{sy + HH} {cx - HW:.0f},{sy}" fill="#ffffff" stroke="{INK}" stroke-width="1"/>',
            t(cx, sy - 3, l1, 12, 600), t(cx, sy + 13, l2, 12, 600)]))

    # ---------- elementos ----------
    def inicio(self, nombre, sub=None, focal=False):
        self._conectar()
        w = ancho_caja(nombre, sub, minimo=160)
        self.ovalo(self.x, self.SY - 24, w, 48, nombre, sub, focal)
        self.centros.append((self.x + w / 2, self.SY + 24))
        self.x += w

    fin = inicio

    def paso(self, nombre, sub=None, tag=None, tipo="paso"):
        self._conectar()
        h = 64 if tag else 56
        w = ancho_caja(nombre, sub, tag)
        self.caja(self.x, self.SY - h / 2, w, h, nombre, sub, tag, tipo)
        self.centros.append((self.x + w / 2, self.SY + h / 2))
        self.x += w

    def decision(self, l1, l2, caja, si="SÍ", no="NO"):
        """SÍ ↓ táctica; NO →; ambas ramas se unen en un punto del eje."""
        self._conectar()
        cx = self.x + HW
        self.centros.append((cx, self.SY + HH))
        self.rombo(cx, l1, l2)
        tw = ancho_caja(*caja[:3])
        self._abajo(cx, self.T, si)
        self.caja(cx - tw / 2, self.T, tw, 64, *caja)
        mx = cx + max(HW + 48, tw / 2 + 32)
        self.linea(cx + HW, self.SY, mx - 4, self.SY, flecha=None)
        self.etiqueta((cx + HW + mx) / 2, self.SY - 14, no)
        self._union(cx, cx + tw / 2, mx)
        self.x = mx + 4

    def decision_doble(self, l1, l2, caja_si, caja_no, si="SÍ", no="NO"):
        """SÍ ↓ caja inferior; NO → caja en el eje; ambas se unen después."""
        self._conectar()
        cx = self.x + HW
        self.centros.append((cx, self.SY + HH))
        self.rombo(cx, l1, l2)
        tw = ancho_caja(*caja_si[:3])
        self._abajo(cx, self.T, si)
        self.caja(cx - tw / 2, self.T, tw, 64, *caja_si)
        nx = cx + HW + GAP
        self.linea(cx + HW, self.SY, nx, self.SY)
        self.etiqueta((cx + HW + nx) / 2, self.SY - 14, no)
        nw = ancho_caja(*caja_no[:3])
        self.caja(nx, self.SY - 32, nw, 64, *caja_no)
        mx = max(nx + nw + 32, cx + tw / 2 + 32)
        self.linea(nx + nw, self.SY, mx - 4, self.SY, flecha=None)
        self._union(cx, cx + tw / 2, mx)
        self.x = mx + 4

    def decision_salida(self, l1, l2, salida, abajo="NO", derecha="SÍ"):
        """Una rama baja y termina en un óvalo; la otra sigue por el eje."""
        self._conectar()
        cx = self.x + HW
        self.centros.append((cx, self.SY + HH))
        self.rombo(cx, l1, l2)
        ow = ancho_caja(*salida[:2], minimo=160)
        self._abajo(cx, self.T, abajo)
        self.ovalo(cx - ow / 2, self.T, ow, 48, *salida)
        self.fondo_y = max(self.fondo_y, self.T + 48)
        self.pend = derecha
        self.x = cx + HW

    def decision_vuelta(self, l1, l2, destino, abajo="NO", derecha="SÍ"):
        """Una rama vuelve por debajo a un elemento anterior (índice destino)."""
        self._conectar()
        cx = self.x + HW
        self.centros.append((cx, self.SY + HH))
        self.rombo(cx, l1, l2)
        tx, tb = self.centros[destino]
        yl = self.SY + HH + 40
        self.camino(f"M{cx:.0f},{self.SY + HH} V{yl - 8} Q{cx:.0f},{yl} {cx - 8:.0f},{yl} H{tx + 8:.0f} Q{tx:.0f},{yl} {tx:.0f},{yl - 8} V{tb}")
        self.etiqueta(cx + 8, self.SY + HH + 20, abajo, anchor="start")
        self.fondo_y = max(self.fondo_y, yl + 8)
        self.pend = derecha
        self.x = cx + HW

    def nota_aqui(self, lineas):
        """Anotación sobre el último elemento del eje."""
        cx = self.centros[-1][0]
        self.nota(cx, 44, lineas)

    def html(self):
        return super().html(r4(self.x + 32), self.fondo_y)


# ======================================================================
# Diagrama de secuencia
# ======================================================================
LANE = 208


class Secuencia(Base):
    LEYENDA = [
        ("call", "Llamada", lambda x, y: f'<line x1="{x}" y1="{y + 22}" x2="{x + 26}" y2="{y + 22}" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>'),
        ("link", "Llamada por red (TLS)", lambda x, y: f'<line x1="{x}" y1="{y + 22}" x2="{x + 26}" y2="{y + 22}" stroke="{LINK}" stroke-width="1.2" marker-end="url(#arrow-link)"/>'),
        ("ret", "Retorno", lambda x, y: f'<line x1="{x}" y1="{y + 22}" x2="{x + 26}" y2="{y + 22}" stroke="{MUTED}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#arrow)"/>'),
        ("async", "Asíncrono", lambda x, y: f'<line x1="{x}" y1="{y + 22}" x2="{x + 26}" y2="{y + 22}" stroke="{MUTED}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#arrow-open)"/>'),
        ("accent", "Respuesta principal", lambda x, y: f'<line x1="{x}" y1="{y + 22}" x2="{x + 26}" y2="{y + 22}" stroke="{ACCENT}" stroke-width="1.4" marker-end="url(#arrow-accent)"/>'),
        ("frag", "Fragmento (opt / alt / loop)", lambda x, y: f'<rect x="{x}" y="{y + 16}" width="24" height="12" rx="2" fill="rgba(45,49,66,0.02)" stroke="rgba(45,49,66,0.22)"/>'),
    ]

    def __init__(self, slug, eyebrow, titulo, desc, actores):
        """actores: lista de (nombre, sub, tag, tipo)"""
        super().__init__(slug, eyebrow, titulo, desc)
        self.actores = actores
        self.xs = [120 + i * LANE for i in range(len(actores))]
        self.ev = []

    def msg(self, a, b, etiqueta, tipo="call"):
        self.ev.append(("msg", a, b, etiqueta, tipo))

    def auto(self, a, etiqueta):
        self.ev.append(("auto", a, etiqueta))

    def frag(self, op, guarda, a, b):
        self.ev.append(("frag", op, guarda, a, b))

    def sino(self, guarda):
        self.ev.append(("sino", guarda))

    def fin_frag(self):
        self.ev.append(("finfrag",))

    def html(self):
        ancho = r4(self.xs[-1] + 120 + 32)
        top = 32
        y = top + 64 + 40
        # primera pasada: posiciones verticales
        pos, frames, abierto = [], [], None
        uso = {i: [] for i in range(len(self.actores))}
        for e in self.ev:
            if e[0] == "msg":
                y += 8
                pos.append((e, y))
                uso[e[1]].append(y)
                uso[e[2]].append(y)
                y += 36
            elif e[0] == "auto":
                y += 8
                pos.append((e, y))
                uso[e[1]] += [y, y + 24]
                y += 52
            elif e[0] == "frag":
                abierto = {"op": e[1], "guardas": [(e[2], y)], "a": e[3], "b": e[4], "y": y - 8, "div": []}
                y += 36
            elif e[0] == "sino":
                abierto["div"].append(y - 4)
                abierto["guardas"].append((e[1], y))
                y += 32
            elif e[0] == "finfrag":
                abierto["h"] = y - abierto["y"] - 4
                frames.append(abierto)
                abierto = None
                y += 12
        fondo = y + 16

        # fragmentos
        for f in frames:
            self.tipos.add("frag")
            x0 = self.xs[f["a"]] - 64
            x1 = self.xs[f["b"]] + 28
            hay_auto_der = any(e[0] == "auto" and e[1] == f["b"] and f["y"] < yy < f["y"] + f["h"] for e, yy in pos)
            if hay_auto_der:
                x1 += 150
            w, fy = x1 - x0, f["y"]
            op = f["op"].upper()
            tw = r4(len(op) * 6 + 16)
            self.fondo.append(f'<rect x="{x0}" y="{fy}" width="{w}" height="{f["h"]}" rx="4" fill="rgba(45,49,66,0.02)" stroke="rgba(45,49,66,0.22)" stroke-width="1"/>')
            self.fondo.append(f'<rect x="{x0}" y="{fy}" width="{tw}" height="16" rx="2" fill="{PAPER}" stroke="rgba(45,49,66,0.22)" stroke-width="1"/>')
            self.fondo.append(t(x0 + tw / 2, fy + 12, op, 8, fam=MONO, fill=MUTED, extra=' letter-spacing="0.12em"'))
            for g, gy in f["guardas"]:
                gx = self.xs[f["a"]] + 12
                gyy = fy + 12 if gy - 8 == fy else gy + 12
                self.fondo.append(t(gx, gyy, g, 8, fam=MONO, fill=MUTED, anchor="start", extra=' letter-spacing="0.04em"'))
            for dy in f["div"]:
                self.fondo.append(f'<line x1="{x0 + 8}" y1="{dy}" x2="{x1 - 8}" y2="{dy}" stroke="rgba(45,49,66,0.20)" stroke-width="1" stroke-dasharray="4,3"/>')

        # líneas de vida y barras de activación
        act = {}
        for i, x in enumerate(self.xs):
            self.fondo.append(f'<line x1="{x}" y1="{top + 64}" x2="{x}" y2="{fondo}" stroke="rgba(45,49,66,0.22)" stroke-width="1" stroke-dasharray="3,3"/>')
            if len(uso[i]) >= 2:
                a, b = min(uso[i]) - 8, max(uso[i]) + 8
                act[i] = (a, b)
                self.fondo.append(f'<rect x="{x - 4}" y="{a}" width="8" height="{b - a}" fill="#ececec" stroke="{MUTED}" stroke-width="0.8"/>')

        def borde(i, yy, hacia_derecha):
            x = self.xs[i]
            if i in act and act[i][0] <= yy <= act[i][1]:
                return x + 4 if hacia_derecha else x - 4
            return x

        # mensajes
        estilos = {"call": (MUTED, "arrow", None, 1.2), "link": (LINK, "arrow-link", None, 1.2),
                   "ret": (MUTED, "arrow", "5,4", 1.2), "async": (MUTED, "arrow-open", "5,4", 1.2),
                   "accent": (ACCENT, "arrow-accent", None, 1.4)}
        for e, yy in pos:
            if e[0] == "msg":
                _, a, b, lab, tipo = e
                self.tipos.add(tipo)
                der = self.xs[b] > self.xs[a]
                x1, x2 = borde(a, yy, der), borde(b, yy, not der)
                c, m, d, sw = estilos[tipo]
                self.linea(x1, yy, x2, yy, c, m, d, sw)
                vecino = self.xs[a] + (LANE if der else -LANE)
                self.etiqueta((self.xs[a] + vecino) / 2, yy - 14, lab, color=c if tipo in ("link", "accent") else MUTED)
            else:
                _, a, lab = e
                self.tipos.add("call")
                x = self.xs[a] + 4
                self.camino(f"M{x},{yy} H{x + 32} V{yy + 24} H{x + 2}")
                self.etiqueta(x + 40, yy + 12, lab, anchor="start")

        # actores
        for (nombre, sub, tag, tipo), x in zip(self.actores, self.xs):
            w = 184
            self.caja(x - w / 2, top, w, 64, nombre, sub, None, tipo)
            if tag:
                tc = ACCENT if tipo == "focal" else SOFT
                tw = r4(len(tag) * 5.4 + 10)
                self.nodos.append(f'<rect x="{x - w / 2 + 6:.0f}" y="{top + 6}" width="{tw}" height="12" rx="2" fill="none" stroke="{tc}" stroke-opacity="0.5" stroke-width="0.8"/>'
                                  + t(x - w / 2 + 6 + tw / 2, top + 15, tag, 7, 500, MONO, tc, extra=' letter-spacing="0.1em"'))
        # los actores no cuentan para la leyenda de tipos de mensaje
        self.tipos -= {"paso", "focal", "externo", "tactica", "fuera"}
        return super().html(ancho, fondo)


# ======================================================================
# Diagramas de flujo
# ======================================================================
def general():
    d = Flujo("metodologia", "Flujo general · Metodología",
              "Selección de tácticas de seguridad en un sistema cuántico híbrido",
              "Las cinco fases de la metodología, con una vuelta a la selección de tácticas si la lista de verificación falla.")
    d.inicio("Sistema híbrido", "SDK + nube + QPU")
    d.paso("1. Caracterizar", "capas C1–C6")
    d.paso("2. Identificar casos", "tabla de casos")
    d.paso("3. Elegir tácticas", "flujo por caso", tipo="focal")
    d.paso("4. Antipatrones", "lista de chequeo")
    d.decision_vuelta("¿Pasa la", "verificación?", destino=3)
    d.paso("5. Verificar código", "modelos + revisión")
    d.fin("Tácticas listas", "por componente")
    return d


def caso1():
    d = Flujo("caso1-qpu-nube", "Caso 1 · Capa C5 · Acceso a servicios cuánticos en la nube",
              "Envío de un trabajo a una QPU en la nube",
              "Decisiones para elegir TLS, OAuth2 o token, el almacenamiento de la credencial y la gestión de sesión al enviar un circuito a una QPU remota.",
              con_notas=True)
    d.inicio("Circuito listo", "cliente del SDK")
    d.paso("TLS con verificación", "SslCredentials · cacert.pem", "OBLIGATORIA", "focal")
    d.nota_aqui(["Nunca verifySSL = false", "(antipatrón en cuda-quantum)"])
    d.decision_doble("¿Identidad", "delegada en IdP?",
                     ("OAuth2", "service account · refresh", "TÁCTICA · C5", "tactica"),
                     ("Token based auth.", "Authorization: Bearer", "TÁCTICA · C5", "tactica"))
    d.paso("Credencial fuera", "env var · getpass")
    d.decision("¿Envío y sondeo", "en varios pasos?",
               ("Session management", "cookies del ServerHelper", "TÁCTICA · C5", "tactica"))
    d.fin("Trabajo en la QPU", "proveedor valida token")
    return d


def caso2():
    d = Flujo("caso2-ssh", "Caso 2 · Capa C4 · Runtime y orquestación híbrida",
              "Ejecución remota mediante SSH",
              "Decisiones para autenticar con llaves SSH, transferir binarios por SCP o SFTP y abrir un túnel al ejecutar un programa cuántico en un host remoto.",
              con_notas=True)
    d.inicio("Binario compilado", "ejecutor remoto")
    d.decision_salida("¿Host propio sin", "API de proveedor?", ("Ir al caso 1 o 3", "servicio gestionado"))
    d.paso("SSH con par de llaves", "sin contraseña en prompt", "OBLIGATORIA", "focal")
    d.nota_aqui(["Llave privada solo en", "la máquina del usuario"])
    d.decision("¿Transferir", "binarios o datos?",
               ("SCP / SFTP", "SCP.deploy · cifrado", "TÁCTICA · C4", "tactica"))
    d.decision("¿Canal de control", "persistente?",
               ("Túnel SSH", "reenvío de puertos", "TÁCTICA · C4", "tactica"))
    d.fin("Resultados locales", "limpiar artefactos")
    return d


def caso3():
    d = Flujo("caso3-hibrido", "Caso 3 · Capa C4 · Trabajos híbridos en la nube",
              "Trabajo híbrido clásico-cuántico en la nube",
              "Decisiones para proteger un trabajo híbrido: TLS en la API, credencial de nube, token del registro de contenedores y ACL privada para los resultados.")
    d.inicio("Trabajo híbrido", "contenedor + QPU")
    d.paso("TLS en la API", "PROTOCOL_TLS_CLIENT", "OBLIGATORIA", "focal")
    d.paso("Credencial por rol", "IAM · sin claves en código", "FUERA DEL ESQUEMA", "fuera")
    d.decision("¿Imagen en", "registro privado?",
               ("Token de registro", "token de Amazon ECR", "TÁCTICA · C4", "tactica"))
    d.decision("¿Resultados en", "almacenamiento?",
               ("ACL privada", 'ACL="private"', "TÁCTICA · C4", "tactica"))
    d.fin("Resultados protegidos", "bucket S3 del trabajo")
    return d


def caso4():
    d = Flujo("caso4-datos", "Caso 4 · Capa C1 · Aplicación",
              "Protección de datos e integridad con criptografía",
              "Decisiones para elegir AES, SHA-256 y firma post-cuántica según la confidencialidad, integridad y autenticidad que requieren los datos.",
              con_notas=True)
    d.inicio("Datos de la aplicación", "cartera · transacciones")
    d.decision("¿Deben ser", "confidenciales?",
               ("AES-256", "AESHelper · cartera", "TÁCTICA · C1", "tactica"))
    d.decision("¿Verificar", "su integridad?",
               ("SHA-256", "sha2_256 · bloques", "TÁCTICA · C1", "tactica"))
    d.decision("¿Firma válida", "por muchos años?",
               ("Firma post-cuántica", "XMSS · no RSA ni ECC", "POST-CUÁNTICA", "focal"))
    d.nota_aqui(["RSA y ECC no resisten", "el algoritmo de Shor"])
    d.fin("Datos protegidos", "MD5 solo como ID")
    return d


def caso5():
    d = Flujo("caso5-entradas", "Caso 5 · Capa C2 · SDK, bibliotecas y simuladores",
              "Validación de entradas en el SDK o simulador",
              "Decisiones para validar los argumentos de la API y los circuitos de terceros antes de ejecutar, rechazando la llamada si alguna validación falla.")
    d.inicio("Llamada a la API", "SDK o simulador")
    d.decision("¿Parámetros", "del usuario?",
               ("Input validation", "validate_* por argumento", "TÁCTICA · C2", "focal"))
    d.decision("¿Circuitos", "de terceros?",
               ("Validar el formato", "gramática OpenQASM", "RECOMENDADO", "fuera"))
    d.decision_salida("¿Falla alguna", "validación?", ("Rechazar la llamada", "error explícito"), abajo="SÍ", derecha="NO")
    d.fin("Ejecutar", "simulador o QPU")
    return d


# ======================================================================
# Diagramas de secuencia
# ======================================================================
def sec1():
    d = Secuencia("secuencia-caso1", "Caso 1 · Diagrama de secuencia",
                  "Envío de un trabajo a una QPU en la nube",
                  "Mensajes entre el programa, el SDK, el proveedor de identidad, la API del proveedor y la QPU al enviar y sondear un trabajo con token, OAuth2, TLS y cookies.",
                  [("Programa", "aplicación", "C1", "paso"),
                   ("Cliente del SDK", "ServerHelper", "C5", "focal"),
                   ("Proveedor de identidad", "Google · Okta", "IDP", "externo"),
                   ("API del proveedor", "REST / gRPC", "C6", "paso"),
                   ("QPU", "hardware", "C6", "externo")])
    d.msg(0, 1, "EJECUTAR CIRCUITO")
    d.auto(1, "LEER TOKEN · ENV VAR")
    d.frag("opt", "[identidad delegada]", 1, 2)
    d.msg(1, 2, "REFRESH TOKEN", "link")
    d.msg(2, 1, "ACCESS TOKEN", "ret")
    d.fin_frag()
    d.msg(1, 3, "POST JOB · BEARER", "link")
    d.auto(3, "VALIDAR TOKEN")
    d.msg(3, 4, "ENCOLAR")
    d.msg(3, 1, "JOB ID · COOKIE", "ret")
    d.frag("loop", "[hasta completar]", 1, 3)
    d.msg(1, 3, "GET ESTADO · COOKIE", "link")
    d.msg(3, 1, "ESTADO", "ret")
    d.fin_frag()
    d.msg(1, 0, "RESULTADOS", "accent")
    return d


def sec2():
    d = Secuencia("secuencia-caso2", "Caso 2 · Diagrama de secuencia",
                  "Ejecución remota mediante SSH",
                  "Mensajes entre el usuario, el ejecutor local, el servidor SSH del host y el proceso remoto al desplegar y ejecutar un programa cuántico.",
                  [("Usuario", "frontend", "C1", "paso"),
                   ("Ejecutor local", "catalyst.executor", "C4", "focal"),
                   ("Host remoto", "servidor SSH", "HOST", "externo"),
                   ("Proceso remoto", "programa cuántico", "HOST", "paso")])
    d.msg(0, 1, "EJECUTAR REMOTO")
    d.msg(1, 2, "SSH · LLAVE", "link")
    d.msg(2, 1, "SESIÓN ABIERTA", "ret")
    d.frag("opt", "[hay binarios o datos]", 1, 2)
    d.msg(1, 2, "SCP DEPLOY", "link")
    d.fin_frag()
    d.msg(1, 2, "TÚNEL DE PUERTOS", "link")
    d.msg(2, 3, "LANZAR PROCESO")
    d.msg(3, 2, "SALIDA", "ret")
    d.msg(2, 1, "SALIDA CIFRADA", "ret")
    d.msg(1, 2, "BORRAR ARTEFACTOS", "link")
    d.msg(1, 0, "RESULTADOS", "accent")
    return d


def sec3():
    d = Secuencia("secuencia-caso3", "Caso 3 · Diagrama de secuencia",
                  "Trabajo híbrido clásico-cuántico en la nube",
                  "Mensajes entre el SDK, la API de trabajos, el registro de contenedores, el contenedor del trabajo y el almacenamiento de resultados.",
                  [("SDK del usuario", "credencial IAM", "C5", "paso"),
                   ("API de trabajos", "Amazon Braket", "C6", "paso"),
                   ("Registro", "Amazon ECR", "C4", "externo"),
                   ("Contenedor", "algoritmo híbrido", "C4", "focal"),
                   ("Almacenamiento", "bucket S3", "C4", "externo")])
    d.msg(0, 1, "CREAR TRABAJO", "link")
    d.msg(1, 2, "PULL · TOKEN ECR", "link")
    d.msg(2, 1, "IMAGEN", "ret")
    d.msg(1, 3, "INICIAR")
    d.frag("loop", "[cada iteración]", 3, 3)
    d.auto(3, "CIRCUITO EN QPU")
    d.fin_frag()
    d.msg(3, 4, "PUT · ACL PRIVATE", "link")
    d.msg(3, 1, "TERMINADO", "async")
    d.msg(1, 0, "ESTADO COMPLETO", "ret")
    d.msg(0, 1, "GET RESULTADOS", "link")
    d.msg(4, 0, "RESULTADOS", "accent")
    return d


def sec4():
    d = Secuencia("secuencia-caso4", "Caso 4 · Diagrama de secuencia",
                  "Protección de datos e integridad con criptografía",
                  "Mensajes al firmar una transacción en una blockchain post-cuántica: descifrado AES de la cartera, hash SHA-256 y firma XMSS verificada por la red.",
                  [("Usuario", "titular", "C1", "paso"),
                   ("Cartera", "AESHelper · XMSS", "C1", "focal"),
                   ("Archivo de cartera", "disco local", "C1", "externo"),
                   ("Red", "nodos de la cadena", "RED", "externo")])
    d.msg(0, 1, "CONTRASEÑA")
    d.msg(1, 2, "LEER CARTERA")
    d.msg(2, 1, "CARTERA CIFRADA", "ret")
    d.auto(1, "DESCIFRAR · AES")
    d.auto(1, "HASH · SHA-256")
    d.auto(1, "FIRMAR · XMSS")
    d.msg(1, 3, "TX FIRMADA")
    d.auto(3, "VERIFICAR FIRMA")
    d.msg(3, 1, "TX EN BLOQUE", "accent")
    d.msg(1, 0, "CONFIRMACIÓN", "ret")
    return d


def sec5():
    d = Secuencia("secuencia-caso5", "Caso 5 · Diagrama de secuencia",
                  "Validación de entradas en el SDK o simulador",
                  "Mensajes entre el programa, la API del simulador, las funciones de validación y el núcleo del simulador, con la rama de error cuando un argumento no es válido.",
                  [("Programa", "usuario del SDK", "C1", "paso"),
                   ("API del simulador", "QuEST", "C2", "paso"),
                   ("Validación", "validate_*", "C2", "focal"),
                   ("Núcleo", "vector de estado", "C2", "externo")])
    d.msg(0, 1, "APLICAR COMPUERTA")
    d.msg(1, 2, "VALIDAR ARGUMENTOS")
    d.frag("alt", "[argumentos válidos]", 0, 3)
    d.msg(2, 1, "OK", "ret")
    d.msg(1, 3, "ACTUALIZAR ESTADO")
    d.msg(3, 1, "ESTADO NUEVO", "ret")
    d.msg(1, 0, "RESULTADO", "accent")
    d.sino("[argumento inválido]")
    d.msg(2, 1, "ERROR", "ret")
    d.msg(1, 0, "ERROR EXPLÍCITO", "ret")
    d.fin_frag()
    return d


def main():
    render, figuras = os.path.join(AQUI, "render"), os.path.join(AQUI, "figuras")
    os.makedirs(render, exist_ok=True)
    os.makedirs(figuras, exist_ok=True)
    chrome = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))
    chrome = os.environ.get("CHROME") or (chrome[-1] if chrome else None)
    for f in (general, caso1, caso2, caso3, caso4, caso5, sec1, sec2, sec3, sec4, sec5):
        d = f()
        doc, w, h = d.html()
        ruta = os.path.join(render, f"{d.slug}.html")
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(doc)
        print(f"render/{d.slug}.html  ({w}x{h})")
        if chrome:
            png = os.path.join(figuras, f"{d.slug}.png")
            subprocess.run([chrome, "--no-sandbox", "--hide-scrollbars", "--force-device-scale-factor=2",
                            f"--window-size={w + 64},{h + 140}", "--virtual-time-budget=15000",
                            f"--screenshot={png}", "file://" + ruta],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


if __name__ == "__main__":
    main()
