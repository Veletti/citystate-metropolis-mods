"""Genera SOLO la Moderna Blanca (clase alta) de HouseFamiliar, con las ventanas en la franja que el juego enciende.

Uso:  blender.exe -b --factory-startup --python-exit-code 1 --python generar_moderna.py -- <carpeta de salida>
Escribe moderna.fbx, moderna_albedo/normal/mask/tint.png y vistas de prueba en <salida>/vistas.
No genera ninguna otra casa, no toca los JSON, no compila y no publica nada.

Atlas (V = 0 abajo): el cuadrante U 0,5-1 / V 0-0,5 queda reservado al cristal de las ventanas.
"""
import math, os, struct, sys, zlib
import bpy
import numpy as np

SALIDA = sys.argv[sys.argv.index("--") + 1]
M = 3.0                     # media celda (cuadricula de 6 m)
H = 3.0                     # altura de planta
ALTO = 9.0
CEL, PAD, N = 512, 16, 4    # atlas de 4 x 4 casillas de 512 px
UTIL = CEL - 2 * PAD
LADOS = {"I": "W", "L": "WS", "H": "WE", "U": "WSN", "O": ""}
EJES = {"W": ((-1, 0), (0, -1)), "S": ((0, -1), (1, 0)), "E": ((1, 0), (0, 1)), "N": ((0, 1), (-1, 0))}
GIRO = {"S": 0, "E": 90, "N": 180, "W": 270}
IZQ = {"W": "N", "S": "W", "E": "S", "N": "E"}      # lado que toca el extremo izquierdo (u = -3)
DER = {v: k for k, v in IZQ.items()}

# ------------------------------------------------------------------ TEXTURAS
rng = np.random.default_rng(7)
YY, XX = np.mgrid[0:UTIL, 0:UTIL]            # fila 0 = abajo


