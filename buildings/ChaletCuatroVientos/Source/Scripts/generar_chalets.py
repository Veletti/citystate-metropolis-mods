"""ChaletCuatroVientos - casas aisladas (a cuatro vientos) para las tres clases.

  Clase baja   CottageCream, CottageBrick           una planta, sencillas
  Clase media  VillaWhite, VillaStone                   dos plantas y tejado de teja
  Clase alta   ModernWhite, ModernConcrete   dos plantas, cubierta plana y ventanales

La pared exterior va RETRANQUEO metros dentro de la celda de 6 m en todos los lados abiertos. Asi,
aunque dos parcelas se toquen, entre las casas quedan 2 x RETRANQUEO metros libres.
SUPUESTO, falta verlo en el juego: que un lado que da a la parcela vecina cuenta como "abierto".

Uso en Blender 5.x: File > New > General, pestana Scripting > Open > este archivo > Run Script.
O sin ventana:  blender.exe -b --factory-startup --python-exit-code 1 --python generar_chalets_v7.py
Antes hay que crear en el juego el mod de la variable MOD (Mods > Create > New mod).

Crea las piezas con su version lejana (LOD1) y la puerta que se abre, exporta un FBX por estilo, escribe
las texturas y rellena Source/<estilo>.json (con copia .bak en la carpeta del mod).
No compila ni publica nada. Va en un mod aparte: no toca HouseFamiliar.

Luz de noche: el juego enciende como ventana lo que cae en la franja U 0,5-1 / V 0-0,25 del atlas.
Ahi solo van cristales y sus marcos.
"""
import bpy
import json
import math
import os
import shutil
import struct
import zlib
from itertools import product
import numpy as np

# ==================================================================== AJUSTES
MOD = os.path.join(os.path.expanduser("~"), "AppData", "LocalLow", "Andy Sztark",
                   "Citystate Metropolis", "Mods", "ChaletCuatroVientos")
MOD = os.environ.get("CASA_MOD", MOD)          # solo para pruebas fuera de tu PC
# Cristales que enciende el juego, medidos en las plantillas (UV, V = 0 abajo). "por" = cristales por cada 75 cm.
REJILLAS = {
    "baja": {"por": 1, "u": [(.5076, .6174), (.6314, .7417), (.7576, .8669), (.8823, .9915)],
             "v": [(.0098, .1223), (.1299, .2432)]},
    "media": {"por": 2, "u": [(.5117, .5654), (.5715, .6250), (.6309, .6841), (.6904, .7441),
                              (.7583, .8120), (.8184, .8716), (.8770, .9307), (.9365, .9897)],
              "v": [(.0137, .0664), (.0718, .1248), (.1301, .1831), (.1885, .2415)]},
}
REJILLAS["chalet"] = dict(REJILLAS["media"], marco=(232, 232, 228))
REJILLAS["basico"] = dict(REJILLAS["baja"], marco=(226, 226, 222))
# clase alta: cristales de tamanos distintos (u0, v0, u1, v1); entre parentesis, ancho / alto
REJILLAS["minimal"] = {"marco": (34, 36, 40), "rects": {
    "A": (.5688, .0117, .7334, .2363), "B": (.7485, .0083, .8750, .2383), "C": (.5117, .0093, .5522, .2388), "D": (.8809, .0083, .9868, .0771)},
    "otros": [(.8857, .0879, .9829, .2090), (.8809, .2168, .9868, .2388)]}
# tipo: basico (1 planta), chalet (2 plantas y tejado) o minimal (2 plantas y cubierta plana).
# bajo y alto: material de cada planta. cambia: material que ocupa la casilla de otro en la textura.
GRIS = {"baldosa": "hormigon"}
ESTILOS = {
    "CottageCream": dict(familia="estate:LC:House", tipo="basico", piezas_h=4, bajo="revoco", alto="revoco",
                         remate="blanco", canto="blanco", acera="hormigon", cambia=GRIS),
    "CottageBrick": dict(familia="estate:LC:House", tipo="basico", piezas_h=4, bajo="ladrillo", alto="ladrillo",
                                 remate="blanco", canto="madera", acera="hormigon", cambia={**GRIS, "rustica": "ladrillo"}, giro=1),
    "VillaWhite": dict(familia="estate:MC:House", tipo="chalet", piezas_h=1, bajo="blanco", alto="blanco",
                         remate="piedra", canto="blanco", acera="piedra", pinones=True, pendiente=.40),
    "VillaStone": dict(familia="estate:MC:House", tipo="chalet", piezas_h=1, bajo="rustica", alto="revoco",
                         remate="madera", canto="madera", acera="baldosa", giro=2, marco=(74, 50, 36)),
    "ModernWhite": dict(familia="estate:UC:House", tipo="minimal", piezas_h=1, bajo="blanco", alto="blanco",
                                remate="blanco", canto="blanco", acera="hormigon", cambia={**GRIS, "teja": "grava"}),
    "ModernConcrete": dict(familia="estate:UC:House", tipo="minimal", piezas_h=1, bajo="madera", alto="hormigon",
                                  remate="hormigon", canto="hormigon", acera="hormigon", cambia={**GRIS, "teja": "grava"}, giro=2),
}
RETRANQUEO = .80                               # metros de la pared al borde de la celda, en los lados abiertos
PENDIENTE = .33                                # tejado: metros que sube por cada metro
PLANTA = 3.0
MEDIA = 3.0                                    # media celda de la cuadricula de 6 m
CRISTAL = .75                                  # lado de un cristal en metros
SOURCE = os.path.join(MOD, "Source")

