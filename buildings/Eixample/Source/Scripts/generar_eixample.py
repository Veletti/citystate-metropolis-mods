"""Mod Eixample - bloques de pisos del Eixample de Barcelona, con la esquina en chaflan.

  EixampleClassic      -> clase baja  (estate:LC:MidRise): revoco crema, contraventanas marrones, balcon corrido
  EixampleOchre        -> clase media (estate:MC:MidRise): ocre con cadenas de piedra, contraventanas grises, locales
  EixampleGrand        -> clase alta  (estate:UC:MidRise): piedra labrada, balcones curvos, tribuna, trencadis y fronton
  GraciaOldTown        -> clase baja : finca antigua de estuco rosado, ventanas pequenas arriba
  GreenAwnings         -> clase baja : bloque de obra vista de los anos 60-70 con toldos verdes
  Sgraffito            -> clase media: estuco esgrafiado con motivos vegetales, distinto en la ultima planta (como la Casa Sahis)
  Rationalist          -> clase media: anos 30, liso, ventanas apaisadas y barandillas de tubo (como el Astoria)
  SpiredCorner         -> clase alta : ladrillo y piedra, tribuna y torre en punta en el chaflan (como la Casa de les Punxes)
  CatalanModernisme    -> clase alta : mosaico, galerias de madera, pretil ondulado y torre de escamas verdes (como la Casa Comalat)
  YellowStripedAwnings -> clase baja : bloque ocre de balcones largos con toldos amarillos a rayas
  ConcretePanels       -> clase baja : bloque de poligono con reticula de hormigon, balcones pequenos y paneles de color
  CrimsonBalconies     -> clase media: bloque crema con franjas verdes y balcones granates
  WhiteGalleries       -> clase media: bloque blanco actual con balcones corridos, tirantes finos y ventanas de madera
  WhiteBands           -> clase alta : franjas blancas quebradas sobre antracita
  FloatingTerraces     -> clase alta : bandas de hormigon claro con terrazas que cambian de sitio en cada planta
  WhiteWaves           -> clase alta : cintas blancas onduladas sobre lamas antracita

Uso en Blender 5.x: File > New > General, pestana Scripting > Open > este archivo > Run Script.
O sin ventana:  blender.exe -b --factory-startup --python-exit-code 1 --python generar_eixample.py

Crea la carpeta del mod si no existe, las 34 piezas de cada estilo con su version lejana (LOD1), un FBX,
las texturas y Source/<estilo>.json (con copia .bak). No compila ni publica nada.

Luz de noche: los cristales van justo donde los tienen las plantillas MidRise del juego (medidas en su mask.png).
SUPUESTO, falta verlo en la ciudad: que el juego encienda esos rectangulos.
"""
import bpy
import json
import math
import os
import shutil
import struct
import uuid
import zlib
import numpy as np

# ==================================================================== AJUSTES
MOD = os.environ.get("EIXAMPLE_MOD") or os.path.join(
    os.path.expanduser("~"), "AppData", "LocalLow", "Andy Sztark", "Citystate Metropolis", "Mods", "Eixample")
SOURCE = os.path.join(MOD, "Source")
CHAFLAN = 3.6                    # metros que se recortan a cada lado de la esquina (pieza L); maximo 4
ESTILOS = {
    "EixampleClassic": dict(familia="estate:LC:MidRise", clase=0, muro=(226, 205, 164), sillar=(214, 172, 132),
                         piedra=(204, 190, 164), panel=(216, 190, 148), contra=(116, 60, 40), marco=(126, 76, 50)),
    "EixampleOchre": dict(familia="estate:MC:MidRise", clase=1, muro=(214, 162, 112), sillar=(196, 188, 170),
                        piedra=(212, 204, 186), panel=(198, 134, 120), contra=(92, 102, 98), marco=(222, 222, 216)),
    "EixampleGrand": dict(familia="estate:UC:MidRise", clase=2, muro=(212, 178, 144), sillar=(196, 164, 132),
                          piedra=(224, 200, 168), panel=(230, 224, 210), contra=(126, 158, 140), marco=(112, 74, 50)),
    "GraciaOldTown": dict(familia="estate:LC:MidRise", clase=0, tipo="gracia", muro=(200, 160, 138), sillar=(196, 178, 150),
                   piedra=(228, 216, 194), panel=(200, 160, 138), contra=(70, 98, 80), marco=(226, 222, 210), arco=(0, 0)),
    "GreenAwnings": dict(familia="estate:LC:MidRise", clase=0, tipo="toldos", muro=(168, 100, 72), sillar=(170, 166, 158),
                         piedra=(214, 208, 196), panel=(206, 200, 186), contra=(196, 190, 174), marco=(150, 152, 152),
                         toldo=(44, 108, 70), baranda="macizo"),
    "Sgraffito": dict(familia="estate:MC:MidRise", clase=1, tipo="esgrafiat", muro=(188, 122, 92), sillar=(206, 194, 170),
                      piedra=(224, 212, 186), panel=(132, 150, 138), contra=(96, 70, 52), marco=(92, 64, 46), arco=(.40, .22)),
    "Rationalist": dict(familia="estate:MC:MidRise", clase=1, tipo="racional", muro=(214, 214, 194), sillar=(92, 98, 94),
                         piedra=(232, 230, 218), panel=(188, 200, 180), contra=(206, 204, 190), marco=(62, 84, 74), baranda="tubo"),
    "SpiredCorner": dict(familia="estate:UC:MidRise", clase=2, tipo="punxes", muro=(166, 84, 62), sillar=(206, 190, 160),
                   piedra=(222, 206, 174), panel=(166, 84, 62), contra=(92, 66, 48), marco=(90, 62, 46), escama=(120, 128, 112), arco=(.45, .45)),
    "CatalanModernisme": dict(familia="estate:UC:MidRise", clase=2, tipo="modernista", muro=(214, 160, 150), sillar=(208, 190, 160),
                       piedra=(226, 210, 180), panel=(230, 224, 210), contra=(70, 104, 88), marco=(96, 62, 42), escama=(58, 128, 92),
                       hierro=(58, 88, 74), arco=(.75, .75)),
    "YellowStripedAwnings": dict(familia="estate:LC:MidRise", clase=0, tipo="rayas", muro=(188, 146, 78), sillar=(168, 150, 122),
                            piedra=(206, 178, 126), panel=(188, 146, 78), contra=(150, 118, 84), marco=(236, 234, 226), acento=(178, 104, 72),
                            rayas=((226, 168, 36), (242, 238, 226)), hierro=(214, 212, 204), baranda="barrotes", losa="escama"),
    "ConcretePanels": dict(familia="estate:LC:MidRise", clase=0, tipo="poligono", muro=(204, 196, 172), sillar=(150, 146, 134),
                            piedra=(158, 150, 128), panel=(198, 190, 166), contra=(196, 136, 88), marco=(214, 216, 214), acento=(222, 170, 74),
                            rayas=((62, 120, 88), (62, 120, 88)), baranda="macizo"),
    "CrimsonBalconies": dict(familia="estate:MC:MidRise", clase=1, tipo="granate", muro=(232, 222, 192), sillar=(128, 130, 130),
                             piedra=(226, 218, 194), panel=(232, 222, 192), contra=(172, 164, 146), marco=(238, 238, 234), acento=(126, 158, 116),
                             hierro=(134, 36, 42), baranda="chapa", losa="metal"),
    "WhiteGalleries": dict(familia="estate:MC:MidRise", clase=1, tipo="pasarela", muro=(236, 235, 230), sillar=(214, 210, 200),
                             piedra=(240, 239, 235), panel=(236, 235, 230), contra=(206, 170, 118), marco=(182, 128, 70), acento=(206, 164, 108),
                             hierro=(232, 232, 228), baranda="barrotes", sofito="escama", terrado=(178, 172, 160)),
    "WhiteBands": dict(familia="estate:UC:MidRise", clase=2, tipo="bandas", muro=(74, 77, 84), sillar=(66, 68, 74),
                          piedra=(238, 238, 236), panel=(238, 238, 236), contra=(92, 95, 102), marco=(52, 54, 60), acento=(74, 77, 84), cinta=.14, terrado=(150, 150, 148)),
    "FloatingTerraces": dict(familia="estate:UC:MidRise", clase=2, tipo="terrazas", muro=(64, 62, 60), sillar=(92, 88, 82),
                            piedra=(214, 206, 192), panel=(214, 206, 192), contra=(120, 114, 106), marco=(48, 48, 48), acento=(64, 62, 60),
                            baranda="macizo", cinta=.20, terrado=(166, 158, 146)),
    "WhiteWaves": dict(familia="estate:UC:MidRise", clase=2, tipo="ondas", muro=(84, 82, 92), sillar=(72, 71, 78),
                         piedra=(242, 242, 240), panel=(66, 64, 72), contra=(98, 96, 104), marco=(196, 198, 200), acento=(84, 82, 92), cinta=.14, terrado=(150, 150, 152)),
}
BLOQUES = ("rayas", "poligono", "granate", "pasarela", "bandas", "terrazas", "ondas")   # los siete de las fotos del 24-12
MODERNOS = ("toldos", "racional") + BLOQUES
# Cristales de las plantillas MidRise, estilo 0, por clase: (U0, V0, U1, V1), V = 0 abajo.
# Cada mitad de la hoja es una ventana; el cristal ancho de cada mitad sirve para las balconeras.
REJAS = {
    0: [[(.5171, .0083, .7358, .2295)], [(.7847, .0161, .9668, .2148)]],
    1: [[(.5996, .0059, .7422, .2412), (.5117, .0088, .5874, .1636), (.5127, .1777, .5874, .2393)],
        [(.8491, .0054, .9932, .2422), (.7627, .0088, .8379, .1636), (.7617, .1777, .8369, .2402)]],
    2: [[(.5596, .0200, .7432, .2412), (.5059, .0200, .5562, .0884), (.5103, .0986, .5503, .2397)],
        [(.8091, .0195, .9932, .2407), (.7559, .0195, .8066, .0889), (.7607, .0986, .7993, .2383)]],
}

# ==================================================================== TEXTURAS
ATLAS, CELDA, MARGEN, UTIL = 4096, 1024, 64, 896          # cada material: 6 x 6 m en 896 px + margen
PPM = 200                                                 # pixeles por metro de puertas, contraventanas y relieves
CASILLAS = {"muro": (0, 0), "sillar": (1, 0), "piedra": (0, 1), "panel": (1, 1), "baldosa": (0, 2), "metal": (1, 2),
            "madera": (0, 3), "escama": (3, 3)}
CASILLAS_FOTOS = [(2, 2), (3, 2), (1, 3), (2, 3)]
rng = np.random.default_rng(7)


def ruido(escala, n=UTIL):
    f = np.fft.fftfreq(n)
    filtro = np.exp(-((f[:, None] ** 2 + f[None, :] ** 2) * (escala * 2.5) ** 2))
    r = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * filtro))
    return (r - r.min()) / (r.max() - r.min())


def voronoi(u, v, nx, ny):
    """Teselas irregulares: devuelve junta (0-1) y dos numeros al azar por tesela."""
    px, py, t1, t2 = rng.random((4, ny, nx))
    d1, d2, a1, a2 = np.full(u.shape, 9.), np.full(u.shape, 9.), np.zeros(u.shape), np.zeros(u.shape)
    cx, cy = np.floor(u * nx).astype(int), np.floor(v * ny).astype(int)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            a, b = (cx + i) % nx, (cy + j) % ny
            d = np.hypot(cx + i + px[b, a] * .8 - u * nx, cy + j + py[b, a] * .8 - v * ny)
            m = d < d1
            d2 = np.where(m, d1, np.minimum(d2, d))
            a1, a2, d1 = np.where(m, t1[b, a], a1), np.where(m, t2[b, a], a2), np.where(m, d, d1)
    return np.clip((d2 - d1) / .14, 0, 1), a1, a2


