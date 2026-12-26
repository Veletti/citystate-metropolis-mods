"""HouseFamiliar - casas familiares de clase baja y media.

  Casa3Plantas -> adosado catalan de obra vista (estate:MC:House): 3 plantas, garaje, balcon macizo, mirador
  AdosadoOcre  -> el mismo adosado, en ladrillo ocre (estate:MC:House)
  VillaPiedra  -> casa mediterranea (estate:MC:House): piedra y revoco, galeria de arcos, 2-3 plantas
  CasaPueblo   -> casa de pueblo    (estate:LC:House): blanca, zocalo de piedra, arcos de ladrillo, 1-2 plantas

Uso en Blender 5.x: File > New > General, pestana Scripting > Open > este archivo > Run Script.
O sin ventana:  blender.exe -b --factory-startup --python-exit-code 1 --python generar_familiares.py

Crea las piezas con su version lejana (LOD1) y la puerta que se abre, exporta un FBX por estilo,
escribe las texturas y rellena Source/<estilo>.json (con copia .bak en la carpeta del mod).
No compila ni publica nada.

Luz de noche: el juego enciende como ventana lo que cae en la franja U 0,5-1 / V 0-0,25 del atlas.
Ahi solo van cristales; tejados, muros y puertas quedan fuera de todo el cuadrante de ventanas.
"""
import bpy
import json
import math
import os
import shutil
import struct
import zlib
import numpy as np

# ==================================================================== AJUSTES
MOD = os.path.join(os.path.expanduser("~"), "AppData", "LocalLow", "Andy Sztark",
                   "Citystate Metropolis", "Mods", "HouseFamiliar")
MOD = os.environ.get("CASA_MOD", MOD)          # solo para pruebas fuera de tu PC
# Cristales que enciende el juego, medidos en las plantillas (UV, V = 0 abajo). "por" = cristales por cada 75 cm.
REJILLAS = {
    "baja": {"por": 1, "u": [(.5076, .6174), (.6314, .7417), (.7576, .8669), (.8823, .9915)],
             "v": [(.0098, .1223), (.1299, .2432)]},
    "media": {"por": 2, "u": [(.5117, .5654), (.5715, .6250), (.6309, .6841), (.6904, .7441),
                              (.7583, .8120), (.8184, .8716), (.8770, .9307), (.9365, .9897)],
              "v": [(.0137, .0664), (.0718, .1248), (.1301, .1831), (.1885, .2415)]},
}
REJILLAS["adosado"] = dict(REJILLAS["media"], marco=(232, 232, 228))
LADRILLOS = {"rojizo": (150, 78, 58), "ocre": (184, 128, 84)}   # los dos tonos de las fotos
ESTILOS = {
    "CasaPueblo": {"familia": "estate:LC:House", "tipo": "baja", "piezas_h": 4},
    "Casa3Plantas": {"familia": "estate:MC:House", "tipo": "adosado", "piezas_h": 1, "ladrillo": "rojizo"},
    "AdosadoOcre": {"familia": "estate:MC:House", "tipo": "adosado", "piezas_h": 1, "ladrillo": "ocre"},
    "VillaPiedra": {"familia": "estate:MC:House", "tipo": "media", "piezas_h": 1},
}
PLANTA = 3.0
MEDIA = 3.0                                    # media celda de la cuadricula de 6 m
CRISTAL = .75                                  # lado de un cristal en metros
SOURCE = os.path.join(MOD, "Source")

# ==================================================================== TEXTURAS
ATLAS, CELDA, MARGEN, UTIL = 4096, 1024, 64, 896    # cada material: 6 x 6 m en 896 px + margen
PPM = 200                                      # pixeles por metro de puertas y contraventanas
rng = np.random.default_rng(7)
# casillas de 1024 px (columna, fila) fuera del cuadrante de ventanas (columnas 2-3, filas 0-1)
CASILLAS = {"revoco": (0, 0), "blanco": (1, 0), "rustica": (0, 1), "piedra": (1, 1), "teja": (0, 2), "grava": (1, 2),
            "madera": (2, 2), "metal": (3, 2), "ladrillo": (0, 3)}
CASILLA_FOTOS = [(1, 3), (2, 3), (3, 3)]


def ruido(escala, n=UTIL):
    """Ruido suave que se repite sin costura, entre 0 y 1."""
    f = np.fft.fftfreq(n)
    filtro = np.exp(-((f[:, None] ** 2 + f[None, :] ** 2) * (escala * 2.5) ** 2))
    r = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * filtro))
    return (r - r.min()) / (r.max() - r.min())


def material(nombre):
    """Devuelve color (0-255), relieve (metros aprox.), brillo (0-255), metal (0-255). Fila 0 = abajo."""
    n = UTIL
    v, u = np.mgrid[0:n, 0:n] / n
    fino, medio, grueso = ruido(1), ruido(6), ruido(60)
    brillo, metal = 40.0, 0.0

    def piezas(nx, ny, junta_x, junta_y, desfase=0.0):
        fy = v * ny
        fila = np.floor(fy)
        fx = u * nx + (fila % 2) * desfase
        col = np.floor(fx) % nx
        dx, dy = np.abs(fx % 1 - .5), np.abs(fy % 1 - .5)
        dentro = np.clip(np.minimum((.5 - junta_x - dx) / .04, (.5 - junta_y - dy) / .08), 0, 1)
        tabla = rng.random((ny, nx))
        return dentro, tabla[fila.astype(int), col.astype(int)], fx % 1, fy % 1

    if nombre == "ladrillo":
        d, az, _, _ = piezas(24, 90, .02, .08, .5)
        base = np.array([158, 84, 58]) * (.78 + .36 * az + .10 * fino)[..., None]
        base += np.stack([az * 12, (az > .85) * 14, (az > .85) * 8], -1)
        color = base * d[..., None] + np.array([176, 164, 146]) * (1 - d[..., None])
        color *= (.90 + .16 * grueso)[..., None]
        alto = d * .006 + fino * .002
    elif nombre.startswith("vista"):                                 # obra vista: ladrillo largo, llaga fina
        d, az, _, _ = piezas(22, 102, .012, .07, .5)
        base = np.array(LADRILLOS[nombre[6:]]) * (.80 + .34 * az + .08 * fino)[..., None]
        color = base * d[..., None] + np.array(LADRILLOS[nombre[6:]]) * .55 * (1 - d[..., None]) + 34 * (1 - d[..., None])
        color *= (.93 + .10 * grueso)[..., None]
        alto = d * .005 + fino * .001
    elif nombre == "revoco":
        color = np.array([226, 212, 184]) * (.88 + .07 * medio + .07 * grueso + .04 * fino)[..., None]
        alto = fino * .002 + medio * .001
    elif nombre == "piedra":
        d, az, _, _ = piezas(6, 12, .006, .012, .5)
        color = np.array([176, 164, 142]) * (.80 + .16 * az + .12 * medio + .06 * fino)[..., None]
        color *= (.62 + .38 * d)[..., None]
        alto = d * .008 + medio * .004 + fino * .002
    elif nombre == "teja":
        _, az, fx, fy = piezas(24, 15, 0, 0)
        lomo = np.sin(fx * math.pi)
        color = np.array([176, 92, 60]) * ((.62 + .40 * lomo) * (.80 + .30 * az + .08 * fino))[..., None]
        color *= (1 - .45 * np.clip((fy - .9) * 10, 0, 1))[..., None]
        alto = lomo * .05 + (1 - fy) * .02
    elif nombre == "grava":                                          # cubierta plana oscura
        color = np.array([112, 98, 91]) * (.66 + .50 * fino + .16 * medio)[..., None]
        alto = fino * .012
    elif nombre == "metal":
        color = np.array([46, 47, 50]) * (.92 + .12 * medio)[..., None]
        alto, brillo, metal = fino * .0004, 120.0, 120.0
    elif nombre == "madera":
        d, az, _, _ = piezas(40, 1, .06, 0)
        veta = ruido(1.5)[np.zeros(n, int)][:, :] * .5 + ruido(3) * .5
        color = np.array([158, 104, 62]) * ((.30 + .70 * d) * (.80 + .24 * az + .16 * veta))[..., None]
        alto, brillo = d * .02, 70.0
    elif nombre == "grava":
        color = np.array([150, 147, 141]) * (.70 + .45 * fino + .12 * grueso)[..., None]
        alto = fino * .012
    elif nombre == "rustica":                               # mamposteria irregular: celdas de Voronoi
        nx, ny = 14, 20
        px, py = rng.random((ny, nx)) * .7 + .15, rng.random((ny, nx)) * .7 + .15
        tono = rng.random((ny, nx))
        d1, d2, az = np.full((n, n), 9.0), np.full((n, n), 9.0), np.zeros((n, n))
        cx, cy = np.floor(u * nx).astype(int), np.floor(v * ny).astype(int)
        for i in range(-1, 2):
            for j in range(-1, 2):
                a, b = cx + i, cy + j
                dist = np.hypot((a + px[b % ny, a % nx] - u * nx) * 1.0, (b + py[b % ny, a % nx] - v * ny) * .8)
                cerca = dist < d1
                d2 = np.where(cerca, d1, np.minimum(d2, dist))
                az = np.where(cerca, tono[b % ny, a % nx], az)
                d1 = np.where(cerca, dist, d1)
        junta = np.clip((d2 - d1) / .12, 0, 1)
        color = (np.array([186, 164, 128]) * (.74 + .34 * az + .10 * medio + .06 * fino)[..., None]
                 + np.stack([az * 0, (az > .7) * -8, (az > .7) * -18], -1))
        color = color * junta[..., None] + np.array([170, 156, 132]) * (1 - junta[..., None])
        alto = junta * .02 + medio * .006
    else:                                                   # blanco
        color = np.array([238, 237, 233]) * (.94 + .04 * grueso + .03 * medio)[..., None]
        alto, brillo = fino * .0006, 60.0
    return color, alto, np.full((n, n), brillo), np.full((n, n), metal)