# ==================================================================== TEXTURAS
ATLAS, CELDA, MARGEN, UTIL = 4096, 1024, 64, 896    # cada material: 6 x 6 m en 896 px + margen
PPM = 200                                      # pixeles por metro de puertas y contraventanas
rng = np.random.default_rng(7)
# casillas de 1024 px (columna, fila) fuera del cuadrante de ventanas (columnas 2-3, filas 0-1)
CASILLAS = {"revoco": (0, 0), "blanco": (1, 0), "rustica": (0, 1), "piedra": (1, 1), "teja": (0, 2), "baldosa": (1, 2),
            "madera": (2, 2), "metal": (3, 2), "seto": (0, 3)}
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
    elif nombre == "hormigon":
        d, az, _, _ = piezas(3, 4, .003, .004)
        color = np.array([158, 157, 153]) * (.84 + .06 * az + .12 * grueso + .05 * fino)[..., None] * (.80 + .20 * d)[..., None]
        alto = d * .004 + fino * .001
    elif nombre == "seto":
        color = np.array([74, 98, 48]) * (.35 + .75 * ruido(2.5) + .45 * medio + .15 * fino)[..., None]
        alto, brillo = ruido(3) * .05, 20.0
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
    elif nombre == "baldosa":
        d, az, _, _ = piezas(20, 20, .012, .012)
        color = np.array([172, 104, 76]) * ((.55 + .45 * d) * (.84 + .16 * az + .08 * medio))[..., None]
        alto = d * .003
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

    def lamas(ancho, alto, paso, tono):
        d = Dibujo(ancho, alto, tono)
        for i in range(round(alto / paso)):
            d.r(0, ancho, i * paso, i * paso + .02, tuple(c * .6 for c in tono), -.004)
        return d
    lisa = tablones(.95, 2.45, (156, 100, 60), 1)
    lisa.r(.80, .83, .45, 1.95, (40, 42, 46), .03, 200)
    return {
        "garaje_basico": lamas(2.55, 2.15, .12, (206, 206, 200)), "puerta_basico": tablones(.95, 2.15, (118, 84, 58), 3, True),
        "garaje_minimal": lamas(2.55, 2.45, .49, (58, 61, 66)), "puerta_minimal": lisa,
        "garaje_chalet": tablones(2.55, 2.25, (150, 100, 62), 14, travesanos=(.2, 1.05, 1.9)),
        "puerta_chalet": tablones(.95, 2.25, (146, 92, 54), 5, True, (.2, 1.0, 1.85)),
    }


MATERIAL_HECHO, FOTOS_HECHAS = {}, {}


def crear_atlas(tipo, cambia, marco):
    color = np.full((ATLAS, ATLAS, 3), 110.0)
    alto, brillo, metal = np.zeros((ATLAS, ATLAS)), np.full((ATLAS, ATLAS), 60.0), np.zeros((ATLAS, ATLAS))
    pendiente = np.full((ATLAS, ATLAS), UTIL / 6.0)
    zonas = {}
    for nombre, (cx, cy) in CASILLAS.items():
        nombre = cambia.get(nombre, nombre)
        ox, oy = cx * CELDA, cy * CELDA
        z = (slice(oy, oy + CELDA), slice(ox, ox + CELDA))
        if nombre not in MATERIAL_HECHO:
            MATERIAL_HECHO[nombre] = material(nombre)
        c, a, b, m = MATERIAL_HECHO[nombre]
        borde = ((MARGEN, MARGEN), (MARGEN, MARGEN))
        color[z] = np.pad(c, borde + ((0, 0),), mode="wrap")
        alto[z], brillo[z], metal[z] = (np.pad(k, borde, mode="wrap") for k in (a, b, m))
        zonas[nombre] = (ox + MARGEN, oy + MARGEN)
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
    color[zf], brillo[zf] = marco or r.get("marco", (74, 50, 36)), 70
    if "rects" in r:
        rects = [(q, 0, 1) for q in list(r["rects"].values()) + r["otros"]]
    else:
        n = 4 if r["por"] == 2 else 2                                # visillo a los lados de cada ventana
        rects = [((u0, v0, u1, v1), i % n, n) for i, (u0, u1) in enumerate(r["u"]) for v0, v1 in r["v"]]
    for (u0, v0, u1, v1), i, n in rects:
        z = (slice(round(v0 * ATLAS), round(v1 * ATLAS)), slice(round(u0 * ATLAS), round(u1 * ATLAS)))
        h, w = z[0].stop - z[0].start, z[1].stop - z[1].start
        yy, xx = np.mgrid[0:h, 0:w]
        vidrio = np.array([46, 58, 66]) * (.8 + .4 * yy / h + .08 * np.sin((xx + yy * .7) / 30))[..., None]
        tela = np.array([164, 158, 144]) * (.80 + .16 * np.sin(xx / 5))[..., None]
        vidrio = np.where((np.abs((i + xx / w) / n - .5) > (.43 if n == 1 else .34))[..., None], tela * .8, vidrio)
        color[z], alto[z], brillo[z], metal[z] = vidrio, -.01, 230, 255   # metal < 230: Day/Night no lo ve como cristal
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
MEDIOS = dict.fromkeys("WSEN", MEDIA)          # del centro a la pared, por lado; lo fija hacer_pieza
IZQ = {"W": "N", "S": "W", "E": "S", "N": "E"}
DER = {"W": "S", "S": "E", "E": "N", "N": "W"}