def material(nombre, e):
    n = UTIL
    v, u = np.mgrid[0:n, 0:n] / n
    fino, medio, grueso = ruido(1), ruido(6), ruido(70)
    sucio = (.90 + .07 * medio + .10 * grueso + .04 * fino)[..., None]
    brillo, metal, alto = 40., 0., fino * .0015 + medio * .001

    def hiladas(nx, ny, jx, jy):
        fy = v * ny
        fila = np.floor(fy)
        fx = u * nx + (fila % 2) * .5
        d = np.clip(np.minimum((.5 - jx - np.abs(fx % 1 - .5)) / .02, (.5 - jy - np.abs(fy % 1 - .5)) / .04), 0, 1)
        return d, rng.random((ny, nx))[fila.astype(int), np.floor(fx).astype(int) % nx]
    tipo = e.get("tipo", "")

    def trencadis(tonos, corte):
        d, a, b = voronoi(u, v, 44, 44)
        mancha = np.clip((ruido(16) - .47) * 5, 0, 1)
        idx = np.where(a < corte + .62 * mancha, 3 + (b * 5).astype(int), (b * 3).astype(int))
        c = np.array(tonos, float)[np.clip(idx, 0, 7)] * (.86 + .16 * b)[..., None]
        return c * d[..., None] + np.array([188, 180, 164.]) * (1 - d[..., None]), d * .004

    def ladrillo(base):
        d, az = hiladas(24, 90, .02, .08)
        return np.array(base, float) * (.84 + .24 * az)[..., None] * (.80 + .20 * d)[..., None] * sucio, d * .005

    def esgrafiado(base, crema, nx, ny, gira):
        """Estuco de dos capas: motivo vegetal claro sobre fondo de color, repetido sin costura."""
        x, y = (u * nx) % 1 - .5, (v * ny) % 1 - .5
        q, w = np.hypot(x, y), np.arctan2(y, x)
        flor = q < .15 + .07 * np.cos(6 * w)
        ojo = q < .055
        tallo = np.abs(y - .20 * np.sin(2 * math.pi * x) * gira) < .022
        hojas = np.zeros_like(flor)
        for cx, cy, s in ((.36, .30, 1), (-.36, -.30, 1), (.36, -.30, -1), (-.36, .30, -1), (.28, .02, 1), (-.28, -.02, 1)):
            a, b = (x - cx) + s * (y - cy), (y - cy) - s * (x - cx)
            hojas |= (a / .16) ** 2 + (b / .065) ** 2 < 1
        aro = np.abs(np.hypot(np.abs(x) - .5, np.abs(y) - .5) - .17) < .022
        m = ((flor & ~ojo) | tallo | hojas | aro).astype(float)
        return (np.array(base, float) * (1 - m)[..., None] + np.array(crema, float) * m[..., None]) * sucio, m * .004
    if tipo in BLOQUES and nombre in ("muro", "sillar", "piedra", "panel", "escama"):
        color = np.array(e["acento" if nombre == "escama" else nombre], float) * (.93 + .07 * sucio)
        if nombre == "sillar":                             # aplacado liso de la planta baja
            d = np.clip(np.minimum((.495 - np.abs(u * 6 % 1 - .5)) / .01, (.49 - np.abs(v * 8 % 1 - .5)) / .012), 0, 1)
            color, alto = color * (.72 + .28 * d)[..., None], alto + d * .006
        if tipo == "ondas" and nombre == "panel":          # lamas verticales
            d = np.abs(np.sin(u * 60 * math.pi)) ** .5
            color, alto = color * (.55 + .5 * d)[..., None], d * .02
    elif tipo == "esgrafiat" and nombre in ("muro", "panel"):
        color, alto = esgrafiado(e[nombre], (220, 192, 160), *((8, 6, 1) if nombre == "muro" else (12, 8, -1)))
    elif tipo in ("toldos", "punxes") and nombre in ("muro", "panel") and not (tipo == "toldos" and nombre == "panel"):
        color, alto = ladrillo(e[nombre])
    elif tipo == "modernista" and nombre == "muro":
        color, alto = trencadis([[226, 178, 168], [216, 160, 150], [232, 196, 184], [236, 228, 212], [120, 160, 184], [222, 186, 110], [130, 164, 132], [238, 230, 216]], .06)
        brillo = 140.
    elif tipo in ("toldos", "racional") and nombre == "sillar":
        color = np.array(e[nombre], float) * sucio
        brillo = 120. if tipo == "racional" else 50.
    elif nombre == "escama":                              # escamas de ceramica vidriada
        fy = v * 40
        fx = u * 30 + (np.floor(fy) % 2) * .5
        q = np.hypot((fx % 1 - .5) * 1.1, 1 - fy % 1)
        az = rng.random((40, 30))[np.floor(fy).astype(int), np.floor(fx).astype(int) % 30]
        color = np.array(e.get("escama", (120, 120, 116)), float) * (.72 + .42 * az)[..., None] * (1.08 - .5 * np.clip(q - .45, 0, 1))[..., None]
        alto, brillo = (1 - q) * .01, 120.
    elif nombre in ("muro", "sillar"):
        base = np.array(e[nombre], float)
        if nombre == "muro" and e["clase"] < 2:
            color = base * sucio
        else:
            d, az = hiladas(*((6, 12, .008, .03) if nombre == "sillar" else (8, 15, .005, .016)))
            color = base * sucio * (.94 + .09 * az)[..., None] * (.62 + .38 * d)[..., None]
            alto = alto + d * (.022 if nombre == "sillar" else .006)
    elif nombre == "panel" and e["clase"] == 2:            # trencadis
        color, alto = trencadis([[238, 234, 222], [232, 226, 208], [226, 222, 214], [70, 112, 158], [120, 164, 188], [214, 168, 72], [96, 142, 112], [206, 128, 120]], .30)
        brillo = 150.
    elif nombre == "panel" and e["clase"] == 1:            # ladrillo visto rosado
        color, alto = ladrillo(e["panel"])
    elif nombre == "baldosa":                             # rasilla de terrado
        d, az = hiladas(22, 44, .012, .02)
        color = np.array(e.get("terrado", (176, 108, 80)), float) * ((.62 + .38 * d) * (.82 + .2 * az))[..., None] * sucio
        alto = d * .003
    elif nombre == "metal":
        color = np.array(e.get("hierro", (40, 43, 44)), float) * sucio
        brillo, metal = 110., 90.
    elif nombre == "madera":
        color = np.array([112, 66, 40.]) * (.72 + .30 * ruido(2) + .16 * np.sin(u * 300) ** 2)[..., None]
        brillo = 80.
    else:
        color = np.array(e[nombre], float) * sucio
    return color, alto, brillo, metal


class Dibujo:
    """Imagen en metros, origen abajo a la izquierda: color, relieve y brillo."""
    def __init__(self, w, h, color, brillo=60.):
        self.w, self.h = round(w * PPM), round(h * PPM)
        self.c = np.ones((self.h, self.w, 3)) * np.array(color, float)
        self.a, self.s = np.zeros((self.h, self.w)), np.full((self.h, self.w), brillo)
        self.y, self.x = np.mgrid[0:self.h, 0:self.w] / PPM

    def r(self, x0, x1, y0, y1, color, alto=0., brillo=60.):
        z = (slice(max(0, round(y0 * PPM)), round(y1 * PPM)), slice(max(0, round(x0 * PPM)), round(x1 * PPM)))
        self.c[z], self.a[z], self.s[z] = color, alto, brillo

    def relieve(self, h, hondo=.05):
        """Labra una altura 0-1: sombras en los huecos y luz desde arriba a la izquierda."""
        gy, gx = np.gradient(h)
        self.c *= np.clip(.66 + .38 * h + 1.6 * (gx - gy), .35, 1.18)[..., None]
        self.a += h * hondo


def _voluta(d, cx, cy, r, giro):
    x, y = (d.x - cx) * giro, d.y - cy
    q = np.hypot(x, y) / r
    return np.where(q < 1, (.5 + .5 * np.cos(np.arctan2(y, x) - q * 11)) * np.clip((1 - q) * 5, 0, 1), 0)


def _roseta(d, cx, cy, r, petalos=8):
    x, y = d.x - cx, d.y - cy
    q = np.hypot(x, y) / r
    return np.where(q < 1, np.maximum((.55 + .45 * np.cos(petalos * np.arctan2(y, x))) * np.sin(np.clip(q, 0, 1) * math.pi) ** .6, np.clip(1.3 - q * 4, 0, 1)), 0)


def fotos(e):
    piedra, contra = np.array(e["piedra"], float), np.array(e["contra"], float)
    res = {}
    d = Dibujo(.5, 2.3, contra)                            # hoja de contraventana de librillo
    for y0, y1 in ((.10, 1.08), (1.20, 2.20)):
        for i in range(int((y1 - y0) / .05)):
            d.r(.07, .43, y0 + i * .05, y0 + i * .05 + .018, contra * .50, -.01)
            d.r(.07, .43, y0 + i * .05 + .018, y0 + i * .05 + .046, contra * (.88 + .2 * rng.random()), .004)
    d.r(0, .012, 0, 2.3, contra * .4)
    res["contra"] = d
    d = Dibujo(2.2, 2.6, (122, 124, 124), 90.)             # persiana metalica de local
    d.c *= (.66 + .42 * np.abs(np.sin(d.y / .09 * math.pi)) ** .5)[..., None]
    d.a = np.abs(np.sin(d.y / .09 * math.pi)) * .012
    d.r(0, 2.2, 0, .1, (60, 62, 62))
    res["persiana"] = d
    d = Dibujo(1.8, 2.8, (124, 74, 40), 90.)               # portal: dos hojas de madera, vidrio y forja
    for x in (.08, .94):
        d.r(x, x + .78, .10, .80, (98, 56, 30), -.01)
        d.r(x + .10, x + .68, .20, .70, (134, 82, 46), .01)
        d.r(x + .08, x + .70, .95, 2.05, (24, 30, 34), -.03, 220)
        for i in range(6):
            d.r(x + .12 + i * .105, x + .135 + i * .105, .95, 2.05, (62, 60, 56), 0, 120)
        q = np.hypot(d.x - x - .39, d.y - 1.5)
        for r in (.13, .27):
            m = np.abs(q - r) < .012
            d.c[m] = (70, 66, 60)
    d.r(.08, 1.72, 2.18, 2.74, (28, 34, 38), -.03, 220)
    for i in range(9):
        x = .9 + (i - 4) * .19
        d.r(x - .01, x + .01, 2.18, 2.74, (62, 60, 56), 0, 120)
    d.r(.885, .915, 0, 2.1, (74, 42, 24))
    if e.get("tipo") in BLOQUES:                           # portal actual: carpinteria lisa y vidrio
        d = Dibujo(1.8, 2.8, np.array(e["marco"], float) * .8, 90.)
        for x0, x1, y0, y1 in ((.08, .86, .12, 2.12), (.94, 1.72, .12, 2.12), (.08, 1.72, 2.22, 2.72)):
            d.r(x0, x1, y0, y1, (30, 36, 42), -.03, 220)
        for x in (.80, .97):
            d.r(x, x + .03, .85, 1.45, (170, 172, 172), .02, 160)
    res["portal"] = d
    d = Dibujo(1.7, .50, piedra)                           # guirnalda sobre la ventana
    h = np.maximum(_roseta(d, .85, .27, .21), np.maximum(_voluta(d, .50, .24, .17, 1), _voluta(d, 1.20, .24, .17, -1)))
    for s in (-1, 1):
        for k in range(5):
            h = np.maximum(h, .8 * _roseta(d, .85 + s * (.50 + k * .07), .22 - .10 * math.sin(k * .8), .065, 5))
    d.relieve(h)
    res["guirnalda"] = d
    d = Dibujo(3.4, 1.7, piedra)                           # fronton labrado
    h = np.maximum(_roseta(d, 1.7, .85, .42, 12), np.maximum(_voluta(d, 1.0, .55, .38, 1), _voluta(d, 2.4, .55, .38, -1)))
    for s in (-1, 1):
        for k in range(6):
            t = .5 + k * .19
            h = np.maximum(h, _roseta(d, 1.7 + s * 1.42 * math.sin(t), .12 + 1.36 * math.cos(t), .12, 6))
    d.relieve(h, .08)
    res["fronton"] = d
    d = Dibujo(2.2, 2.3, contra)                           # persiana enrollable de lamas
    d.c *= (.70 + .34 * np.clip((d.y / .055 % 1) * 4, 0, 1))[..., None]
    res["enrollable"] = d
    d = Dibujo(.7, 2.2, (40, 50, 58), 220.)                # costado de galeria: vidrio oscuro sin metalico
    d.c *= (.62 + .22 * d.y / 2.2 + .06 * np.sin((d.x + d.y * .7) * 5))[..., None]
    d.r(0, .7, 1.52, 1.57, np.array(e["marco"], float))
    res["lateral"] = d
    res["liso"] = Dibujo(.3, .3, e["marco"])               # palos de las ventanas
    c1, c2 = e.get("rayas") or ((e["toldo"],) * 2 if "toldo" in e else ((182, 56, 50) if e["clase"] < 2 else (52, 84, 72), (232, 226, 212)))
    d = Dibujo(LONA, 1.0, c1)                              # toldo: cinco rayas de cada color
    for i in range(5):
        d.r(LONA * (i + .5) / 5, LONA * (i + 1) / 5, 0, 1, c2)
    res["toldo"] = d
    return res


ZONAS = {}
LONA = 2.                                                 # metros de toldo que caben en la textura