def ruido(escala, fuerza):
    n = np.zeros((UTIL, UTIL))
    for e in (escala, escala // 2, max(escala // 4, 1)):
        k = max(UTIL // e, 2)
        g = rng.random((k, k))
        x, y = XX / UTIL * k, YY / UTIL * k
        xi, yi = x.astype(int), y.astype(int)
        fx, fy = x - xi, y - yi
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a, b = g[yi % k, xi % k], g[yi % k, (xi + 1) % k]
        c, d = g[(yi + 1) % k, xi % k], g[(yi + 1) % k, (xi + 1) % k]
        n += (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy
    return (n / 3 - 0.5) * 2 * fuerza


def liso(color, f=0.04, alto=0.0, brillo=0.15, metal=0.0, esc=60):
    v = 1 + ruido(esc, f) + rng.normal(0, f * 0.35, (UTIL, UTIL))
    return [np.array(color)[None, None] * v[..., None], v * alto, np.full((UTIL, UTIL), brillo), np.full((UTIL, UTIL), metal)]


def rect(t, x0, x1, y0, y1, color=None, alto=None, brillo=None, mul=None):
    s = (slice(int(y0 * UTIL), int(round(y1 * UTIL))), slice(int(x0 * UTIL), int(round(x1 * UTIL))))
    if color is not None: t[0][s] = color
    if mul is not None: t[0][s] *= mul
    if alto is not None: t[1][s] = alto
    if brillo is not None: t[2][s] = brillo


def ladrillo():
    alto, largo = 10, 40
    fila = YY // alto
    x = (XX + (fila % 2) * largo // 2) % UTIL
    junta = (YY % alto < 2) | (x % largo < 2)
    tono = rng.random((UTIL // alto, UTIL // largo))[fila, x // largo]
    c = np.array((164, 88, 62))[None, None] * (0.8 + 0.36 * tono)[..., None]
    c[junta] = (186, 172, 152)
    c *= (1 + rng.normal(0, 0.035, (UTIL, UTIL)))[..., None]
    return [c, np.where(junta, 0.0, 2.0), np.full((UTIL, UTIL), 0.12), np.zeros((UTIL, UTIL))]


def teja():
    an, al = 32, 60
    curva = np.abs(np.sin(np.pi * ((XX % an) + .5) / an))
    paso = (YY % al) / al
    tono = rng.random((UTIL // al, UTIL // an))[YY // al, XX // an]
    c = np.array((186, 98, 62))[None, None] * ((0.72 + 0.36 * tono) * (0.5 + 0.5 * curva) * (0.72 + 0.28 * np.minimum(1, (1 - paso) * 6)))[..., None]
    c *= (1 + ruido(80, .1))[..., None]
    return [c, curva * 7 + (1 - paso) * 3, np.full((UTIL, UTIL), 0.15), np.zeros((UTIL, UTIL))]


def baldosa(color, lado, junta=(150, 140, 128)):
    j = (XX % lado < 2) | (YY % lado < 2)
    k = UTIL // lado
    tono = rng.random((k, k))[YY // lado % k, XX // lado % k]
    c = np.array(color)[None, None] * (0.92 + 0.14 * tono + ruido(50, .03))[..., None]
    c[j] = junta
    return [c, np.where(j, 0, 1.2), np.full((UTIL, UTIL), 0.3), np.zeros((UTIL, UTIL))]


def tablas(color, ancho, horizontal=False):
    a, b = (YY, XX) if horizontal else (XX, YY)
    k = UTIL // ancho
    tono = rng.random(k)[a // ancho % k]
    veta = np.interp((a + 3 * np.sin(b / 37.0)) % 48, np.arange(48), rng.random(48))
    c = np.array(color)[None, None] * (0.78 + 0.26 * tono + 0.12 * veta)[..., None]
    j = a % ancho < 3
    c[j] *= 0.35
    return [c, np.where(j, 0, 3.0), np.full((UTIL, UTIL), 0.25), np.zeros((UTIL, UTIL))]


def vidrio(marco, borde, partes=1, travesanos=0, claro=1.0):
    y, x = YY / UTIL, XX / UTIL
    c = (np.array((38, 52, 62)) * (1 - y[..., None]) + np.array((104, 130, 146)) * y[..., None]) * claro
    c = c * (1 + 0.16 * (np.abs(x + y * .5 - .8) < .09))[..., None]
    t = [c, np.zeros((UTIL, UTIL)), np.full((UTIL, UTIL), 0.9), np.zeros((UTIL, UTIL))]
    m = (x < borde) | (x > 1 - borde) | (y < borde) | (y > 1 - borde)
    for i in range(1, partes): m |= np.abs(x - i / partes) < borde * .8
    for i in range(1, travesanos + 1): m |= np.abs(y - i / (travesanos + 1)) < borde * .45
    t[0][m] = marco; t[1][m] = 4; t[2][m] = 0.35
    return t


def arco(pared):
    t = vidrio((112, 70, 42), .07, 2, 1)
    y, x = YY / UTIL, XX / UTIL
    fuera = (y > .6) & (((x - .5) / .5) ** 2 + ((y - .6) / .4) ** 2 > 1)
    anillo = (y > .6) & ~fuera & (((x - .5) / .43) ** 2 + ((y - .6) / .33) ** 2 > 1)
    t[0][anillo] = (112, 70, 42); t[1][anillo] = 4
    t[0][fuera] = pared; t[1][fuera] = 6; t[2][fuera] = .15
    return t


def lamas(color, n=22):
    f = (YY * n / UTIL) % 1
    c = np.array(color)[None, None] * (0.45 + 0.6 * f)[..., None]
    t = [c, f * 4, np.full((UTIL, UTIL), .25), np.zeros((UTIL, UTIL))]
    for r in ((0, .09, 0, 1), (.91, 1, 0, 1), (0, 1, 0, .05), (0, 1, .95, 1)): rect(t, *r, color=color, alto=5)
    return t


def garaje(color, filas):
    t = tablas(color, 24, True)
    for i in range(filas): rect(t, 0, 1, i / filas, i / filas + .012, color=(25, 25, 25), alto=0)
    return t


def puerta(color, cristal):
    t = tablas(color, 48)
    if cristal:
        rect(t, .68, .84, .08, .92, color=(70, 92, 104), alto=0, brillo=.9)
        rect(t, .1, .15, .25, .75, color=(190, 190, 188), alto=8, brillo=.7)
    else:
        for y0, y1 in ((.08, .42), (.5, .92)):
            rect(t, .14, .46, y0, y1, mul=.7, alto=0); rect(t, .54, .86, y0, y1, mul=.7, alto=0)
        rect(t, .88, .93, .44, .5, color=(190, 160, 90), alto=6, brillo=.7)
    return t


CREMA = (226, 204, 164)
def texturas(estilo):
    if estilo == "catalan":
        return {"muro": liso(CREMA, .05), "base": ladrillo(), "tejado": teja(), "piedra": baldosa((176, 160, 134), 120),
                "ribete": liso((232, 224, 206), .03), "ventana": vidrio((112, 70, 42), .06, 2, 1), "persiana": lamas((62, 92, 70)),
                "garaje": garaje((128, 82, 50), 5), "puerta": puerta((112, 64, 36), False), "suelo": baldosa((176, 98, 70), 40),
                "metal": liso((36, 36, 38), .05, brillo=.4, metal=.6), "arco": arco(CREMA),
                "balconera": vidrio((112, 70, 42), .06, 2, 2), "madera": tablas((120, 76, 46), 40)}
    return {"muro": liso((236, 235, 231), .02, brillo=.25), "base": baldosa((196, 184, 164), 160, (150, 142, 130)), "tejado": liso((158, 156, 150), .14, esc=8),
            "ribete": liso((244, 244, 241), .015, brillo=.3), "ventana": vidrio((34, 35, 37), .03), "madera": tablas((158, 104, 62), 24),
            "garaje": garaje((60, 62, 66), 6), "puerta": puerta((142, 90, 52), True), "suelo": baldosa((208, 204, 196), 80, (165, 162, 156)),
            "metal": liso((40, 41, 44), .03, brillo=.5, metal=.7), "baranda": vidrio((176, 196, 200), .012, 1, 0, 1.75),
            "tierra": liso((74, 58, 42), .2, esc=12)}


def png(ruta, a):
    a = np.clip(a, 0, 255).astype(np.uint8)[::-1]
    h, w = a.shape[:2]
    filas = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, -1)], 1).tobytes()
    def tr(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(ruta, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + tr(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + tr(b"IDAT", zlib.compress(filas, 6)) + tr(b"IEND", b""))


# Casilla de cada textura (columna + 4 * fila). Las casillas 2, 3, 6 y 7 son el cuadrante de ventanas: no se usan.
CASILLA = {"muro": 0, "base": 1, "madera": 4, "garaje": 5, "tejado": 8, "ribete": 9, "puerta": 10, "suelo": 11, "metal": 12, "baranda": 13, "tierra": 14}
LUZ = (.5688, .0117, .7334, .2363)      # cristal que enciende el juego en clase alta (u0, v0, u1, v1), medido en su plantilla
MARCO, BORDE = (34, 35, 37), .03        # color y ancho del marco de la ventana (parte de cada hoja)

REPITE = {"muro", "base", "tejado", "piedra", "ribete", "suelo", "metal", "madera", "tierra"}
def atlas(estilo):
    texturas("catalan")                  # solo gasta los mismos numeros al azar que antes: el grano no cambia
    tx = texturas(estilo)
    T = CEL * N
    alb = np.full((T, T, 4), 255.0); nor = np.full((T, T, 4), 255.0); mas = np.zeros((T, T, 4)); idx = {}
    nor[..., :2] = 128
    for nombre, (c, h, b, m) in tx.items():
        if nombre == "ventana": continue  # se dibuja aparte, en la franja de luz
        i = CASILLA[nombre]
        modo = "wrap" if nombre in REPITE else "edge"
        p = lambda a: np.pad(a, ((PAD, PAD), (PAD, PAD)) + ((0, 0),) * (a.ndim - 2), modo)
        c, h, b, m = p(c), p(h), p(b), p(m)
        dy, dx = np.gradient(h)
        n = np.dstack([-dx * .5, -dy * .5, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
        x, y = i % N * CEL, i // N * CEL; s = (slice(y, y + CEL), slice(x, x + CEL))
        alb[s][..., :3] = c; nor[s][..., :3] = n * 127.5 + 127.5
        mas[s][..., 0] = m * 255; mas[s][..., 1] = 255; mas[s][..., 3] = b * 255
        idx[nombre] = ((x + PAD) / T, (y + PAD) / T, UTIL / T, UTIL / T)
    # Ventanas: marco en todo el cuadrante y un cristal exactamente en LUZ
    z = (slice(0, T // 2), slice(T // 2, T))
    alb[z][..., :3] = MARCO; mas[z] = (0, 255, 0, .35 * 255)
    h = np.full((T, T), 4.0)
    x0, y0, x1, y1 = (round(k * T) for k in LUZ)
    v = (slice(y0, y1), slice(x0, x1)); yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
    y, x = BORDE + (1 - 2 * BORDE) * (yy + .5) / (y1 - y0), BORDE + (1 - 2 * BORDE) * (xx + .5) / (x1 - x0)
    c = np.array((38, 52, 62)) * (1 - y[..., None]) + np.array((104, 130, 146)) * y[..., None]
    alb[v][..., :3] = c * (1 + 0.16 * (np.abs(x + y * .5 - .8) < .09))[..., None]
    mas[v] = (255, 255, 0, .9 * 255); h[v] = 0
    dy, dx = np.gradient(h); n = np.dstack([-dx * .5, -dy * .5, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    nor[z][..., :3] = n[z] * 127.5 + 127.5
    an, al = (x1 - x0) / T / (1 - 2 * BORDE), (y1 - y0) / T / (1 - 2 * BORDE)
    idx["ventana"] = (x0 / T - an * BORDE, y0 / T - al * BORDE, an, al)
    base = os.path.join(SALIDA, estilo)
    png(base + "_albedo.png", alb); png(base + "_normal.png", nor); png(base + "_mask.png", mas)
    png(base + "_tint.png", np.tile(np.array([0, 0, 0, 255.0]), (64, 64, 1)))      # sin tenir: conserva los colores
    return idx


# ------------------------------------------------------------------ GEOMETRIA
def cortar(pol, eje, lim, menor):
    out = []
    for i in range(len(pol)):
        a, b = pol[i - 1], pol[i]
        da, db = (lim - a[1][eje], lim - b[1][eje]) if menor else (a[1][eje] - lim, b[1][eje] - lim)
        if (da >= -1e-7) != (db >= -1e-7):
            t = da / (da - db)
            out.append(tuple(tuple(p + (q - p) * t for p, q in zip(a[k], b[k])) for k in (0, 1)))
        if db >= -1e-7: out.append(b)
    return out


class Pieza:
    def __init__(self, nombre, idx):
        self.nombre, self.idx, self.v, self.f, self.uv, self.anclas = nombre, idx, [], [], [], []

    def cara(self, pts, uvs, mat):
        limpios = [(p, q) for i, (p, q) in enumerate(zip(pts, uvs)) if math.dist(p, pts[i - 1]) > 1e-4]
        if len(limpios) < 3: return
        x, y, an, al = self.idx[mat]; n = len(self.v)
        self.v += [p for p, _ in limpios]; self.f.append(tuple(range(n, n + len(limpios))))
        self.uv += [(x + a * an, y + b * al) for _, (a, b) in limpios]

    def losas(self, pts, mts, mat):
        """Poligono convexo con coordenadas en metros, cortado cada 3 m para repetir la textura."""
        a0, a1 = min(m[0] for m in mts), max(m[0] for m in mts); b0, b1 = min(m[1] for m in mts), max(m[1] for m in mts)
        for i in range(math.floor(a0 / 3 + 1e-6), math.ceil(a1 / 3 - 1e-6)):
            for j in range(math.floor(b0 / 3 + 1e-6), math.ceil(b1 / 3 - 1e-6)):
                p = list(zip(pts, mts))
                for eje, lim, menor in ((0, i * 3, False), (0, i * 3 + 3, True), (1, j * 3, False), (1, j * 3 + 3, True)):
                    p = cortar(p, eje, lim, menor) if p else p
                if len(p) >= 3: self.cara([q[0] for q in p], [(q[1][0] / 3 - i, q[1][1] / 3 - j) for q in p], mat)

    @staticmethod
    def P(l, u, d, z):
        (nx, ny), (rx, ry) = EJES[l]
        return (nx * (M + d) + rx * u, ny * (M + d) + ry * u, z)

    def muro(self, l, u0, u1, z0, z1, mat, d=0.0):
        q = ((u0, z0), (u1, z0), (u1, z1), (u0, z1))
        self.losas([self.P(l, u, d, z) for u, z in q], q, mat)

    def foto(self, l, u0, u1, z0, z1, mat, d=0.0):
        self.cara([self.P(l, u, d, z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))], ((0, 0), (1, 0), (1, 1), (0, 1)), mat)

    def quad(self, l, q, mat):
        """q: 4 puntos (u, d, z); textura a escala por sus lados."""
        p = [self.P(l, *x) for x in q]
        a, b = min(1, math.dist(p[0], p[1]) / 3), min(1, math.dist(p[1], p[2]) / 3)
        self.cara(p, ((0, 0), (a, 0), (a, b), (0, b)), mat)

    def caja(self, l, u0, u1, d0, d1, z0, z1, mat, caras="FLRTB", tapa=None):
        c = {"F": ((u0, d1, z0), (u1, d1, z0), (u1, d1, z1), (u0, d1, z1)), "R": ((u1, d1, z0), (u1, d0, z0), (u1, d0, z1), (u1, d1, z1)),
             "L": ((u0, d0, z0), (u0, d1, z0), (u0, d1, z1), (u0, d0, z1)), "T": ((u0, d1, z1), (u1, d1, z1), (u1, d0, z1), (u0, d0, z1)),
             "B": ((u0, d0, z0), (u1, d0, z0), (u1, d1, z0), (u0, d1, z0))}
        for k in caras: self.quad(l, c[k], tapa if tapa and k == "T" else mat)

    def banda(self, l, lados, z0, z1, d, mat):
        """Cornisa corrida, ingletada en las esquinas salientes y con 1 cm de caida."""
        a = -M - (d if IZQ[l] in lados else 0); b = M + (d if DER[l] in lados else 0); zc = z1 - .01
        self.quad(l, ((a, d, z0), (b, d, z0), (b, d, zc), (a, d, zc)), mat)
        self.quad(l, ((a, d, zc), (b, d, zc), (M, 0, z1), (-M, 0, z1)), mat)
        self.quad(l, ((-M, 0, z0), (M, 0, z0), (b, d, z0), (a, d, z0)), mat)

    def pared(self, l, huecos, materiales):
        """Muro con huecos reales. hueco: (u0, u1, z0, z1, imagen, fondo, hojas)."""
        us = sorted({-M, 0.0, M} | {h[0] for h in huecos} | {h[1] for h in huecos})
        for u0, u1 in zip(us, us[1:]):
            libres = [(0.0, ALTO)]
            for h in huecos:
                if h[0] < u1 - 1e-6 and h[1] > u0 + 1e-6:
                    libres = [t for a, b in libres for t in ((a, min(b, h[2])), (max(a, h[3]), b)) if t[1] - t[0] > 1e-6]
            for a, b in libres:
                for p, mat in enumerate(materiales):
                    x, y = max(a, p * H), min(b, p * H + H)
                    if y - x > 1e-6: self.muro(l, u0, u1, x, y, mat)
        for u0, u1, z0, z1, foto, r, n in huecos:
            mat = materiales[min(2, int(z0 / H))]
            self.quad(l, ((u0, 0, z0), (u0, -r, z0), (u0, -r, z1), (u0, 0, z1)), mat)
            self.quad(l, ((u1, -r, z0), (u1, 0, z0), (u1, 0, z1), (u1, -r, z1)), mat)
            self.quad(l, ((u0, 0, z0), (u1, 0, z0), (u1, -r, z0), (u0, -r, z0)), "ribete")
            self.quad(l, ((u0, -r, z1), (u1, -r, z1), (u1, 0, z1), (u0, 0, z1)), mat)
            for i in range(n): self.foto(l, u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n, z0, z1, foto, -r)

    def ancla(self, l, tipo, tam, u, d, z):
        self.anclas.append((f"SG_{tipo}_{tam}", self.P(l, u, d, z), GIRO[l]))

    def objeto(self, col):
        me = bpy.data.meshes.new(self.nombre); me.from_pydata(self.v, [], self.f)
        capa = me.uv_layers.new(name="UVMap")
        for i, q in enumerate(self.uv): capa.data[i].uv = q
        me.update()
        o = bpy.data.objects.new(self.nombre, me); col.objects.link(o)
        for n, p, g in self.anclas:
            e = bpy.data.objects.new(n, None); e.empty_display_size = .4; e.location = p; e.rotation_euler = (0, 0, math.radians(g)); e.parent = o
            col.objects.link(e)
        return o

    def tris(self): return sum(len(f) - 2 for f in self.f)


# ------------------------------------------------------------------ TEJADOS
def tejado_teja(p, forma, lejos):
    """Faldones que suben hacia el interior; todas las piezas coinciden en las juntas."""
    lados = LADOS[forma]; K = .42; vuelo = .45; z = lambda d: ALTO + .12 + K * d
    lo = -M; W0 = -M - vuelo
    def falda(l, pts):            # pts: (u, distancia al muro)
        q = [Pieza.P(l, u, -d, z(d)) for u, d in pts]
        f = 3 / (3 + vuelo)
        if lejos: p.cara(q, [((u + 3.45) / 6.9, (d + vuelo) / 3.45) for u, d in pts], "tejado")
        else: p.losas(q, [(u, (d + vuelo) * f) for u, d in pts], "tejado")
    for l in lados:
        izq, der = IZQ[l] in lados, DER[l] in lados
        a = -M - (vuelo if izq else 0); b = M + (vuelo if der else 0)
        if forma == "U" and l != "W":       # faldones largos con limatesa hacia W
            pts = [(a, -vuelo), (b, -vuelo)] + ([(M, 3.0), (0, 3.0)] if izq else [(0, 3.0), (-M, 3.0)])
        elif forma == "U": pts = [(a, -vuelo), (b, -vuelo), (0, 3.0)]
        elif izq and not der: pts = [(a, -vuelo), (b, -vuelo), (M, 3.0), (0, 3.0)]
        elif der and not izq: pts = [(a, -vuelo), (b, -vuelo), (0, 3.0), (-M, 3.0)]
        else: pts = [(a, -vuelo), (b, -vuelo), (b, 3.0), (a, 3.0)]
        falda(l, pts)
        if not lejos:
            ze = z(-vuelo)
            p.quad(l, ((a, vuelo, ze - .14), (b, vuelo, ze - .14), (b, vuelo, ze), (a, vuelo, ze)), "ribete")
            p.quad(l, ((-M, 0, ze - .14), (M, 0, ze - .14), (b, vuelo, ze - .14), (a, vuelo, ze - .14)), "madera")
    for l in "WSEN":                        # cierres interiores (solo se ven si el vecino es mas bajo)
        if l in lados: continue
        izq, der = IZQ[l] in lados, DER[l] in lados
        if forma == "O" or not (izq or der): perfil = [(-M, 3.0), (M, 3.0)]
        elif izq and der: perfil = [(-M, 0.0), (0.0, 3.0), (M, 0.0)]
        elif izq: perfil = [(-M, 0.0), (0.0, 3.0), (M, 3.0)]
        else: perfil = [(-M, 3.0), (0.0, 3.0), (M, 0.0)]
        zb = ALTO - .3
        q = [(-M, zb), (M, zb)] + [(u, z(d)) for u, d in reversed(perfil)]
        p.cara([Pieza.P(l, u, 0, h) for u, h in q], [((u + 3) / 6, (h - zb) / 3) for u, h in q], "muro")
    if forma in "OIL":                      # azotea ceramica (terrat) a la altura de la cumbrera
        t = z(3.0); x0, y0 = (-M if forma == "O" else 0), (0 if forma == "L" else -M)
        q = [(x0, y0), (M, y0), (M, M), (x0, M)]
        if lejos: p.cara([(x, y, t) for x, y in q], ((0, 0), (1, 0), (1, 1), (0, 1)), "suelo")
        else: p.losas([(x, y, t) for x, y in q], q, "suelo")
        p.anclas.append(("SG_Roof_2" if forma == "O" else "SG_Roof_0", ((x0 + M) / 2, (y0 + M) / 2, t + .005), 0))


def tejado_plano(p, forma, lejos):
    lados = LADOS[forma]; zt = ALTO + .1; alto = ALTO + .55; g = .25
    q = [(-M, -M), (M, -M), (M, M), (-M, M)]
    if lejos: p.cara([(x, y, zt) for x, y in q], ((0, 0), (1, 0), (1, 1), (0, 1)), "tejado")
    else: p.losas([(x, y, zt) for x, y in q], q, "tejado")
    for l in lados:
        izq, der = IZQ[l] in lados, DER[l] in lados
        d = .6; a, b = -M - (d if izq else 0), M + (d if der else 0)
        ai, bi = -M + (g if izq else 0), M - (g if der else 0)
        p.quad(l, ((a, d, ALTO - .15), (b, d, ALTO - .15), (b, d, alto - .02), (a, d, alto - .02)), "ribete")
        p.quad(l, ((a, d, alto - .02), (b, d, alto - .02), (bi, -g, alto), (ai, -g, alto)), "ribete")
        if lejos: continue
        p.quad(l, ((bi, -g, zt), (ai, -g, zt), (ai, -g, alto), (bi, -g, alto)), "ribete")
        p.quad(l, ((-M, 0, ALTO - .15), (M, 0, ALTO - .15), (b, d, ALTO - .15), (a, d, ALTO - .15)), "ribete")
        for recto, u0, u1 in ((not izq, -M - g, -M), (not der, M, M + g)):   # cierra los rincones interiores
            if recto: p.caja(l, u0, u1, -g + .02, -.02, zt, alto - .03, "ribete", "FLRT"); p.quad(l, ((u1, -g + .02, zt), (u0, -g + .02, zt), (u0, -g + .02, alto - .03), (u1, -g + .02, alto - .03)), "ribete")
    for l in "WSEN":
        if l not in lados and not lejos: p.quad(l, ((-M, 0, ALTO - .15), (M, 0, ALTO - .15), (M, 0, zt), (-M, 0, zt)), "ribete")
    if forma == "O": p.anclas.append(("SG_Roof_6", (0, 0, zt + .005), 0))
    elif forma in "UL": p.anclas.append(("SG_Roof_2", (.8, .8, zt + .005), 0))


# ------------------------------------------------------------------ FACHADAS
def balcon_hierro(p, l, u0, u1, z, d=.9):
    p.caja(l, u0, u1, 0, d, z - .16, z, "ribete", tapa="suelo")
    zt = z + 1.0
    p.caja(l, u0, u1, d - .05, d, zt - .05, zt, "metal", "FT"); p.caja(l, u0, u1, d - .04, d - .01, z + .08, z + .12, "metal", "F")
    n = max(2, round((u1 - u0) / .17))
    for i in range(n + 1):
        u = u0 + .015 + (u1 - u0 - .03) * i / n; p.quad(l, ((u - .012, d - .02, z), (u + .012, d - .02, z), (u + .012, d - .02, zt), (u - .012, d - .02, zt)), "metal")
    for u, k in ((u0, "L"), (u1, "R")):
        a, b = (u, u + .04) if k == "L" else (u - .04, u)
        p.caja(l, a, b, 0, d, zt - .05, zt, "metal", k + "T")
        for i in range(1, 5):
            x = d * i / 5; q = ((u, x - .012, z), (u, x + .012, z), (u, x + .012, zt), (u, x - .012, zt))
            p.quad(l, q if k == "L" else (q[1], q[0], q[3], q[2]), "metal")
    p.ancla(l, "Balcony", 1, (u0 + u1) / 2, d / 2, z + .005)


def balcon_vidrio(p, l, u0, u1, z, d=1.25, jardinera=False):
    p.caja(l, u0, u1, 0, d, z - .25, z, "ribete", tapa="suelo")
    zt = z + 1.05; n = max(1, round((u1 - u0) / 1.2))
    for i in range(n): p.foto(l, u0 + (u1 - u0) * i / n + .01, u0 + (u1 - u0) * (i + 1) / n - .01, z, zt - .04, "baranda", d - .03)
    for u, k in ((u0 + .03, "L"), (u1 - .03, "R")):
        q = ((u, 0, z), (u, d - .03, z), (u, d - .03, zt - .04), (u, 0, zt - .04))
        p.cara([p.P(l, *x) for x in (q if k == "L" else (q[1], q[0], q[3], q[2]))], ((0, 0), (1, 0), (1, 1), (0, 1)), "baranda")
    p.caja(l, u0, u1, d - .06, d, zt - .04, zt, "metal", "FTLR"); p.caja(l, u0, u1, d - .06, d + .005, z, z + .1, "metal", "FT")
    for i in range(n + 1):
        u = u0 + .025 + (u1 - u0 - .05) * i / n; p.caja(l, u - .02, u + .02, d - .05, d + .005, z, zt - .04, "metal", "F")
    if jardinera:                          # jardinera hueca con parterre (tamano 2 = 1,8 m)
        a, b, x0, x1 = u0 + .15, u0 + 2.15, d - .72, d - .12; h = .5
        p.caja(l, a, b, x0, x1, z, z + h, "ribete", "FLR"); p.caja(l, a, b, x1 - .07, x1, z, z + h, "ribete", "T")
        p.quad(l, ((b, x0, z), (a, x0, z), (a, x0, z + h), (b, x0, z + h)), "ribete")
        for q in (((a, x1 - .07, z + h), (b, x1 - .07, z + h), (b, x0, z + h - .2), (a, x0, z + h - .2)),): p.quad(l, q, "tierra")
        p.ancla(l, "Flowers", 2, (a + b) / 2, (x0 + x1) / 2, z + h - .15)
    else: p.ancla(l, "Balcony", 2, (u0 + u1) / 2, d / 2, z + .005)


def persianas(p, l, u0, u1, z0, z1):
    a = (u1 - u0) / 2 * .92
    for x0, x1 in ((u0 - a - .03, u0 - .03), (u1 + .03, u1 + a + .03)): p.foto(l, x0, x1, z0, z1, "persiana", .04)


def catalana(p, l, lados, dis, entrada, lejos):
    mats = ("base", "muro", "muro"); r = .18; h = []; sh = []; bal = []; arcos = []; trib = None
    V = lambda c, a, pl, z0=.9, z1=2.35: (c - a / 2, c + a / 2, pl * H + z0, pl * H + z1, "ventana", r, 1)
    B = lambda c, a, pl, n=1: (c - a / 2, c + a / 2, pl * H + .02, pl * H + 2.35, "balconera", r, n)
    if entrada:
        h += [(-2.5, 1.95, 0, 2.35, "garaje", .3, 1), (2.1, 2.92, 0, 2.2, "puerta", .3, 1)]
    elif dis == 0: h += [V(-1.4, 1.0, 0), V(1.4, 1.0, 0)]; sh += h[-2:]
    elif dis == 1: h += [B(0, 2.6, 0, 2)]
    elif dis == 2: h += [B(-1.3, 1.3, 0), V(1.4, 1.0, 0)]
    else: h += [V(-1.5, .9, 0), V(0, .9, 0), V(1.5, .9, 0)]
    if entrada or dis == 0:
        h += [B(0, 1.8, 1)]; sh += h[-1:]; bal += [(-1.95, 1.95, 3)]
        if dis % 2: h += [V(-1.4, .95, 2), V(1.4, .95, 2)]; sh += h[-2:]
        else: arcos += [-1.5, -.5, .5, 1.5]
    elif dis == 1: h += [V(-1.4, 1.0, 1), V(1.4, 1.0, 1), B(0, 1.8, 2)]; sh += h[-3:]; bal += [(-1.9, 1.9, 6)]
    elif dis == 2: h += [B(-1.1, 1.1, 1), B(1.1, 1.1, 1)]; bal += [(-1.95, 1.95, 3)]; arcos += [-1.2, 0, 1.2]
    else: trib = True; h += [V(-1.4, 1.0, 2), V(1.4, 1.0, 2)]; sh += h[-2:]
    if lejos:
        p.foto(l, -M, M, 0, H, "base"); p.foto(l, -M, M, H, ALTO, "muro")
        for x in h: p.foto(l, x[0], x[1], x[2], x[3], x[4], .01)
        if arcos: p.foto(l, arcos[0] - .35, arcos[-1] + .35, 7, 8.2, "ventana", .01)
        for a, b, z in bal: p.quad(l, ((a, .9, z), (b, .9, z), (b, 0, z), (a, 0, z)), "suelo")
        if trib: p.foto(l, -1.3, 1.3, 3.5, 5.4, "ventana", .5)
        return
    p.pared(l, h, mats)
    p.banda(l, lados, 2.86, 3.04, .1, "ribete"); p.banda(l, lados, 5.94, 6.04, .06, "ribete")
    for x in h:                             # alfeizares
        if x[4] == "ventana": p.caja(l, x[0] - .08, x[1] + .08, 0, .09, x[2] - .07, x[2], "ribete", "FTLR")
    for x in sh: persianas(p, l, *x[:4])
    for a, b, z in bal: balcon_hierro(p, l, a, b, z + .06)
    for c in arcos: p.foto(l, c - .36, c + .36, 6.95, 8.2, "arco", .005); p.caja(l, c - .42, c + .42, 0, .08, 6.88, 6.95, "ribete", "FTLR")
    if trib:                                # tribuna catalana acristalada
        p.caja(l, -1.35, 1.35, 0, .55, 3.15, 3.5, "ribete"); p.caja(l, -1.35, 1.35, 0, .6, 5.4, 5.62, "ribete")
        for i in range(3): p.foto(l, -1.35 + .9 * i, -.45 + .9 * i, 3.5, 5.4, "balconera", .55)
        for u, k in ((-1.35, 0), (1.35, 1)):
            q = ((u, 0, 3.5), (u, .55, 3.5), (u, .55, 5.4), (u, 0, 5.4))
            p.cara([p.P(l, *x) for x in ((q[1], q[0], q[3], q[2]) if k else q)], ((0, 0), (1, 0), (1, 1), (0, 1)), "balconera")


def moderna(p, l, lados, dis, entrada, lejos):
    mats = ("muro",) * 3; r = .3; h = []; mad = []; bal = []; piedra = None
    G = lambda a, b, z0, z1, n: (a, b, z0, z1, "ventana", r, n)
    if entrada: h += [(-2.5, 1.95, 0, 2.4, "garaje", .35, 1), (2.1, 2.92, 0, 2.4, "puerta", .35, 1)]
    if entrada or dis == 0:
        if not entrada: h += [G(-2.2, 2.2, .05, 2.6, 3)]
        h += [G(-2.2, 2.2, 3.05, 5.6, 3)]; bal += [(-1.65, 1.65, 3, True)]
        if dis % 2: h += [G(-2.2, .4, 6.05, 8.6, 2)]; mad += [(.7, 2.4, 6.1, 8.7)]
        else: h += [G(-.6, 2.2, 6.05, 8.6, 2)]; mad += [(-2.4, -.9, 6.1, 8.7)]
    elif dis == 1:
        h += [G(-.2, 2.3, .05, 2.6, 2), G(-2.3, 2.3, 4.1, 5.4, 3), G(-2.2, 1.0, 6.05, 8.6, 2)]
        piedra = (-2.6, -.5, 0, 2.7); mad += [(1.3, 2.4, 6.1, 8.7)]; bal += [(-1.65, 1.65, 6, False)]
    elif dis == 2:
        h += [G(-1.9, .9, .05, 5.5, 2), G(-2.2, 2.2, 6.05, 8.6, 3)]; mad += [(1.2, 2.5, .1, 5.6)]; bal += [(-1.65, 1.65, 6, True)]
    else:
        h += [G(-2.3, -.4, .05, 2.6, 1), G(.4, 2.3, .05, 2.6, 1), G(-1.6, 1.6, 3.4, 5.5, 2), G(-2.3, 2.3, 7.0, 8.4, 4)]
        mad += [(-2.7, -1.75, 3.2, 5.7), (1.75, 2.7, 3.2, 5.7)]
    if lejos:
        p.foto(l, -M, M, 0, ALTO, "muro")
        for x in h: p.foto(l, x[0], x[1], x[2], x[3], x[4], .01)
        for a, b, z0, z1 in mad: p.foto(l, a, b, z0, z1, "madera", .01)
        for a, b, z, _ in bal: p.quad(l, ((a, 1.25, z), (b, 1.25, z), (b, 0, z), (a, 0, z)), "suelo"); p.foto(l, a, b, z - .25, z + 1, "baranda", 1.25)
        return
    p.pared(l, h, mats)
    if not (dis == 2 and not entrada): p.banda(l, lados, 2.72, 2.95, .3, "ribete")
    else:                                   # la doble altura interrumpe la losa: tramos laterales
        for a, b in ((-M, -1.9), (2.5, M)): p.caja(l, a - (.3 if a == -M and IZQ[l] in lados else 0), b + (.3 if b == M and DER[l] in lados else 0), 0, .3, 2.72, 2.95, "ribete")
    p.banda(l, lados, 5.72, 5.95, .3, "ribete")
    for a, b, z0, z1 in mad:
        z1 = min(z1, 5.7) if z0 < 6 else z1
        p.muro(l, a, b, z0, z1, "madera", .06); p.caja(l, a, b, 0, .06, z0, z1, "madera", "LRT")
    if piedra: a, b, z0, z1 = piedra; p.muro(l, a, b, z0, z1, "base", .08); p.caja(l, a, b, 0, .08, z0, z1, "base", "LRT")
    for a, b, z, j in bal: balcon_vidrio(p, l, a, b, z + .05, jardinera=j)


def crear(estilo, idx, sub, forma, lejos, col):
    p = Pieza(f"s{sub}_{forma}" + ("_LOD1" if lejos else ""), idx); lados = LADOS[forma]
    calle = None if sub < 4 else ("S" if (sub, forma) == (5, "L") else "W")
    for k, l in enumerate(lados):
        ent = l == calle; dis = (sub if ent or sub < 4 else sub - 4) if k == 0 or ent else (sub + k) % 4
        (catalana if estilo == "catalan" else moderna)(p, l, lados, dis, ent, lejos)
    (tejado_teja if estilo == "catalan" else tejado_plano)(p, forma, lejos)
    if lejos: p.anclas = []
    return p, p.objeto(col)


# ------------------------------------------------------------------ VISTAS DE PRUEBA
ROT = {"W": "N", "N": "E", "E": "S", "S": "W"}
def forma_de(c, i, j):
    ab = {s for s, (a, b) in {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}.items() if (i + a, j + b) not in c}
    if not ab: return "O", 0
    for f in "ILHU":
        s = set(LADOS[f])
        for k in range(4):
            if s == ab: return f, k
            s = {ROT[x] for x in s}


def vistas(estilo, objs):
    esc = bpy.context.scene; col = bpy.data.collections.new("Prueba"); esc.collection.children.link(col)
    mat = bpy.data.materials.new(estilo); mat.use_nodes = True; mat.use_backface_culling = True
    nt = mat.node_tree; im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(os.path.join(SALIDA, estilo + "_albedo.png"))
    nt.links.new(im.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"]); nt.nodes.active = im
    for o in objs.values(): o.data.materials.append(mat); o.hide_render = True
    fila = {(i, j) for i in range(4) for j in range(2)}; ele = {(i, j) for i in range(3) for j in range(3)} - {(2, 2)} ; ala = {(0, 0), (1, 0), (2, 0), (1, 1), (1, 2)}
    s = 0
    for celdas, x0, lod, puerta in ((fila, 0, "", (1, 0)), (ele, 32, "", (2, 0)), (ala, 58, "", (0, 0)), (fila, 0, "_LOD1", (1, 0))):
        for i, j in sorted(celdas):
            f, k = forma_de(celdas, i, j); s = (s * 5 + 3 + i) % 4; sub = s
            if (i, j) == puerta and f == "I": sub = 4
            if f == "L" and (i, j) == puerta: sub = 5 if k == 0 else 4
            if f == "U" and (i, j) == puerta: sub = 5
            if f == "H": sub = 0
            o = objs[f"s{sub}_{f}{lod}"].copy(); o.hide_render = False; o.location = (x0 + 6 * i, 6 * j + (-60 if lod else 0), 0); o.rotation_euler = (0, 0, -k * math.pi / 2); col.objects.link(o)
    sh = esc.display.shading; esc.render.engine = "BLENDER_WORKBENCH"
    sh.light = "STUDIO"; sh.color_type = "TEXTURE"; sh.show_shadows = True; sh.show_cavity = True; sh.show_backface_culling = True
    esc.view_settings.view_transform = "Standard"; esc.render.resolution_x, esc.render.resolution_y = 1500, 1000
    esc.world = bpy.data.worlds.new("w"); esc.world.color = (.55, .65, .72)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); esc.collection.objects.link(cam); esc.camera = cam; cam.data.lens = 40; cam.data.clip_end = 900
    from mathutils import Vector
    for n, c, d in (("calle", (9, 3, 4.5), (-.45, -1, .3)), ("esquina", (38, 6, 4.5), (1, -1, .75)), ("rincon", (38, 6, 4.5), (1, 1, .8)), ("ala", (64, 5, 4.5), (-1, .9, .7)), ("lejos", (9, -57, 4.5), (-.45, -1, .3))):
        d = Vector(d).normalized(); cam.location = Vector(c) + d * 36; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        esc.render.filepath = os.path.join(SALIDA, "vistas", f"{estilo}_{n}.png"); bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(os.path.join(SALIDA, "vistas"), exist_ok=True)
    piezas = sorted([(0, "H")] + [(s, f) for s in range(4) for f in "ULIO"] + [(s, f) for s in (4, 5) for f in "ULI"])
    for estilo in ("moderna",):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        idx = atlas(estilo); col = bpy.data.collections.new(estilo); bpy.context.scene.collection.children.link(col); objs = {}; linea = []
        for sub, f in piezas:
            t = []
            for lejos in (False, True):
                p, o = crear(estilo, idx, sub, f, lejos, col); o.location = ("ULHIO".index(f) * 12 + (70 if lejos else 0), sub * 14, 0); objs[p.nombre] = o; t.append(p.tris())
            linea.append(f"s{sub}_{f}:{t[0]}/{t[1]}")
        bpy.context.view_layer.update()
        bpy.ops.export_scene.fbx(filepath=os.path.join(SALIDA, estilo + ".fbx"))
        print("TRIS", estilo, " ".join(linea)); vistas(estilo, objs)
    print("LISTO")


main()