def limites(lado):
    """Extremos (u0, u1) de una fachada: la junta con la vecina o la esquina retranqueada."""
    return -MEDIOS[IZQ[lado]], MEDIOS[DER[lado]]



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
    k = MEDIOS[lado] + d
    return (nx * k + rx * u, ny * k + ry * u, z)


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

    def cristales_primero(self):
        """Pone los cristales al principio: Day/Night solo recorta los primeros triangulos de cada ventana."""
        caras, k = [], 0
        for f in self.f:
            caras.append(([self.v[i] for i in f], self.uv[k:k + len(f)]))
            k += len(f)
        caras.sort(key=lambda c: not all(u >= .5 and v <= .25 for u, v in c[1]))
        self.v, self.f, self.uv = [], [], []
        for puntos, uvs in caras:
            self._cara(puntos, uvs)

    def objeto(self, nombre, origen=(0, 0, 0)):
        self.cristales_primero()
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


PROPORCION = {t: (c - a) / (d - b) for t, (a, b, c, d) in REJILLAS["minimal"]["rects"].items()}


def vidrio(c, z0, alto, paneles):
    """Ventanal con paneles A, B, C o D de la clase alta, centrado en c."""
    w = alto * sum(PROPORCION[t] for t in paneles)
    return Hueco(c - w / 2, z0, w, alto, "vidrio", .25, marco=False, paneles=paneles)


class Pieza:
    def __init__(self, estilo):
        self.tipo, self.estilo, self.canto = estilo["tipo"], estilo, estilo["canto"]
        self.cerca, self.lejos, self.cristal = Malla(), Malla(), Malla()
        self.puerta, self.bisagra, self.anclas = None, None, []
        self.remate = estilo["remate"]

    def planta(self, lado, piso, mat, huecos, techo=None):
        z = piso * PLANTA
        zt = z + PLANTA if techo is None else techo
        m = self.cerca
        ini, fin = limites(lado)
        self.lejos.muro(lado, ini, fin, z, zt, mat)
        for junta, a, b in ((IZQ[lado], ini - RETRANQUEO - .03, ini), (DER[lado], fin, fin + RETRANQUEO + .03)):
            if MEDIOS[junta] == MEDIA:           # sigue tras la pared vecina: cierra los rincones entrantes
                m.muro(lado, a, b, z, zt, mat, -.02)
                self.lejos.muro(lado, a, b, z, zt, mat, -.02)
        u = ini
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
                   [(0, 0), (h.u1 - h.u0, 0), (h.u1 - h.u0, h.fondo), (0, h.fondo)], "baldosa" if h.clase == "logia" else self.remate)
            self.rellenar(lado, h, z, mat)
            if h.extra.get("marco", True):
                self.moldura(lado, h, z)
            u = h.u1
        m.muro(lado, u, fin, z, zt, mat)

    def rellenar(self, lado, h, z, mat):
        m, e = self.cerca, h.extra
        if h.clase == "ventana":
            m.cristales(lado, h.u0, z + h.z0, e["cols"], e["filas"], -h.fondo, e["sem"])
            self.lejos.cristales(lado, h.u0, z + h.z0, e["cols"], e["filas"], .01, e["sem"])
            if h.z0 > .4:
                m.caja(lado, h.u0 - .1, h.u1 + .1, z + h.z0 - .09, z + h.z0, 0, .10, self.remate, "ftbld")
        elif h.clase == "garaje":
            m.foto(lado, h.u0, h.u1, z, z + h.z1, -h.fondo, "garaje_" + self.tipo)
            self.lejos.foto(lado, h.u0, h.u1, z, z + h.z1, .01, "garaje_" + self.tipo)
        elif h.clase == "vidrio":
            alto = h.z1 - h.z0
            m.muro(lado, h.u0, h.u1, z + h.z0, z + h.z1, "metal", -h.fondo)
            self.lejos.muro(lado, h.u0, h.u1, z + h.z0, z + h.z1, "metal", .01)
            u = h.u0
            for tipo in e["paneles"]:
                w = alto * PROPORCION[tipo]
                a, b, c, d = ZONAS["rejilla"]["rects"][tipo]
                for malla, dd in ((m, .01 - h.fondo), (self.lejos, .02)):
                    q = ((u + .04, z + h.z0 + .05), (u + w - .04, z + h.z0 + .05), (u + w - .04, z + h.z1 - .05), (u + .04, z + h.z1 - .05))
                    malla._cara([punto(lado, x, dd, y) for x, y in q], [(a, b), (c, b), (c, d), (a, d)])
                u += w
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
            for u0, u1 in ((h.u0 - a, h.u0), (h.u1, h.u1 + a)):
                m.caja(lado, u0, u1, z + h.z0, z + borde[0][1], 0, s, self.remate, "fld")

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
            m.caja(lado, u, u, z + .19, z + 1.02, i * d / 5 - .009, i * d / 5 + .009, "metal", "ld")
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
    return MEDIOS[lado] - (nx * x + ny * y)