def crear_atlas(e):
    color = np.full((ATLAS, ATLAS, 3), 110, np.float32)
    alto, brillo, metal = (np.full((ATLAS, ATLAS), k, np.float32) for k in (0, 60, 0))
    pend = np.full((ATLAS, ATLAS), UTIL / 6., np.float32)
    ZONAS.clear()
    for nombre, (cx, cy) in CASILLAS.items():
        ox, oy = cx * CELDA, cy * CELDA
        z = (slice(oy, oy + CELDA), slice(ox, ox + CELDA))
        c, a, b, m = material(nombre, e)
        g = (MARGEN, MARGEN)
        color[z], alto[z], brillo[z], metal[z] = np.pad(c, (g, g, (0, 0)), mode="wrap"), np.pad(a, (g, g), mode="wrap"), b, m
        ZONAS[nombre] = (ox + MARGEN, oy + MARGEN)
    casilla, x, y, fila, g = 0, 16, 16, 0, 8
    for nombre, d in sorted(fotos(e).items(), key=lambda k: -k[1].h):
        if x + d.w + 16 > CELDA:
            x, y, fila = 16, y + fila + 24, 0
        if y + d.h + 16 > CELDA:
            casilla, x, y, fila = casilla + 1, 16, 16, 0
        ox, oy = (k * CELDA for k in CASILLAS_FOTOS[casilla])
        z = (slice(oy + y - g, oy + y + d.h + g), slice(ox + x - g, ox + x + d.w + g))
        color[z] = np.pad(d.c, ((g, g), (g, g), (0, 0)), mode="edge")
        alto[z], brillo[z], pend[z] = np.pad(d.a, g, mode="edge"), np.pad(d.s, g, mode="edge"), PPM
        ZONAS[nombre] = (ox + x, oy + y, d.w, d.h)
        x, fila = x + d.w + 24, max(fila, d.h)
    zf = (slice(0, ATLAS // 2), slice(ATLAS // 2, ATLAS))  # cuadrante de ventanas: marco y cristales, nada mas
    color[zf], brillo[zf] = e["marco"], 80
    ZONAS["reja"] = REJAS[e["clase"]]
    for i, mitad in enumerate(REJAS[e["clase"]]):
        for u0, v0, u1, v1 in mitad:
            z = (slice(round(v0 * ATLAS), round(v1 * ATLAS)), slice(round(u0 * ATLAS), round(u1 * ATLAS)))
            yy, xx = np.mgrid[0:z[0].stop - z[0].start, 0:z[1].stop - z[1].start]
            vid = np.array([50, 62, 72.]) * (.60 + (.45 * yy + z[0].start * .45) / 1000 + .07 * np.sin((xx + yy * .7) / 60 + i))[..., None]
            if i:                                          # visillos en una de las dos ventanas
                q = np.abs(xx / xx.max() - .5) * 2
                vid = np.where((q > .52)[..., None], np.array([176, 170, 156]) * (.80 + .16 * np.sin(xx / 9))[..., None], vid)
            color[z], alto[z], brillo[z], metal[z] = vid, 0, 230, 255   # metal 255: asi reconoce el cristal el mod Day/Night
    gy, gx = np.gradient(alto)
    nx, ny = np.clip(-gx * pend, -1.5, 1.5), np.clip(-gy * pend, -1.5, 1.5)
    k = np.sqrt(nx ** 2 + ny ** 2 + 1)
    normal = np.stack([nx / k, ny / k, 1 / k], -1).reshape(ATLAS // 2, 2, ATLAS // 2, 2, 3).mean((1, 3))   # a mitad de tamano: 16 MB menos por estilo
    normal = normal / np.linalg.norm(normal, axis=-1, keepdims=True) * 127.5 + 127.5
    masc = np.stack([metal, np.full_like(metal, 255), metal * 0, brillo], -1).reshape(ATLAS // 2, 2, ATLAS // 2, 2, 4).mean((1, 3))
    return {"albedo": color, "normal": normal, "mask": masc, "tint": np.zeros((64, 64, 3))}   # tint negro: sin tenir


def escribir_png(ruta, datos):
    d = np.clip(datos, 0, 255).astype(np.uint8)[::-1]
    h, w, c = d.shape
    filas = np.zeros((h, w * c + 1), np.uint8)
    filas[:, 1:] = d.reshape(h, -1)

    def trozo(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    with open(ruta, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[c], 0, 0, 0))
                + trozo(b"IDAT", zlib.compress(filas.tobytes(), 6)) + trozo(b"IEND", b""))


# ==================================================================== GEOMETRIA
def cortar(poli, eje, valor, mayor):
    s, res = (1 if mayor else -1), []
    for a, b in zip(poli, poli[1:] + poli[:1]):
        da, db = s * (a[eje] - valor), s * (b[eje] - valor)
        if da >= -1e-7:
            res.append(a)
        if (da > 1e-7 and db < -1e-7) or (da < -1e-7 and db > 1e-7):
            t = da / (da - db)
            res.append(tuple(p + (q - p) * t for p, q in zip(a, b)))
    return res if len(res) > 2 else []


class Tramo:
    """Trozo recto de fachada, de a hasta b (izquierda a derecha visto desde la calle)."""
    def __init__(self, a, b, clase):
        self.a, self.b, self.clase, self.esquina = a, b, clase, False
        self.largo = math.dist(a, b)
        self.r = ((b[0] - a[0]) / self.largo, (b[1] - a[1]) / self.largo)
        self.n = (self.r[1], -self.r[0])

    def p(self, u, d, z):
        return (self.a[0] + self.r[0] * u + self.n[0] * d, self.a[1] + self.r[1] * u + self.n[1] * d, z)


def esquinas(rec):
    """Marca los tramos que acaban en esquina recta, para que los relieves la cierren."""
    for t in rec[:-1]:
        t.esquina = True
    return rec


def planta(forma, sub=0):
    """Recorridos de fachada de cada forma en la rotacion 0 del kit.

    La L lleva chaflan en los sub-sets pares y esquina recta en los impares: EixampleCorners.dll elige cual
    toca en cada columna (chaflan si los dos lados dan a la calle). La U remata un ala y es siempre recta."""
    c = CHAFLAN
    T = Tramo
    oeste, este = [T((-3, 3), (-3, -3), "recto")], [T((3, -3), (3, 3), "recto")]
    if forma == "I":
        return [oeste]
    if forma == "H":
        return [oeste, este]
    if forma == "L" and sub % 2:
        return [esquinas([T((-3, 3), (-3, -3), "recto"), T((-3, -3), (3, -3), "recto")])]
    if forma == "L":
        return [[T((-3, 3), (-3, -3 + c), "ala1"), T((-3, -3 + c), (-3 + c, -3), "chaflan"), T((-3 + c, -3), (3, -3), "ala2")]]
    if forma == "U":
        return [esquinas([T((3, 3), (-3, 3), "recto"), T((-3, 3), (-3, -3), "recto"), T((-3, -3), (3, -3), "recto")])]
    return []


def desplazar(rec, d, extra=0.):
    """Recorrido paralelo a la fachada, a distancia d hacia fuera, con ingletes; extra alarga los extremos."""
    t0, t1 = rec[0], rec[-1]
    pts = [t0.p(-extra, d, 0)[:2]]
    for a, b in zip(rec, rec[1:]):
        nx, ny = a.n[0] + b.n[0], a.n[1] + b.n[1]
        k = d / (1 + a.n[0] * b.n[0] + a.n[1] * b.n[1])
        pts.append((a.b[0] + nx * k, a.b[1] + ny * k))
    return pts + [t1.p(t1.largo + extra, d, 0)[:2]]


class Malla:
    def __init__(self):
        self.v, self.f, self.uv = [], [], []

    def cara(self, pts, uvs):
        n = len(self.v)
        self.v += pts
        self.f.append(tuple(range(n, n + len(pts))))
        self.uv += uvs

    def poli(self, pts, uvm, mat):
        """Poligono con un material: uvm en metros; se parte en las repeticiones de 6 m."""
        q0 = [tuple(p) + tuple(t) for p, t in zip(pts, uvm)]
        us, vs = [p[3] for p in q0], [p[4] for p in q0]
        ox, oy = ZONAS[mat]
        for i in range(math.floor(min(us) / 6 + 1e-6), max(math.ceil(max(us) / 6 - 1e-6), math.floor(min(us) / 6 + 1e-6) + 1)):
            for j in range(math.floor(min(vs) / 6 + 1e-6), max(math.ceil(max(vs) / 6 - 1e-6), math.floor(min(vs) / 6 + 1e-6) + 1)):
                q = q0
                for eje, k in ((3, i), (4, j)):
                    q = cortar(q, eje, k * 6, True) if q else q
                    q = cortar(q, eje, k * 6 + 6, False) if q else q
                if q:
                    self.cara([p[:3] for p in q], [((ox + (p[3] / 6 - i) * UTIL) / ATLAS, (oy + (p[4] / 6 - j) * UTIL) / ATLAS) for p in q])

    def quad(self, t, e, d, mat):
        self.poli([t.p(u, d, z) for u, z in e], e, mat)

    def muro(self, t, u0, u1, z0, z1, mat, d=0.):
        if u1 - u0 > 1e-3 and z1 - z0 > 1e-3:
            self.quad(t, [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], d, mat)

    def foto(self, t, u0, u1, z0, z1, d, nombre, fx=1., fy=1., espejo=False):
        x, y, w, h = ZONAS[nombre]
        x0, x1 = (x + w * fx, x) if espejo else (x, x + w * fx)
        self.cara([t.p(u0, d, z0), t.p(u1, d, z0), t.p(u1, d, z1), t.p(u0, d, z1)],
                  [(a / ATLAS, b / ATLAS) for a, b in ((x0, y), (x1, y), (x1, y + h * fy), (x0, y + h * fy))])

    def cristal(self, t, u0, u1, z0, z1, d, sem, cols=2, barras=False):
        """Ventana: un cristal entero de la plantilla (cols 2) o media hoja (cols 4), con los palos en relieve."""
        mitad = ZONAS["reja"][sem % 2]
        r = [mitad[0]] if cols == 2 else mitad
        a, b, c, e = min(k[0] for k in r) - .003, min(k[1] for k in r) - .003, max(k[2] for k in r) + .003, max(k[3] for k in r) + .003
        if sem // 2 % 2:
            a, c = c, a
        self.cara([t.p(u0, d, z0), t.p(u1, d, z0), t.p(u1, d, z1), t.p(u0, d, z1)], [(a, b), (c, b), (c, e), (a, e)])
        if barras:
            n = max(1, round((u1 - u0) / .55) - 1)
            for i in range(n):
                u = u0 + (u1 - u0) * (i + 1) / (n + 1)
                self.foto(t, u - .028, u + .028, z0, z1, d + .02, "liso")
            y = z0 + (z1 - z0) * .70
            self.foto(t, u0, u1, y - .022, y + .022, d + .015, "liso")

    def caja(self, t, u0, u1, z0, z1, d0, d1, mat, caras="ftbld", caida=.01):
        if t.esquina and u1 > t.largo - .001:              # dobla la esquina recta
            u1, caras = t.largo + d1, caras + ("" if "d" in caras else "d")
        P, h = t.p, d1 - d0
        zt = z1 - caida
        if "f" in caras:
            self.muro(t, u0, u1, z0, zt, mat, d1)
        if "t" in caras:
            self.poli([P(u0, d1, zt), P(u1, d1, zt), P(u1, d0, z1), P(u0, d0, z1)], [(u0, 0), (u1, 0), (u1, h), (u0, h)], mat)
        if "b" in caras:
            self.poli([P(u0, d0, z0), P(u1, d0, z0), P(u1, d1, z0), P(u0, d1, z0)], [(u0, 0), (u1, 0), (u1, h), (u0, h)], mat)
        if "l" in caras:
            self.poli([P(u0, d0, z0), P(u0, d1, z0), P(u0, d1, zt), P(u0, d0, z1)], [(0, z0), (h, z0), (h, zt), (0, z1)], mat)
        if "d" in caras:
            self.poli([P(u1, d1, z0), P(u1, d0, z0), P(u1, d0, z1), P(u1, d1, zt)], [(0, z0), (h, z0), (h, z1), (0, zt)], mat)

    def cinta(self, t, pl0, z0, pl1, z1, mat):
        """Banda entre dos plantas [(u, d)...]: pl0 a la altura z0 y pl1 a la altura z1."""
        s = 0
        for (a, b), (c, e), (a1, b1), (c1, e1) in zip(pl0, pl0[1:], pl1, pl1[1:]):
            w, h = max(math.hypot(c - a, e - b), .01), max(abs(z1 - z0), math.hypot(a1 - a, b1 - b), .01)
            self.poli([t.p(a, b, z0), t.p(c, e, z0), t.p(c1, e1, z1), t.p(a1, b1, z1)], [(s, 0), (s + w, 0), (s + w, h), (s, h)], mat)
            s += w

    def tapa(self, t, pl, z, mat, arriba=True):
        q = pl if arriba else pl[::-1]
        self.poli([t.p(u, d, z) for u, d in q], [(u, d + 1) for u, d in q], mat)

    def perfil(self, rec, puntos, mat, extra=0., tapas=False):
        """Moldura que recorre la fachada. puntos [(d, z)...] de abajo arriba por fuera."""
        filas = [[(x, y, z) for x, y in desplazar(rec, d, extra)] for d, z in puntos]
        h = 0
        for (d0, z0), (d1, z1), f0, f1 in zip(puntos, puntos[1:], filas, filas[1:]):
            g, s = max(math.hypot(d1 - d0, z1 - z0), .01), 0
            for i in range(len(f0) - 1):
                w = math.dist(f0[i], f0[i + 1])
                self.poli([f0[i], f0[i + 1], f1[i + 1], f1[i]], [(s, h), (s + w, h), (s + w, h + g), (s, h + g)], mat)
                s += w
            h += g
        if tapas:
            for k, orden in ((0, 1), (-1, -1)):
                q = [f[k] for f in filas][::orden]
                self.poli(q, [(d + 1, z) for d, z in puntos][::orden], mat)

    def objeto(self, nombre):
        # Los cristales van primero: el mod Day/Night solo mira los primeros triangulos que rodean cada ventana.
        def cristal(cara):
            return all(self.uv[i][0] >= .5 and self.uv[i][1] <= .25 for i in cara)
        orden = [i for cara in sorted(self.f, key=lambda c: not cristal(c)) for i in cara]
        nuevo, caras = 0, []
        for cara in sorted(self.f, key=lambda c: not cristal(c)):
            caras.append(tuple(range(nuevo, nuevo + len(cara))))
            nuevo += len(cara)
        me = bpy.data.meshes.new(nombre)
        me.from_pydata([self.v[i] for i in orden], [], caras)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", [c for i in orden for c in self.uv[i]])
        me.update()
        return bpy.data.objects.new(nombre, me)


# ==================================================================== ELEMENTOS DE FACHADA
FONDO = .22


class Hueco:
    def __init__(self, c, z0, ancho, alto, clase="balconera", flecha=0., **k):
        self.c, self.u0, self.u1, self.z0, self.z1 = c, c - ancho / 2, c + ancho / 2, z0, z0 + alto
        self.clase, self.flecha, self.k = clase, flecha, k

    def curva(self, n=6):
        if not self.flecha:
            return [(self.u0, self.z1), (self.u1, self.z1)]
        a, f = (self.u1 - self.u0) / 2, self.flecha
        r = (a * a + f * f) / (2 * f)
        g = math.asin(min(1, a / r))
        return [(self.c + r * math.sin(x), self.z1 - r + r * math.cos(x)) for x in (-g + 2 * g * i / n for i in range(n + 1))]


class Pieza:
    def __init__(self, e):
        self.e, self.clase = e, e["clase"]
        self.m, self.l, self.anclas = Malla(), Malla(), []

    def ancla(self, tipo, tam, t, u, d, z):
        self.anclas.append((f"SG_{tipo}_{tam}", t.p(u, d, z), math.degrees(math.atan2(t.n[1], t.n[0])) + 90))

    def piso(self, t, z, zt, mat, huecos, jamba="piedra"):
        """Muro de una planta con sus huecos: derrame, cristal o puerta, moldura y contraventanas."""
        m, u = self.m, 0.
        self.l.muro(t, 0, t.largo, z, zt, mat)
        for h in sorted(huecos, key=lambda k: k.u0):
            m.muro(t, u, h.u0, z, zt, mat)
            m.muro(t, h.u0, h.u1, z, z + h.z0, mat)
            borde = [(a, z + b) for a, b in h.curva()]
            f = h.k.get("fondo", FONDO)
            for (a0, b0), (a1, b1) in zip(borde, borde[1:]):
                m.quad(t, [(a0, b0), (a1, b1), (a1, zt), (a0, zt)], 0, mat)
                m.poli([t.p(a0, -f, b0), t.p(a1, -f, b1), t.p(a1, 0, b1), t.p(a0, 0, b0)], [(a0, 0), (a1, 0), (a1, f), (a0, f)], jamba)
            y, a = z + h.z0, borde[0][1]
            m.poli([t.p(h.u0, 0, y), t.p(h.u0, -f, y), t.p(h.u0, -f, a), t.p(h.u0, 0, a)], [(0, y), (f, y), (f, a), (0, a)], jamba)
            m.poli([t.p(h.u1, -f, y), t.p(h.u1, 0, y), t.p(h.u1, 0, a), t.p(h.u1, -f, a)], [(0, y), (f, y), (f, a), (0, a)], jamba)
            m.poli([t.p(h.u0, 0, y), t.p(h.u1, 0, y), t.p(h.u1, -f, y), t.p(h.u0, -f, y)], [(0, 0), (1, 0), (1, f), (0, f)], jamba)
            self.relleno(t, h, z, f)
            u = h.u1
        m.muro(t, u, t.largo, z, zt, mat)

    def relleno(self, t, h, z, f):
        m, l, k = self.m, self.l, h.k
        y0, y1 = z + h.z0, z + h.z1
        if h.clase in ("balconera", "escaparate"):
            cols = 4 if h.clase == "escaparate" else 2
            m.cristal(t, h.u0, h.u1, y0, y1, -f, k.get("sem", 0), cols, True)
            l.cristal(t, h.u0, h.u1, y0, y1, .01, k.get("sem", 0), cols)
        else:
            m.foto(t, h.u0, h.u1, y0, y1, -f, h.clase)
            l.foto(t, h.u0, h.u1, y0, y1, .01, h.clase)
        estado = k.get("contra")                           # contraventanas: a = abiertas, c = cerradas, m = media
        alto = (h.z1 - h.z0) - h.flecha
        if estado in ("a", "m"):
            for s, a in ((0, h.u0 - .50), (1, h.u1 + .02)):
                if estado == "m" and s:
                    continue
                m.foto(t, a, a + .48, y0, y0 + alto, .05, "contra", espejo=bool(s))
                m.caja(t, a, a + .48, y0, y0 + alto, 0, .05, "madera", "tld")
                l.foto(t, a, a + .48, y0, y0 + alto, .012, "contra")
        if estado in ("c", "m"):
            for s in (0, 1):
                if estado == "m" and not s:
                    continue
                a = h.c - (0 if s else h.u1 - h.c)
                m.foto(t, a, a + h.u1 - h.c, y0, y1, -f + .05, "contra", espejo=bool(s))
                l.foto(t, a, a + h.u1 - h.c, y0, y1, .02, "contra")
        if k.get("moldura", True):
            self.moldura(t, h, z)
        if k.get("guirnalda"):
            g = .75
            m.foto(t, h.c - g, h.c + g, y1 + .14, y1 + .54, .045, "guirnalda")
            m.caja(t, h.c - g, h.c + g, y1 + .14, y1 + .54, 0, .045, "piedra", "ld")
            l.foto(t, h.c - g, h.c + g, y1 + .14, y1 + .54, .012, "guirnalda")
        if k.get("dintel"):                                # guardapolvo sobre dos mensulas
            w, y = h.u1 - h.c + .22, y1 + k["dintel"]
            m.caja(t, h.c - w, h.c + w, y, y + .09, 0, .17, "piedra")
            m.caja(t, h.c - w + .06, h.c + w - .06, y - .06, y, 0, .10, "piedra", "fbld", 0)

    def moldura(self, t, h, z):
        m, a, s = self.m, .13, .035
        borde = [(u, z + b) for u, b in h.curva()]
        if h.flecha:
            f = 1 + 2 * a / (h.u1 - h.u0)
            ext = [(h.c + (u - h.c) * f, b + a) for u, b in borde]
        else:
            ext = [(h.u0 - a, borde[0][1] + a), (h.u1 + a, borde[0][1] + a)]
        for p, q, q1, p1 in zip(borde, borde[1:], ext[1:], ext):
            m.quad(t, [p, q, q1, p1], s, "piedra")
            m.poli([t.p(p1[0], s, p1[1]), t.p(q1[0], s, q1[1]), t.p(q1[0], 0, q1[1] + .01), t.p(p1[0], 0, p1[1] + .01)], [(0, 0), (1, 0), (1, .04), (0, .04)], "piedra")
        for u0, u1, e0, c in ((h.u0 - a, h.u0, ext[0], "l"), (h.u1, h.u1 + a, ext[-1], "d")):
            y = borde[0][1]
            m.quad(t, [(u0, z + h.z0), (u1, z + h.z0), (u1, y if c == "l" else e0[1]), (u0, e0[1] if c == "l" else y)], s, "piedra")
            u = u0 if c == "l" else u1
            q = [(0, z + h.z0), (s, z + h.z0), (s, e0[1]), (0, e0[1])]
            if c == "d":
                q = [(s, q[0][1]), (0, q[1][1]), (0, q[2][1]), (s, q[3][1])]
            m.poli([t.p(u, d, y) for d, y in q], [(d + 1, y) for d, y in q], "piedra")

    def balcon(self, t, c, medio, vuelo, z, curvo=False, ancla=False):
        """Losa moldurada, mensulas y barandilla de forja. curvo: planta abombada y barrotes con panza."""
        m, l = self.m, self.l
        estilo = self.e.get("baranda", "forja")

        def pl(k, v):
            """Planta de la losa encogida k metros, con vuelo v."""
            a = medio - k
            if not curvo:
                return [(c - a, 0), (c - a, v), (c + a, v), (c + a, 0)]
            r = min(.42, a / 2)
            q = [(c - a, 0), (c - a, v * .42), (c - a + r * .35, v * .78), (c - a + r, v)]
            return q + [(2 * c - u, d) for u, d in q[::-1]]
        g = .13
        losa, sofito = self.e.get("losa", "piedra"), self.e.get("sofito", "piedra")
        m.cinta(t, pl(0, vuelo), z, pl(0, vuelo), z + g, losa)
        m.cinta(t, pl(.10, vuelo - .10), z - .10, pl(.02, vuelo - .02), z, sofito)
        if curvo:                                          # peana que se recoge hacia el muro
            m.cinta(t, pl(.42, vuelo * .30), z - .30, pl(.10, vuelo - .10), z - .10, "piedra")
            m.tapa(t, pl(.42, vuelo * .30), z - .30, "piedra", False)
        else:
            m.tapa(t, pl(.10, vuelo - .10), z - .10, sofito, False)
            n = max(2, round(medio * 2 / 1.1))
            for i in range(n if estilo == "forja" else 0):
                u = c - medio + .28 + i * (2 * medio - .56) / (n - 1)
                m.poli([t.p(u - .07, 0, z - .42), t.p(u + .07, 0, z - .42), t.p(u + .07, vuelo * .75, z - .10), t.p(u - .07, vuelo * .75, z - .10)],
                       [(0, 0), (.14, 0), (.14, .5), (0, .5)], "piedra")
                for a, s in ((u - .07, 1), (u + .07, -1)):
                    m.poli([t.p(a, *q) for q in ((0, z - .42), (vuelo * .75, z - .10), (0, z - .10))][::s], [(0, 0), (.3, .3), (0, .3)][::s], "piedra")
        m.tapa(t, pl(0, vuelo), z + g, "baldosa")
        b, z0 = pl(.05, vuelo - .05), z + g
        for h0, h1 in ((.92, .97), (.07, .10)):
            m.cinta(t, b, z0 + h0, b, z0 + h1, "metal")
        m.cinta(t, b, z0 + .97, pl(.09, vuelo - .09), z0 + .975, "metal")
        if estilo == "macizo":                             # antepecho de obra con pasamanos
            m.cinta(t, pl(0, vuelo), z0, pl(0, vuelo), z0 + .72, "panel")
            m.cinta(t, pl(.0, vuelo), z0 + .72, pl(.12, vuelo - .12), z0 + .725, "piedra")
            m.cinta(t, pl(.12, vuelo - .12)[::-1], z0, pl(.12, vuelo - .12)[::-1], z0 + .725, "panel")
            l.muro(t, c - medio, c + medio, z0, z0 + .72, "panel", vuelo)
        if estilo == "chapa":                              # chapa pintada con pasamanos
            m.cinta(t, b, z0 + .10, b, z0 + .66, "metal")
            q = pl(.07, vuelo - .07)[::-1]
            m.cinta(t, q, z0 + .10, q, z0 + .66, "metal")
            m.cinta(t, b[::-1], z0 + .92, b[::-1], z0 + .97, "metal")
            l.muro(t, c - medio, c + medio, z0 + .10, z0 + .66, "metal", vuelo)
        if estilo == "tubo":
            for h0 in (.24, .41, .58, .75):
                m.cinta(t, b, z0 + h0, b, z0 + h0 + .035, "metal")
                m.cinta(t, b[::-1], z0 + h0, b[::-1], z0 + h0 + .035, "metal")
            m.cinta(t, b[::-1], z0 + .92, b[::-1], z0 + .97, "metal")
        for (a0, d0), (a1, d1) in zip(b, b[1:]):           # barrotes
            w = math.hypot(a1 - a0, d1 - d0)
            n = max(1, round(w / {"forja": .135, "barrotes": .16, "tubo": 1.1, "macizo": 1.1, "chapa": .8}[estilo]))
            r, no = ((a1 - a0) / w, (d1 - d0) / w), (-(d1 - d0) / w, (a1 - a0) / w)
            for i in range(n):
                q = (i + .5) / n
                a, d = a0 + (a1 - a0) * q, d0 + (d1 - d0) * q
                e = [(0, .10), (.055, .30), (0, .60), (0, .92)] if curvo else [(0, .10), (0, .92)]
                for (o0, y0), (o1, y1) in zip(e, e[1:]):
                    m.poli([t.p(a + no[0] * o + r[0] * s, d + no[1] * o + r[1] * s, z0 + y) for o, y, s in
                            ((o0, y0, -.010), (o0, y0, .010), (o1, y1, .010), (o1, y1, -.010))], [(0, 0), (.02, 0), (.02, .5), (0, .5)], "metal")
        l.muro(t, c - medio, c + medio, z - .1, z + g, losa, vuelo)
        l.poli([t.p(c - medio, vuelo, z + g), t.p(c + medio, vuelo, z + g), t.p(c + medio, 0, z + g), t.p(c - medio, 0, z + g)], [(0, 0), (1, 0), (1, 1), (0, 1)], "baldosa")
        l.muro(t, c - medio, c + medio, z + g + .86, z + g + .97, "metal", vuelo)
        if ancla:
            self.ancla("Balcony", 1, t, c, vuelo / 2, z + g + .005)

    def lona(self, g, t, u0, u1, z1, z0, vuelo, dorso=True):
        """Pano inclinado con las rayas a su escala: se parte cada LONA metros."""
        u = u0
        while u < u1 - .01:
            b = min(u + LONA, u1)
            x, y, w, h = ZONAS["toldo"]
            w *= (b - u) / LONA
            uv = [(q / ATLAS, r / ATLAS) for q, r in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
            q = [t.p(u, vuelo, z0), t.p(b, vuelo, z0), t.p(b, .04, z1), t.p(u, .04, z1)]
            g.cara(q, uv)
            if dorso:
                g.cara([(x_, y_, z_ - .015) for x_, y_, z_ in q[::-1]], uv[::-1])
            u = b

    def toldo(self, t, u0, u1, z1, z0, vuelo):
        """Lona inclinada con faldon, visible por las dos caras. A rayas: faldon de ondas, una por raya."""
        self.lona(self.m, t, u0, u1, z1, z0, vuelo)
        self.lona(self.l, t, u0, u1, z1, z0, vuelo, False)
        x, y, w, h = ZONAS["toldo"]
        ondas = self.e.get("tipo") == "rayas"
        paso, u, i = LONA / 10 if ondas else LONA, u0, 0
        while u < u1 - .01:
            b = min(u + paso, u1)
            k = i % 10 if ondas else 0
            f = lambda q: (x + w * min(.999, k / 10 + (q - u) / LONA)) / ATLAS
            c = (u + b) / 2
            q = [(u, z0), (u, z0 - .13), (u + (c - u) * .5, z0 - .19), (c, z0 - .21), (c + (b - c) * .5, z0 - .19), (b, z0 - .13), (b, z0)] if ondas else [(u, z0), (u, z0 - .2), (b, z0 - .2), (b, z0)]
            uv = [(f(a), (y + h * (.5 + r - z0)) / ATLAS) for a, r in q]
            self.m.cara([t.p(a, vuelo, r) for a, r in q], uv)
            self.m.cara([t.p(a, vuelo - .012, r) for a, r in q[::-1]], uv[::-1])
            u, i = b, i + 1

    def cinta_fachada(self, t, u0, u1, z0, z1, d, abajo, arriba, n=1, topes=""):
        """Banda en relieve. z0, z1 y d son funciones de u; abajo/arriba dibujan esos cantos; topes: extremos cerrados."""
        for g, k in ((self.m, n), (self.l, max(1, n // 3))):
            for i in range(k):
                a, b = u0 + (u1 - u0) * i / k, u0 + (u1 - u0) * (i + 1) / k
                e = [(a, z0(a)), (b, z0(b)), (b, z1(b)), (a, z1(a))]
                g.poli([t.p(u, d(u), z) for u, z in e], [(u + 1, z) for u, z in e], "piedra")
                if arriba:
                    g.poli([t.p(a, d(a), z1(a)), t.p(b, d(b), z1(b)), t.p(b, 0, z1(b)), t.p(a, 0, z1(a))], [(a + 1, 0), (b + 1, 0), (b + 1, .3), (a + 1, .3)], "piedra")
                if abajo and g is self.m:
                    g.poli([t.p(a, 0, z0(a)), t.p(b, 0, z0(b)), t.p(b, d(b), z0(b)), t.p(a, d(a), z0(a))], [(a + 1, 0), (b + 1, 0), (b + 1, .3), (a + 1, .3)], "piedra")
            for u, lado in ((u0, "l"), (u1, "d")):
                if lado in topes:
                    q = [(0, z0(u)), (d(u), z0(u)), (d(u), z1(u)), (0, z1(u))]
                    q = q if lado == "l" else [q[1], q[0], q[3], q[2]]
                    g.poli([t.p(u, a, z) for a, z in q], [(a, z) for a, z in q], "piedra")

    def torre(self, t, c, d, perfil, lados=8):
        """Cuerpo de revolucion. perfil: [(radio, z, material del tramo que empieza ahi)...]."""
        for m, n in ((self.m, lados), (self.l, 5)):
            for (r0, z0, mat), (r1, z1, _) in zip(perfil, perfil[1:]):
                h = max(math.hypot(r1 - r0, z1 - z0), .01)
                for i in range(n):
                    f = [(math.cos(2 * math.pi * (j + .5) / n), math.sin(2 * math.pi * (j + .5) / n)) for j in (i, i + 1)]
                    q = [t.p(c + a * b[0], d + a * b[1], y) for a, b, y in ((r0, f[1], z0), (r0, f[0], z0), (r1, f[0], z1), (r1, f[1], z1))]
                    w = 2 * max(r0, r1) * math.sin(math.pi / n)
                    k = w * (1 - min(r0, r1) / max(r0, r1)) / 2
                    e = [(0, 0), (w, 0), (w - k, h), (k, h)] if r0 >= r1 else [(k, 0), (w - k, 0), (w, h), (0, h)]
                    if min(r0, r1) < .001:
                        q, e = (q[:3], e[:3]) if r1 < r0 else (q[1:], e[1:])
                    m.poli(q, e, mat)

    def tribuna(self, t, c, medio, vuelo, z, zt, sem, mat="piedra", peana=True):
        """Galeria acristalada: frente en tres panos algo girados y dos costados.

        El giro (unos 33 grados) hace que Day/Night encienda cada pano por separado y no el frente entero."""
        ancho = (2 * medio - .60) / 3
        fuera = [(-medio, 0), (-medio + .30, vuelo - ancho * .65), (-ancho / 2, vuelo)]
        fuera += [(-x, d) for x, d in fuera[::-1]]

        def P(k):
            return [(c + x * (1 - k * .55 / medio) - math.copysign(k * .3, x) * (d == 0), d * (1 - k / vuelo)) for x, d in fuera]
        for m in (self.m, self.l):
            m.cinta(t, P(0), z, P(0), z + .55, mat)
            m.cinta(t, P(.02), zt - .30, P(-.10), zt, mat)
            m.tapa(t, P(-.10), zt, mat)
            b = P(.03)
            for i, ((a0, d0), (a1, d1)) in enumerate(zip(b, b[1:])):
                s = Tramo(t.p(a0, d0, 0)[:2], t.p(a1, d1, 0)[:2], "")
                if i in (0, 4):                            # costados: vidrio que no se enciende
                    m.foto(s, 0, s.largo, z + .55, zt - .30, 0, "lateral")
                else:
                    m.cristal(s, 0, s.largo, z + .55, zt - .30, 0, sem + i, 2, m is self.m)
                if m is self.m:
                    for u in (0, s.largo):
                        m.caja(s, max(0, u - .05), min(s.largo, u + .05), z + .55, zt - .30, 0, .04, mat, "fld", 0)
        if not peana:
            return
        self.m.cinta(t, P(.55), z - .45, P(0), z, "piedra")
        self.m.tapa(t, P(.55), z - .45, "piedra", False)

    def imposta(self, rec, z, alto=.16, vuelo=.09):
        self.m.perfil(rec, [(0, z - .03), (vuelo, z), (vuelo, z + alto - .03), (0, z + alto)], "piedra")
        for t in rec:
            self.l.muro(t, 0, t.largo, z, z + alto, "piedra", .015)

    def cadena(self, t, u0, u1, z0, z1):
        """Cadena de sillares en los bordes del pano, como en la fachada ocre."""
        paso, i, z = .375, 0, z0
        while z < z1 - .01:
            y = min(z + paso, z1)
            k = 0 if i % 2 else .14
            a, b = max(0, u0 + (k if u0 > .01 else 0)), min(t.largo, u1 - (k if u1 < t.largo - .01 else 0))
            self.m.caja(t, a, b, z + .008, y - .008, 0, .045, "piedra", ("f" + ("l" if a > .01 else "") + ("d" if b < t.largo - .01 else "")), 0)
            z, i = y, i + 1
        self.l.muro(t, u0, u1, z0, z1, "piedra", .012)


# ==================================================================== COMPOSICION
def ejes(t):
    """Centros de los huecos (u) y medio ancho libre para su balcon."""
    return {"recto": [(1.5, .98), (4.5, .98)], "ala1": [(1.35, .95)], "ala2": [(t.largo - 1.35, .95)],
            "chaflan": [(t.largo / 2 - 1.22, 1.0), (t.largo / 2 + 1.22, 1.0)], "ochava": [(t.largo / 2, .80)],
            "testa": [(t.largo / 2, 1.05)], "lado1": [(1.45, .9), (3.45, .85)], "lado2": [(1.05, .85), (3.05, .9)]}[t.clase]


def contra(p, t, sem):
    return None if t.clase == "ochava" or p.e.get("tipo") in ("punxes", "modernista") else "acamaacama"[(sem * 7 + sem // 2 * 3) % 10]


def fila_planta_baja(p, sub, rec, nr):
    """Fila de 6 m: locales y portal abajo (3,2 m) y el principal encima (2,8 m)."""
    m, l, cl = p.m, p.l, p.clase
    arco = p.e["arco"][sub] if "arco" in p.e else {0: .30, 1: 0., 2: .30}[cl] if sub == 0 else {0: 0., 1: .22, 2: .45}[cl]
    Z = 3.2
    for i, t in enumerate(rec):
        sem = sub * 3 + i * 2 + nr
        hs, rot = [], []
        if t.clase == "chaflan":                           # portal grande en el centro del chaflan
            hs = [Hueco(t.largo / 2, 0, 1.8, 2.8, "portal", max(arco, .25), fondo=.35)]
            hs += [Hueco(t.largo / 2 + s * 1.78, .75, .8, 1.8, sem=sem + 1) for s in (-1, 1)]
        elif t.clase == "testa":
            hs = [Hueco(t.largo / 2, 0, 1.8, 2.8, "portal", max(arco, .25), fondo=.35)]
        elif t.clase == "ochava":
            hs = [Hueco(t.largo / 2, .75, .8, 1.8, sem=sem)]
        else:
            cs = [c for c, _ in ejes(t)] if t.clase == "recto" else [t.largo / 2]
            for j, c in enumerate(cs):
                if t.clase == "recto" and sub == 0 and j == 1:
                    hs.append(Hueco(c, 0, 1.7, 2.75, "portal", max(arco, .25), fondo=.35))
                    continue
                w = 2.1 if t.largo > 2.5 else 1.75
                tipo = "persiana" if (sem + j) % 3 == 0 else "escaparate"
                hs.append(Hueco(c, 0 if tipo == "persiana" else .35, w, 2.55 if tipo == "persiana" else 2.2, tipo, arco * .8, sem=sem + j, fondo=.30))
                rot.append((c, w, tipo, j))
        p.piso(t, 0, Z, "sillar", hs)
        for c, w, tipo, j in rot:                          # rotulo liso y toldo
            y = 2.68
            m.caja(t, c - w / 2, c + w / 2, y, y + .34, .035, .10, "madera", "ftbld") if not arco else None
            if tipo == "escaparate" and (sem + j) % 2 == 0:
                z1, z0, v = 2.62, 2.12, .75
                p.lona(m, t, c - w / 2, c + w / 2, z1, z0, v)
                p.lona(l, t, c - w / 2, c + w / 2, z1, z0, v, False)
        cortes = [0] + [x for h in sorted(hs, key=lambda k: k.u0) for x in (h.u0 - .14, h.u1 + .14) if h.z0 < .5] + [t.largo]
        for a, b in zip(cortes[::2], cortes[1::2]):        # zocalo
            if b - a > .02:
                m.caja(t, a, b, 0, .55, 0, .05, "piedra", "ft" + ("l" if a > 0 else "") + ("d" if b < t.largo else ""))
        # principal
        ps, balc = [], []
        for j, (c, w) in enumerate(ejes(t)):
            s = sem + j * 2 + 1
            ancho = .95 if t.clase == "ochava" else 1.1
            ps.append(Hueco(c, .12, ancho, 2.15, flecha={"gracia": 0, "modernista": .45}.get(p.e.get("tipo"), .16 if cl == 0 else 0), sem=s, contra=contra(p, t, s),
                            guirnalda=False, dintel=.18 if cl == 1 else 0))
            balc.append((c, w))
        tri = cl > 0 and t.clase in ("chaflan", "testa") and (sub == 1 or cl == 2)
        if tri:
            c = t.largo / 2
            p.piso(t, Z, 6, "muro", [])
            p.tribuna(t, c, min(1.75, t.largo / 2 - .1), .75, Z + .05, 5.85 if p.e.get("tipo") != "punxes" else 6, sem, "madera" if p.e.get("tipo") == "modernista" else "piedra")
        else:
            p.piso(t, Z, 6, "muro", ps)
            vuelo = .55 if t.clase != "ochava" else .35
            if (sub == 1 or (cl == 0 and p.e.get("tipo") != "gracia")) and t.clase in ("recto", "chaflan"):
                p.balcon(t, t.largo / 2, t.largo / 2 - .55, vuelo, Z, cl == 2, True)
            else:
                for c, w in balc:
                    p.balcon(t, c, w, vuelo, Z, cl == 2, t.clase != "ochava")
        if cl == 1 and "tipo" not in p.e:
            cadenas(p, t, Z + .16, 6)
    p.imposta(rec, Z - .10, .18, .12)


def cadenas(p, t, z0, z1):
    if t.clase == "recto":
        tr = [(0, .34), (2.66, 3.34), (5.66, 6)]
    elif t.clase == "chaflan":
        tr = [(0, .26), (t.largo - .26, t.largo)]
    elif t.clase == "ochava":
        return
    else:
        tr = [(0, .26), (t.largo - .26, t.largo)]
    for a, b in tr:
        p.cadena(t, a, b, z0, z1)


def fila_pisos(p, sub, rec, nr):
    """Fila de 6 m con dos plantas. 4 y 5 son tambien la ultima fila bajo el tejado."""
    m, l, cl = p.m, p.l, p.clase
    tipo = p.e.get("tipo", "")
    esquina = len(rec) == 2 or rec[0].clase == "ala1"      # la L puede venir del otro sub-set de la pareja: sin galeria
    alta = sub >= 4 and tipo != "gracia"                   # Gracia sin planta de ventanas pequenas: el juego la repetia a media altura
    for i, t in enumerate(rec):
        sem = sub * 5 + i * 3 + nr
        for n in range(2):
            z = n * 3.
            coronado = alta and n == 1                     # planta mas adornada
            mat = "panel" if coronado and cl > 0 and (cl == 1 or (sub == 5 and not esquina)) else "muro"
            galeria = cl == 2 and sub == 5 and n == 1 and not esquina and t.clase in ("recto", "chaflan")
            hs = []
            if galeria:                                    # galeria de arcos con trencadis
                k = 5 if t.clase == "recto" else 4
                paso = t.largo / k
                hs = [Hueco(paso * (j + .5), .14, .78, 2.05, flecha=.39, sem=sem + j) for j in range(k)]
            else:
                for j, (c, w) in enumerate(ejes(t)):
                    s = sem + n * 3 + j * 2
                    hs.append(Hueco(c, .12, .95 if t.clase == "ochava" else 1.1, 2.15 if cl == 2 or coronado else 2.25,
                                    flecha=.18 if (cl == 0 and tipo != "gracia") or (tipo == "esgrafiat" and sub in (3, 5)) or (cl == 2 and sub in (3, 4)) else 0, sem=s, contra=contra(p, t, s),
                                    guirnalda=cl == 2 and t.clase != "ochava", dintel=.20 if cl == 1 or (cl == 0 and (sub in (3, 4) or tipo == "gracia")) else 0))
            p.piso(t, z, z + 3, mat, hs)
            vuelo = .50 if t.clase != "ochava" else .32
            corrido = galeria or (t.clase in ("recto", "chaflan") and ((cl == 0 and sub != 5 and tipo != "gracia") or (cl == 1 and sub == 3 and n == 0) or (cl == 1 and sub == 4 and n == 1)
                                                                      or (cl == 2 and sub == 3 and n == 0)))
            if corrido:
                p.balcon(t, t.largo / 2, t.largo / 2 - .55, vuelo, z, cl == 2, True)
            else:
                for j, (c, w) in enumerate(ejes(t)):
                    p.balcon(t, c, w, vuelo, z, cl == 2 or tipo == "esgrafiat", (sem + j + n) % 2 == 0 and t.clase != "ochava")
        if cl == 1 and "tipo" not in p.e:
            cadenas(p, t, .16, 3 if alta else 6)
        if cl == 1 and tipo in ("", "esgrafiat"):
            if alta:
                for a, b in [(0, .30), (t.largo - .30, t.largo)] + ([(2.7, 3.3)] if t.clase == "recto" else []):
                    m.caja(t, a, b, 3.16, 6, 0, .06, "piedra", "f" + ("l" if a > 0 else "") + ("d" if b < t.largo else ""), 0)
                    l.muro(t, a, b, 3.16, 6, "piedra", .012)
        if cl == 2 and t.clase == "recto":                 # medias canas entre ejes
            m.caja(t, 2.88, 3.12, .16, 2.95 if galeria or sub == 5 else 5.98, 0, .09, "piedra", "fld", 0)
    p.imposta(rec, 0, .13, .07)
    p.imposta(rec, 2.98, .13 if not alta else .20, .07 if not alta else .13)


def piso_siglo_xx(p, t, z, sub, n, sem):
    """Planta de los estilos del siglo XX. El balcon hondo va al principio del tramo: asi no choca en los rincones."""
    racional = p.e["tipo"] == "racional"
    hs, balc = [], []

    def hueco(c, w, puerta, k=0):
        z0, h = (.12, 2.2) if puerta else (.95, 1.35)
        hs.append(Hueco(c, z0, w, h, "escaparate" if w > 1.2 else "balconera", sem=sem + k, moldura=False, fondo=.16,
                        baja=0 if racional and (sem + k) % 3 else (0, .35, .6, 1, .25, 0, .45, .2)[(sem * 3 + k) % 8]))
    if t.clase == "recto":
        if (sub + n * (sub > 3)) % 2 == 0:
            hueco(1.65, 2.3, True)
            hueco(4.65, 1.9 if racional else 1.4, False, 1)
            balc = [(1.65, 1.42)]
        else:
            hueco(1.35, 1.5, True)
            hueco(3.45, 1.5, True, 1)
            hueco(5.2, .75, False, 2)
            balc = [(2.4, 2.15)]
    elif t.clase == "chaflan":
        hueco(t.largo / 2 - 1.15, 1.9, True)
        hueco(t.largo / 2 + 1.15, 1.9, True, 1)
        balc = [(t.largo / 2, t.largo / 2 - .18)]
    elif t.clase == "testa":
        hueco(1.5, 2.1, True)
        balc = [(1.5, 1.3)]
    elif t.clase == "ochava":
        hueco(t.largo / 2, 1.1, False)
    elif t.clase in ("ala1", "ala2"):
        hueco(1.35 if t.clase == "ala1" else t.largo - 1.35, 1.5, False)
    else:
        hueco(1.3, 1.5, False)
        hueco(3.3, 1.5, False, 1)
    p.piso(t, z, z + 3, "muro", hs, "muro" if racional else "piedra")
    for h in hs:
        if h.k["baja"]:                                    # persiana enrollable a medio bajar
            y = z + h.z1 - (h.z1 - h.z0) * h.k["baja"]
            p.m.foto(t, h.u0, h.u1, y, z + h.z1, -h.k["fondo"] + .05, "enrollable", 1, h.k["baja"] * (h.z1 - h.z0) / 2.3)
            p.l.foto(t, h.u0, h.u1, y, z + h.z1, .02, "enrollable", 1, h.k["baja"] * (h.z1 - h.z0) / 2.3)
        if h.z0 > .5:
            p.m.caja(t, h.u0 - .06, h.u1 + .06, z + h.z0 - .07, z + h.z0, 0, .08, "piedra")
    for k, (c, w) in enumerate(balc):
        p.balcon(t, c, w, .85, z, racional, True)
        if not racional and (sem * 5 + n) % 4 != 1:
            p.toldo(t, c - w + .1, c + w - .1, z + 2.72, z + (2.05 if (sem + n) % 2 else 1.75), .95)


def inglete(rec, t, d):
    """Cuanto hay que alargar cada extremo del tramo para que un relieve d cierre con el tramo vecino."""
    i = rec.index(t)
    return [0 if o is t else d * math.tan(math.acos(max(-1, min(1, t.n[0] * o.n[0] + t.n[1] * o.n[1]))) / 2)
            for o in (rec[max(0, i - 1)], rec[min(len(rec) - 1, i + 1)])]


def piso_bloque(p, rec, t, z, sub, n, sem):
    """Planta de los siete bloques de las fotos. Los balcones acaban a 1 m o mas del final del tramo (rincones)."""
    m, l, tipo, L, cl = p.m, p.l, p.e["tipo"], t.largo, t.clase
    c, hs, balc, color = L / 2, [], [], []
    var = sub * 2 + n

    def hueco(x, w, z0, h, k=0, baja=None):
        hs.append(Hueco(x, z0, w, h, "escaparate" if w > 1.2 else "balconera", sem=sem + k, moldura=False, fondo=.16,
                        baja=(0, .35, 0, 1, .25, 0, .45, 0)[(sem * 3 + k) % 8] if baja is None else baja))

    def puerta(x, w, k=0, baja=None):
        hueco(x, w, .13, 2.25, k, baja)
    banda = tipo in ("bandas", "terrazas", "ondas")
    vz, vh = {"poligono": (.95, 1.4), "granate": (.95, 1.4), "bandas": (1.0, 1.4), "terrazas": (.92, 1.6), "ondas": (.80, 1.7)}.get(tipo, (.95, 1.35))
    if cl == "ochava":
        hueco(c, 1.0, vz, vh)
    elif cl in ("ala1", "ala2"):
        hueco(1.35 if cl == "ala1" else L - 1.35, 1.3, vz, vh)
    elif cl in ("lado1", "lado2"):
        hueco(1.3, 1.4, vz, vh)
        hueco(3.3, 1.4, vz, vh, 1)
    elif tipo in ("rayas", "granate", "poligono") and cl == "chaflan":
        puerta(c - 1.15, 1.7)
        puerta(c + 1.15, 1.7, 1)
        balc = [(c, c - .18)]
    elif tipo in ("rayas", "granate", "poligono", "pasarela") and cl == "testa":
        puerta(1.5, 1.8)
        balc = [(1.5, 1.3)]
    elif tipo == "rayas":
        puerta(1.8, 1.4)
        puerta(3.5, 1.4, 1)
        hueco(5.2, .8, vz, vh, 2)
        balc = [(2.65, 1.75)]                              # de 0,90 a 4,40: libre en los rincones
    elif tipo == "granate":
        puerta(2.35, 2.3)
        hueco(4.75, 1.3, vz, vh, 1)
        balc = [(2.35, 1.4)]
        color = [(3.85, 5.85, vz, vz + vh, "escama")]
    elif tipo == "poligono":
        puerta(1.5, 1.9)
        balc = [(1.5, 1.15)]
        for j, x in enumerate((3.85, 5.05)):
            k = (var * 2 + j * 3 + sem) % 5
            if k in (0, 1, 3):
                hueco(x, .85, .30, 2.25, 1 + j, 0 if k else .5)
            else:
                m.caja(t, x - .43, x + .43, z + .30, z + 2.55, 0, .04, "escama", "ftbld", 0)
                l.muro(t, x - .43, x + .43, z + .30, z + 2.55, "escama", .012)
    elif tipo == "pasarela":
        if cl == "chaflan":
            for j, x in enumerate((c - 1.5, c, c + 1.5)):
                puerta(x, .95, j, 0)
            balc = [(c, c - .15)]
        else:
            for j, x in enumerate((1.0, 3.0, 5.0)):
                puerta(x, .95, j, 0)
            balc = [(3.0, 2.0)] if var % 2 == 0 else [(3.0, .85), (1.0, .62), (5.0, .62)]
            if var % 2 == 0:
                hs[0].c, hs[0].u0, hs[0].u1 = 1.55, 1.075, 2.025
                hs[2].c, hs[2].u0, hs[2].u1 = 4.45, 3.975, 4.925
        # tirantes de arriba abajo; en 4 y 5, que pueden ser la ultima fila, acaban en la barandilla
        zt = 1.1 if sub >= 4 and n == 1 else 3
        for x in ((2.2, 3.8) if cl == "recto" else (.2, L - .2)):    # tirantes de arriba abajo
            m.caja(t, x - .02, x + .02, z, z + zt, .79, .83, "metal", "fld", 0)
            m.poli([t.p(x + .02, .79, z), t.p(x - .02, .79, z), t.p(x - .02, .79, z + zt), t.p(x + .02, .79, z + zt)], [(0, 0), (.04, 0), (.04, zt), (0, zt)], "metal")
    elif cl in ("chaflan", "testa"):                       # bandas, terrazas y ondas
        k = 2 if cl == "chaflan" else 1
        if tipo == "terrazas" and var % 3:
            balc = [(c, c - .22)]
        for j in range(k):
            x = L * (j + .5) / k
            (puerta(x, 1.8, j, 0) if balc else hueco(x, 1.9, vz, vh, j, 0))
    else:
        if tipo == "terrazas":
            balc = [[(2.4, 1.4)], [(3.1, 1.75)], [(3.0, 2.0)], [(2.4, 1.4)], [], [(3.4, 1.5)]][var % 6]
        for j, x in enumerate((1.05, 3.0, 4.95)):
            w = 1.45 if tipo != "bandas" or j != (var + 1) % 3 else .9
            if balc and abs(x - balc[0][0]) < balc[0][1] - w / 2:
                puerta(x, w, j, 0)
            else:
                hueco(x, w, vz, vh, j, 0 if tipo == "terrazas" else None)
        if tipo == "ondas":
            color = [(.05, 5.95, vz, vz + vh, "panel")]
    p.piso(t, z, z + 3, "muro", hs, "muro")
    for u0, u1, y0, y1, mat in color:                      # pano de color entre ventanas
        cortes = [u0] + [x for h in sorted(hs, key=lambda q: q.u0) if h.u1 > u0 for x in (h.u0, h.u1)] + [u1]
        for a, b in zip(cortes[::2], cortes[1::2]):
            if b - a > .05:
                m.caja(t, a, b, z + y0, z + y1, 0, .025, mat, "ftbld", 0)
                l.muro(t, a, b, z + y0, z + y1, mat, .012)
    for h in hs:
        if h.k["baja"]:
            y = z + h.z1 - (h.z1 - h.z0) * h.k["baja"]
            for g, d in ((m, -h.k["fondo"] + .05), (l, .02)):
                g.foto(t, h.u0, h.u1, y, z + h.z1, d, "enrollable", 1, h.k["baja"] * (h.z1 - h.z0) / 2.3)
        if h.z0 > .5 and not banda:
            m.caja(t, h.u0 - .06, h.u1 + .06, z + h.z0 - .07, z + h.z0, 0, .08, "escama" if tipo == "rayas" else "piedra")
    for k, (x, w) in enumerate(balc):
        p.balcon(t, x, w, .22 if k else .85, z, False, not k)
    if tipo == "rayas":
        for k, h in enumerate(q for q in hs if q.z0 < .5):
            if (sem * 3 + var + k * 2) % 5 not in (1, 4):
                p.toldo(t, h.c - (.84 if cl == "recto" else 1.0), h.c + (.84 if cl == "recto" else .95 if cl != "testa" else 1.2), z + 2.74, z + (2.05, 1.85, 1.95)[(sem + k) % 3], .98)
    if tipo == "poligono":
        for a, b in {"recto": [(0, .12), (2.88, 3.12), (5.88, 6)], "chaflan": [(0, .12), (L - .12, L)]}.get(cl, []):
            m.caja(t, a, b, z + .18, z + 3, 0, .10, "piedra", "f" + ("l" if a else "") + ("d" if b < L - .01 else ""), 0)
            l.muro(t, a, b, z + .18, z + 3, "piedra", .012)
        for k, (x, w) in enumerate(balc):
            if (sem + var) % 5 == 0:
                p.toldo(t, x - w + .1, x + w - .1, z + 2.72, z + 1.9, .95)
    if banda:
        d0 = p.e["cinta"]
        a0, a1 = inglete(rec, t, d0)
        u0, u1 = -a0, L + a1
        s = lambda u: math.sin(math.pi * max(0, min(1, u / L))) ** 2
        d, sube, cuelga, k = (lambda u: d0), (lambda u: z + .86), (lambda u: z + 2.62), 1
        if tipo == "ondas":
            g = var % 4
            k, x = (12 if cl in ("recto", "chaflan") else 6), 1 if cl == "recto" else .5
            # el relieve es igual en todas las plantas, asi la cinta encaja con la de arriba
            d = lambda u: d0 + .24 * x * s(u)
            sube = lambda u: z + .50 + x * (.62 if g in (0, 3) else .06) * s(u)
            cuelga = lambda u: z + 2.68 - x * (.55 if g == 1 else .22 if g == 3 else 0) * s(u)
        if tipo == "bandas" and cl == "recto":             # franja quebrada
            a, b = ((1.9, 2.4), (.3, .8), (3.6, 4.1))[var % 3]
            f = lambda u: max(0, min(1, (u - a) / (b - a))) * max(0, min(1, (5.95 - u) / .5))
            cuelga, k = (lambda u: z + 2.68 - .26 * f(u)), 24
        tramos = [(u0, u1, "")]
        if balc:
            x, w = balc[0]
            tramos = [(u0, x - w, "d"), (x + w, u1, "l")]
        for a, b, tope in tramos:
            p.cinta_fachada(t, a, b, lambda u: z, sube, d, False, True, k if tipo == "ondas" else 1, tope)
        p.cinta_fachada(t, u0, u1, cuelga, lambda u: z + 3, d, True, False, k)


def fila_moderna(p, sub, rec, nr):
    nuevo = p.e["tipo"] in BLOQUES

    def piso_moderno(p, t, z, sub, n, sem):
        piso_bloque(p, rec, t, z, sub, n, sem) if nuevo else piso_siglo_xx(p, t, z, sub, n, sem)
    for i, t in enumerate(rec):
        sem = sub * 5 + i * 3 + nr
        if sub > 1:
            piso_moderno(p, t, 0, sub, 0, sem)
            piso_moderno(p, t, 3, sub, 1, sem + 2)
            continue
        c = t.largo / 2
        if t.clase in ("chaflan", "testa"):
            hs = [Hueco(c, 0, 1.7, 2.6, "portal", fondo=.35, moldura=False)]
            if t.clase == "chaflan":
                hs += [Hueco(c + s * 1.68, .35, 1.2, 2.25, sem=sem + 1, moldura=False) for s in (-1, 1)]
        elif t.clase == "ochava":
            hs = [Hueco(c, .9, 1.1, 1.6, sem=sem, moldura=False)]
        elif t.clase == "recto" and sub == 0:
            hs = [Hueco(1.6, .35, 2.5, 2.25, "escaparate", sem=sem, moldura=False), Hueco(4.5, 0, 1.7, 2.6, "portal", fondo=.35, moldura=False)]
        elif t.clase == "recto":
            hs = [Hueco(1.55, 0, 2.3, 2.6, "persiana", moldura=False), Hueco(4.45, .35, 2.5, 2.25, "escaparate", sem=sem, moldura=False)]
        else:
            hs = [Hueco(c, .35, min(2.0, t.largo - .5), 2.25, "escaparate", sem=sem, moldura=False)]
        p.piso(t, 0, 3, "sillar", hs, "sillar")
        piso_moderno(p, t, 3, sub, 1, sem)
    if sub > 1:
        if p.e["tipo"] == "poligono":
            p.imposta(rec, 0, .18, .12)
            p.imposta(rec, 3, .18, .12)
        return
    v = .40 if "cinta" in p.e else .30
    p.m.perfil(rec, [(0, 2.80), (v, 2.83), (v, 2.97), (0, 3.0)], "piedra")
    for t in rec:
        p.l.muro(t, 0, t.largo, 2.80, 3.0, "piedra", .02)


def fila_modernista(p, sub, rec, nr):
    """Plantas altas de Punxes y Modernista."""
    punxes = p.e["tipo"] == "punxes"
    fl = .20 if punxes else .52
    for i, t in enumerate(rec):
        sem = sub * 5 + i * 3 + nr
        for n in range(2):
            z, c = n * 3., t.largo / 2
            arriba = sub >= 4 and n == 1
            hs, balc, trib = [], [], None

            def grupo(c, k, paso=.86, guir=True):
                for j in range(k):
                    hs.append(Hueco(c + (j - (k - 1) / 2) * paso, .12, .70, 2.1, flecha=.35 if arriba or not punxes else .12, sem=sem + j,
                                    guirnalda=guir and punxes and j == (k - 1) // 2 and k % 2 == 1))
            if t.clase in ("chaflan", "testa") and (punxes or (sub % 2 == 0 and not arriba)):
                trib = (c, min(1.75, c - .1), .75, sem)
            elif t.clase == "recto" and not punxes and sub % 2 == 0 and not arriba:
                trib = (1.65, 1.35, .60, sem)
                hs.append(Hueco(4.5, .12, 1.15, 2.25, flecha=fl, sem=sem + 1))
                balc = [(4.5, .98)]
            elif t.clase == "recto" and arriba:
                grupo(c, 6 if punxes else 5, .95 if punxes else 1.1)
                balc = [(c, c - .55)]
            elif t.clase == "recto" and punxes and sub in (2, 5):
                grupo(c, 3)
                hs += [Hueco(q, .9, .6, 1.35, sem=sem + k, flecha=.10) for k, q in enumerate((.85, 5.15))]
                balc = [(c, 1.55)]
            elif t.clase == "chaflan":
                grupo(c, 4, 1.12)
                balc = [(c, c - .55)]
            else:
                for j, (q, w) in enumerate(ejes(t)):
                    hs.append(Hueco(q, .12, .95 if t.clase == "ochava" else 1.15, 2.2, flecha=fl if t.clase != "ochava" else .15, sem=sem + j + n,
                                    guirnalda=punxes and t.clase != "ochava"))
                    balc.append((q, w))
            p.piso(t, z, z + 3, "panel" if arriba and not punxes else "muro", hs)
            if trib:
                q, w, v, k = trib
                p.tribuna(t, q, w, v, z, z + 3, k, "piedra" if punxes else "madera", not punxes and n == 0)
            for q, w in balc:
                p.balcon(t, q, w, .5 if t.clase != "ochava" else .32, z, True, (sem + n) % 2 == 0 and t.clase != "ochava")
        if punxes and t.clase == "recto":                  # fajas de piedra en los bordes
            p.m.caja(t, 0, .16, .16, 5.98, 0, .06, "piedra", "fd", 0)
            p.m.caja(t, 5.84, 6, .16, 5.98, 0, .06, "piedra", "fl", 0)
    p.imposta(rec, 0, .13, .07)
    p.imposta(rec, 2.98, .15, .09)


def pretil_onda(p, rec, D, g):
    """Pretil ondulado: baja a la misma altura en cada junta, asi la onda sigue de pieza en pieza."""
    for t in rec:
        amp = {"recto": .95, "chaflan": .55, "testa": .6, "lado1": .5, "lado2": .5}.get(t.clase, .15)
        a0, a1 = [0 if t is rec[k] else D * math.tan(math.acos(max(-1, min(1, t.n[0] * o.n[0] + t.n[1] * o.n[1]))) / 2)
                  for k, o in ((0, rec[max(0, rec.index(t) - 1)]), (-1, rec[min(len(rec) - 1, rec.index(t) + 1)]))]
        u0, u1 = -a0, t.largo + a1

        def h(q):
            return 1.0 + amp * math.sin(math.pi * q) ** 2
        for m, n in ((p.m, 14), (p.l, 6)):
            for i in range(n):
                q0, q1 = i / n, (i + 1) / n
                a, b, y0, y1 = u0 + (u1 - u0) * q0, u0 + (u1 - u0) * q1, h(q0), h(q1)
                m.quad(t, [(a, .5), (b, .5), (b, y1), (a, y0)], D, "panel")
                m.poli([t.p(u, D - g, y) for u, y in ((b, .3), (a, .3), (a, y0), (b, y1))], [(b, .3), (a, .3), (a, y0), (b, y1)], "muro")
                s, v = .12, .07
                m.quad(t, [(a, y0 - .02), (b, y1 - .02), (b, y1 + s), (a, y0 + s)], D + v, "piedra")
                m.poli([t.p(a, D + v, y0 + s), t.p(b, D + v, y1 + s), t.p(b, D - g - v, y1 + s), t.p(a, D - g - v, y0 + s)], [(a, 0), (b, 0), (b, .4), (a, .4)], "piedra")
                m.poli([t.p(u, D - g - v, y) for u, y in ((b, y1 - .02), (a, y0 - .02), (a, y0 + s), (b, y1 + s))], [(b, 0), (a, 0), (a, .14), (b, .14)], "piedra")


def hastial(p, t, c, ancho, z, alto, d):
    """Pinon triangular de ladrillo con borde y remate de piedra."""
    a, g = ancho / 2, .30
    for m in (p.m, p.l):
        q = [(c - a, z), (c + a, z), (c, z + alto)]
        m.quad(t, q, d, "muro")
        m.poli([t.p(u, d - g, y) for u, y in q[::-1]], q[::-1], "muro")
        for s in (-1, 1):
            e = [(c + s * a, z), (c, z + alto), (c, z + alto + .28), (c + s * (a + .14), z)]
            f = e if s > 0 else e[::-1]
            f = f[::-1]
            m.quad(t, f, d + .07, "piedra")
            m.poli([t.p(u, d - g - .07, y) for u, y in f[::-1]], f[::-1], "piedra")
            x0, x1 = (c + s * (a + .14), z), (c, z + alto + .28)
            k = [t.p(x0[0], d + .07, x0[1]), t.p(x0[0], d - g - .07, x0[1]), t.p(x1[0], d - g - .07, x1[1]), t.p(x1[0], d + .07, x1[1])]
            m.poli(k if s > 0 else k[::-1], [(0, 0), (.4, 0), (.4, 2), (0, 2)], "piedra")
    p.torre(t, c, d - g / 2, [(.10, z + alto + .15, "piedra"), (.10, z + alto + .5, "piedra"), (.2, z + alto + .65, "piedra"), (0, z + alto + 1.15, "piedra")], 6)
    p.m.foto(t, c - .75, c + .75, z + .45, z + .85, d + .012, "guirnalda")


def fronton(p, t, c, ancho, z, alto, d, labrado):
    """Fronton curvo exento con cara, dorso y canto."""
    n, a, g = 12, ancho / 2, .34
    arco = [(c - a * math.cos(math.pi * i / n), z + .35 + (alto - .35) * math.sin(math.pi * i / n)) for i in range(n + 1)]
    cont = [(c - a, z), (c + a, z)] + arco[::-1]
    for m in (p.m, p.l):
        q = cont if m is p.m else [(c - a, z), (c + a, z)] + arco[::-3]
        if m is p.l and q[-1] != arco[0]:
            q.append(arco[0])
        m.quad(t, q, d, "piedra")
        m.poli([t.p(u, d - g, y) for u, y in q[::-1]], q[::-1], "piedra")
        for (u0, y0), (u1, y1) in zip(q[1:], q[2:] + q[:1]):
            w = max(math.hypot(u1 - u0, y1 - y0), .01)
            m.poli([t.p(u0, d, y0), t.p(u0, d - g, y0), t.p(u1, d - g, y1), t.p(u1, d, y1)], [(0, 0), (g, 0), (g, w), (0, w)], "piedra")
    m = p.m
    s = [(c + (u - c) * 1.09, y + .10) for u, y in arco]   # moldura del arco
    for q, r, r1, q1 in zip(arco, arco[1:], s[1:], s):
        m.quad(t, [q, r, r1, q1], d + .10, "piedra")
        m.poli([t.p(q1[0], d + .10, q1[1]), t.p(r1[0], d + .10, r1[1]), t.p(r1[0], d - g, r1[1]), t.p(q1[0], d - g, q1[1])], [(0, 0), (.4, 0), (.4, .44), (0, .44)], "piedra")
        m.poli([t.p(u, d - g, y) for u, y in (r, q, q1, r1)], [r, q, q1, r1], "piedra")
        m.poli([t.p(q[0], d, q[1]), t.p(r[0], d, r[1]), t.p(r[0], d + .10, r[1]), t.p(q[0], d + .10, q[1])], [(0, 0), (.4, 0), (.4, .1), (0, .1)], "piedra")
    if labrado:                                            # relieve recortado al medio punto
        x, y, w, h = ZONAS["fronton"]
        k = .90
        q = [(c - a * k * math.cos(math.pi * i / n), z + .35 + (alto - .35) * k * math.sin(math.pi * i / n)) for i in range(n + 1)][::-1]
        for g_, off in ((p.m, .006), (p.l, .015)):
            g_.cara([t.p(u, d + off, b) for u, b in q], [((x + w * ((u - c) / (2 * a * k) + .5)) / ATLAS, (y + h * .98 * (b - z - .35) / ((alto - .35) * k)) / ATLAS) for u, b in q])
        for r0, r1, z0, z1 in ((.20, .13, 0, .30), (.13, .24, .30, .55), (.24, 0, .55, 1.0)):   # remate
            for i in range(6):
                f = [(math.cos(math.pi * j / 3), math.sin(math.pi * j / 3)) for j in (i, i + 1)]
                y = z + alto + .08
                pts = [t.p(c + r * fx, d - g / 2 + r * fy, yy) for r, (fx, fy), yy in ((r0, f[1], y + z0), (r0, f[0], y + z0), (r1, f[0], y + z1), (r1, f[1], y + z1))]
                m.poli(pts if r1 else pts[:3], [(0, 0), (.2, 0), (.2, .3), (0, .3)][:len(pts if r1 else pts[:3])], "piedra")


def fila_tejado(p, sub, rec, forma):
    """Cornisa, pretil y terrado."""
    m, l, cl = p.m, p.l, p.clase
    tipo = p.e.get("tipo", "")
    suelo, D = .30, -.32                                   # el pretil va metido: no asoma si encima sigue una torre
    if forma == "O":
        for g in (m, l):
            g.poli([(-3, -3, suelo), (3, -3, suelo), (3, 3, suelo), (-3, 3, suelo)], [(0, 0), (6, 0), (6, 6), (0, 6)], "baldosa")
        if sub == 6:                                       # azotea despejada: lo que haya encima lo pone el juego
            p.anclas.append(("SG_Roof_3", (.9, -.7, suelo + .005), 0))
        else:
            p.anclas.append(("SG_Roof_6", (0, 0, suelo + .005), 0))
        return
    v = (.34, .42, .46)[cl]
    if "cinta" in p.e:                                     # remate liso que tapa la ultima banda
        for q in (m, l):
            q.perfil(rec, [(0, -.004), (.40, 0), (.40, .42), (D, .54)], "piedra")
    else:
        m.perfil(rec, [(0, -.02), (.05, 0), (.07, .16), (v * .55, .24), (v, .34), (v, .44), (D, .54)], "piedra")
        l.perfil(rec, [(0, -.02), (v * .8, .20), (v * .8, .44), (D, .54)], "piedra")
    for t in rec:
        n = max(1, round(t.largo / .75))
        if cl and tipo not in MODERNOS[1:]:                      # canecillos
            for i in range(n):
                u = (i + .5) * t.largo / n
                m.caja(t, u - .07, u + .07, .02, .30, .05, v * .72, "piedra", "fbld", 0)
    alto = 1.20
    macizo = tipo == "gracia" or tipo in MODERNOS          # igual en 6 y 7: la L puede venir del otro sub-set de la pareja
    g = .24
    if tipo == "modernista":
        pretil_onda(p, rec, D, g)
        m.perfil(rec, [(-.004, .30), (-.004, .515), (D - .015, .525), (D - .015, .98), (D - g + .015, .97), (D - g + .015, suelo)], "piedra", .56, True)
    elif macizo:
        for q, extra, k in ((m, 0, 0), (m, .56, .015), (l, 0, 0)):
            q.perfil(rec, ([(-.004, .30), (-.004, .515)] if extra else []) + [(D - k, .5 + (.025 if extra else 0)), (D - k, alto - .12 - k), (D - k + .05, alto - .10 - k), (D - k + .05, alto - k), (D - g + k, alto - .01 - k), (D - g + k, suelo)],
                     "piedra" if cl == 2 else "muro", extra, extra > 0)
    else:                                                  # zocalo corrido, machones y reja
        for q, extra, k in ((m, 0, 0), (m, .56, .015), (l, 0, 0)):
            q.perfil(rec, ([(-.004, .30), (-.004, .515)] if extra else []) + [(D - k, .5 + (.025 if extra else 0)), (D - k, .74 - k), (D - g + k, .75 - k), (D - g + k, suelo)], "muro" if cl < 2 else "piedra", extra, extra > 0)
        for t in rec:
            us = {"recto": [.75, 3, 5.25], "chaflan": [.45, t.largo - .45], "ala1": [.75, t.largo - .3], "ala2": [.3, t.largo - .75],
                  "ochava": [], "testa": [.3, t.largo - .3], "lado1": [.75, 2.6, t.largo - .3], "lado2": [.3, 1.9, t.largo - .75]}[t.clase]
            if tipo in MODERNOS:
                us = []
            for u in us:
                for q in (m, l):
                    q.caja(t, u - .24, u + .24, .72, alto, D - g - .02, D + .03, "piedra", "ftld")
                    q.poli([t.p(u + .24, D - g - .02, .72), t.p(u - .24, D - g - .02, .72), t.p(u - .24, D - g - .02, alto), t.p(u + .24, D - g - .02, alto)], [(0, 0), (.5, 0), (.5, .6), (0, .6)], "piedra")
                m.caja(t, u - .30, u + .30, alto, alto + .10, D - g - .07, D + .08, "piedra", "ftbld")
                m.poli([t.p(u + s * .30, D - g - .07, y) for s, y in ((1, alto), (-1, alto), (-1, alto + .10), (1, alto + .10))], [(0, 0), (.6, 0), (.6, .1), (0, .1)], "piedra")
            a, d = (0, t.largo), D - g / 2
            x0, x1 = (.13 if t is not rec[0] else 0), t.largo - (.13 if t is not rec[-1] else 0)
            for z0, z1 in ((1.05, 1.12), (.78, .82)):      # reja vista por las dos caras
                m.muro(t, x0, x1, z0, z1, "metal", d)
                m.poli([t.p(x1, d, z0), t.p(x0, d, z0), t.p(x0, d, z1), t.p(x1, d, z1)], [(0, 0), (x1, 0), (x1, .05), (0, .05)], "metal")
            n = round((x1 - x0) / .16)
            for i in range(n):
                u = x0 + (i + .5) * (x1 - x0) / n
                if any(abs(u - c) < .24 for c in us):
                    continue
                m.muro(t, u - .015, u + .015, .74, 1.06, "metal", d)
                m.poli([t.p(u + .015, d, .74), t.p(u - .015, d, .74), t.p(u - .015, d, 1.06), t.p(u + .015, d, 1.06)], [(0, 0), (.02, 0), (.02, .4), (0, .4)], "metal")
            l.muro(t, 0, t.largo, 1.03, 1.12, "metal", d)
    for t in rec:                                          # remate solo en chaflan y testero
        if t.clase in ("chaflan", "testa"):
            w = min(3.4, t.largo - .9)
            c, k = t.largo / 2, 1. if t.clase == "chaflan" else .72
            if tipo == "punxes":                           # torre en punta sobre la tribuna del chaflan
                p.torre(t, c, D - .75 * k, [(1.62 * k, .02, "muro"), (1.62 * k, 2.6, "piedra"), (1.85 * k, 2.75, "piedra"), (1.85 * k, 2.95, "escama"),
                                            (.95 * k, 5.4 * k + .8, "escama"), (.10, 8.6 * k + .6, "piedra"), (.24, 8.85 * k + .6, "piedra"), (0, 9.8 * k + .6, "piedra")], 10)
                for j in range(10):                        # ventanas del tambor
                    x = 2 * math.pi * j / 10
                    r_ = 1.62 * k * math.cos(math.pi / 10)
                    o = [t.p(c + r_ * math.cos(x) - s * .27 * math.sin(x), D - .75 * k + r_ * math.sin(x) + s * .27 * math.cos(x), 0)[:2] for s in (1, -1)]
                    s = Tramo(o[0], o[1], "")
                    m.cristal(s, 0, s.largo, 1.05, 2.25, .012, j)
                    m.caja(s, -.08, s.largo + .08, .93, 1.05, 0, .10, "piedra")
                    m.caja(s, -.08, s.largo + .08, 2.25, 2.37, 0, .08, "piedra")
            elif tipo == "modernista" and sub == 6:        # cupula bulbosa de escamas verdes
                p.torre(t, c, D - 1.35 * k, [(1.35 * k, .3, "piedra"), (1.35 * k, 1.75, "piedra"), (1.55 * k, 1.9, "piedra"), (1.50 * k, 2.05, "escama"), (1.66 * k, 2.6 * k + .3, "escama"),
                                             (1.45 * k, 3.4 * k + .3, "escama"), (.80 * k, 4.3 * k + .3, "escama"), (.34 * k, 5.1 * k + .3, "escama"), (.16, 6.0 * k + .3, "piedra"),
                                             (.28, 6.2 * k + .3, "piedra"), (0, 6.9 * k + .3, "piedra")], 12)
            elif tipo == "esgrafiat":
                fronton(p, t, c, w * .8, .5, 1.6, D + .06, True)
            elif tipo:
                pass
            elif cl == 2:
                fronton(p, t, t.largo / 2, w, .5, 2.45 if t.clase == "chaflan" else 2.0, D + .06, True)
            elif sub == 6 or cl == 1:
                fronton(p, t, t.largo / 2, w * .72, .5, 1.45 if cl == 0 else 1.70, D + .06, cl == 1)
        elif tipo == "punxes" and sub == 7 and t.clase == "recto":
            hastial(p, t, 3, 3.6, .5, 2.7, D + .04)
    # terrado: la planta de la pieza menos el pretil
    if forma == "H":
        q = [(-3 - D, -3), (3 + D, -3), (3 + D, 3), (-3 - D, 3)]
    else:
        q = desplazar(rec, D)
        q += {"I": [(3, -3), (3, 3)], "L": [(3, 3)], "U": []}[forma]
    for r in (m, l):
        r.poli([(x, y, suelo) for x, y in q], [(x + 3, y + 3) for x, y in q], "baldosa")
    if forma in "IL":
        p.anclas.append(("SG_Roof_1", (1.2, 1.2, suelo + .005), 0))


def hacer_pieza(e, sub, forma):
    p = Pieza(e)
    recs = planta(forma, sub)
    if sub >= 6:
        if forma == "H":
            rec = [t for r in recs for t in r]
            for r in recs:                                 # dos fachadas opuestas, un solo suelo
                n = len(p.m.f), len(p.l.f)
                fila_tejado(p, sub, r, "H")
                if r is not recs[-1]:                      # el suelo se dibuja una vez
                    for g in (p.m, p.l):
                        k = len(g.f[-1])
                        del g.f[-1], g.v[-k:], g.uv[-k:]
        else:
            fila_tejado(p, sub, recs[0] if recs else [], forma)
        return p
    for i, r in enumerate(recs):
        tipo = e.get("tipo", "")
        if tipo in MODERNOS:
            fila_moderna(p, sub, r, i)
        elif sub < 2:
            fila_planta_baja(p, sub, r, i)
        else:
            (fila_modernista if tipo in ("punxes", "modernista") else fila_pisos)(p, sub, r, i)
    return p


# ==================================================================== MONTAJE Y EXPORTACION
HUECOS = [f"s{s}_{f}" for s in range(6) for f in "ULHI"] + [f"s{s}_{f}" for s in (6, 7) for f in "ULHIO"]


def limpiar():
    for item in ESTILOS:
        col = bpy.data.collections.get(item)
        if col:
            for o in list(col.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(col)
    bpy.ops.outliner.orphans_purge(do_recursive=True)


def montar(item):
    e, todos, informe = ESTILOS[item], [], []
    col = bpy.data.collections.new(item)
    bpy.context.scene.collection.children.link(col)
    for ident in HUECOS:
        if ident in bpy.data.objects:
            raise RuntimeError(f"Ya existe un objeto {ident}. Usa File > New > General y repite.")
        sub, forma = int(ident[1]), ident[3]
        p = hacer_pieza(e, sub, forma)
        base, lejos = p.m.objeto(ident), p.l.objeto(ident + "_LOD1")
        base.location = ("ULHIO".index(forma) * 12, sub * 12, 0)
        lejos.location = (70 + "ULHIO".index(forma) * 12, sub * 12, 0)
        hijos = []
        for nombre, pos, giro in p.anclas:
            a = bpy.data.objects.new(nombre, None)
            a.location, a.rotation_euler = pos, (0, 0, math.radians(giro))
            hijos.append(a)
        for o in [base, lejos] + hijos:
            col.objects.link(o)
            todos.append(o)
        for h in hijos:
            h.parent = base
        informe.append((ident, *(sum(len(q.vertices) - 2 for q in o.data.polygons) for o in (base, lejos))))
    return todos, informe


def guardar_json(item, mapas):
    ruta = os.path.join(SOURCE, item + ".json")
    datos = {"name": item, "category": "building", "values": []}
    if os.path.isfile(ruta):
        with open(ruta, encoding="utf-8-sig") as f:
            datos = json.load(f)
        shutil.copy2(ruta, os.path.join(MOD, item + ".json.bak"))
    val = {v["key"]: v["value"] for v in datos.get("values", [])}
    val.update({"family": ESTILOS[item]["familia"], "keepMaterial": "false", "copyAnchors": "false", "previewLayout": "corner", **mapas})
    val.setdefault("template", "0")
    for i in HUECOS:
        val[i], val[i + "_LOD1"] = f"{item}.fbx > {i}", f"{item}.fbx > {i}_LOD1"
    datos["values"] = [{"key": k, "value": v} for k, v in val.items()]
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)


def preparar_mod():
    if not os.path.isdir(os.path.dirname(MOD)):
        raise FileNotFoundError("No encuentro la carpeta Mods del juego: " + os.path.dirname(MOD))
    os.makedirs(SOURCE, exist_ok=True)
    ruta = os.path.join(MOD, "mod.json")
    if not os.path.isfile(ruta):                           # el id no debe cambiar nunca
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump({"id": uuid.uuid4().hex, "title": "Eixample", "description": "Bloques de pisos del Eixample con chaflan.",
                       "author": "", "version": "1.0", "workshopId": "", "visibility": "private", "dependencies": []}, f, indent=2)


def main():
    preparar_mod()
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    solo = os.environ.get("EIXAMPLE_SOLO")
    for item, e in ESTILOS.items():
        if solo and item != solo:
            continue
        mapas = {}
        for clave, datos in crear_atlas(e).items():
            mapas[clave] = f"{item}_{clave}.png"
            escribir_png(os.path.join(SOURCE, mapas[clave]), datos)
        limpiar()                                          # los nombres de pieza se repiten entre estilos
        objetos, informe = montar(item)
        bpy.context.view_layer.update()
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in objetos:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objetos[0]
        bpy.ops.export_scene.fbx(filepath=os.path.join(SOURCE, item + ".fbx"), use_selection=True)
        guardar_json(item, mapas)
        for ident, a, b in informe:
            print(f"  {ident:6} {a:5} triangulos, lejana {b:4} ({100 * b / max(a, 1):.0f} %)")
        print(f"LISTO {item}: {len(HUECOS)} piezas, {sum(i[1] for i in informe)} triangulos")


if __name__ == "__main__":
    main()