class Dibujo:
    """Imagen pequena (ventana, puerta...) en metros, origen abajo a la izquierda."""
    def __init__(self, ancho, alto, color):
        self.w, self.h = round(ancho * PPM), round(alto * PPM)
        self.ancho, self.alto = ancho, alto
        self.c = np.ones((self.h, self.w, 3)) * color
        self.a = np.zeros((self.h, self.w))
        self.s = np.full((self.h, self.w), 70.0)

    def r(self, x0, x1, y0, y1, color, alto=0.0, brillo=70):
        z = (slice(max(0, round(y0 * PPM)), round(y1 * PPM)), slice(max(0, round(x0 * PPM)), round(x1 * PPM)))
        self.c[z], self.a[z], self.s[z] = color, alto, brillo

    def cristal(self, x0, x1, y0, y1, cortina=0.0):
        self.r(x0, x1, y0, y1, (40, 52, 60), -.02, 235)
        z = (slice(round(y0 * PPM), round(y1 * PPM)), slice(round(x0 * PPM), round(x1 * PPM)))
        h, w = self.c[z].shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        self.c[z] *= (.75 + .55 * yy / h + .10 * np.sin((xx + yy * .6) / 45))[..., None]
        if cortina:
            tela = (np.abs(xx / w - .5) > .5 - cortina / 2)
            pliegue = .82 + .18 * np.sin(xx / 3.2)
            self.c[z] = np.where(tela[..., None], np.array([150, 146, 136]) * pliegue[..., None], self.c[z])

    def persiana(self, x0, x1, y0, y1, color):
        self.r(x0, x1, y0, y1, color, 0, 60)
        z = (slice(round(y0 * PPM), round(y1 * PPM)), slice(round(x0 * PPM), round(x1 * PPM)))
        f = (np.arange(self.c[z].shape[0]) / PPM / .05) % 1
        self.c[z] *= (.62 + .38 * np.clip(f * 5, 0, 1))[:, None, None]
        self.a[z] = (f * .008)[:, None]



def fotos():
    """Puertas, garajes y contraventanas (nunca cristales: esos van en la rejilla)."""
    def tablones(ancho, alto, color, n, herrajes=False, travesanos=()):
        d = Dibujo(ancho, alto, tuple(c * .45 for c in color))
        p = ancho / n
        for i in range(n):
            k = .86 + .2 * rng.random()
            d.r(i * p + .008, (i + 1) * p - .008, 0, alto, tuple(c * k for c in color), .004)
        for y in travesanos:
            d.r(.03, ancho - .03, y, y + .12, tuple(c * .8 for c in color), .02)
        if herrajes:
            d.r(ancho - .16, ancho - .10, 1.0, 1.16, (60, 56, 50), .02, 160)
        return d

    def persiana_madera(color):
        d = Dibujo(.7, 1.5, color)
        for i in range(24):
            y = .08 + i * .057
            d.r(.07, .63, y, y + .02, tuple(c * .55 for c in color), -.01)
        return d
    def lamas_blancas(ancho, alto, paso, tono=(226, 227, 224), mirillas=False):
        d = Dibujo(ancho, alto, tono)
        for i in range(int(alto / paso)):
            d.r(0, ancho, i * paso, i * paso + paso * .16, tuple(c * .74 for c in tono), -.004)
        if mirillas:
            for i in range(4):
                d.r(ancho / 2 - .62 + i * .33, ancho / 2 - .44 + i * .33, 1.62, 1.98, (58, 64, 70), -.01, 200)
        return d

    def puerta_blanca():
        d = Dibujo(.95, 2.15, (228, 228, 224))
        d.r(.12, .83, .15, .95, (212, 212, 208), -.006)
        d.r(.12, .83, 1.08, 2.0, (212, 212, 208), -.006)
        d.r(.82, .87, .98, 1.12, (150, 150, 150), .02, 200)
        return d
    return {
        "garaje_adosado": lamas_blancas(3.0, 2.25, .15, mirillas=True), "puerta_adosado": puerta_blanca(),
        "persiana_adosado": lamas_blancas(3.0, 2.25, .055),
        "garaje_baja": tablones(2.8, 2.3, (128, 88, 56), 16, travesanos=(.25, 1.1, 1.95)),
        "garaje_media": tablones(4.3, 2.4, (104, 66, 42), 24, travesanos=(.2, 1.1, 2.0)),
        "puerta_baja": tablones(1.05, 2.4, (112, 70, 44), 6, True, (.3, 1.5)),
        "puerta_media": tablones(1.05, 2.5, (86, 52, 34), 6, True, (.2, 1.1, 1.8)),
        "contra_baja": persiana_madera((92, 112, 84)), "contra_media": persiana_madera((112, 72, 48)),
    }


MATERIAL_HECHO, FOTOS_HECHAS = {}, {}