# Que diagonal vacia cubre cada pieza de tejado: "S" es la esquina entre S y el lado a su derecha (E), etc.
# Lo elige el codigo RoofCorners.dll. En las entradas (4 y 5) no hay hueco para variantes.
RINCONES = {"L": ("", "E", "", "E"), "I": ("", "S", "E", "SE"), "O": ("", "S", "SE", "SN")}


def rincones(sub, forma):
    return RINCONES[forma][sub] if sub < 4 and forma in RINCONES else ""


def cubierta(p, H, faldones, abiertos, mat, falta="", ALERO=.35, tope=MEDIA + MEDIA - RETRANQUEO):
    """Tejado sobre una altura H. faldones: lados abiertos hacia los que cae el agua; los demas lados
    abiertos son hastiales. falta: esquinas entre dos juntas donde no hay casa en diagonal; alli el tejado
    baja hasta el rincon (limahoya). En las juntas, un cierre tapa la diferencia con la pieza vecina."""
    PEND = p.estilo.get("pendiente", PENDIENTE)
    lim = {s: MEDIOS[s] + (ALERO if s in abiertos else 0) for s in "WSEN"}
    marco = [(-lim["W"], -lim["S"]), (lim["E"], -lim["S"]), (lim["E"], lim["N"]), (-lim["W"], lim["N"])]

    def recorte(cond):
        q = [c + (0, 0, 0) for c in marco]
        for a, b, c in cond:
            q = [(x, y, 0, a * x + b * y + c, 0) for x, y, *_ in q]
            q = cortar(q, 3, 0, True)
            if not q:
                return []
        return [(x, y) for x, y, *_ in q]

    # cada agua es (lado, a, b, c): distancia a su linea de alero = a x + b y + c
    R = MEDIA - RETRANQUEO
    agua = lambda s, fondo: (s, -EJES[s][0][0], -EJES[s][0][1], fondo)
    aguas = [agua(s, MEDIOS[s]) for s in faldones]
    valles = [(agua(s, R), agua(DER[s], R)) for s in falta]          # en un rincon manda la mayor de las dos
    valor = lambda f, x, y: f[1] * x + f[2] * y + f[3]
    resta = lambda f, g: tuple(i - j for i, j in zip(f[1:], g[1:]))

    def alto(x, y):
        return H + PEND * min([tope] + [valor(f, x, y) for f in aguas] + [max(valor(f, x, y), valor(g, x, y)) for f, g in valles])
    largo = math.hypot(1, PEND)
    for m in (p.cerca, p.lejos):
        for rama in product((0, 1), repeat=len(valles)):
            cond = [resta(v[k], v[1 - k]) for v, k in zip(valles, rama)]
            cond += [(v[k][1], v[k][2], v[k][3] + ALERO) for v, k in zip(valles, rama)]
            planos = aguas + [v[k] for v, k in zip(valles, rama)]
            for i, f in enumerate(planos):
                rx, ry = EJES[f[0]][1]
                q = recorte(cond + [(-f[1], -f[2], tope - f[3])] + [resta(g, f) for j, g in enumerate(planos) if j != i])
                q = [c for k, c in enumerate(q) if math.dist(c, q[k - 1]) > 1e-5]
                if len(q) > 2:
                    m.poli([(x, y, H + PEND * valor(f, x, y)) for x, y in q],
                           [(rx * x + ry * y + 3, valor(f, x, y) * largo) for x, y in q], "teja")
        if not aguas and not valles:                                 # celda interior: faldon llano
            m.poli([(x, y, H + PEND * tope) for x, y in marco], [(x + 3, y + 3) for x, y in marco], "teja")
    for s in falta:                                                  # aleros del rincon
        z1, d = H - PEND * ALERO, ALERO - RETRANQUEO
        for lado, u0, u1, u2, g in ((s, R + ALERO, MEDIA, R, 0), (DER[s], -MEDIA, -R - ALERO, -MEDIA, .1)):
            for m in (p.cerca, p.lejos):
                m.muro(lado, u0, u1, z1 - .12, z1, p.canto, d)
            q = [(u2, -RETRANQUEO), (u1, -RETRANQUEO), (u1, d), (u2, d)]
            p.cerca.poli([punto(lado, u, e, z1 - .12) for u, e in q], [(u + 3, e + 3) for u, e in q], p.canto)
            p.cerca.caja(lado, u0, u1 - g, z1 - .10, z1, d, d + .10, "metal", "ftb", .01)
    for s in "WSEN":
        u0, u1 = limites(s)
        a = ALERO if IZQ[s] in abiertos else 0
        b = ALERO if DER[s] in abiertos else 0
        if s in faldones:                                            # alero
            z1 = H - PEND * ALERO
            for m in (p.cerca, p.lejos):
                m.muro(s, u0 - a, u1 + b, z1 - .12, z1, p.canto, ALERO)
            p.cerca.poli([punto(s, u0, 0, z1 - .12), punto(s, u1, 0, z1 - .12),
                          punto(s, u1 + (b if DER[s] in faldones else 0), ALERO, z1 - .12), punto(s, u0 - (a if IZQ[s] in faldones else 0), ALERO, z1 - .12)],
                         [(0, 0), (6, 0), (6 + b, ALERO), (-a, ALERO)], p.canto)
            p.cerca.caja(s, u0 - a, u1 + b, z1 - .10, z1, ALERO, ALERO + .10, "metal", "ftbld", .01)   # canalon
        elif s in abiertos:                                          # hastial
            def perf(u):
                return alto(*punto(s, u, 0, 0)[:2])
            c = [(u0, H), (u1, H), (0, perf(0))]
            pts = [(u, perf(u)) for u in (u0 - a, 0, u1 + b)]
            for m in (p.cerca, p.lejos):
                m.poli([punto(s, u, 0, z) for u, z in c], [(u + 3, z) for u, z in c], mat)
                for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
                    m.poli([punto(s, a0, ALERO, z0 - .16), punto(s, a1, ALERO, z1 - .16), punto(s, a1, ALERO, z1), punto(s, a0, ALERO, z0)],
                           [(a0 + 3, 0), (a1 + 3, 0), (a1 + 3, .16), (a0 + 3, .16)], p.canto)
            z1 = H - PEND * ALERO                                    # tapas de los aleros laterales
            for q in ([(u0 - a, z1 - .12), (u0, z1 - .12), (u0, H), (u0 - a, z1)], [(u1, z1 - .12), (u1 + b, z1 - .12), (u1 + b, z1), (u1, H)]):
                p.cerca.poli([punto(s, u, 0, z) for u, z in q], [(u + 3, z) for u, z in q], p.canto)
            for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
                p.cerca.poli([punto(s, a0, 0, z0 - .16), punto(s, a1, 0, z1 - .16), punto(s, a1, ALERO, z1 - .16), punto(s, a0, ALERO, z0 - .16)],
                             [(a0 + 3, 0), (a1 + 3, 0), (a1 + 3, ALERO), (a0 + 3, ALERO)], p.canto)
        else:                                                        # junta con otra pieza de la casa
            u0, u1 = -R if IZQ[s] in falta else u0, R if s in falta else u1
            rectas = [(f[1] * EJES[s][1][0] + f[2] * EJES[s][1][1], valor(f, *punto(s, 0, 0, 0)[:2]))
                      for f in aguas + [g for v in valles for g in v]] + [(0, tope)]
            cortes = {(d - b) / (a - c) for a, b in rectas for c, d in rectas if abs(a - c) > .5}
            us = [u0] + sorted(u for u in cortes if u0 + 1e-3 < u < u1 - 1e-3) + [u1]
            arriba = [(u0, H), (u1, H)] + [(u, alto(*punto(s, u, 0, 0)[:2])) for u in us[::-1]]
            arriba = [q for k, q in enumerate(arriba) if math.dist(q, arriba[k - 1]) > 1e-4]
            for m in (p.cerca, p.lejos):                             # sobre el alero, de teja: parece un faldon mas
                m.muro(s, u0, u1, H - .3, H, mat)
                if len(arriba) > 2:
                    m.poli([punto(s, u, 0, z) for u, z in arriba], [(u + 3, z - H) for u, z in arriba], "teja")
    r = MEDIA - RETRANQUEO                                           # bajo las esquinas interiores, por si dan a un rincon
    for s in "WSEN":
        if s not in abiertos and DER[s] not in abiertos and s not in falta:
            q = [punto(s, r, 0, H - .3), punto(s, MEDIA, 0, H - .3), punto(s, MEDIA, -RETRANQUEO, H - .3), punto(s, r, -RETRANQUEO, H - .3)]
            for m in (p.cerca, p.lejos):
                m.poli(q[::-1], [(0, 0), (.8, 0), (.8, .8), (0, .8)], p.canto)


def gablete(p, lado, H, c, sem, w=1.65, subida=1.20):
    """Pinon sobre la fachada, con ventanita: su cumbrera muere en el faldon principal."""
    P = lambda u, d, z: punto(lado, u, d, z)
    fondo, k, vuelo, we = subida / p.estilo.get("pendiente", PENDIENTE), subida / w, .50, w + .25
    for m in (p.cerca, p.lejos):
        t = [(c - w, H), (c + w, H), (c, H + subida)]
        m.poli([P(u, .02, z) for u, z in t], [(u + 3, z) for u, z in t], p.estilo["alto"])
        m.cristales(lado, c - .375, H + .16, 1, 1, .03, sem)
        L = math.hypot(we, we * k)
        m.poli([P(c - we, vuelo, H - .25 * k), P(c, vuelo, H + subida), P(c, -fondo, H + subida), P(c - w, 0, H)],
               [(0, 0), (0, L), (vuelo + fondo, L), (vuelo, .3)], "teja")
        m.poli([P(c, vuelo, H + subida), P(c + we, vuelo, H - .25 * k), P(c + w, 0, H), P(c, -fondo, H + subida)],
               [(0, L), (0, 0), (vuelo, .3), (vuelo + fondo, L)], "teja")
        for a, b in (((c - we, H - .25 * k), (c, H + subida)), ((c, H + subida), (c + we, H - .25 * k))):
            m.poli([P(a[0], vuelo, a[1] - .18), P(b[0], vuelo, b[1] - .18), P(b[0], vuelo, b[1]), P(a[0], vuelo, a[1])],
                   [(0, 0), (L, 0), (L, .18), (0, .18)], p.canto)
            if m is p.cerca:
                m.poli([P(a[0], 0, a[1] - .18), P(b[0], 0, b[1] - .18), P(b[0], vuelo, b[1] - .18), P(a[0], vuelo, a[1] - .18)],
                       [(0, 0), (L, 0), (L, vuelo), (0, vuelo)], p.canto)
    p.cerca.caja(lado, c - .5, c + .5, H + .08, H + .16, .02, .10, "piedra")