def crear_atlas(tipo, ladrillo="rojizo"):
    color = np.full((ATLAS, ATLAS, 3), 110.0)
    alto, brillo, metal = np.zeros((ATLAS, ATLAS)), np.full((ATLAS, ATLAS), 60.0), np.zeros((ATLAS, ATLAS))
    pendiente = np.full((ATLAS, ATLAS), UTIL / 6.0)
    zonas = {}
    for nombre, (cx, cy) in CASILLAS.items():
        if tipo == "adosado" and nombre == "rustica":
            nombre = "vista_" + ladrillo
        ox, oy = cx * CELDA, cy * CELDA
        z = (slice(oy, oy + CELDA), slice(ox, ox + CELDA))
        if nombre not in MATERIAL_HECHO:
            MATERIAL_HECHO[nombre] = material(nombre)
        c, a, b, m = MATERIAL_HECHO[nombre]
        borde = ((MARGEN, MARGEN), (MARGEN, MARGEN))
        color[z] = np.pad(c, borde + ((0, 0),), mode="wrap")
        alto[z], brillo[z], metal[z] = (np.pad(k, borde, mode="wrap") for k in (a, b, m))
        zonas[nombre.split("_")[0]] = (ox + MARGEN, oy + MARGEN)
    if not FOTOS_HECHAS:
        FOTOS_HECHAS.update(fotos())
    casilla, x, y, fila, g = 0, 16, 16, 0, 8
    for nombre, d in sorted(((n, d) for n, d in FOTOS_HECHAS.items() if n.endswith("_" + tipo)), key=lambda k: -k[1].w):
        if x + d.w + 16 > CELDA:
            x, y, fila = 16, y + fila + 24, 0
        if y + d.h + 16 > CELDA:
            casilla, x, y, fila = casilla + 1, 16, 16, 0
        ox, oy = (k * CELDA for k in CASILLA_FOTOS[casilla])
        z = (slice(oy + y - g, oy + y + d.h + g), slice(ox + x - g, ox + x + d.w + g))
        color[z] = np.pad(d.c, ((g, g), (g, g), (0, 0)), mode="edge")
        alto[z], brillo[z], pendiente[z] = np.pad(d.a, g, mode="edge"), np.pad(d.s, g, mode="edge"), PPM
        zonas[nombre] = (ox + x, oy + y, d.w, d.h, d.ancho, d.alto)
        x, fila = x + d.w + 24, max(fila, d.h)
    # cristales, justo donde el juego enciende la luz; el resto de la franja es marco
    r = REJILLAS[tipo]
    zf = (slice(0, ATLAS // 4), slice(ATLAS // 2, ATLAS))
    color[zf], brillo[zf] = r.get("marco", (74, 50, 36)), 70
    for i, (u0, u1) in enumerate(r["u"]):
        for j, (v0, v1) in enumerate(r["v"]):
            z = (slice(round(v0 * ATLAS), round(v1 * ATLAS)), slice(round(u0 * ATLAS), round(u1 * ATLAS)))
            h, w = z[0].stop - z[0].start, z[1].stop - z[1].start
            yy, xx = np.mgrid[0:h, 0:w]
            vidrio = np.array([46, 58, 66]) * (.8 + .4 * yy / h + .08 * np.sin((xx + yy * .7) / 30))[..., None]
            grupo = 4 if r["por"] == 2 else 2                        # visillo a los lados de cada ventana
            pos = (i % grupo + xx / w) / grupo
            tela = np.array([164, 158, 144]) * (.80 + .16 * np.sin(xx / 5))[..., None]
            vidrio = np.where((np.abs(pos - .5) > .34)[..., None], tela * .8, vidrio)
            color[z], alto[z], brillo[z], metal[z] = vidrio, -.01, 230, 255
    gy, gx = np.gradient(alto)
    nx, ny = np.clip(-gx * pendiente, -1.5, 1.5), np.clip(-gy * pendiente, -1.5, 1.5)
    largo = np.sqrt(nx ** 2 + ny ** 2 + 1)
    normal = np.stack([nx / largo, ny / largo, 1 / largo], -1) * 127.5 + 127.5
    uno = np.full((ATLAS, ATLAS), 255.0)
    mascara = np.stack([metal, uno, uno * 0, brillo], -1)
    mascara = mascara.reshape(ATLAS // 2, 2, ATLAS // 2, 2, 4).mean((1, 3))
    return zonas, {"albedo": color, "normal": normal, "mask": mascara,
                   "tint": np.zeros((64, 64, 3))}           # negro: la ciudad no lo tine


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
LADOS = {"I": "W", "L": "WS", "H": "WE", "U": "WSN", "O": ""}
EJES = {"W": ((-1, 0), (0, -1)), "S": ((0, -1), (1, 0)), "E": ((1, 0), (0, 1)), "N": ((0, 1), (-1, 0))}
ZONAS = {}


def cortar(poli, eje, valor, mayor):
    """Recorta un poligono de vertices (x, y, z, u, v) por un plano eje = valor."""
    s = 1 if mayor else -1
    res = []
    for a, b in zip(poli, poli[1:] + poli[:1]):
        da, db = s * (a[eje] - valor), s * (b[eje] - valor)
        if da >= -1e-7:
            res.append(a)
        if (da > 1e-7 and db < -1e-7) or (da < -1e-7 and db > 1e-7):
            t = da / (da - db)
            res.append(tuple(p + (q - p) * t for p, q in zip(a, b)))
    return res if len(res) > 2 else []


def punto(lado, u, d, z):
    """Punto de una fachada: u hacia la derecha visto desde la calle, d hacia fuera del muro."""
    (nx, ny), (rx, ry) = EJES[lado]
    return (nx * (MEDIA + d) + rx * u, ny * (MEDIA + d) + ry * u, z)


class Malla:
    def __init__(self):
        self.v, self.f, self.uv = [], [], []

    def _cara(self, pts, uvs):
        n = len(self.v)
        self.v += pts
        self.f.append(tuple(range(n, n + len(pts))))
        self.uv += uvs

    def poli(self, pts, uvm, mat):
        """Poligono con un material: uvm en metros; se parte en las repeticiones de 6 m."""
        poli = [tuple(p) + tuple(t) for p, t in zip(pts, uvm)]
        us, vs = [p[3] for p in poli], [p[4] for p in poli]
        ox, oy = ZONAS[mat]
        for i in range(math.floor(min(us) / 6 + 1e-6), math.ceil(max(us) / 6 - 1e-6) or 1):
            for j in range(math.floor(min(vs) / 6 + 1e-6), math.ceil(max(vs) / 6 - 1e-6) or 1):
                q = poli
                for eje, k in ((3, i), (4, j)):
                    q = cortar(q, eje, k * 6, True) if q else q
                    q = cortar(q, eje, k * 6 + 6, False) if q else q
                if q:
                    self._cara([p[:3] for p in q], [((ox + (p[3] / 6 - i) * UTIL) / ATLAS,
                                                     (oy + (p[4] / 6 - j) * UTIL) / ATLAS) for p in q])

    def muro(self, lado, u0, u1, z0, z1, mat, d=0.0):
        if u1 - u0 > 1e-4 and z1 - z0 > 1e-4:
            e = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]
            self.poli([punto(lado, u, d, z) for u, z in e], [(u + 3, z) for u, z in e], mat)

    def foto(self, lado, u0, u1, z0, z1, d, nombre):
        x, y, w, h = ZONAS[nombre][:4]
        self._cara([punto(lado, u0, d, z0), punto(lado, u1, d, z0), punto(lado, u1, d, z1), punto(lado, u0, d, z1)],
                   [(a / ATLAS, b / ATLAS) for a, b in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))])

    def cristales(self, lado, u0, z0, cols, filas, d, semilla=0):
        """Ventana hecha con cristales enteros de la rejilla (cols x filas de 75 cm): asi se enciende de noche."""
        r = ZONAS["rejilla"]
        por, paso = r["por"], CRISTAL / r["por"]
        lim = {}
        for eje in "uv":                                             # cortes por el centro de cada marco
            p = r[eje]
            m = (p[1][0] - p[0][1]) / 2
            lim[eje] = [p[0][0] - m] + [(a[1] + b[0]) / 2 for a, b in zip(p, p[1:])] + [p[-1][1] + m]
        nu, nv = cols * por, filas * por
        for a in range(0, nu, 4):
            na = min(4, nu - a)
            i = semilla % (len(r["u"]) // na) * na
            for b in range(0, nv, len(r["v"])):
                nb = min(len(r["v"]), nv - b)
                x0, x1, y0, y1 = u0 + a * paso, u0 + (a + na) * paso, z0 + b * paso, z0 + (b + nb) * paso
                p0, p1, q0, q1 = lim["u"][i], lim["u"][i + na], lim["v"][0], lim["v"][nb]
                self._cara([punto(lado, x0, d, y0), punto(lado, x1, d, y0), punto(lado, x1, d, y1), punto(lado, x0, d, y1)],
                           [(p0, q0), (p1, q0), (p1, q1), (p0, q1)])

    def cristales_plano(self, a, b, z0, cols, filas, semilla=0):
        """Como cristales(), entre dos puntos (x, y) de planta, de izquierda a derecha vistos desde fuera."""
        n0 = len(self.v)
        self.cristales("S", 0, z0, cols, filas, 0, semilla)
        w = cols * CRISTAL
        for k in range(n0, len(self.v)):
            x, _, z = self.v[k]
            self.v[k] = (a[0] + (b[0] - a[0]) * x / w, a[1] + (b[1] - a[1]) * x / w, z)

    def recorte_foto(self, lado, u0, u1, z0, z1, d, nombre):
        """Parte superior izquierda de una foto, a escala real."""
        x, y, w, h, an, al = ZONAS[nombre]
        a, b = x + w * min(1, (u1 - u0) / an), y + h * (1 - min(1, (z1 - z0) / al))
        self._cara([punto(lado, u0, d, z0), punto(lado, u1, d, z0), punto(lado, u1, d, z1), punto(lado, u0, d, z1)],
                   [(p / ATLAS, q / ATLAS) for p, q in ((x, b), (a, b), (a, y + h), (x, y + h))])

    def cinta(self, lado, planta, z0, z1, mat, z0i=None, planta_i=None):
        """Banda vertical que sigue una planta [(u, d)...]; con planta_i, inclinada desde esa otra en z0."""
        largo = 0
        abajo = planta_i or planta
        for (a, b), (c, e), (ai, bi), (ci, ei) in zip(planta, planta[1:], abajo, abajo[1:]):
            t = math.hypot(c - a, e - b)
            self.poli([punto(lado, ai, bi, z0), punto(lado, ci, ei, z0), punto(lado, c, e, z1), punto(lado, a, b, z1)],
                      [(largo, z0), (largo + t, z0), (largo + t, z1), (largo, z1)], mat)
            largo += t

    def tapa(self, lado, planta, z, mat, arriba=True):
        q = planta if arriba else planta[::-1]
        self.poli([punto(lado, u, d, z) for u, d in q], [(u + 3, d) for u, d in q], mat)

    def caja(self, lado, u0, u1, z0, z1, d0, d1, mat, caras="ftbld", caida=0.0):
        """Caja pegada a la fachada. f frente, t arriba, b abajo, l y d costados."""
        P = lambda u, d, z: punto(lado, u, d, z)
        zt, zb = z1 - caida, z0 + caida
        if "f" in caras:
            self.poli([P(u0, d1, zb), P(u1, d1, zb), P(u1, d1, zt), P(u0, d1, zt)],
                      [(u0 + 3, zb), (u1 + 3, zb), (u1 + 3, zt), (u0 + 3, zt)], mat)
        if "t" in caras:
            self.poli([P(u0, d1, zt), P(u1, d1, zt), P(u1, d0, z1), P(u0, d0, z1)],
                      [(u0 + 3, 0), (u1 + 3, 0), (u1 + 3, d1 - d0), (u0 + 3, d1 - d0)], mat)
        if "b" in caras:
            self.poli([P(u0, d0, z0), P(u1, d0, z0), P(u1, d1, zb), P(u0, d1, zb)],
                      [(u0 + 3, 0), (u1 + 3, 0), (u1 + 3, d1 - d0), (u0 + 3, d1 - d0)], mat)
        if "l" in caras:
            self.poli([P(u0, d0, z0), P(u0, d1, zb), P(u0, d1, zt), P(u0, d0, z1)],
                      [(0, z0), (d1 - d0, zb), (d1 - d0, zt), (0, z1)], mat)
        if "d" in caras:
            self.poli([P(u1, d1, zb), P(u1, d0, z0), P(u1, d0, z1), P(u1, d1, zt)],
                      [(0, zb), (d1 - d0, z0), (d1 - d0, z1), (0, zt)], mat)

    def hueco(self, lado, u0, u1, z0, z1, fondo, mat):
        """Caras interiores de un hueco (jambas, dintel y umbral)."""
        P = lambda u, d, z: punto(lado, u, d, z)
        for q, a in (([P(u0, 0, z0), P(u0, -fondo, z0), P(u0, -fondo, z1), P(u0, 0, z1)], z1 - z0),
                     ([P(u1, -fondo, z0), P(u1, 0, z0), P(u1, 0, z1), P(u1, -fondo, z1)], z1 - z0),
                     ([P(u0, -fondo, z1), P(u1, -fondo, z1), P(u1, 0, z1), P(u0, 0, z1)], None),
                     ([P(u0, 0, z0), P(u1, 0, z0), P(u1, -fondo, z0), P(u0, -fondo, z0)], None)):
            t = [(0, 0), (fondo, 0), (fondo, a), (0, a)] if a else [(0, 0), (u1 - u0, 0), (u1 - u0, fondo), (0, fondo)]
            self.poli(q, t, mat)

    def objeto(self, nombre, origen=(0, 0, 0)):
        me = bpy.data.meshes.new(nombre)
        me.from_pydata([tuple(a - b for a, b in zip(p, origen)) for p in self.v], [], self.f)
        capa = me.uv_layers.new(name="UVMap")
        capa.data.foreach_set("uv", [c for par in self.uv for c in par])
        me.update()
        return bpy.data.objects.new(nombre, me)


class Hueco:
    """Abertura en un muro. z relativo al suelo de su planta. flecha > 0: arco en la parte alta."""
    def __init__(self, u0, z0, ancho, alto, clase, fondo=.20, flecha=0.0, **extra):
        self.u0, self.u1, self.z0, self.z1 = u0, u0 + ancho, z0, z0 + alto
        self.clase, self.fondo, self.flecha, self.extra = clase, fondo, flecha, extra

    def curva(self, n=6):
        """Puntos (u, z) del borde superior, de izquierda a derecha."""
        if not self.flecha:
            return [(self.u0, self.z1), (self.u1, self.z1)]
        a, f = (self.u1 - self.u0) / 2, self.flecha
        r = (a * a + f * f) / (2 * f)
        ang = math.asin(min(1, a / r)) if f <= a else math.pi / 2
        c = (self.u0 + self.u1) / 2
        return [(c + r * math.sin(t), self.z1 - r + r * math.cos(t))
                for t in (-ang + 2 * ang * i / n for i in range(n + 1))]


def ventana(c, z0, cols, filas, sem=0, arco=False, marco=True, contra=False):
    w = cols * CRISTAL
    return Hueco(c - w / 2, z0, w, filas * CRISTAL, "ventana", .20,
                 min(w / 2, .45 if cols < 4 else .5) if arco else 0, cols=cols, filas=filas, sem=sem, marco=marco, contra=contra)


class Pieza:
    def __init__(self, tipo):
        self.tipo = tipo
        self.cerca, self.lejos, self.cristal = Malla(), Malla(), Malla()
        self.puerta, self.bisagra, self.anclas = None, None, []
        self.remate = {"baja": "ladrillo", "adosado": "blanco"}.get(tipo, "piedra")

    def planta(self, lado, piso, mat, huecos, techo=None):
        z = piso * PLANTA
        zt = z + PLANTA if techo is None else techo
        m = self.cerca
        self.lejos.muro(lado, -3, 3, z, zt, mat)
        u = -3.0
        for h in sorted(huecos, key=lambda k: k.u0):
            m.muro(lado, u, h.u0, z, zt, mat)
            m.muro(lado, h.u0, h.u1, z, z + h.z0, mat)
            borde = [(a, z + b) for a, b in h.curva()]
            for (a0, b0), (a1, b1) in zip(borde, borde[1:]):         # muro sobre el hueco y su intrados
                e = [(a0, b0), (a1, b1), (a1, zt), (a0, zt)]
                m.poli([punto(lado, a, 0, b) for a, b in e], [(a + 3, b) for a, b in e], mat)
                m.poli([punto(lado, a0, -h.fondo, b0), punto(lado, a1, -h.fondo, b1), punto(lado, a1, 0, b1), punto(lado, a0, 0, b0)],
                       [(a0 + 3, 0), (a1 + 3, 0), (a1 + 3, h.fondo), (a0 + 3, h.fondo)], mat)
            lz = borde[0][1]
            for q in ([punto(lado, h.u0, 0, z + h.z0), punto(lado, h.u0, -h.fondo, z + h.z0), punto(lado, h.u0, -h.fondo, lz), punto(lado, h.u0, 0, lz)],
                      [punto(lado, h.u1, -h.fondo, z + h.z0), punto(lado, h.u1, 0, z + h.z0), punto(lado, h.u1, 0, lz), punto(lado, h.u1, -h.fondo, lz)]):
                m.poli(q, [(0, z + h.z0), (h.fondo, z + h.z0), (h.fondo, lz), (0, lz)], mat)
            m.poli([punto(lado, h.u0, 0, z + h.z0), punto(lado, h.u1, 0, z + h.z0), punto(lado, h.u1, -h.fondo, z + h.z0), punto(lado, h.u0, -h.fondo, z + h.z0)],
                   [(0, 0), (h.u1 - h.u0, 0), (h.u1 - h.u0, h.fondo), (0, h.fondo)], "ladrillo" if h.clase == "logia" else self.remate)
            self.rellenar(lado, h, z, mat)
            if h.extra.get("marco", True):
                self.moldura(lado, h, z)
            u = h.u1
        m.muro(lado, u, 3, z, zt, mat)

    def rellenar(self, lado, h, z, mat):
        m, e = self.cerca, h.extra
        if h.clase == "ventana":
            m.cristales(lado, h.u0, z + h.z0, e["cols"], e["filas"], -h.fondo, e["sem"])
            self.lejos.cristales(lado, h.u0, z + h.z0, e["cols"], e["filas"], .01, e["sem"])
            if e.get("persiana"):
                b = z + h.z1 - (h.z1 - h.z0) * e["persiana"]
                m.recorte_foto(lado, h.u0, h.u1, b, z + h.z1, -h.fondo + .04, "persiana_adosado")
                self.lejos.recorte_foto(lado, h.u0, h.u1, b, z + h.z1, .02, "persiana_adosado")
            if h.z0 > .4:
                m.caja(lado, h.u0 - .1, h.u1 + .1, z + h.z0 - .09, z + h.z0, 0, .10, self.remate, "ftbld")
            if e["contra"]:
                alto = h.z1 - h.z0
                for a in (h.u0 - .82, h.u1 + .12):
                    m.foto(lado, a, a + .7, z + h.z0, z + h.z0 + alto, .05, "contra_" + self.tipo)
                    m.caja(lado, a, a + .7, z + h.z0, z + h.z0 + alto, 0, .05, "madera", "tld")
                    self.lejos.foto(lado, a, a + .7, z + h.z0, z + h.z0 + alto, .01, "contra_" + self.tipo)
        elif h.clase == "garaje":
            m.foto(lado, h.u0, h.u1, z, z + h.z1, -h.fondo, "garaje_" + self.tipo)
            self.lejos.foto(lado, h.u0, h.u1, z, z + h.z1, .01, "garaje_" + self.tipo)
        elif h.clase == "puerta":
            foto = "puerta_" + self.tipo
            self.lejos.foto(lado, h.u0, h.u1, z, z + h.z1, .01, foto)
            m.muro(lado, h.u0, h.u1, z, z + h.z1, "metal", -h.fondo)  # fondo oscuro del recibidor
            d = -.22
            self.puerta = Malla()
            self.puerta.foto(lado, h.u0, h.u1, z, z + h.z1, d, foto)
            x, y, w, al = ZONAS[foto][:4]
            q = [punto(lado, a, d - .05, b) for a, b in ((h.u1, z), (h.u0, z), (h.u0, z + h.z1), (h.u1, z + h.z1))]
            self.puerta._cara(q, [(a / ATLAS, b / ATLAS) for a, b in ((x + w, y), (x, y), (x, y + al), (x + w, y + al))])
            self.puerta.caja(lado, h.u0, h.u1, z, z + h.z1, d - .05, d, "madera", "ld")
            self.bisagra = punto(lado, h.u0, d, z)                   # gira a izquierdas, hacia dentro
        elif h.clase == "porche":                                    # garaje y puerta retranqueados
            f, zt = -h.fondo, z + h.z1
            gu0, gu1, pu0, pu1 = -2.55, .45, 1.2, 2.15
            for a, b in ((h.u0, gu0), (gu1, pu0), (pu1, h.u1)):
                m.muro(lado, a, b, z, zt, "revoco", f)
            m.muro(lado, gu0, gu1, z + 2.25, zt, "revoco", f)
            m.muro(lado, pu0, pu1, z + 2.15, zt, "revoco", f)
            m.foto(lado, gu0, gu1, z, z + 2.25, f - .06, "garaje_adosado")
            self.lejos.muro(lado, h.u0, h.u1, z, zt, "revoco", .01)
            self.lejos.foto(lado, gu0, gu1, z, z + 2.25, .02, "garaje_adosado")
            self.lejos.foto(lado, pu0, pu1, z, z + 2.15, .02, "puerta_adosado")
            P = lambda u, d, zz: punto(lado, u, d, zz)
            fin = f - 1.1                                            # recibidor oscuro tras la puerta
            m.muro(lado, pu0, pu1, z, z + 2.15, "metal", fin)
            for q in ([P(pu0, f, z), P(pu0, fin, z), P(pu0, fin, z + 2.15), P(pu0, f, z + 2.15)],
                      [P(pu1, fin, z), P(pu1, f, z), P(pu1, f, z + 2.15), P(pu1, fin, z + 2.15)],
                      [P(pu0, fin, z + 2.15), P(pu1, fin, z + 2.15), P(pu1, f, z + 2.15), P(pu0, f, z + 2.15)],
                      [P(pu0, f, z), P(pu1, f, z), P(pu1, fin, z), P(pu0, fin, z)]):
                m.poli(q, [(0, 0), (1, 0), (1, 1), (0, 1)], "metal")
            d = f - .03
            self.puerta = Malla()
            self.puerta.foto(lado, pu0, pu1, z, z + 2.15, d, "puerta_adosado")
            x, y, w, al = ZONAS["puerta_adosado"][:4]
            self.puerta._cara([P(a, d - .05, b) for a, b in ((pu1, z), (pu0, z), (pu0, z + 2.15), (pu1, z + 2.15))],
                              [(a / ATLAS, b / ATLAS) for a, b in ((x + w, y), (x, y), (x, y + al), (x + w, y + al))])
            self.puerta.caja(lado, pu0, pu1, z, z + 2.15, d - .05, d, "blanco", "ld")
            self.bisagra = P(pu0, d, z)
        elif h.clase == "logia":
            m.muro(lado, h.u0, h.u1, z + h.z0, z + h.z1, mat, -h.fondo)
            c, z0 = (h.u0 + h.u1) / 2, z + h.z0
            m.cristales(lado, c - .75, z0, 2, 3, -h.fondo + .02, e["sem"])
            self.lejos.muro(lado, h.u0, h.u1, z0, z + h.z1, "metal", .01)
            self.lejos.cristales(lado, c - .75, z0, 2, 3, .02, e["sem"])
            barandilla(m, lado, h.u0 + .01, h.u1 - .01, -.06, z0, .16)

    def moldura(self, lado, h, z):
        """Marco: dovelas en los arcos, dintel recto en los demas."""
        m, a, s = self.cerca, .20, .035
        borde = h.curva()
        if h.flecha:
            c = (h.u0 + h.u1) / 2
            ext = [(c + (u - c) * (1 + 2 * a / (h.u1 - h.u0)), b + a) if 0 < i < len(borde) - 1 else (u + (a if i else -a), b)
                   for i, (u, b) in enumerate(borde)]
            for i in range(len(borde) - 1):
                e = [borde[i], borde[i + 1], ext[i + 1], ext[i]]
                m.poli([punto(lado, u, s, z + b) for u, b in e], [(i * .25, 0), (i * .25 + .25, 0), (i * .25 + .25, a), (i * .25, a)], self.remate)
                m.poli([punto(lado, ext[i][0], s, z + ext[i][1]), punto(lado, ext[i + 1][0], s, z + ext[i + 1][1]),
                        punto(lado, ext[i + 1][0], 0, z + ext[i + 1][1]), punto(lado, ext[i][0], 0, z + ext[i][1])],
                       [(0, 0), (.3, 0), (.3, s), (0, s)], self.remate)
        else:
            m.caja(lado, h.u0 - a, h.u1 + a, z + h.z1, z + h.z1 + a, 0, s, self.remate)
        if not h.extra.get("contra") and h.clase != "logia":
            for u0, u1, c in ((h.u0 - a, h.u0, "l"), (h.u1, h.u1 + a, "d")):
                m.caja(lado, u0, u1, z + h.z0, z + borde[0][1], 0, s, self.remate, "f" + c)

    def ancla(self, tipo, tam, lado, u, d, z):
        giro = {"S": 0, "E": 90, "N": 180, "W": 270}[lado]
        self.anclas.append((f"SG_{tipo}_{tam}", punto(lado, u, d, z), giro))


def barandilla(m, lado, u0, u1, d, z, paso=.14):
    m.caja(lado, u0, u1, z + .94, z + .98, d - .04, d, "metal", "ft")
    m.caja(lado, u0, u1, z + .08, z + .11, d - .02, d, "metal", "f")
    n = round((u1 - u0) / paso)
    for i in range(n + 1):
        u = u0 + .01 + i * (u1 - u0 - .02) / n
        m.muro(lado, u - .009, u + .009, z + .11, z + .94, "metal", d - .01)


def balcon(p, lado, c, medio, vuelo, z):
    m = p.cerca
    m.caja(lado, c - medio, c + medio, z - .08, z + .08, 0, vuelo, p.remate)
    p.lejos.caja(lado, c - medio, c + medio, z - .08, z + .08, 0, vuelo, p.remate, "ft")
    d, a, b = vuelo - .04, c - medio + .03, c + medio - .03
    barandilla(m, lado, a, b, d, z + .08)
    for cara, u in (("l", a), ("d", b)):
        for z0, z1 in ((.94, .98), (.08, .11)):
            m.caja(lado, u, u, z + .08 + z0, z + .08 + z1, 0, d, "metal", cara)
        for i in range(1, 5):
            m.caja(lado, u, u, z + .19, z + 1.02, i * d / 5 - .009, i * d / 5 + .009, "metal", cara)
    if vuelo > .6:
        p.ancla("Balcony", 1, lado, c + medio - .5, vuelo / 2, z + .085)


def tejadillo(p, lado, u0, u1, z, vuelo=.55):
    """Visera de teja sobre puertas y garaje."""
    P = lambda u, d, zz: punto(lado, u, d, zz)
    h = .32
    for m in (p.cerca, p.lejos):
        m.poli([P(u0, vuelo, z), P(u1, vuelo, z), P(u1, 0, z + h), P(u0, 0, z + h)],
               [(u0 + 3, 0), (u1 + 3, 0), (u1 + 3, .64), (u0 + 3, .64)], "teja")
        m.muro(lado, u0, u1, z - .09, z, "madera", vuelo)
    m = p.cerca
    m.poli([P(u0, 0, z - .09), P(u1, 0, z - .09), P(u1, vuelo, z - .09), P(u0, vuelo, z - .09)],
           [(0, 0), (u1 - u0, 0), (u1 - u0, vuelo), (0, vuelo)], "madera")
    m.poli([P(u0, 0, z - .09), P(u0, vuelo, z - .09), P(u0, vuelo, z), P(u0, 0, z + h)], [(0, 0), (vuelo, 0), (vuelo, .09), (0, .4)], "madera")
    m.poli([P(u1, vuelo, z - .09), P(u1, 0, z - .09), P(u1, 0, z + h), P(u1, vuelo, z)], [(0, 0), (vuelo, 0), (vuelo, .4), (0, .09)], "madera")
    for u in (u0 + .12, u1 - .12):                                  # tornapuntas
        m.caja(lado, u - .05, u + .05, z - .42, z - .09, 0, .12, "madera", "fbld")


# ------------------------------------------------------------------ cubiertas
def distancia(lado, x, y):
    (nx, ny), _ = EJES[lado]
    return MEDIA - (nx * x + ny * y)


def plana(p, H, bajo, abiertos, mat, alto=.38):
    """Cubierta plana de grava con murete bajo: rincones y centro de las casas grandes."""
    g = .22
    for m in (p.cerca, p.lejos):
        m.poli([(-3, -3, H), (3, -3, H), (3, 3, H), (-3, 3, H)], [(0, 0), (6, 0), (6, 6), (0, 6)], "grava")
        for s in abiertos or "WSEN":
            v = .05 if abiertos else 0                               # la albardilla solo vuela hacia la calle
            e = [(-3 - (v if t in abiertos else 0)) * k for t, k in
                 (({"W": "N", "S": "W", "E": "S", "N": "E"}[s], 1), ({"W": "S", "S": "E", "E": "N", "N": "W"}[s], -1))]
            z = H + alto
            m.muro(s, -3, 3, H, z, mat)
            m.poli([punto(s, u, -g, h) for u, h in ((3, H), (-3, H), (-3, z), (3, z))], [(0, 0), (6, 0), (6, alto), (0, alto)], mat)
            for u, k in ((-3, 1), (3, -1)):
                m.poli([punto(s, u, d, h) for d, h in ((-g, H), (0, H), (0, z), (-g, z))][::k], [(0, 0), (g, 0), (g, alto), (0, alto)][::k], mat)
            m.caja(s, e[0], e[1], z, z + .07, -g - .05, v, p.remate, "ftbld")
            m.poli([punto(s, u, -g - .05, h) for u, h in ((3, z), (-3, z), (-3, z + .07), (3, z + .07))], [(0, 0), (6, 0), (6, .07), (0, .07)], p.remate)
        for s in "WSEN":
            if s not in abiertos:
                m.muro(s, -3, 3, bajo, H, mat)


def cubierta(p, H, bajo, faldones, abiertos, mat, plano=True, PEND=.5, tope=3.0, ALERO=.38, canto="madera", canes=True, cruz=False):
    """Tejado sobre una altura H. faldones: lados hacia los que cae el agua.
    Lados abiertos: alero (o hastial si el agua no cae hacia ellos). Lados interiores: muro desde
    'bajo' hasta el perfil del tejado, que solo se ve si la pieza vecina es mas baja.
    cruz (piezas I y L): el agua del lado W sigue de largo y un hastial se cruza con ella, de modo que
    los bordes interiores tienen el mismo perfil que los de las piezas vecinas."""
    aleros = set(abiertos) | (set(faldones) - set(abiertos) if len(faldones) == 4 else set())
    ext = {s: (ALERO if s in aleros else 0) for s in "WSEN"}
    marco = [(-3 - ext["W"], -3 - ext["S"]), (3 + ext["E"], -3 - ext["S"]), (3 + ext["E"], 3 + ext["N"]), (-3 - ext["W"], 3 + ext["N"])]

    def recorte(cond):
        q = [c + (0, 0, 0) for c in marco]
        for a, b, c in cond:
            q = [(x, y, 0, a * x + b * y + c, 0) for x, y, *_ in q]
            q = cortar(q, 3, 0, True)
            if not q:
                return []
        return [(x, y) for x, y, *_ in q]
    largo = math.hypot(1, PEND)

    def antes(s, t):                                                 # donde el lado s queda mas cerca que el t
        return (EJES[s][0][0] - EJES[t][0][0], EJES[s][0][1] - EJES[t][0][1], 0)
    if cruz:
        sur = [antes("W", "S")] if "S" in abiertos else []
        aguas = [("N", [antes("N", "S"), antes("W", "N")]), ("W", [(-1, 0, tope - 3), antes("N", "S"), antes("N", "W")] + sur)]
        aguas += [("S", [antes("N", "S"), antes("S", "W"), (0, -1, tope - 3)])] if sur else []
        aguas += ([("S", [antes("S", "N")])] if "S" in abiertos else
                  [("S", [antes("S", "N"), antes("W", "S")]), ("W", [(-1, 0, tope - 3), antes("S", "N"), antes("S", "W")])])
        llano = [(1, 0, 3 - tope)] + ([antes("N", "S")] if "S" in abiertos else [])
    else:
        aguas = [(s, [(*EJES[s][0], tope - 3)] + [antes(s, t) for t in faldones if t != s]) for s in faldones]
        llano = [(-EJES[t][0][0], -EJES[t][0][1], 3 - tope) for t in faldones]
    for m in (p.cerca, p.lejos):
        for s, cond in aguas:
            (nx, ny), (rx, ry) = EJES[s]
            q = recorte(cond)
            if q:
                m.poli([(x, y, H + PEND * distancia(s, x, y)) for x, y in q],
                       [(rx * x + ry * y + 3, distancia(s, x, y) * largo) for x, y in q], "teja")
        q = recorte(llano)
        if q and len({round(x, 3) for x, _ in q}) > 1 and len({round(y, 3) for _, y in q}) > 1:
            m.poli([(x, y, H + PEND * tope) for x, y in q], [(x + 3, y + 3) for x, y in q], "teja" if plano else "grava")

    def alto(x, y):
        if cruz:
            principal = min([tope] + [distancia(t, x, y) for t in abiertos])
            return H + PEND * max(principal, min(distancia("S", x, y), distancia("N", x, y)))
        return H + PEND * min([tope] + [distancia(t, x, y) for t in faldones])
    for s in "WSEN":
        izq = {"W": "N", "S": "W", "E": "S", "N": "E"}[s]
        der = {"W": "S", "S": "E", "E": "N", "N": "W"}[s]
        a, b = ext[izq], ext[der]
        if s in aleros and s in faldones and not (cruz and s == "W"):  # alero con canecillos
            z1 = H - PEND * ALERO
            for m in (p.cerca, p.lejos):
                m.muro(s, -3 - a, 3 + b, z1 - .10, z1, canto, ALERO)
            p.cerca.poli([punto(s, -3, 0, z1 - .1), punto(s, 3, 0, z1 - .1), punto(s, 3 + b, ALERO, z1 - .1), punto(s, -3 - a, ALERO, z1 - .1)],
                         [(0, 0), (6, 0), (6 + b, ALERO), (-a, ALERO)], canto)
            if s in abiertos and canes:
                for i in range(6):
                    u = -2.5 + i
                    p.cerca.caja(s, u - .05, u + .05, z1 - .24, z1 - .10, 0, ALERO - .08, "madera", "fbld")
        elif s in aleros:                                            # hastial: muro en punta y borde de teja
            def perf(u):
                return alto(*punto(s, u, 0, 0)[:2])
            c = [(-3, H), (3, H)]
            for u in (3, 0, -3):
                if math.dist(c[-1], (u, perf(u))) > 1e-4 and math.dist(c[0], (u, perf(u))) > 1e-4:
                    c.append((u, perf(u)))
            for m in (p.cerca, p.lejos):
                m.poli([punto(s, u, 0, z) for u, z in c], [(u + 3, z) for u, z in c], mat)
            pts = [(u, perf(u)) for u in (-3 - a, 0, 3 + b)]
            for (u0, z0), (u1, z1) in zip(pts, pts[1:]):
                for m in (p.cerca, p.lejos):
                    m.poli([punto(s, u0, ALERO, z0 - .14), punto(s, u1, ALERO, z1 - .14), punto(s, u1, ALERO, z1), punto(s, u0, ALERO, z0)],
                           [(u0 + 3, 0), (u1 + 3, 0), (u1 + 3, .14), (u0 + 3, .14)], canto)
                p.cerca.poli([punto(s, u0, 0, z0 - .14), punto(s, u1, 0, z1 - .14), punto(s, u1, ALERO, z1 - .14), punto(s, u0, ALERO, z0 - .14)],
                             [(u0 + 3, 0), (u1 + 3, 0), (u1 + 3, ALERO), (u0 + 3, ALERO)], canto)
        if s not in abiertos:                                        # medianera, del mismo material que el muro
            perfil = [(3, H), (3, alto(*punto(s, 3, 0, 0)[:2])), (0, alto(*punto(s, 0, 0, 0)[:2])), (-3, alto(*punto(s, -3, 0, 0)[:2])), (-3, H)]
            tri = [q for k, q in enumerate(perfil) if math.dist(q, perfil[k - 1]) > 1e-4]
            for m in (p.cerca, p.lejos):
                m.muro(s, -3, 3, bajo, H, mat)
                if len(tri) > 2 and max(z for _, z in tri) > H + .01:
                    m.poli([punto(s, u, 0, z) for u, z in tri], [(u + 3, z) for u, z in tri], mat)
            if H - bajo > 2.5:                                       # ventanita sobre el tejado vecino
                for m in (p.cerca, p.lejos):
                    m.cristales(s, -.375, H - 1.05, 1, 1, .01, 1)
                p.cerca.caja(s, -.5, .5, H - 1.15, H - 1.05, 0, .08, p.remate)


def chimenea(p, H, x, y, mat, alto=2.25):
    base, z1 = H - .2, H + alto
    for m in (p.cerca, p.lejos):
        for s, u, d in (("W", -y, -x - 3), ("E", y, x - 3), ("S", x, -y - 3), ("N", -x, y - 3)):
            m.muro(s, u - .3, u + .3, base, z1, mat, d + .3)
            m.poli([punto(s, u - .4, d + .4, z1 + .04), punto(s, u + .4, d + .4, z1 + .04), punto(s, u, d, z1 + .34)],
                   [(0, 0), (.8, 0), (.4, .5)], "teja")
            if m is p.cerca:
                m.muro(s, u - .4, u + .4, z1 - .04, z1 + .04, p.remate, d + .4)
                m.muro(s, u - .14, u + .14, z1 - .36, z1 - .12, "metal", d + .305)


# ------------------------------------------------------------------ casa baja (LC)
def casa_baja(p, sub, forma, abiertos, calle):
    """Dos plantas, con cuerpos bajos de una: blanca, zocalo rustico y arcos de ladrillo."""
    if forma == "O":
        plana(p, 6 + 6 * .36 - .28, 2.6, "", "blanco", .30)
        return
    una = sub == 2
    H = 3.0 if una else 6.0
    for i, lado in enumerate(abiertos):
        k = (sub + i * (1 if forma == "L" else 2)) % 4
        sem = sub * 5 + i * 3
        if lado == calle:
            abajo = [Hueco(-2.75, 0, 2.8, 2.3, "garaje", .22, .35), ventana(.92, 1.35, 1, 1, sem),
                     Hueco(1.72, 0, 1.05, 2.4, "puerta", 1.1, .45)]
            arriba = [ventana(0, .10, 2, 3, sem + 1, True)] if sub == 4 else [ventana(-1.5, .85, 2, 2, sem + 1), ventana(1.5, .85, 2, 2, sem + 2)]
        else:
            abajo = [[ventana(-1.4, .95, 2, 2, sem, contra=True), ventana(1.6, .95, 1, 2, sem + 1, True)],
                     [ventana(0, .95, 2, 2, sem, True, contra=True)],
                     [ventana(-1.5, .95, 1, 2, sem, True), ventana(1.2, .1, 2, 3, sem + 1, True)],
                     [ventana(-1.5, .95, 1, 2, sem, True), ventana(1.5, .95, 1, 2, sem + 1, True)]][k]
            arriba = [[ventana(-1.4, .95, 1, 2, sem + 2, True), ventana(1.4, .95, 1, 2, sem + 3, True)],
                      [ventana(0, .10, 2, 3, sem + 2, True)],
                      [ventana(-1.4, .95, 2, 2, sem + 2, contra=True), ventana(1.7, 1.2, 1, 1, sem + 3)],
                      [ventana(.0, .95, 2, 2, sem + 2, contra=True)]][k]
        p.planta(lado, 0, "blanco", abajo)
        zocalos = [(-3, 3)] if lado != calle else [(.05 + .2, 1.52)]
        cortes = sorted((h.u0 - .2, h.u1 + .2) for h in abajo if h.z0 < .8) if lado != calle else []
        for a, b in zocalos:                                         # zocalo de mamposteria
            for c0, c1 in cortes:
                p.cerca.caja(lado, a, c0, 0, .8, 0, .06, "rustica", "ftd")
                a = c1
            p.cerca.caja(lado, a, b, 0, .8, 0, .06, "rustica", "ftld" if lado == calle else "ftl" if cortes else "ft")
            p.lejos.muro(lado, -3, 3, 0, .8, "rustica", .012) if lado != calle else None
        if not una:
            p.planta(lado, 1, "blanco", arriba)
            if lado == calle and sub == 4:
                balcon(p, lado, 0, 1.3, .75, 3.0)
            elif lado != calle and k == 1:
                balcon(p, lado, 0, 1.1, .45, 3.0)
            elif lado == calle or k == 3:
                tejadillo(p, lado, -2.4, 2.4 if lado == calle else 2.2, 2.92 if lado == calle else 2.86)
    if una:
        cubierta(p, H, 2.6, "SN" if forma == "U" else abiertos, abiertos, "blanco", tope=6.0)
    else:                                                            # dos aguas; en 1 y 4, con hastial cruzado
        cubierta(p, H, 2.6, "SN" if forma == "U" else abiertos, abiertos, "blanco", PEND=.36, tope=6.0,
                 cruz=sub in (1, 4) and forma in "IL")
    if sub in (0, 5):
        chimenea(p, H, 1.4, .9, "blanco", 2.9)


# ------------------------------------------------------------------ casa media (MC)
def casa_media(p, sub, forma, abiertos, calle):
    """Tres plantas, con cuerpos de dos: planta baja de piedra, revoco y galeria de arcos."""
    if forma == "O":
        plana(p, 9 + 6 * .36 - .28, 5.6, "", "revoco", .30)
        return
    dos = sub == 2 and forma != "H"                                  # cuerpos bajos, con teja hasta el muro alto
    pisos = 2 if dos else 3
    H = pisos * PLANTA
    for i, lado in enumerate(abiertos):
        k = (sub + i * (1 if forma == "L" else 2)) % 4
        sem = sub * 7 + i * 3
        if lado == calle:
            plantas = [[Hueco(-2.75, 0, 4.2, 2.4, "garaje", .25, .30), Hueco(1.78, 0, 1.05, 2.5, "puerta", 1.1, .50)],
                       [ventana(-1.35, .10, 2, 3, sem, True), ventana(1.35, .10, 2, 3, sem + 1, True)],
                       [ventana(c, .95, 1, 2, sem + 2, True) for c in (-1.15, 0, 1.15)]]
        else:
            plantas = [[[ventana(-1.4, .85, 2, 2, sem), ventana(1.4, .85, 2, 2, sem + 1)],
                        [ventana(0, .10, 4, 3, sem, True)],
                        [ventana(-1.4, .10, 2, 3, sem, True), ventana(1.4, .10, 2, 3, sem + 1, True)],
                        [ventana(0, .85, 2, 2, sem, True, contra=True)]][k],
                       [[ventana(0, .85, 2, 2, sem + 1, True, contra=True)],
                        [ventana(-1.5, .85, 1, 2, sem + 1), ventana(0, .10, 2, 3, sem + 2), ventana(1.5, .85, 1, 2, sem + 1)],
                        [Hueco(-2.45, .10, 2.2, 2.55, "logia", 1.3, .75, sem=sem + 1), Hueco(.25, .10, 2.2, 2.55, "logia", 1.3, .75, sem=sem + 2)],
                        [ventana(-1.4, .85, 2, 2, sem + 1), ventana(1.4, .85, 2, 2, sem + 2)]][k],
                       [[ventana(c, .95, 1, 2, sem + 2, True) for c in (-1.15, 0, 1.15)],
                        [ventana(-1.4, .95, 1, 2, sem + 3), ventana(1.4, .95, 1, 2, sem + 3)],
                        [ventana(0, .85, 2, 2, sem + 3, True, contra=True)],
                        [ventana(c, .95, 1, 2, sem + 2, True) for c in (-1.15, 0, 1.15)]][k]]
        for n in range(pisos):
            p.planta(lado, n, "rustica" if n == 0 else "revoco", plantas[n])
        p.cerca.caja(lado, -3, 3, PLANTA - .10, PLANTA + .06, 0, .07, "piedra", "ftb", .01)   # imposta
        p.lejos.muro(lado, -3, 3, PLANTA - .10, PLANTA + .06, "piedra", .015)
        if lado == calle:
            balcon(p, lado, 0, 2.2, .75, PLANTA + .02)
        elif k == 1:
            balcon(p, lado, 0, 1.15, .75, PLANTA + .02)
    if dos:
        cubierta(p, H, 5.6, "SN" if forma == "U" else abiertos, abiertos, "revoco", tope=6.0)
    else:                                                            # dos aguas; en 0 y 5, con hastial cruzado
        cubierta(p, H, 5.6, "SN" if forma == "U" else abiertos, abiertos, "revoco", PEND=.36, tope=6.0,
                 cruz=sub in (0, 5) and forma in "IL")
    if sub in (1, 3):
        chimenea(p, H, 1.4, .9, "rustica", 2.9)


# ------------------------------------------------------------------ adosado catalan (MC)
def balcon_macizo(p, lado, c, w, z, mat, vuelo=.9):
    """Balcon con peto macizo, frente en chaflan y barandilla blanca de tubo."""
    pl = [(c - w, 0), (c - w, vuelo * .5), (c - w + .55, vuelo), (c + w - .55, vuelo), (c + w, vuelo * .5), (c + w, 0)]
    dentro = [(c - w + .1, 0), (c - w + .1, vuelo * .45), (c - w + .6, vuelo - .1), (c + w - .6, vuelo - .1), (c + w - .1, vuelo * .45), (c + w - .1, 0)]
    m = p.cerca
    m.cinta(lado, pl, z - .30, z - .06, "blanco")
    m.cinta(lado, pl, z - .06, z + .72, mat)
    p.lejos.cinta(lado, pl[1:5], z - .30, z + .72, mat)
    m.tapa(lado, pl[::-1], z - .30, "blanco", False)
    m.tapa(lado, dentro[::-1], z + .08, "ladrillo")
    m.cinta(lado, dentro[::-1], z + .08, z + .72, "revoco")
    for (a, b), (e, f), (g, h), (i, j) in zip(pl, pl[1:], dentro, dentro[1:]):     # albardilla
        m.poli([punto(lado, a, b, z + .72), punto(lado, e, f, z + .72), punto(lado, i, j, z + .72), punto(lado, g, h, z + .72)],
               [(0, 0), (1, 0), (1, .1), (0, .1)], "blanco")
    eje = [((a + g) / 2, (b + h) / 2) for (a, b), (g, h) in zip(pl, dentro)]
    for z0 in (.84, 1.02):                                           # tubos, vistos por fuera y por dentro
        m.cinta(lado, eje, z + z0, z + z0 + .045, "blanco")
        m.cinta(lado, [(u + (.03 if u < c else -.03), max(0, d - .03)) for u, d in eje][::-1], z + z0, z + z0 + .045, "blanco")
    for a, b in eje[1:5]:
        m.caja(lado, a - .02, a + .02, z + .72, z + 1.03, b - .02, b + .02, "blanco", "fld")
    p.ancla("Balcony", 1, lado, c + w - 1.0, vuelo * .45, z + .085)


def mirador(p, lado, c, z, sem, filas=2, faldon=.40, mat_bajo="blanco"):
    """Mirador poligonal blanco: 1,5 m de frente y dos costados en chaflan de 75 cm."""
    v, z1 = .55, z + filas * CRISTAL
    pl = [(c - 1.26, 0), (c - .75, v), (c + .75, v), (c + 1.26, 0)]
    for m in (p.cerca, p.lejos):
        for k, (a, b) in enumerate(zip(pl, pl[1:])):
            q0, q1 = punto(lado, *a, 0), punto(lado, *b, 0)
            m.cristales_plano(q0[:2], q1[:2], z, 2 if k == 1 else 1, filas, sem if k == 1 else sem + 1)
        m.cinta(lado, pl, z1, z1 + .16, "blanco")
        m.cinta(lado, pl, z - faldon, z, mat_bajo, planta_i=[(c - .9, 0), (c - .5, .05), (c + .5, .05), (c + .9, 0)] if mat_bajo == "blanco" else None)
    m, borde = p.cerca, [(c - 1.36, 0), (c - .80, v + .08), (c + .80, v + .08), (c + 1.36, 0)]
    m.cinta(lado, borde, z - .07, z, "blanco")
    m.cinta(lado, borde, z1 + .10, z1 + .18, "blanco")
    m.tapa(lado, borde[::-1], z1 + .10, "blanco", False)
    for (a, b), (e, f) in zip(borde, borde[1:]):                     # tejadillo
        m.poli([punto(lado, a, b, z1 + .18), punto(lado, e, f, z1 + .18), punto(lado, c, 0, z1 + .42)], [(0, 0), (1, 0), (.5, .6)], "blanco")


def casa_adosada(p, sub, forma, abiertos, calle):
    """Tres plantas de obra vista. Los extremos acaban en hastial y siguen la cumbrera de las piezas del centro."""
    H, muro = 9.0, "vista"
    tejado = dict(PEND=.36, tope=6.0, ALERO=.50, canto="blanco", canes=False)
    if forma == "O":
        plana(p, H + 6 * .36 - .28, 8.6, "", muro, .30)
        return
    W = lambda c, z, a, b, s, per=0: Hueco(c - a * .375, z, a * CRISTAL, b * CRISTAL, "ventana", .18, 0,
                                           cols=a, filas=b, sem=s, marco=False, contra=False, persiana=per)
    for i, lado in enumerate(abiertos):
        sem, k = sub * 5 + i * 3, (sub + i) % 4
        ciego = forma == "U" and lado != "W"                         # testero lateral, casi sin ventanas
        balcones, miradores = [], []
        if lado == calle:
            entrada = Hueco(-2.7, 0, 5.4, 2.55, "porche", .85, .55 if sub == 5 else 0, marco=sub == 5)
            plantas = [[entrada], [W(0, .10, 4, 3, sem, .35)], [W(2.2, 1.2, 1, 1, sem, .5)] if sub == 4 else [W(0, .10, 2, 3, sem + 1, .3), W(2.2, 1.2, 1, 1, sem)]]
            balcones = [(0, 2.45, 3, "piedra" if sub == 4 else muro)] + ([(0, 1.7, 6, muro)] if sub == 5 else [])
            miradores = [(-.6, 7.0, 2, .40, "blanco")] if sub == 4 else []
        elif ciego:
            plantas = [[[W(1.6, 1.0, 1, 2, sem, .3)], [W(-1.2, 1.1, 1, 1, sem)], []][(sub + i) % 3],
                       [[W(1.6, 1.0, 1, 2, sem + 1, .6)], [], [W(0, 1.0, 1, 2, sem)]][(sub + i) % 3],
                       [[W(1.6, 1.0, 1, 1, sem + 2)], [W(-1.2, .9, 1, 2, sem, .4)], [W(0, 1.0, 1, 2, sem + 1, .3)]][(sub + i) % 3]]
        else:
            plantas = [[[W(-1.5, .9, 2, 2, sem, .3), W(1.3, .10, 2, 3, sem + 1)], [W(-1.3, .10, 2, 3, sem, .2), W(1.5, .9, 2, 2, sem + 1)],
                        [W(-1.5, .9, 2, 2, sem, .5), W(1.5, .9, 2, 2, sem + 1, .2)], [W(0, .10, 4, 3, sem, .25)]][k],
                       [[W(0, .10, 4, 3, sem + 1, .3)], [W(0, .10, 4, 3, sem + 2, .15)], [W(-1.5, .9, 2, 2, sem + 1, .2), W(1.5, .9, 2, 2, sem, .55)], []][k],
                       [[W(2.2, 1.2, 1, 1, sem, .5)], [W(0, .10, 2, 3, sem + 1, .3), W(2.2, 1.2, 1, 1, sem)], [W(-2.2, 1.2, 1, 1, sem)], []][k]]
            balcones = [[(0, 2.2, 3, "piedra")], [(0, 2.2, 3, muro), (0, 1.6, 6, muro)], [], []][k]
            miradores = [[(-.6, 7.0, 2, .4, "blanco")], [], [(.4, 7.0, 2, .4, "blanco")],
                         [(0, 4.0, 2, .8, "blanco"), (0, 7.0, 2, 1.32, muro)]][k]
        for n in range(3):
            p.planta(lado, n, muro, plantas[n])
        p.cerca.caja(lado, -3, 3, 5.88, 6.04, 0, .06, "piedra", "ftb", .01)                   # imposta clara
        p.lejos.muro(lado, -3, 3, 5.88, 6.04, "piedra", .015)
        if lado == calle and sub == 4:                               # machones claros
            for a, b in ((-2.98, -2.70), (2.70, 2.98)):
                p.cerca.caja(lado, a, b, 0, 5.88, 0, .06, "piedra", "fld")
                p.lejos.muro(lado, a, b, 0, 5.88, "piedra", .015)
        for b in balcones:
            balcon_macizo(p, lado, *b)
        for c, z, f, fal, mat in miradores:
            mirador(p, lado, c, z, sem + 2, f, fal, mat)
    cubierta(p, H, 8.6, "SN" if forma == "U" else abiertos, abiertos, muro, True, **tejado)
    if sub in (0, 2, 4, 5) and forma != "H":
        chimenea(p, H, 1.5, 1.7, muro, 2.75)


def hacer_pieza(tipo, sub, forma):
    p, abiertos = Pieza(tipo), LADOS[forma]
    calle = None
    if sub >= 4 and forma != "O":
        calle = "S" if (sub, forma) == (5, "L") else "W"             # s5_L: SUPUESTO, falta verlo en el juego
    {"baja": casa_baja, "media": casa_media, "adosado": casa_adosada}[tipo](p, sub, forma, abiertos, calle)
    return p


# ==================================================================== MONTAJE Y EXPORTACION
def huecos_de_la_plantilla(familia, piezas_h):
    """Lista de piezas con modelo propio, del contract.json exportado por el juego si existe."""
    base = os.path.join(SOURCE, "Templates", "building")
    nombre = familia.replace("estate:", "").replace(":", " ")
    for carpeta in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        ruta = os.path.join(base, carpeta, "contract.json")
        if carpeta.startswith(nombre) and os.path.isfile(ruta):
            with open(ruta, encoding="utf-8-sig") as f:
                return [s["id"] for s in json.load(f)["slots"] if not s.get("aliasOf")], carpeta
    return ([f"s{s}_H" for s in range(piezas_h)] + [f"s{s}_{f}" for s in range(4) for f in "ULIO"]
            + [f"s{s}_{f}" for s in (4, 5) for f in "ULI"]), None


def limpiar(nombre):
    col = bpy.data.collections.get(nombre)
    if col:
        for o in list(col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(col)
    bpy.ops.outliner.orphans_purge(do_recursive=True)


def montar(item, tipo, ids):
    col = bpy.data.collections.new(item)
    bpy.context.scene.collection.children.link(col)
    todos, informe = [], []
    for ident in ids:
        if ident in bpy.data.objects:
            raise RuntimeError(f"Ya existe un objeto {ident}. Usa File > New > General y repite.")
        sub, forma = int(ident[1]), ident[3]
        p = hacer_pieza(tipo, sub, forma)
        base = p.cerca.objeto(ident)
        lejos = p.lejos.objeto(ident + "_LOD1")
        base.location = ("ULHIO".index(forma) * 12, sub * 12, 0)
        lejos.location = (70 + "ULHIO".index(forma) * 12, sub * 12, 0)
        hijos = []
        if p.cristal.f:
            hijos.append(p.cristal.objeto(ident + "_Glass"))
        if p.puerta:
            h = p.puerta.objeto(ident + "_Door", p.bisagra)
            h.location = p.bisagra
            hijos.append(h)
        for nombre, pos, giro in p.anclas:
            e = bpy.data.objects.new(nombre, None)
            e.location, e.rotation_euler = pos, (0, 0, math.radians(giro))
            hijos.append(e)
        for o in [base, lejos] + hijos:
            col.objects.link(o)
            todos.append(o)
        for h in hijos:
            h.parent = base
        tri = [sum(len(q.vertices) - 2 for q in o.data.polygons) for o in (base, lejos)]
        informe.append((ident, *tri))
    return todos, informe


def guardar_json(item, familia, ids, mapas):
    ruta = os.path.join(SOURCE, item + ".json")
    datos = {"name": item, "category": "building", "values": []}
    if os.path.isfile(ruta):
        with open(ruta, encoding="utf-8-sig") as f:
            datos = json.load(f)
        shutil.copy2(ruta, os.path.join(MOD, item + ".json.bak"))
    val = {v["key"]: v["value"] for v in datos.get("values", [])}
    val.update({"family": familia, "template": "0", "keepMaterial": "false", "copyAnchors": "false", **mapas})
    for i in ids:
        val[i] = f"{item}.fbx > {i}"
        val[i + "_LOD1"] = f"{item}.fbx > {i}_LOD1"
    datos["values"] = [{"key": k, "value": v} for k, v in val.items()]
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)


def main():
    if not os.path.isdir(SOURCE):
        raise FileNotFoundError("No encuentro " + SOURCE + ". Revisa MOD al principio del script.")
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for item, e in ESTILOS.items():
        ZONAS.clear()
        zonas, texturas = crear_atlas(e["tipo"], e.get("ladrillo", "rojizo"))
        ZONAS.update(zonas, rejilla=REJILLAS[e["tipo"]])
        mapas = {}
        for clave, datos in texturas.items():
            mapas[clave] = f"{item}_{clave}.png"
            escribir_png(os.path.join(SOURCE, mapas[clave]), datos)
        for otro in ESTILOS:                                         # los nombres de pieza se repiten entre estilos
            limpiar(otro)
        ids, carpeta = huecos_de_la_plantilla(e["familia"], e["piezas_h"])
        objetos, informe = montar(item, e["tipo"], ids)
        bpy.context.view_layer.update()
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in objetos:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objetos[0]
        bpy.ops.export_scene.fbx(filepath=os.path.join(SOURCE, item + ".fbx"), use_selection=True)
        guardar_json(item, e["familia"], ids, mapas)
        print(f"\n{item}: plantilla {carpeta or 'no exportada aqui: uso la lista medida'}")
        for ident, a, b in informe:
            print(f"  {ident:6} {a:5} triangulos, lejana {b:4} ({100 * b / max(a, 1):.0f} %)")
        print(f"LISTO {item}: {len(ids)} piezas, {sum(i[1] for i in informe)} triangulos")


main()