def losa(p, lado, abiertos, z0, z1, vuelo, mat, dentro=0.0, suelo=None):
    """Canto de forjado que vuela alrededor de la casa, con ingletes en las esquinas.
    Con dentro > 0 es un peto: tapa hasta esa distancia y cara interior hasta la cota suelo."""
    P = lambda u, d, z: punto(lado, u, d, z)
    u0, u1 = limites(lado)
    a, b = (int(k in abiertos) for k in (IZQ[lado], DER[lado]))
    tramos = [(u0, u1, a, b, 0)]                                     # y dos prolongaciones por si hay rincon
    tramos += [] if a else [(u0 - RETRANQUEO, u0, 0, 0, .02)]
    tramos += [] if b else [(u1, u1 + RETRANQUEO, 0, 0, .03)]
    for m in (p.cerca, p.lejos):
        for x0, x1, i, j, menos in tramos if m is p.cerca else tramos[:1]:
            v, za, zb, n = vuelo - menos, z0 + menos, z1 - menos, dentro - menos if dentro else 0
            m.muro(lado, x0 - i * v, x1 + j * v, za, zb, mat, v)
            for z, q in ((zb, [(x0 - i * v, v), (x1 + j * v, v), (x1 - j * n, -n), (x0 + i * n, -n)]),
                         (za, [(x0, 0), (x1, 0), (x1 + j * v, v), (x0 - i * v, v)])):
                if m is p.lejos and z == za:
                    continue
                m.poli([P(u, d, z) for u, d in q], [(u + 4, d + 1) for u, d in q], mat)
            if dentro and m is p.cerca:
                q = [(x1 - j * n, suelo), (x0 + i * n, suelo), (x0 + i * n, zb), (x1 - j * n, zb)]
                m.poli([P(u, -n, z) for u, z in q], [(u + 4, z) for u, z in q], mat)


def cubierta_plana(p, H, abiertos):
    """Azotea de grava con peto; vuela 35 cm."""
    suelo = H + .12
    q = [(-MEDIOS["W"], -MEDIOS["S"]), (MEDIOS["E"], -MEDIOS["S"]), (MEDIOS["E"], MEDIOS["N"]), (-MEDIOS["W"], MEDIOS["N"])]
    for m in (p.cerca, p.lejos):
        m.poli([(x, y, suelo) for x, y in q], [(x + 3, y + 3) for x, y in q], "grava")
        for s in "WSEN":
            if s in abiertos:
                losa(p, s, abiertos, H - .15, H + .42, .35, p.canto, .20, suelo) if m is p.cerca else None
            else:                                                    # cierre en las juntas, visible solo en un rincon
                m.muro(s, *limites(s), H - .13, suelo, p.canto)
            if s not in abiertos and DER[s] not in abiertos:
                r = MEDIA - RETRANQUEO
                e = [(r, 0), (MEDIA, 0), (MEDIA, -RETRANQUEO), (r, -RETRANQUEO)]
                m.poli([punto(s, u, d, H - .13) for u, d in e][::-1], [(0, 0), (.8, 0), (.8, .8), (0, .8)], p.canto)


def chimenea(p, H, x, y, mat, alto=2.25):
    base, z1 = H - .2, H + alto
    for m in (p.cerca, p.lejos):
        for s, u, c in (("W", -y, -x), ("E", y, x), ("S", x, -y), ("N", -x, y)):
            d = c - MEDIOS[s]
            m.muro(s, u - .3, u + .3, base, z1, mat, d + .3)
            m.poli([punto(s, u - .4, d + .4, z1 + .04), punto(s, u + .4, d + .4, z1 + .04), punto(s, u, d, z1 + .34)],
                   [(0, 0), (.8, 0), (.4, .5)], "teja")
            if m is p.cerca:
                m.muro(s, u - .4, u + .4, z1 - .04, z1 + .04, p.remate, d + .4)
                m.muro(s, u - .14, u + .14, z1 - .36, z1 - .12, "metal", d + .305)


# ------------------------------------------------------------------ chalet blanco (MC)
def acera(p, lado, libres):
    """Franja entre la pared y el borde de la celda: pavimento y setos en los tramos sin puertas."""
    u0, u1 = limites(lado)
    esquina = MEDIOS[DER[lado]] < MEDIA                              # la esquina la pone uno solo de los dos lados
    tramos = [(u0, u1 + (RETRANQUEO if esquina else 0), .03)]
    tramos += [(a, b, z) for j, a, b, z in ((IZQ[lado], u0 - RETRANQUEO, u0, .02), (DER[lado], u1, u1 + RETRANQUEO, .015)) if MEDIOS[j] == MEDIA]
    for a, b, z in tramos:
        q = [(a, RETRANQUEO), (b, RETRANQUEO), (b, 0), (a, 0)]
        for m in (p.cerca, p.lejos):
            m.poli([punto(lado, u, d, z) for u, d in q], [(u + 3, d) for u, d in q], p.estilo["acera"])
    for a, b in libres:
        if b - a > .6:
            p.cerca.caja(lado, a + .1, b - .1, .02, .50, 0, .58, "seto", "ftld", .03)
            p.lejos.caja(lado, a + .1, b - .1, .02, .50, 0, .58, "seto", "ft")


def casa_chalet(p, sub, forma, abiertos, calle):
    """Dos plantas con recercados, porche en arco, pinones y tejado de teja.
    Todas las aberturas caben en +-2,05 m: asi sirven en paredes con esquina, con junta o con las dos."""
    H, bajo, muro = 2 * PLANTA, p.estilo["bajo"], p.estilo["alto"]
    pinones = p.estilo.get("pinones", False)
    if forma == "O":
        cubierta(p, H, "", "", muro, rincones(sub, forma))
        return
    V = ventana
    for i, lado in enumerate(abiertos):
        k, sem = (sub + i + p.estilo.get("giro", 0)) % 4, sub * 5 + i * 3
        # pinon solo donde el faldon principal es lo bastante hondo; en esquina, hacia el lado de la junta
        pinon = pinones and forma in "IL" and (sub == 2 and forma == "L" and i == 0 or sub == 5 and i == 0 or sub == 4 and lado == calle or sub == 5 and lado == calle)
        c = 0 if forma == "I" else (-.80 if MEDIOS[IZQ[lado]] == MEDIA else .80)
        if lado == calle:
            abajo = [Hueco(-2.05, 0, 2.55, 2.25, "garaje", .30), Hueco(.98, 0, .95, 2.25, "puerta", 1.1)]
            arriba = [V(c, .10, 2, 3, sem)] if pinon else [V(-1.15, .85, 2, 2, sem), V(1.15, .85, 2, 2, sem + 1)]
        else:
            abajo = [[V(-1.15, .85, 2, 2, sem), V(1.15, .85, 2, 2, sem + 1)],
                     [V(0, .10, 4, 3, sem, True)],
                     [Hueco(-1.75, .06, 3.5, 2.60, "logia", 1.3, .70, sem=sem)] if forma in "IL" and i == 0 else [V(0, .10, 2, 3, sem, True)],
                     [V(-1.1, .10, 2, 3, sem + 1), V(1.3, 1.1, 1, 1, sem)]][k]
            arriba = [[V(-1.15, .85, 2, 2, sem + 1), V(1.15, .85, 2, 2, sem)],
                      [V(0, .10, 2, 3, sem + 2)],
                      [V(-.9, .10, 2, 3, sem + 1), V(1.4, .85, 1, 2, sem)],
                      [V(0, .85, 2, 2, sem + 2)]][k]
            if pinon:
                arriba = [V(c, .10, 2, 3, sem + 2)]
        p.planta(lado, 0, bajo, abajo)
        p.planta(lado, 1, muro, arriba)
        for h in arriba:                                             # balconera: bandeja de piedra y barandilla
            if h.z0 < .4:
                balcon(p, lado, (h.u0 + h.u1) / 2, 1.05, .45, PLANTA + .02)
        if lado == calle:
            tejadillo(p, lado, -2.15, 2.10, 2.50, .62)
        if pinon:
            gablete(p, lado, H, c, sem)
        acera(p, lado, [] if lado == calle else tramos_libres(lado, abajo))
    if forma == "U":
        cubierta(p, H, "SN", abiertos, muro)
    else:
        cubierta(p, H, abiertos, abiertos, muro, rincones(sub, forma))
    if sub == 0 and forma == "L":
        chimenea(p, H, 1.2, 1.3, bajo, 3.1)


def tramos_libres(lado, huecos):
    """Trozos de fachada sin puertas ni balconeras, donde cabe un seto."""
    u0, u1 = limites(lado)
    libres, u = [], u0
    for a, b in sorted((h.u0 - .2, h.u1 + .2) for h in huecos if h.z0 < .4) + [(u1, u1)]:
        libres.append((u, a))
        u = b
    return libres


# ------------------------------------------------------------------ chalet basico (LC)
def casa_basica(p, sub, forma, abiertos, calle):
    """Una planta: paredes lisas, ventanas pequenas y tejado sencillo."""
    H, muro = PLANTA, p.estilo["bajo"]
    if forma == "O":
        cubierta(p, H, "", "", muro, rincones(sub, forma))
        return
    V = lambda c, z, a, b, s: ventana(c, z, a, b, s, marco=False)
    for i, lado in enumerate(abiertos):
        k, sem = (sub + i + p.estilo.get("giro", 0)) % 4, sub * 5 + i * 3
        if lado == calle:
            huecos = [Hueco(-2.05, 0, 2.55, 2.15, "garaje", .18, marco=False), Hueco(.98, 0, .95, 2.15, "puerta", 1.0, marco=False)]
        else:
            huecos = [[V(-1.1, .85, 2, 2, sem), V(1.3, .85, 1, 2, sem + 1)],
                      [V(0, .85, 2, 2, sem)],
                      [V(-.9, .10, 2, 3, sem), V(1.4, 1.6, 1, 1, sem + 1)],
                      [V(-1.3, 1.6, 1, 1, sem), V(.9, .85, 2, 2, sem + 1)]][k]
        p.planta(lado, 0, muro, huecos)
        if lado == calle:
            tejadillo(p, lado, .75, 2.15, 2.30, .60)
        acera(p, lado, tramos_libres(lado, huecos) if k in (0, 3) and lado != calle else [])
        if lado != calle and k == 1:
            p.ancla("Flora", 0, lado, 1.6, .45, .03)
    cubierta(p, H, "SN" if forma == "U" else abiertos, abiertos, muro, rincones(sub, forma))
    if sub == 0 and forma == "L":
        chimenea(p, H, 1.2, 1.3, muro, 2.9)


# ------------------------------------------------------------------ chalet minimalista (UC)
def baranda_vidrio(p, lado, c, medio, vuelo, z):
    """Balcon de losa fina con peto de vidrio de verdad y pasamanos."""
    m = p.cerca
    m.caja(lado, c - medio, c + medio, z - .16, z, 0, vuelo, p.canto)
    p.lejos.caja(lado, c - medio, c + medio, z - .16, z, 0, vuelo, p.canto, "f")
    d = vuelo - .05
    p.cristal.muro(lado, c - medio + .04, c + medio - .04, z, z + .95, "metal", d)
    m.caja(lado, c - medio + .02, c + medio - .02, z + .95, z + .99, d - .03, d + .02, "metal")
    for u in (c - medio + .04, c + medio - .04):
        P = lambda x, zz: punto(lado, u, x, zz)
        p.cristal.poli([P(0, z), P(d, z), P(d, z + .95), P(0, z + .95)], [(0, 0), (1, 0), (1, 1), (0, 1)], "metal")
        m.caja(lado, u - .02, u + .02, z + .95, z + .99, 0, d, "metal")


def casa_minimal(p, sub, forma, abiertos, calle):
    """Volumenes lisos, ventanales de suelo a techo, panos de madera y cubierta plana."""
    H, bajo, alto = 2 * PLANTA, p.estilo["bajo"], p.estilo["alto"]
    pano = "madera" if bajo != "madera" else "hormigon"              # material de contraste
    if forma == "O":
        cubierta_plana(p, H, "")
        p.ancla("Roof", 3, "S", 0, -MEDIA, H + .12)
        return
    for i, lado in enumerate(abiertos):
        k = (sub + i + p.estilo.get("giro", 0)) % 4
        if lado == calle:
            abajo = [Hueco(-2.05, 0, 2.55, 2.45, "garaje", .12, marco=False), Hueco(.98, 0, .95, 2.45, "puerta", 1.1, marco=False)]
            arriba = [vidrio(0, .12, 2.5, "AA")] if sub == 4 else [vidrio(-.1, .12, 2.5, "BAC")]
        else:
            abajo = [[vidrio(0, .10, 2.5, "AA")], [vidrio(-1.0, .10, 2.5, "B")], [vidrio(0, 1.75, .75, "DD")], [vidrio(.2, .10, 2.5, "BB")]][k]
            arriba = [[vidrio(-.9, .12, 2.5, "A")], [vidrio(0, .12, 2.5, "AA")], [vidrio(.3, .12, 2.5, "BB")], [vidrio(0, 1.55, .75, "DD")]][k]
        p.planta(lado, 0, bajo, abajo)
        p.planta(lado, 1, alto, arriba)
        paneles = [] if lado == calle else [[(.35, 1.95, 1)], [(.0, 1.95, 0)], [], []][k]
        for a, b, n in paneles:                                      # pano de contraste junto al ventanal
            z0, z1 = n * PLANTA + (.12 if n else .03), n * PLANTA + (2.62 if n else 2.60)
            p.cerca.caja(lado, a, b, z0, z1, 0, .06, pano)
            p.lejos.muro(lado, a, b, z0, z1, pano, .02)
        losa(p, lado, abiertos, PLANTA - .22, PLANTA + .02, .30, p.canto)
        if lado == calle or k == 1:
            baranda_vidrio(p, lado, 0, 2.0, .75, PLANTA + .06)
        acera(p, lado, tramos_libres(lado, abajo) if k in (2, 3) and lado != calle else [])
    cubierta_plana(p, H, abiertos)
    if sub in (0, 2):
        p.ancla("Roof", 1, "S", .8, -MEDIOS["S"] - .8, H + .12)


def hacer_pieza(estilo, sub, forma):
    abiertos = LADOS[forma]
    for s in "WSEN":
        MEDIOS[s] = MEDIA - RETRANQUEO if s in abiertos else MEDIA
    p, calle = Pieza(estilo), None
    if sub >= 4 and forma != "O":
        calle = "S" if (sub, forma) == (5, "L") else "W"             # s5_L: SUPUESTO, falta verlo en el juego
    {"basico": casa_basica, "chalet": casa_chalet, "minimal": casa_minimal}[p.tipo](p, sub, forma, abiertos, calle)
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


def montar(item, estilo, ids):
    col = bpy.data.collections.new(item)
    bpy.context.scene.collection.children.link(col)
    todos, informe = [], []
    for ident in ids:
        if ident in bpy.data.objects:
            raise RuntimeError(f"Ya existe un objeto {ident}. Usa File > New > General y repite.")
        sub, forma = int(ident[1]), ident[3]
        p = hacer_pieza(estilo, sub, forma)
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
        zonas, texturas = crear_atlas(e["tipo"], e.get("cambia", {}), e.get("marco"))
        ZONAS.update(zonas, rejilla=REJILLAS[e["tipo"]])
        mapas = {}
        for clave, datos in texturas.items():
            mapas[clave] = f"{item}_{clave}.png"
            escribir_png(os.path.join(SOURCE, mapas[clave]), datos)
        for otro in ESTILOS:                                         # los nombres de pieza se repiten entre estilos
            limpiar(otro)
        ids, carpeta = huecos_de_la_plantilla(e["familia"], e["piezas_h"])
        objetos, informe = montar(item, e, ids)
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
