# -*- coding: utf-8 -*-
"""
Monumentos de Barcelona para Citystate Metropolis (props gigantes, sin codigo C#).

Uso (Blender 4.x o 5.x):
  blender --background --python generar_monumentos.py -- --monumento TorreAgbar --salida "C:\\ruta\\Source"
Opciones:
  --monumento X     TorreAgbar, ArcDeTriomf, LaPedrera, CasaBatllo o todos (por defecto, todos)
  --salida carpeta  donde se guardan los FBX (X.fbx y X_far.fbx)
  --atlas carpeta   carpeta con Prop_0_albedo.png (solo para verlo con textura en Blender)
  --ancho 18        CasaBatllo: ancho en metros. 18 = 3 cuadros, laterales a ras; crece entera, sin deformarse. 14.5 = tamano real
  --sin-luces       ventanas sin luz de noche
  --sin-exportar    solo crea la escena

Ejes: el frente mira a -Y, el origen es el centro de la base, a ras de suelo. 1 unidad = 1 metro.
Tamano de parcela (cuadros de 6 m): TorreAgbar 8x8, ArcDeTriomf 5x3, LaPedrera 6x10, CasaBatllo 3x5.
"""
import bpy, math, random, sys, os
from mathutils.geometry import delaunay_2d_cdt
from mathutils import Vector

def opcion(nombre, defecto=None):
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return a[a.index(nombre) + 1] if nombre in a else defecto
def bandera(nombre):
    return "--" in sys.argv and nombre in sys.argv[sys.argv.index("--") + 1:]

SALIDA = opcion("--salida", os.path.dirname(os.path.abspath(__file__)))
ATLAS  = opcion("--atlas")
CUAL   = opcion("--monumento", "todos")
ANCHO  = float(opcion("--ancho", "18"))
LUCES  = not bandera("--sin-luces")

# ------------------------------------------------------------------ zonas del atlas Prop_0
# (columna0, fila0, columna1, fila1) en celdas de 8x8, fila 0 arriba; metros que cubre el ancho.
ZONAS = {
    "rojo":        (3.54, 4.54, 3.72, 4.67, 3.0),
    "rojoluz":     (4.632, 6.25, 4.65, 6.44, 3.0),
    "naranja":     (4.03, 6.03, 4.28, 6.12, 3.0),
    "granate":     (7.25, 2.86, 7.45, 2.93, 3.0),
    "ladrillo":    (5.03, 0.05, 5.97, 0.93, 2.6),
    "obra":        (5.04, 2.04, 5.45, 2.30, 2.4),     # chapa roja con rayas horizontales: parecen hiladas de ladrillo
    "tocho":       (5.03, 0.06, 5.97, 0.93, 2.2, 0.76), # teja muy pequena y ensanchada: de lejos se lee como hiladas de ladrillo
    "terracota":   (5.02, 2.52, 5.2, 2.95, 2.0),
    "rosa":        (4.1, 1.2, 4.9, 1.44, 3.0),
    "teja_roja":   (5.03, 2.05, 5.45, 2.3, 3.0),
    "azul":        (6.35, 2.66, 6.93, 2.93, 3.0),
    "azulon":      (3.8, 4.54, 3.97, 4.66, 3.0),
    "azulvivo":    (2.64, 4.3, 2.95, 4.9, 3.0),
    "turquesa":    (3.13, 2.56, 3.5, 2.94, 3.0),
    "agua":        (5.05, 6.05, 5.95, 6.95, 8.0),
    "celeste":     (0.1, 0.08, 0.9, 0.45, 3.0),
    "gris":        (0.05, 2.54, 0.95, 2.7, 3.0),
    "hormigon":    (7.03, 4.03, 7.97, 4.97, 6.0),
    "crema":       (4.04, 4.64, 4.96, 4.96, 6.0),
    "blanco":      (2.04, 1.56, 2.28, 1.8, 3.0),
    "verdeclaro":  (1.04, 2.3, 1.45, 2.46, 3.0),
    "verdecont":   (6.1, 2.1, 6.3, 2.4, 3.0),
    "verdeosc":    (1.55, 2.02, 1.95, 2.1, 3.0),
    "dorado":      (3.8, 4.73, 3.95, 4.84, 3.0),
    "cupula":      (7.03, 0.03, 7.97, 0.47, 4.0),
    "vidrio":      (7.03, 0.52, 7.95, 0.97, 4.0),
    "luz":         (4.365, 6.12, 4.455, 6.36, 2.0),
    "yeso":        (5.03, 1.03, 5.97, 1.3, 5.0),
    "piedra":      (3.03, 5.03, 3.97, 5.97, 5.0),
    "hierro":      (3.03, 4.03, 3.45, 4.45, 3.0),
    "gravilla":    (0.03, 4.03, 0.97, 4.97, 3.5),
    "marino":      (1.02, 1.05, 1.98, 1.95, 5.0),
    "cornisa":     (2.03, 5.03, 2.97, 5.5, 5.0),
    "suelo":       (2.03, 5.52, 2.97, 5.97, 5.0),
    "negro":       (5.05, 3.05, 5.4, 3.4, 3.0),
    "lisa":        (4.1, 4.655, 4.9, 4.765, 8.0),
    "verde":       (4.05, 7.05, 4.95, 7.95, 5.0),
    "bronce":      (4.03, 2.05, 4.45, 2.45, 3.0),
    # colores lisos: trocitos de atlas sin dibujo, para paneles que se ven de cerca
    "p_rojo":      (3.58, 4.646, 3.70, 4.672, 3.0),
    "p_teja":      (4.132, 6.07, 4.18, 6.117, 3.0),
    "p_oxido":     (4.195, 6.57, 4.243, 6.617, 3.0),
    "p_vino":      (7.07, 2.57, 7.118, 2.617, 3.0),
    "p_marron":    (3.757, 4.007, 3.805, 4.055, 3.0),
    "p_rosa":      (4.632, 1.257, 4.68, 1.305, 3.0),
    "p_azul":      (2.945, 4.007, 2.99, 4.055, 3.0),
    "p_petroleo":  (3.195, 2.57, 3.243, 2.617, 3.0),
    "p_mar":       (5.632, 2.695, 5.68, 2.743, 3.0),
    "p_anil":      (3.90, 4.608, 3.95, 4.64, 3.0),
    "p_vivo":      (2.757, 4.257, 2.805, 4.305, 3.0),
    "p_cielo":     (5.10, 6.13, 5.20, 6.23, 3.0),
    "p_claro":     (0.145, 3.71, 0.235, 3.80, 3.0),
    "p_blanco":    (1.785, 3.19, 1.87, 3.27, 3.0),
    "p_gris":      (1.08, 5.91, 1.165, 5.985, 3.0),
    "p_pizarra":   (7.195, .82, 7.243, .867, 3.0),
    # trencadis y ceramica de la Casa Batllo: trocitos lisos
    "s_malva":    (4.545, 1.274, 4.586, 1.315, 3.0),
    "s_vino":     (7.768, 2.787, 7.809, 2.828, 3.0),
    "s_naranja":  (4.106, 6.059, 4.147, 6.100, 3.0),
    "s_piedra":   (3.861, 5.619, 3.902, 5.660, 3.0),
    "s_ocre":     (7.914, 3.080, 7.955, 3.121, 3.0),
    "s_arena":    (5.668, 1.029, 5.709, 1.070, 3.0),
    "s_marfil":   (4.545, 4.692, 4.586, 4.733, 3.0),
    "s_hueso":    (7.719, 4.154, 7.760, 4.195, 3.0),
    "s_oliva":    (1.371, 6.108, 1.412, 6.149, 3.0),
    "s_verde":    (1.274, 2.348, 1.315, 2.389, 3.0),
    "s_musgo":    (6.742, 2.201, 6.783, 2.242, 3.0),
    "s_botella":  (1.762, 2.445, 1.803, 2.486, 3.0),
    "s_agua":     (5.180, 6.108, 5.221, 6.149, 3.0),
    "s_petrol":   (3.666, 2.690, 3.707, 2.731, 3.0),
    "s_turq":     (7.279, 2.055, 7.320, 2.096, 3.0),
    "s_lavanda":  (4.008, 5.815, 4.049, 5.856, 3.0),
    "s_marino":   (2.934, 4.057, 2.975, 4.098, 3.0),
    "s_anil":     (3.910, 4.643, 3.951, 4.684, 3.0),
    "s_blanco":   (2.543, 1.811, 2.584, 1.852, 3.0),
    "s_calida":   (4.4815, 6.199, 4.4855, 6.258, 3.0, 3.0),      # interior pardo oscuro de dia, ambar de noche
    "s_ambar":    (4.194, 6.41, 4.206, 6.43, 3.0, 3.0),      # vidrio naranja que brilla de noche
    "s_luz":      (4.540, 6.189, 4.584, 6.241, 3.0),      # cristal oscuro de dia que brilla de noche
    "s_rosa":     (4.672, 1.203, 4.704, 1.235, 3.0),
    "s_vidrio":   (7.69, .54, 7.93, .72, 3.0),
    "tierra":      (4.05, .05, 4.95, .95, 2.5),
    "tejado":      (7.03, 4.05, 7.97, 4.97, 6.0),
}
Z = math.pi
random.seed(1882)

# ------------------------------------------------------------------ constructor de malla
_azar = random.Random(7)
def cristal(p=0.5):
    """Zona de una ventana: encendida de noche con probabilidad p."""
    return "luz" if LUCES and _azar.random() < p else "vidrio"

class Malla:
    def __init__(s):
        s.v, s.f, s.uv, s.z = [], [], [], []; s.nor = {}
    def cara(s, pts, zona, uv=None):
        """pts en sentido antihorario visto desde fuera; uv en metros, o None = proyeccion."""
        n = len(s.v)
        s.v += [tuple(p) for p in pts]
        s.f.append(tuple(range(n, n + len(pts))))
        s.uv.append(encajar(uv or proyectar(pts), zona))
        s.z.append(zona)
    def __iadd__(s, o):
        n = len(s.v)
        s.v += o.v; s.f += [tuple(i + n for i in f) for f in o.f]; s.uv += o.uv; s.z += o.z
        return s
    def movida(s, dx=0, dy=0, dz=0, giro=0.0):
        c, q = math.cos(giro), math.sin(giro)
        o = Malla(); o.f, o.uv, o.z = list(s.f), list(s.uv), list(s.z)
        o.v = [(x * c - y * q + dx, x * q + y * c + dy, z + dz) for x, y, z in s.v]
        return o
    def tris(s):
        return sum(len(f) - 2 for f in s.f)

def resta(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def suma(a, b, k=1.0): return (a[0]+b[0]*k, a[1]+b[1]*k, a[2]+b[2]*k)
def cruz(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def punto(a, b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def unidad(a):
    m = math.sqrt(punto(a, a)) or 1.0
    return (a[0]/m, a[1]/m, a[2]/m)

def normal(pts):
    n = (0.0, 0.0, 0.0)
    for i in range(1, len(pts) - 1):
        n = suma(n, cruz(resta(pts[i], pts[0]), resta(pts[i+1], pts[0])))
    return unidad(n)

def proyectar(pts):
    n = normal(pts)
    if abs(n[2]) > 0.8:
        return [(p[0], p[1]) for p in pts]
    d = unidad((-n[1], n[0], 0.0))
    return [(punto(p, d), p[2]) for p in pts]

def encajar(uv, zona):
    """Mete la cara en su zona del atlas: sin deformar, y espejando en cada repeticion para que case."""
    c0, r0, c1, r1, metros = ZONAS[zona][:5]
    ancho, alto = (c1 - c0) / 8, (r1 - r0) / 8
    mu, mv = metros, ZONAS[zona][5] if len(ZONAS[zona]) > 5 else metros * alto / ancho
    us, vs = [p[0] for p in uv], [p[1] for p in uv]
    du, dv = max(us) - min(us), max(vs) - min(vs)
    k = max(1.0, du / mu, dv / mv)                      # cara mas grande que la zona: se reduce entera
    mu *= k; mv *= k
    def eje(xs, m):
        medio = (min(xs) + max(xs)) / 2
        i = math.floor(medio / m)
        a, b = min(xs) - i * m, max(xs) - i * m
        desp = -a if a < 0 else (m - b if b > m else 0.0)
        r = [min(max((x - i * m + desp) / m, 0.0), 1.0) for x in xs]
        return [1 - x for x in r] if i % 2 else r
    ru, rv = eje(us, mu), eje(vs, mv)
    return [(c0 / 8 + u * ancho, 1 - r1 / 8 + v * alto) for u, v in zip(ru, rv)]

# ------------------------------------------------------------------ piezas basicas
def caja(m, x0, x1, y0, y1, z0, z1, zona, tapa=None, sin=""):
    """sin: caras que no se ven ('b' base, 't' tapa, 'n','s','e','o')."""
    P = lambda x, y, z: (x, y, z)
    c = {"s": [P(x0,y0,z0),P(x1,y0,z0),P(x1,y0,z1),P(x0,y0,z1)],
         "e": [P(x1,y0,z0),P(x1,y1,z0),P(x1,y1,z1),P(x1,y0,z1)],
         "n": [P(x1,y1,z0),P(x0,y1,z0),P(x0,y1,z1),P(x1,y1,z1)],
         "o": [P(x0,y1,z0),P(x0,y0,z0),P(x0,y0,z1),P(x0,y1,z1)],
         "t": [P(x0,y0,z1),P(x1,y0,z1),P(x1,y1,z1),P(x0,y1,z1)],
         "b": [P(x0,y1,z0),P(x1,y1,z0),P(x1,y0,z0),P(x0,y0,z0)]}
    for k, pts in c.items():
        if k not in sin and k != "b" or (k == "b" and "B" in sin):
            m.cara(pts, (tapa or zona) if k == "t" else zona)

def anillo(cx, cy, z, r, n, fase=0.0):
    return [(cx + r * math.cos(fase + 2*Z*i/n), cy + r * math.sin(fase + 2*Z*i/n), z) for i in range(n)]

def torno(m, cx, cy, perfil, n, zona, fase=0.0, tapa=True, zonas=None, giro=0.0):
    """perfil: [(z, r)] de abajo arriba. zonas: una por tramo."""
    prev = anillo(cx, cy, perfil[0][0], perfil[0][1], n, fase)
    for k in range(1, len(perfil)):
        z, r = perfil[k]; z0, r0 = perfil[k-1]
        zn = zonas[k-1] if zonas else zona
        cur = anillo(cx, cy, z, max(r, 1e-4), n, fase + giro * k)
        for i in range(n):
            j = (i + 1) % n
            a, b = 2*Z*i/n*max(r, r0), 2*Z*(i+1)/n*max(r, r0)
            largo = math.hypot(z - z0, r - r0)
            if r < 0.01:
                m.cara([prev[i], prev[j], (cx, cy, z)], zn, [(a, z0), (b, z0), ((a+b)/2, z0+largo)])
            elif r0 < 0.01:
                m.cara([(cx, cy, z0), cur[j], cur[i]], zn, [((a+b)/2, z0), (b, z0+largo), (a, z0+largo)])
            else:
                m.cara([prev[i], prev[j], cur[j], cur[i]], zn, [(a, z0), (b, z0), (b, z0+largo), (a, z0+largo)])
        prev = cur
    if tapa and perfil[-1][1] > 0.01:
        m.cara(prev, zonas[-1] if zonas else zona)

def bola(m, cx, cy, cz, rx, rz, zona, n=8, h=4):
    torno(m, cx, cy, [(cz - rz*math.cos(Z*k/h), rx*math.sin(Z*k/h)) for k in range(h+1)], n, zona, tapa=False)

def viga(m, p, q, r0, r1, zona, n=6):
    """Columna inclinada de p a q."""
    d = unidad(resta(q, p))
    a = unidad(cruz(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))); b = cruz(d, a)
    L = math.sqrt(punto(resta(q, p), resta(q, p)))
    k = max(1, int(L / 5))
    for t in range(k):
        for i in range(n):
            def pt(tt, ii):
                rr = r0 + (r1 - r0) * tt
                w = 2*Z*ii/n
                return suma(suma(suma(p, d, L*tt), a, rr*math.cos(w)), b, rr*math.sin(w))
            u0, u1 = 2*Z*i/n*r0, 2*Z*(i+1)/n*r0
            m.cara([pt(t/k, i), pt(t/k, i+1), pt((t+1)/k, i+1), pt((t+1)/k, i)], zona,
                   [(u0, L*t/k), (u1, L*t/k), (u1, L*(t+1)/k), (u0, L*(t+1)/k)])

class Marco:
    """Plano de fachada: o = punto base, d = derecha (vista desde fuera), n = hacia fuera."""
    def __init__(s, o, ang):
        s.o = o; s.n = (math.cos(ang), math.sin(ang), 0.0); s.d = (-s.n[1], s.n[0], 0.0)
    def __call__(s, x, z, fuera=0.0):
        return (s.o[0] + s.d[0]*x + s.n[0]*fuera, s.o[1] + s.d[1]*x + s.n[1]*fuera, s.o[2] + z)

def poli(m, M, pts, fuera, zona):
    m.cara([M(x, z, fuera) for x, z in pts], zona, [(x, z) for x, z in pts])

def extruido(m, M, pts, f0, f1, zona, canto=None):
    """Poligono de fachada con grosor (f1 = cara de fuera)."""
    poli(m, M, pts, f1, zona)
    for i in range(len(pts)):
        a, b = pts[i], pts[(i+1) % len(pts)]
        m.cara([M(*a, f1), M(*a, f0), M(*b, f0), M(*b, f1)], canto or zona)

def arco(ancho, alto, punta=1.25, n=8):
    """Contorno de ventana apuntada: antihorario desde abajo a la izquierda."""
    a = ancho / 2; h = alto - a * punta
    pts = [(-a, 0), (a, 0)]
    for i in range(n + 1):
        w = Z * i / n
        pts.append((a * math.cos(w), h + a * punta * (math.sin(w) ** 0.85 if 0 < i < n else 0)))
    return pts

def ventana(m, M, x, z, ancho, alto, zona="piedra", grosor=0.45, n=6, vidrio=None, parteluz=True):
    """Cristal al fondo y un marco en relieve alrededor."""
    c = [(x + px, z + pz) for px, pz in arco(ancho, alto, n=n)]
    poli(m, M, c, 0.06, vidrio or cristal(.6))
    g = 0.16 * ancho
    e = [(x + px, z + pz) for px, pz in [(px * (1 + 2*g/ancho), pz * (1 + g/alto)) for px, pz in arco(ancho, alto, n=n)]]
    for i in range(1, len(c)):
        j = (i + 1) % len(c)
        if j == 1: continue
        if i == len(c) - 1 and j == 0:
            pass
        A, B, C, D = c[i], e[i], e[j], c[j]
        m.cara([M(*A, grosor), M(*B, grosor), M(*C, grosor), M(*D, grosor)], zona)
        m.cara([M(*A, 0.0), M(*A, grosor), M(*D, grosor), M(*D, 0.0)], zona)
        m.cara([M(*B, grosor), M(*B, 0.0), M(*C, 0.0), M(*C, grosor)], zona)
    if parteluz:
        w = ancho * 0.05
        extruido(m, M, [(x-w, z), (x+w, z), (x+w, z+alto*0.72), (x-w, z+alto*0.72)], 0.05, grosor*0.7, zona)

def roseton(m, M, x, z, r, zona="piedra", grosor=0.45, n=12):
    pc = lambda q, i: (x + q*math.cos(2*Z*i/n), z + q*math.sin(2*Z*i/n))
    poli(m, M, [pc(r, i) for i in range(n)], 0.07, cristal(.6))
    for i in range(n):
        A, B, C, D = pc(r, i), pc(r*1.28, i), pc(r*1.28, i+1), pc(r, i+1)
        m.cara([M(*A, grosor), M(*B, grosor), M(*C, grosor), M(*D, grosor)], zona)
        m.cara([M(*A, 0), M(*A, grosor), M(*D, grosor), M(*D, 0)], zona)
        m.cara([M(*B, grosor), M(*B, 0), M(*C, 0), M(*C, grosor)], zona)
    for i in range(0, n, 2):
        a = 2*Z*i/n; w = r*0.05
        d, q = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        poli(m, M, [(x+d[0]*r*.25-q[0]*w, z+d[1]*r*.25-q[1]*w), (x+d[0]*r-q[0]*w, z+d[1]*r-q[1]*w),
                    (x+d[0]*r+q[0]*w, z+d[1]*r+q[1]*w), (x+d[0]*r*.25+q[0]*w, z+d[1]*r*.25+q[1]*w)], grosor*0.5, zona)

def azar(*k):
    """Numero fijo entre 0 y 1 segun las claves: siempre sale el mismo edificio."""
    h = 2166136261
    for x in k:
        h = ((h ^ (int(x) & 0xffffffff)) * 16777619) & 0xffffffff
        h ^= h >> 13
    h = (h * 0x5bd1e995) & 0xffffffff
    return ((h ^ (h >> 15)) & 0xffffff) / 0x1000000

def elegir(r, pesos):
    t = sum(p for _, p in pesos) * r
    for k, p in pesos:
        t -= p
        if t <= 0: return k
    return pesos[-1][0]

def interpolar(tabla, x):
    """Curva suave (Hermite) por los puntos [(x, y)]."""
    n = len(tabla)
    if x <= tabla[0][0]: return tabla[0][1]
    if x >= tabla[-1][0]: return tabla[-1][1]
    i = next(k for k in range(n - 1) if tabla[k+1][0] >= x)
    def pend(k):
        a, b = tabla[max(k-1, 0)], tabla[min(k+1, n-1)]
        return (b[1] - a[1]) / (b[0] - a[0])
    (x0, y0), (x1, y1) = tabla[i], tabla[i+1]; h = x1 - x0; t = (x - x0) / h
    return ((2*t**3 - 3*t**2 + 1)*y0 + (t**3 - 2*t**2 + t)*h*pend(i) + (3*t**2 - 2*t**3)*y1 + (t**3 - t**2)*h*pend(i+1))

def losa_poligono(m, borde, huecos, altura, zona, paso=4.0):
    """Suelo o azotea: poligono (antihorario) con huecos, relleno con una malla de triangulos. altura: numero o f(x, y)."""
    f = altura if callable(altura) else (lambda x, y: altura)
    def densa(p):
        r = []
        for a, b in zip(p, p[1:] + p[:1]):
            k = max(1, round(math.dist(a, b) / paso))
            r += [(a[0] + (b[0]-a[0])*i/k, a[1] + (b[1]-a[1])*i/k) for i in range(k)]
        return r
    def dentro(p, q):
        c = False
        for a, b in zip(q, q[1:] + q[:1]):
            if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1]) + a[0]: c = not c
        return c
    lazos = [densa(borde)] + [densa(h) for h in huecos]
    pts, ar = [], []
    for l in lazos:
        n = len(pts); pts += l; ar += [(n + i, n + (i+1) % len(l)) for i in range(len(l))]
    xs, ys = [p[0] for p in borde], [p[1] for p in borde]
    x = min(xs) + paso*.5
    while x < max(xs):
        y = min(ys) + paso*.5
        while y < max(ys):
            if min(math.dist((x, y), p) for l in lazos for p in l) > paso*.55: pts.append((x, y))
            y += paso
        x += paso
    v, _, tri, *_ = delaunay_2d_cdt([Vector(p) for p in pts], ar, [], 0, 1e-4)
    for t in tri:
        P = [(v[i].x, v[i].y) for i in t]
        c = (sum(p[0] for p in P)/3, sum(p[1] for p in P)/3)
        if not dentro(c, borde) or any(dentro(c, h) for h in huecos): continue
        if (P[1][0]-P[0][0])*(P[2][1]-P[0][1]) - (P[1][1]-P[0][1])*(P[2][0]-P[0][0]) < 0: P.reverse()
        m.cara([(a, b, f(a, b)) for a, b in P], zona, P)

def zocalo(m, borde, z0, z1, zona, paso=5.0):
    for a, b in zip(borde, borde[1:] + borde[:1]):
        k = max(1, round(math.dist(a, b)/paso))
        for i in range(k):
            u, v = [(a[0] + (b[0]-a[0])*t/k, a[1] + (b[1]-a[1])*t/k) for t in (i, i+1)]
            m.cara([(*u, z0), (*v, z0), (*v, z1), (*u, z1)], zona)

def cinta(m, pts, ancho, zona, arriba=(0, 0, 1)):
    """Tira de hierro que sigue los puntos, visible por las dos caras."""
    for p, q in zip(pts, pts[1:]):
        d = unidad(resta(q, p)); l = cruz(d, arriba)
        l = unidad(l) if punto(l, l) > 1e-6 else (1.0, 0.0, 0.0)
        w = cruz(l, d); a = ancho/2
        c = [suma(p, w, -a), suma(q, w, -a), suma(q, w, a), suma(p, w, a)]
        m.cara(c, zona); m.cara([suma(x, l, -.02) for x in reversed(c)], zona)

RAMA, MATA, FLOR, HOJAS = (6.10, 6.0, 6.82, 6.995), (6.755, 7.505, 6.995, 7.995), (6.505, 7.505, 6.745, 7.995), (7.055, 7.13, 7.47, 7.46)
def lamina(m, p, eje, lado, largo, ancho, trozo, nor=None):
    """Lamina recortada (hojas del atlas) visible por las dos caras: nace en p y crece hacia eje."""
    c0, r0, c1, r1 = [q/8 for q in trozo]; n = unidad(cruz(lado, eje)); T = [(c0, 1 - r1), (c1, 1 - r1), (c1, 1 - r0), (c0, 1 - r0)]
    P = [suma(suma(p, lado, a*ancho/2), eje, h*largo) for a, h in ((-1, 0), (1, 0), (1, 1), (-1, 1))]
    if n[2] < 0: P = [P[1], P[0], P[3], P[2]]; T = [T[1], T[0], T[3], T[2]]; n = (-n[0], -n[1], -n[2])
    for cara, uv, s in ((P, T, 1), ([suma(q, n, -.004) for q in P[::-1]], T[::-1], -1)):
        m.nor[len(m.f)] = nor or (n if s > 0 else (-n[0], -n[1], -n[2])); m.cara(cara, "verde"); m.uv[-1] = uv

def arbol(m, x, y, lejos, h=7.0, z=.2):
    """Arbol con tronco, ramas y hojas recortadas."""
    k = int(x*7 + y*13); zc = z + h*.64; R, H = h*.33, h*.33
    q = (x + .25*(azar(k, 1) - .5), y + .25*(azar(k, 2) - .5), z + h*.42)
    viga(m, (x, y, z - .1), q, h*.030, h*.020, "tierra", 5 if lejos else 7)
    for i in range(3 if lejos else 6):
        a = 2*Z*(i + .6*azar(k, i, 3))/(3 if lejos else 6); r = R*(.45 + .25*azar(k, i, 4))
        viga(m, q, (x + r*math.cos(a), y + r*math.sin(a), z + h*(.62 + .18*azar(k, i, 5))), h*.014, h*.004, "tierra", 3 if lejos else 5)
    n = 34 if lejos else 110
    for i in range(n):
        u = 1 - 2*(i + .5)/n; a = 2.399963*i + azar(k, i, 6); s = math.sqrt(1 - u*u)
        d = (s*math.cos(a), s*math.sin(a), u); f = .30 + .28*azar(k, i, 7)
        p = (x + R*d[0]*f, y + R*d[1]*f, zc + H*d[2]*f)
        e = unidad((d[0] + .7*(azar(k, i, 8) - .5), d[1] + .7*(azar(k, i, 9) - .5), d[2]*.75 + .30))
        w = unidad((azar(k, i, 10) - .5, azar(k, i, 11) - .5, azar(k, i, 12) - .5)); w = unidad(cruz(e, w)); L = h*(.34 if lejos else .25)*(.85 + .3*azar(k, i, 13))
        lamina(m, p, e, w, L, L*(.95 if lejos else .78), RAMA, unidad((d[0], d[1], d[2] + .55)))

def matas(m, pts, lejos, alto=.9, z=.3, flores=.25):
    """Hierbas altas y flores: dos laminas cruzadas en cada punto."""
    for i, (x, y) in enumerate(pts):
        if lejos and i % 3: continue
        a = azar(i, 91)*Z; h = alto*(.7 + .6*azar(i, 92)); t = FLOR if azar(i, 93) < flores else MATA
        for b in (a, a + Z/2): lamina(m, (x, y, z - .03), (0, 0, 1), (math.cos(b), math.sin(b), 0), h, h*.62, t, (0, 0, 1))

def elipse(m, M, x, z, a, b, f, zona, n=14, giro=0.0):
    poli(m, M, [(x + a*math.cos(2*Z*i/n + giro), z + b*math.sin(2*Z*i/n + giro)) for i in range(n)], f, zona)


# ------------------------------------------------------------------ esculturas y sombreado suave
def capsula(m, p, q, r0, r1, n=10):
    """Capsula cerrada de p a q (radios r0 y r1): pieza para esculpir."""
    d = resta(q, p); L = math.sqrt(punto(d, d)); d = unidad(d) if L > 1e-6 else (0, 0, 1)
    a = unidad(cruz(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))); b = cruz(d, a)
    an = [(-r0*math.cos(Z/2*k/3), r0*math.sin(Z/2*k/3)) for k in range(4)] + [(L + r1*math.sin(Z/2*k/3), r1*math.cos(Z/2*k/3)) for k in range(4)]
    P = lambda o, r, i: suma(suma(suma(p, d, o), a, r*math.cos(2*Z*i/n)), b, r*math.sin(2*Z*i/n))
    for (o0, s0), (o1, s1) in zip(an, an[1:]):
        for i in range(n):
            c = [P(o0, s0, i), P(o0, s0, i+1), P(o1, s1, i+1), P(o1, s1, i)]
            if s0 < 1e-6: c = [c[0], c[2], c[3]]
            elif s1 < 1e-6: c = c[:3]
            m.v += c; k = len(m.v); m.f.append(tuple(range(k - len(c), k)))

_MOLDES = {}
def esculpir(clave, piezas, voxel, tris, suave=4):
    """Funde capsulas [(p, q, r0, r1)] en una sola piel organica. Devuelve [triangulos] y lo guarda por clave."""
    if clave in _MOLDES: return _MOLDES[clave]
    t = Malla()
    for p in piezas: capsula(t, *p)
    me = bpy.data.meshes.new("molde"); me.from_pydata(t.v, [], t.f)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("molde", me); bpy.context.scene.collection.objects.link(o)
    a = o.modifiers.new("r", "REMESH"); a.mode = "VOXEL"; a.voxel_size = voxel
    a = o.modifiers.new("s", "SMOOTH"); a.factor = .5; a.iterations = suave
    dg = bpy.context.evaluated_depsgraph_get(); n = sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).data.polygons)
    a = o.modifiers.new("d", "DECIMATE"); a.ratio = min(1, tris/max(n, 1))
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg).data
    r = [[tuple(e.vertices[i].co) for i in p.vertices] for p in e.polygons if p.area > 1e-9]
    bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    _MOLDES[clave] = r
    return r

def poner(m, molde, M, x, z, k, f, zona, espejo=False, giro=0.0, fondo=1.0):
    """Coloca una escultura (x derecha, y hacia fuera, z arriba) sobre un marco de fachada, a escala k."""
    e = -1 if espejo else 1; co, se = math.cos(giro), math.sin(giro)                                   # (x, fuera, z) es una terna zurda: hay que invertir el giro
    for c in molde:
        p = [M(x + (e*a*co - h*se)*k, z + (e*a*se + h*co)*k, f + y*k*fondo) for a, y, h in c]
        m.cara(p if espejo else p[::-1], zona)

def suavizar(me, m, grados):
    """Normales suaves entre caras que se tocan con menos de esos grados; las aristas vivas se quedan vivas."""
    cl = lambda p: (round(p[0]*500), round(p[1]*500), round(p[2]*500)); lim = math.cos(math.radians(grados))
    N, en = [], {}
    for i, f in enumerate(m.f):
        P = [m.v[j] for j in f]; n = (0., 0., 0.)
        for a in range(1, len(P) - 1): n = suma(n, cruz(resta(P[a], P[0]), resta(P[a+1], P[0])))
        N.append((unidad(n), math.sqrt(punto(n, n))))
        for p in P: en.setdefault(cl(p), []).append(i)
    r = []
    for i, f in enumerate(m.f):
        n = N[i][0]
        if i in m.nor: r += [m.nor[i]]*len(f); continue
        for j in f:
            t = (0., 0., 0.)
            for k in en[cl(m.v[j])]:
                if punto(N[k][0], n) > lim: t = suma(t, N[k][0], N[k][1] + 1e-9)
            r.append(unidad(t) if punto(t, t) > 0 else n)
    me.polygons.foreach_set("use_smooth", [True]*len(me.polygons))
    if hasattr(me, "use_auto_smooth"): me.use_auto_smooth = True
    me.normals_split_custom_set(r)

# ================================================================== TORRE AGBAR (hoy Torre Glories)
# Real: 144,4 m de alto, planta eliptica de 39,4 x 35,4 m, fachada de modulos cuadrados de 92,5 cm.
AG_ALTO, AG_A, AG_B, AG_MOD = 144.4, 19.7, 17.7, 0.925
AG_CURVA = [(0, .985), (.22, 1), (.45, 1), (.585, .975), (.72, .895), (.79, .815), (.856, .705), (.924, .545), (.965, .39), (.985, .27), (.996, .15), (1, .05)]
AG_FRIOS_BAJO = [("p_azul", 4), ("p_anil", 2.2), ("p_petroleo", 3), ("p_mar", 2.5), ("p_cielo", 2.2), ("p_claro", 1.5), ("p_vivo", .35), ("p_gris", 1)]
AG_FRIOS_ALTO = [("p_azul", 2.2), ("p_petroleo", 2), ("p_cielo", 5), ("p_claro", 1.8), ("p_gris", 4.5), ("p_pizarra", 1.5), ("p_anil", .7)]
AG_CALIDOS = [("p_rojo", 3), ("p_teja", 3.5), ("p_vino", 3), ("p_oxido", 2), ("p_rosa", .7)]

def ag_color(a, h, i, j):
    """Color del modulo: brasas en la base que suben en lenguas, azules encima, claros arriba."""
    fuego = .185 + .045*math.sin(2*a + 1.0) + .035*math.sin(5*a + .4) + .03*math.sin(9*a + 2)
    fuego += .16*max(0, math.cos(a - 4.35))**14 + .13*max(0, math.cos(a - 1.2))**18 + .10*max(0, math.cos(a - 2.9))**20
    calor = 1/(1 + math.exp((h - fuego)/.018))
    for a0, h0, da, dh in ((4.75, .79, .13, .085), (5.35, .56, .10, .035), (1.7, .72, .14, .07), (3.1, .60, .10, .05), (.35, .66, .12, .05), (2.3, .47, .09, .04)):
        d = math.remainder(a - a0, 2*Z)
        calor = max(calor, .8*math.exp(-(d/da)**2 - ((h - h0)/dh)**2))
    if azar(i, j, 1) < calor*.93 + .008:
        c = elegir(azar(i, j, 2), AG_CALIDOS)
        return "rojoluz" if LUCES and h*AG_ALTO > 5 and c in ("p_rojo", "p_vino") and azar(i, j, 3) < .75 else c
    k = min(1, max(0, (h - .2)/.55))
    return elegir(azar(i, j, 4), AG_FRIOS_ALTO if azar(i, j, 5) < k else AG_FRIOS_BAJO)

def torre_agbar(lejos):
    m = Malla()
    radio = lambda z: interpolar(AG_CURVA, z/AG_ALTO)
    P = lambda a, z, f=0.0: ((AG_A*radio(z) + f)*math.cos(a), (AG_B*radio(z) + f)*math.sin(a), z)
    N, paso = 128, AG_MOD                                # el modelo lejano lleva los mismos modulos y colores
    z_cupula, z0 = 110*AG_MOD, 0.2
    filas = int(110/(paso/AG_MOD))
    ang = [2*Z*i/N for i in range(N + 1)]
    # fachada: cada modulo de 92,5 cm tiene su color; casi un 30 % son ventanas repartidas sin orden
    for j in range(filas):
        za, zb = max(z0, j*paso), (j + 1)*paso; fila = []
        for i in range(N):
            a = (ang[i] + ang[i+1])/2
            z = ag_color(a, (za + zb)/2/AG_ALTO, i, j)
            r = azar(i, j, 7)
            if za > 5 and r < .28: z = "luz" if LUCES and azar(i, j, 8) < .42 else "vidrio"
            fila.append(z)
        i = 0
        while i < N:                                                  # de lejos se juntan los modulos vecinos del mismo color (hasta 4)
            k = i + 1
            while lejos and k < N and k - i < 4 and fila[k] == fila[i]: k += 1
            m.cara([P(ang[i], za), P(ang[k], za), P(ang[k], zb), P(ang[i], zb)], fila[i]); i = k
    # cupula de vidrio y acero
    k, n = 24, 64
    zs = [z_cupula + (AG_ALTO - z_cupula)*(1 - (1 - t/k)**1.5) for t in range(k + 1)]
    for t in range(k):
        for i in range(n):
            a, b = 2*Z*i/n, 2*Z*(i+1)/n; r = azar(i, t, 11)
            z = "luz" if LUCES and r < .10 else ("cupula" if r < .45 else "celeste" if r < .72 else "agua" if r < .86 else "gris")
            m.cara([P(a, zs[t]), P(b, zs[t]), P(b, zs[t+1]), P(a, zs[t+1])], z)
    m.cara([P(2*Z*i/16, AG_ALTO) for i in range(16)], "gris")
    # segunda piel: lamas de vidrio inclinadas y una pasarela por planta
    n = 48 if lejos else 72
    zl = [4.2 + AG_MOD*i for i in range(int((AG_ALTO - 6)/AG_MOD))]
    for q, z in enumerate(zl):
        planta = q % 4 == 0
        s, dz = (.42, .07) if planta else (.13, .10)
        for i in range(n):
            a, b = 2*Z*i/n, 2*Z*(i+1)/n
            m.cara([P(a, z, s), P(b, z, s), P(b, z + dz, .0), P(a, z + dz, .0)], "gris")
            if planta:
                m.cara([P(a, z - .16, s), P(b, z - .16, s), P(b, z, s), P(a, z, s)], "gris")
                if not lejos: m.cara([P(a, z - .16, .0), P(b, z - .16, .0), P(b, z - .16, s), P(a, z - .16, s)], "marino")
    # antenas
    if not lejos:
        for x, y, h in ((1.2, .3, 5.0), (-1.0, -.6, 3.6), (.1, 1.1, 3.0)):
            viga(m, (x, y, AG_ALTO - .5), (x, y, AG_ALTO + h), .09, .05, "gris", 4)
    ag_entrada(m, P, lejos); ag_jardin(m, P, lejos)
    return m

def ag_entrada(m, P, lejos):
    """Planta baja y acceso de Diagonal, segun fotos: escamas de vidrio mate, puerta giratoria, puertas acristaladas y marquesina en brazo curvo."""
    E = lambda x, z, f=0.0: P(-Z/2 + x/19.0, z, f)                    # x: metros a lo largo de la fachada desde el eje de la entrada
    vanos = ((-4.3, -1.7), (-.15, 2.95), (4.3, 6.3))                   # puertas de vidrio, giratoria, cristalera
    libre = lambda x0, x1: not any(x1 > a and x0 < b for a, b in vanos)
    # escamas: laminas de vidrio que se montan unas sobre otras hasta la primera pasarela
    n = 48 if lejos else 100; filas = 4 if lejos else 9; z0, z1 = .2, 4.05
    for i in range(n):
        x0, x1 = [19.0*(2*Z*(i + e)/n - Z) for e in (0, 1)]; xs = [x0, x1]
        for a, b in vanos:                                            # las laminas se recortan contra el marco del hueco
            if x0 < a < x1: xs = [x0, a]
            if x0 < b < x1: xs = [b, x1]
        x0, x1 = xs
        for j in range(filas):
            h = (z1 - z0)/filas; za = z0 + h*j; zb = za + h*1.12
            if x1 - x0 < .03 or (not libre(x0 + .01, x1 - .01) and za < 3.3): continue
            c = elegir(azar(i//2, j//3, 101), [("p_gris", 7), ("p_claro", 2.5), ("p_vino", 1.6), ("p_gris", .6 if abs(x0) > 9 else 0), ("p_rosa", 1.2)]) if azar(i, j, 102) < .9 else "p_gris"
            m.cara([E(x0, za, .34), E(x1, za, .34), E(x1, zb, .12), E(x0, zb, .12)], c)
            if not lejos: m.cara([E(x1, za, .34), E(x0, za, .34), E(x0, za, .28), E(x1, za, .28)], "p_blanco")
    def panel(x0, x1, za, zb, f, zona, k=1):
        for q in range(k): a, b = x0 + (x1-x0)*q/k, x0 + (x1-x0)*(q+1)/k; m.cara([E(a, za, f), E(b, za, f), E(b, zb, f), E(a, zb, f)], zona)
    def barra(x0, x1, za, zb, f0, f1, zona):
        m.cara([E(x0, za, f1), E(x1, za, f1), E(x1, zb, f1), E(x0, zb, f1)], zona)
        m.cara([E(x0, za, f0), E(x0, za, f1), E(x0, zb, f1), E(x0, zb, f0)], zona); m.cara([E(x1, za, f1), E(x1, za, f0), E(x1, zb, f0), E(x1, zb, f1)], zona)
        m.cara([E(x0, zb, f1), E(x1, zb, f1), E(x1, zb, f0), E(x0, zb, f0)], zona); m.cara([E(x0, za, f0), E(x1, za, f0), E(x1, za, f1), E(x0, za, f1)], zona)
    for a, b, hojas in ((-4.3, -1.7, 2), (4.3, 6.3, 2)):              # puertas y cristalera con la carpinteria roja detras
        panel(a, b, .2, 3.35, .10, "p_pizarra", 2)
        for q in range(hojas + 1): x = a + (b-a)*q/hojas; barra(x - .05, x + .05, .2, 3.4, .1, .36, "p_blanco")
        barra(a, b, 3.35, 3.5, .1, .36, "p_blanco"); barra(a, b, .2, .32, .1, .3, "p_blanco")
        if not lejos:
            for q in range(hojas):
                x = a + (b-a)*q/hojas; w = (b-a)/hojas
                for u0, u1, v0, v1 in ((.12, .24, .32, 3.3), (w-.24, w-.12, .32, 3.3), (.24, w-.24, 3.15, 3.3), (.24, w-.24, .32, .5), (.24, w-.24, 2.45, 2.55)): barra(x+u0, x+u1, v0, v1, .1, .16, "p_rojo")
                barra(x + (w - .38 if q == 0 else .34), x + (w - .34 if q == 0 else .38), .95, 1.75, .16, .26, "p_blanco")
    # puerta giratoria: tambor con dintel blanco curvo
    cx, cy, _ = E(1.4, 0, -.15); R = 1.36; k = 10 if lejos else 20
    panel(-.15, 2.95, .2, 4.05, .08, "p_vino", 2)
    arc = [(cx + R*math.cos(Z + Z*i/k), cy + R*math.sin(Z + Z*i/k)) for i in range(k + 1)]
    for i in range(k):
        (xa, ya), (xb, yb) = arc[i], arc[i+1]; lado = i < k*.26 or i >= k*.74
        if lado: m.cara([(xa, ya, .2), (xb, yb, .2), (xb, yb, 2.72), (xa, ya, 2.72)], "p_pizarra")
        o = lambda x, y, r: (cx + (x-cx)*r, cy + (y-cy)*r)
        A, B, C, D = o(xa, ya, 1.05), o(xb, yb, 1.05), o(xb, yb, .5), o(xa, ya, .5)
        m.cara([(*A, 2.7), (*B, 2.7), (*B, 3.5), (*A, 3.5)], "p_blanco"); m.cara([(*A, 3.5), (*B, 3.5), (cx, cy + .1, 3.5)], "p_blanco"); m.cara([(*B, 2.7), (*A, 2.7), (cx, cy + .1, 2.7)], "p_claro")
    for i in (0, round(k*.26), round(k*.74), k): x, y = arc[i]; viga(m, (x, y, .2), (x, y, 2.75), .07, .07, "p_blanco", 4)
    viga(m, (cx, cy - .2, .2), (cx, cy - .2, 2.7), .06, .06, "p_blanco", 6)
    for q in range(4):                                                # hojas giratorias, con su marco
        a = -Z/2 + .5 + q*Z/2; d = (math.cos(a), math.sin(a)); s = (d[1], -d[0]); r = R*.9; c = (cx, cy - .2)
        if d[1] > .3: r = .5
        for e in (1, -1):
            w = [(c[0], c[1], .3), (c[0] + d[0]*r, c[1] + d[1]*r, .3), (c[0] + d[0]*r, c[1] + d[1]*r, 2.6), (c[0], c[1], 2.6)]; w = [suma(p, (*s, 0), .02*e) for p in w]
            m.cara(w if e > 0 else w[::-1], "vidrio")
        if not lejos:
            p = (c[0] + d[0]*r, c[1] + d[1]*r); viga(m, (*p, .25), (*p, 2.65), .045, .045, "p_blanco", 4)
            for z in (.32, 1.2, 2.6): viga(m, (*c, z), (*p, z), .035, .035, "p_blanco", 4)
    if not lejos:                                                     # rotulo: trazos rectos sobre el dintel
        L = {"T": "0222 1210", "O": "0002 0222 2220 2000", "R": "0002 0222 2221 2101 1120", "E": "0002 0222 0121 0020", "A": "0002 0222 2220 0121", "G": "2202 0200 0020 2021 2111", "B": "0002 0212 1221 2101 2120 2000 "}
        x = -.86
        for ch in "TORRE AGBAR":
            for tr in L.get(ch, "").split():
                p = []
                for a, b in (tr[:2], tr[2:]):
                    an = -Z/2 + (x + int(a)*.045)/(R*1.06); p.append((cx + (R*1.06)*math.cos(an), cy + (R*1.06)*math.sin(an), 3.03 + int(b)*.09))
                d = unidad(resta(p[1], p[0])); nn = unidad((p[0][0] - cx, p[0][1] - cy, 0)); w = cruz(nn, d)
                m.cara([suma(p[0], w, -.013), suma(p[1], w, -.013), suma(p[1], w, .013), suma(p[0], w, .013)], "negro") if True else None
            x += .16
    # marquesina: brazo de lamas que nace en el jardin, sube girando con la torre y acaba en punta pasada la puerta
    a0, a1 = math.radians(-147), math.radians(-64); N = 34 if lejos else 104
    def eje(t):
        a = a0 + (a1 - a0)*t; w = interpolar([(0, .9), (.25, 1.5), (.55, 2.25), (.78, 2.35), (.92, 1.3), (1, .12)], t)      # medio ancho
        f = interpolar([(0, 5.0), (.3, 4.3), (.6, 3.1), (.8, 2.75), (1, 2.0)], t); z = interpolar([(0, .15), (.12, .95), (.3, 2.3), (.5, 3.55), (.68, 4.3), (.85, 4.6), (1, 4.7)], t)
        return a, w, f, z
    def Q(t, u, h=0.0):                                               # u: -1 junto a la torre, 1 fuera
        a, w, f, z = eje(t); f = max(f + u*w, .55); return P2(a, f, z + h - .22*u*u)
    P2 = lambda a, f, z: ((AG_A*.985 + f)*math.cos(a), (AG_B*.985 + f)*math.sin(a), z)
    U = (-1, -.33, .33, 1)
    for i in range(N):
        t0, t1 = i/N, (i + 1)/N; tm = t0 + (t1 - t0)*.55
        for u0, u1 in zip(U, U[1:]):
            m.cara([Q(t0, u1), Q(t1, u1), Q(t1, u0), Q(t0, u0)], "p_claro")          # vidrio, por arriba
            m.cara([Q(t0, u0, -.03), Q(t1, u0, -.03), Q(t1, u1, -.03), Q(t0, u1, -.03)], "p_gris")
            if lejos: continue
            m.cara([Q(t0, u0, -.20), Q(tm, u0, -.20), Q(tm, u1, -.20), Q(t0, u1, -.20)], "p_blanco")     # lama por debajo
            m.cara([Q(t0, u1, -.20), Q(t0, u1, -.03), Q(t0, u0, -.03), Q(t0, u0, -.20)], "p_claro"); m.cara([Q(tm, u0, -.20), Q(tm, u0, -.03), Q(tm, u1, -.03), Q(tm, u1, -.20)], "p_claro")
        if not lejos:
            for u in (-1, 1):
                c = [Q(t0, u, -.20), Q(tm, u, -.20), Q(tm, u, .06), Q(t0, u, .06)]; m.cara(c if u > 0 else c[::-1], "p_blanco")
    k = 14 if lejos else 36                                           # viga de acero sobre las lamas
    for i in range(k):
        t0, t1 = .015 + .93*i/k, .015 + .93*(i+1)/k; g = lambda t: .10 + .42*math.sin(Z*min(1, t*1.05))**.6; b = .22
        G = lambda t, s, h: suma(Q(t, 0, h), (math.cos(eje(t)[0]), math.sin(eje(t)[0]), 0), s*b)
        m.cara([G(t0, 1, 0), G(t1, 1, 0), G(t1, 1, g(t1)), G(t0, 1, g(t0))], "p_pizarra"); m.cara([G(t1, -1, 0), G(t0, -1, 0), G(t0, -1, g(t0)), G(t1, -1, g(t1))], "p_pizarra")
        m.cara([G(t0, 1, g(t0)), G(t1, 1, g(t1)), G(t1, -1, g(t1)), G(t0, -1, g(t0))], "p_gris")
    if LUCES:                                                         # focos bajo la marquesina
        for t in (.52, .60, .68, .76, .84):
            a, w, f, z = eje(t); x, y, z = Q(t, 0, -.23); m.cara([(x - .14, y + .14, z), (x + .14, y + .14, z), (x + .14, y - .14, z), (x - .14, y - .14, z)], "luz")
    for x, y, w, d, h, z in ((-6.6, -20.2, 1.5, .7, .55, "p_rojo"), (-8.6, -21.6, 1.5, .7, .55, "p_teja"), (-5.6, -18.9, 1.1, .8, 1.1, "p_rojo"), (9.6, -21.2, 1.5, .7, .55, "p_rojo"), (12.2, -20.3, 1.5, .7, .55, "p_anil"), (14.4, -21.6, 1.5, .7, .55, "p_teja")):
        caja(m, x - w/2, x + w/2, y - d/2, y + d/2, .2, .2 + h, z)    # cubos de colores para sentarse
    torno(m, 7.4, -18.4, [(.2, .28), (1.2, .28), (1.25, .2)], 6 if lejos else 10, "p_gris")

def ag_jardin(m, P, lejos):
    """Parcela de 8x8: foso con agua que se estrecha hacia la entrada, pretil de piedra, baranda y cuatro jardines."""
    L = 24.0; borde = [(-L, -L), (L, -L), (L, L), (-L, L)]; ne = 36 if lejos else 72
    A0, A1 = math.radians(-90 + 34), math.radians(270 - 34)
    el = lambda a, f: ((AG_A + f)*math.cos(a), (AG_B + f)*math.sin(a)); an = [A0 + (A1 - A0)*i/ne for i in range(ne + 1)]
    fo = lambda a: .15 + 2.45*math.sin(Z*(a - A0)/(A1 - A0))**.45     # ancho del foso
    hueco = [el(a, fo(a) + .5) for a in an] + [el(a, -.9) for a in an[::-1]]
    losa_poligono(m, borde, [hueco], .2, "suelo", 5); zocalo(m, borde, -.9, .2, "piedra")
    for a, b in zip(an, an[1:]):
        c = [el(q, f) for q, f in ((a, -.9), (a, fo(a)), (b, fo(b)), (b, -.9))]; m.cara([(*p, .13) for p in c], "agua")
        i0, i1, e0, e1 = el(a, fo(a)), el(b, fo(b)), el(a, fo(a) + .5), el(b, fo(b) + .5)
        m.cara([(*i0, .5), (*e0, .5), (*e1, .5), (*i1, .5)], "p_claro"); m.cara([(*i1, .13), (*i0, .13), (*i0, .5), (*i1, .5)], "piedra"); m.cara([(*e0, .2), (*e1, .2), (*e1, .5), (*e0, .5)], "p_claro")
    B = lambda a, h: (*el(a, fo(a) + .75), .2 + h)
    if not lejos:                                                     # baranda
        for a in an[::2]: viga(m, B(a, 0), B(a, 1.05), .035, .035, "p_pizarra", 4)
        for h in (.12, .4, .68, 1.05): cinta(m, [B(a, h) for a in an], .07 if h > 1 else .03, "p_pizarra")
        for a, b in ((an[0], 0), (an[-1], 0)): viga(m, B(a, 1.05), (*el(a, .1), 1.25), .035, .035, "p_pizarra", 4)
    I = 22.9
    for sx in (-1, 1):
        for sy in (-1, 1):
            xc = 11.5 if sy < 0 else 9.0; f = 5.4; q = []
            a_ = math.acos(I/(AG_A + f)); b_ = math.acos(xc/(AG_A + f)); n = 8 if lejos else 16
            q = [(sx*(AG_A + f)*math.cos(a), sy*(AG_B + f)*math.sin(a)) for a in [a_ + (b_ - a_)*i/n for i in range(n + 1)]]
            q = [(x, max(-I, min(I, y))) for x, y in q]
            if I - abs(q[-1][1]) > .05: q.append((sx*xc, sy*I))
            q.append((sx*I, sy*I))
            if sum(a[0]*b[1] - b[0]*a[1] for a, b in zip(q, q[1:] + q[:1])) < 0: q.reverse()
            zocalo(m, q, .2, .42, "p_claro"); losa_poligono(m, q, [], .42, "verde", 4)
            dentro = lambda x, y, g=.5: abs(x) < I - g and abs(y) < I - g and abs(x) > xc + g*.6 and (x/(AG_A + f + g))**2 + (y/(AG_B + f + g))**2 > 1
            brazo = sx < 0 and sy < 0
            for x, y, h in ((20.4, 20.6, 8.6), (20.9, 17.4 if brazo else 14.6, 6.6), (14.6, 21.2, 7.2)): arbol(m, sx*x, sy*y, lejos, h, .42)
            pts = [(sx*(xc + (I - xc)*azar(sx, sy, i, 111)), sy*(9 + (I - 9)*azar(sx, sy, i, 112))) for i in range(150)]
            matas(m, [p for p in pts if dentro(*p)], lejos, .8, .42)
# ================================================================== ARC DE TRIOMF
# Publicado: 29,8 m de alto, 27,7 de ancho y 12,4 de fondo. Todo lo demas, medido sobre fotos de frente y copiado de fotos de detalle.
ESCULTURA = "yeso"
def persona(tipo):
    """Capsulas de una persona de altura 1 (x derecha, y hacia el espectador, z arriba). Posturas copiadas de los frisos y de las Famas."""
    c = []; add = lambda *p: c.append(p); sin, cos = math.sin, math.cos
    T = {   # inclinacion, brazo izq. (codo, mano), brazo der., ropa
        "saluda":   (.03, ((-.17, .03, .62), (-.24, .05, .45)), ((.17, .04, .60), (.27, .07, .44)), "tunica"),
        "nu":       (-.03, ((-.18, .02, .60), (-.27, .05, .46)), ((.15, .08, .64), (.10, .15, .56)), "pano"),
        "reza":     (.02, ((-.15, .06, .60), (.0, .14, .73)), ((.15, .06, .60), (.03, .14, .75)), "tunica"),
        "frente":   (0, ((-.14, .05, .58), (-.06, .13, .50)), ((.14, .05, .58), (.05, .13, .47)), "manto"),
        "jarra":    (-.02, ((-.21, .02, .60), (-.08, .10, .52)), ((.16, .05, .63), (.20, .06, .80)), "banda"),
        "rey":      (0, ((-.17, .06, .60), (-.18, .13, .47)), ((.15, .05, .60), (.12, .12, .50)), "capa"),
        "fama":     (.02, ((-.15, .05, .88), (-.17, .08, 1.06)), ((.15, .05, .60), (.12, .13, .44)), "tunica"),
        "trompeta": (0, ((-.15, .11, .70), (-.03, .19, .84)), ((.15, .11, .70), (.05, .25, .84)), "tunica"),
        "sentado":  (-.02, ((-.18, .06, .46), (-.15, .16, .31)), ((.13, .13, .43), (.05, .21, .37)), "sienta"),
        "sentada":  (.03, ((-.15, .03, .45), (-.17, .10, .28)), ((.16, .08, .46), (.18, .18, .34)), "sientaropa"),
        "reina":    (0, ((-.16, .06, .47), (-.18, .16, .36)), ((.17, .07, .52), (.31, .10, .50)), "sientaropa"),
        "rodillas": (.06, ((-.10, .10, .42), (.06, .17, .42)), ((.15, .10, .42), (.20, .16, .34)), "arrodilla")}
    inc, bi, bd, ropa = T[tipo]; baja = {"sienta": .27, "sientaropa": .27, "arrodilla": .31}.get(ropa, 0); u = lambda x, y, z: (x + inc*(z - baja*.5), y, z - baja)
    mujer = ropa in ("tunica", "manto", "banda", "sientaropa", "arrodilla")
    a, y = (.040, .062) if mujer else (.048, .068)
    add(u(-.045, 0, .53), u(.045, 0, .53), .075, .075); add(u(0, 0, .56), u(0, .005, .68), .078, .070); add(u(-.05, .005, .73), u(.05, .005, .73), y + .012, y + .012); add(u(-.10, 0, .785), u(.10, 0, .785), a, a)
    add(u(0, 0, .80), u(0, .012, .88), .030, .028); add(u(0, .02, .905), u(0, .028, .945), .043, .050); add(u(0, .065, .915), u(0, .072, .93), .012, .012)      # cuello, cabeza y nariz
    add(u(-.02, -.012, .955), u(.02, -.012, .955), .052, .052); add(u(0, -.05, .93), u(0, -.055, .90), .038, .03)                                                # pelo
    if mujer:
        for s in (-1, 1): add(u(s*.040, .058, .735), u(s*.040, .066, .73), .032, .030)
    if tipo in ("rey", "fama", "reina"):                       # corona o diadema
        for e in range(7): add(u(.05*cos(e*.9), -.005 + .05*sin(e*.9), .985), u(.058*cos(e*.9), -.005 + .058*sin(e*.9), 1.02), .012, .010)
    for s, (co, ma) in ((-1, bi), (1, bd)):
        h = u(s*.115, 0, .785); co = (co[0] + inc*.5, co[1], co[2]); ma = (ma[0] + inc*.5, ma[1], ma[2]); add(h, co, .038, .028); add(co, ma, .027, .020); add(ma, suma(ma, unidad(resta(ma, co)), .035), .024, .017)
    pies = lambda s, x, y0: add((x, y0, .022), (x + s*.012, y0 + .06, .016), .022, .018)
    if ropa in ("pano", "banda"):
        for s, kx, ky, px in ((-1, -.055, .05, -.05), (1, .07, .02, .085)):
            add((s*.045, 0, .50), (kx, ky, .28), .058, .042); add((kx, ky, .27), (px, 0, .045), .042, .024); pies(s, px, 0)
        n = 9 if ropa == "banda" else 6; zb = .10 if ropa == "banda" else .33
        for e in range(n): w = Z*2*e/n; add((.075*cos(w), .065*sin(w), .55), (.105*cos(w) + .02, .085*sin(w) + .01, zb + .03*(e % 2)), .020, .026)
        for e in range(3): add((-.085 + .01*e, .055, .53 - .02*e), (.09, .06, .57 - .025*e), .016, .016)
        if ropa == "banda":
            for e in range(4): add((-.10 + .02*e, .03, .79), (.07 + .012*e, .075, .56), .015, .016)
    elif ropa in ("tunica", "manto", "capa"):
        add((0, 0, .50), (inc*-.5, 0, .10), .080, .105); add((.05, .02, .50), (.055, .085, .28), .060, .046); add((.055, .085, .28), (.045, .06, .05), .045, .040)       # una rodilla marcada bajo la tela
        n = 13
        for e in range(n): w = Z*2*e/n; add((.072*cos(w), .062*sin(w), .55), ((.135 + .02*(e % 2))*cos(w), .105*sin(w) + .01, .02), .015, .025)
        for e in range(3): add((-.088, .035, .575 - .022*e), (.088, .05, .555 - .03*e), .015, .015)                                                             # cintura
        for s in (-1, 1): pies(s, s*.045, .085)
        if ropa != "tunica":
            for e in range(6): t = e/5*2 - 1; add((.12*t, -.04 + .03*abs(t), .80), ((.20 if ropa == "capa" else .16)*t, -.05 + .05*abs(t), .02), .030, .040)
            for e in range(3): add((-.11, .03, .77 - .05*e), (.10, .07, .66 - .07*e), .017, .019)
    elif ropa in ("sienta", "sientaropa"):
        for s in (-1, 1):
            k = (s*.095, .19 + .02*s, .27); add((s*.05, 0, .25), k, .068, .050); add(k, (s*.085, .17 + .05*s, .04), .046, .030); pies(s, s*.085, .17 + .05*s)
        add((-.10, -.03, .12), (.10, -.03, .12), .12, .12)                                                                                                       # asiento
        if ropa == "sientaropa":
            for e in range(9): t = e/4 - 1; add((.095*t, .195 - .02*t*t, .275 - .05*t*t), (.145*t, .20 + .025*(e % 2), .03), .024, .028)
            for e in range(5): t = e/2 - 1; add((.075*t, .02, .30 - .03*t*t), (.095*t, .19, .285 - .04*t*t), .035, .032)
        else:
            for e in range(4): add((-.10, .02 + .035*e, .30), (.10, .02 + .035*e, .29), .03, .03)
    else:
        for s in (-1, 1): k = (.10 + .05*s, .12, .10 + .07*s); add((s*.04, 0, .22), k, .062, .05); add(k, (-.02 + .05*s, .0, .05), .046, .035)
        for e in range(9): w = Z*2*e/9; add((.07*cos(w), .06*sin(w), .25), (.17*cos(w) - .01, .11*sin(w) + .03, .02), .03, .03)
    return c
ALTO = {"sentado": .75, "sentada": .75, "reina": .75, "rodillas": .69}

def molde_persona(tipo, lejos):
    return esculpir(("p", tipo, lejos), persona(tipo), .0125, 120 if lejos else 780, 2)

def molde_leon(lejos):
    """Leon rampante mirando a la derecha, en metros (1,65 de alto)."""
    c = []; add = lambda *p: c.append(p)
    add((-.10, 0, .36), (-.02, 0, .50), .27, .26); add((-.02, 0, .50), (.10, 0, .98), .23, .25); add((.12, .10, 1.0), (.12, -.10, 1.0), .17, .17)
    for e in range(11):                                        # melena en mechones gruesos
        w = 2*Z*e/11; add((.16, .12*math.cos(w), 1.32 + .12*math.sin(w)), (-.02 - .07*(e % 2), .30*math.cos(w), 1.30 + .33*math.sin(w)), .13, .075)
    for e in range(7): w = Z*(e/6 - .5); add((.20, .20*math.sin(w), 1.12), (.17 + .05*(e % 2), .27*math.sin(w), .84 - .05*(e % 2)), .09, .045)
    add((.20, 0, 1.36), (.28, 0, 1.36), .20, .185); add((.36, 0, 1.36), (.46, 0, 1.36), .125, .105); add((.34, 0, 1.22), (.43, 0, 1.19), .085, .065); add((.53, 0, 1.41), (.54, 0, 1.41), .045, .045)
    for s in (-1, 1):
        add((.36, s*.09, 1.47), (.41, s*.08, 1.47), .045, .035)
        add((-.05, s*.18, .38), (.25, s*.22, .42), .17, .12); add((.25, s*.22, .42), (.08, s*.22, .12), .095, .065); add((.08, s*.22, .07), (.30, s*.22, .06), .07, .075)
        h = (.55, s*.15, 1.22) if s > 0 else (.58, s*.17, .78); add((.14, s*.17, 1.0), (.36, s*.18, (1.0 + h[2])/2 - .07), .11, .08); add((.36, s*.18, (1.0 + h[2])/2 - .07), h, .075, .055); add(h, (h[0] + .08, h[1], h[2] + .02), .075, .06)
    t = [(-.28, 0, .22), (-.46, 0, .10), (-.60, 0, .22), (-.62, 0, .45), (-.52, 0, .60)]
    for a, b in zip(t, t[1:]): add(a, b, .045, .045)
    add(t[-1], (-.44, 0, .66), .08, .03)
    return esculpir(("leon", lejos), c, .028, 220 if lejos else 1900, 2)

def molde_buey(lejos):
    c = []; add = lambda *p: c.append(p)
    add((-.36, 0, .66), (-.05, 0, .60), .165, .20); add((-.05, 0, .60), (.30, 0, .68), .20, .185); add((.22, 0, .80), (.34, 0, .80), .08, .10); add((.30, 0, .66), (.50, .03, .80), .14, .10); add((.50, .05, .80), (.62, .12, .66), .085, .055)
    for s in (-1, 1): add((.50, .05 + s*.06, .87), (.55, .05 + s*.15, .97), .025, .014)
    for x, s, k in ((-.40, -.08, -.03), (-.33, .09, .04), (.26, -.08, -.03), (.33, .09, .05)): add((x, s, .55), (x + k, s, .28), .085, .045); add((x + k, s, .28), (x, s, .03), .042, .040)
    add((-.49, 0, .70), (-.55, 0, .25), .025, .03); add((-.1, .06, .74), (.2, .08, .74), .12, .12)
    return esculpir(("buey", lejos), c, .02, 120 if lejos else 1000, 2)

def molde_floron(lejos):
    """Floron de hojas del borde del arco, apuntando hacia arriba."""
    c = [((0, 0, 0), (0, .02, .22), .06, .05), ((0, .04, .24), (0, .05, .42), .10, .04)]
    for s in (-1, 1): c += [((s*.04, .02, .16), (s*.19, .06, .24), .06, .06), ((s*.19, .06, .24), (s*.20, .08, .14), .05, .03), ((s*.05, .05, .30), (s*.14, .08, .38), .05, .04)]
    return esculpir(("floron", lejos), c, .022, 30 if lejos else 170, 1)

def molde_aguila(lejos):
    """Remate colgante bajo cada arranque del arco: ave con las alas plegadas."""
    c = [((0, .05, 1.15), (0, .12, .55), .24, .20), ((0, .12, .55), (0, .05, .10), .16, .05), ((0, .14, 1.32), (0, .22, 1.36), .15, .12), ((0, .30, 1.33), (0, .38, 1.24), .06, .02)]
    for s in (-1, 1):
        for e in range(4): c.append(((s*(.20 + .04*e), 0, 1.45 - .04*e), (s*(.12 + .06*e), .02, .45 + .13*e), .085, .035))
    return esculpir(("aguila", lejos), c, .03, 90 if lejos else 800, 2)

def corona(m, x, y, z, r, h, lejos, zona, cima=True):
    """Corona real: aro, florones y casquete."""
    n = 8 if lejos else 24
    torno(m, x, y, [(z, r*.80), (z + h*.05, r*.86), (z + h*.12, r*.80), (z + h*.26, r*.84), (z + h*.31, r*.92), (z + h*.36, r*.86)], n, zona, tapa=False)
    torno(m, x, y, [(z + h*.34, r*.80), (z + h*.60, r*.84), (z + h*.80, r*.60), (z + h*.93, r*.22), (z + h, .02)], n, zona, tapa=False)
    for i in range(8):
        a = 2*Z*i/8; T = Marco((x, y, 0), a); w = r*.27
        p = [(-w*.7, z + h*.34), (w*.7, z + h*.34), (w, z + h*.58), (w*.45, z + h*.60), (0, z + h*.80), (-w*.45, z + h*.60), (-w, z + h*.58)]
        f0, f1 = r*.84, r*1.02; g = lambda q: f0 + (f1 - f0)*(q - z - h*.34)/(h*.46)
        m.cara([T(a_, b_, g(b_)) for a_, b_ in p], zona); m.cara([T(a_, b_, g(b_) - .04) for a_, b_ in reversed(p)], zona)
        if not lejos: b = a + Z/8; bola(m, x + r*.98*math.cos(b), y + r*.98*math.sin(b), z + h*.52, r*.09, r*.09, zona, 6, 4)

def angel(m, x, y, z, ang, lejos, i=0):
    """Las Famas: tunica al viento, alas en alto de plumas largas y, a turnos, corona de laurel o trompeta."""
    M = Marco((x, y, z), ang); E = 2.12; zo = ESCULTURA; tipo = "fama" if i % 2 == 0 else "trompeta"
    torno(m, x, y, [(z - .40, .36), (z - .30, .40), (z - .28, .32), (z - .12, .34), (z + .02, .24), (z + .06, .02)], 6 if lejos else 12, zo, tapa=False)
    poner(m, molde_persona(tipo, lejos), M, 0, z*0, E, .02, zo, espejo=i % 4 > 1)
    altas = [((.07, .84), (.50, 1.12), .085), ((.075, .82), (.485, 1.035), .085), ((.08, .80), (.45, .955), .085), ((.085, .775), (.41, .88), .085), ((.085, .75), (.365, .80), .085), ((.085, .72), (.325, .725), .085)]
    bajas = [((.06, .72), (.30, .655), .09), ((.06, .66), (.285, .575), .09), ((.06, .60), (.265, .49), .09), ((.06, .54), (.25, .405), .085), ((.06, .48), (.245, .31), .08), ((.05, .42), (.25, .20), .075)]
    if lejos: altas, bajas = [((.07, .82), (.49, 1.06), .20), ((.08, .76), (.38, .84), .20)], [((.05, .62), (.28, .52), .28), ((.05, .42), (.25, .24), .14)]
    for s in (1, -1):
        for e, ((a, b), (c, d), w) in enumerate(altas + bajas):
            L = math.hypot(c-a, d-b); q = ((c-a)/L, (d-b)/L); t = (-q[1], q[0]); f = -.13 + .016*e
            p = [(a + q[0]*L*u + t[0]*w*v, b + q[1]*L*u + t[1]*w*v) for u, v in ((0, -.30), (.55, -.52), (.88, -.48), (1.0, -.12), (1.0, .18), (.9, .46), (.5, .50), (0, .30))]
            p = [(s*x_*E, z_*E) for x_, z_ in p]; p = p if s > 0 else p[::-1]
            g = lambda x_: f*E*.5 + .22*abs(x_)*.5           # las puntas se adelantan un poco
            m.cara([M(x_, z_, g(x_)) for x_, z_ in p], zo); m.cara([M(x_, z_, g(x_) - .035) for x_, z_ in reversed(p)], zo)
            if not lejos:
                for u in range(len(p)): a_, b_ = p[u], p[(u+1) % len(p)]; m.cara([M(*a_, g(a_[0])), M(*a_, g(a_[0]) - .035), M(*b_, g(b_[0]) - .035), M(*b_, g(b_[0]))], zo)
    if lejos: return
    for s in (1, -1):                                         # canto de ataque del ala
        q = [(.05, .76), (.13, .885), (.28, .995), (.43, 1.09), (.51, 1.16)]
        for (a, b), (c, d) in zip(q, q[1:]): viga(m, M(s*a*E, b*E, -.10 + .11*a*E), M(s*c*E, d*E, -.10 + .11*c*E), .055, .05, zo, 6)
    e = -1 if i % 4 > 1 else 1
    aro_ = lambda cx, cz, f, R: [viga(m, M(cx + R*math.cos(Z*w/5), cz + R*math.sin(Z*w/5), f), M(cx + R*math.cos(Z*(w+1)/5), cz + R*math.sin(Z*(w+1)/5), f), .05, .05, zo, 5) for w in range(10)]
    if tipo == "fama": aro_(-.17*E*e, 1.16*E, .20, .15); aro_(.12*E*e, .37*E, .33, .16)
    else: viga(m, M(.0, .86*E, .30), M(.10*e, .80*E, 1.05), .03, .04, zo, 7); viga(m, M(.10*e, .80*E, 1.05), M(.12*e, .785*E, 1.25), .04, .13, zo, 8)

def arc_de_triomf(lejos):
    m = Malla(); LA, PI = "tocho", "suelo"
    X, Y, SP, RI, RE = 12.1, 4.7, 10.85, 4.87, 7.25          # medio ancho, medio fondo, arranque del arco, radio del paso y de las dovelas
    TX, TY, H = (8.35, 12.1), 4.45, 25.0
    n = 14 if lejos else 32
    def muro(M, x0, x1, z0, z1, f=0.0, zona=LA, paso=2.2):
        a, b = max(1, math.ceil((x1-x0)/paso - .1)), max(1, math.ceil((z1-z0)/(1.5 if lejos else .75) - .1))
        for i in range(a):
            for j in range(b):
                xa, xb, za, zb = x0+(x1-x0)*i/a, x0+(x1-x0)*(i+1)/a, z0+(z1-z0)*j/b, z0+(z1-z0)*(j+1)/b
                poli(m, M, [(xa, za), (xb, za), (xb, zb), (xa, zb)], f, zona)
    def liston(M, x0, x1, z0, z1, f0, f1, zona=LA):
        k = max(1, round((x1-x0)/5))
        for i in range(k):
            a, b = x0+(x1-x0)*i/k, x0+(x1-x0)*(i+1)/k
            extruido(m, M, [(a, z0), (b, z0), (b, z1), (a, z1)], f0, f1, zona)
    def estrella(M, x, z, f, a=.27):
        """Azulejo dorado con una estrella dentro de un circulo."""
        poli(m, M, [(x-a, z-a), (x+a, z-a), (x+a, z+a), (x-a, z+a)], f, "negro")
        if lejos: elipse(m, M, x, z, a*.86, a*.86, f + .015, "dorado", 8); return
        elipse(m, M, x, z, a*.92, a*.92, f + .012, "dorado", 12); elipse(m, M, x, z, a*.68, a*.68, f + .022, "negro", 12)
        for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)): poli(m, M, [(x + u*a*.84 - .035, z + v*a*.84 - .035), (x + u*a*.84 + .035, z + v*a*.84 - .035), (x + u*a*.84 + .035, z + v*a*.84 + .035), (x + u*a*.84 - .035, z + v*a*.84 + .035)], f + .012, "dorado")
        p = [(x + a*(.60 if e % 2 == 0 else .25)*math.cos(Z/2 + Z*e/5), z + a*(.60 if e % 2 == 0 else .25)*math.sin(Z/2 + Z*e/5)) for e in range(10)]
        for e in range(0, 10, 2): poli(m, M, [(x, z), p[e-1], p[e], p[e+1]], f + .034, "dorado")
    def arquillos(M, x0, x1, z, h, f):
        """Tramo de la imposta junto al arco: figurillas doradas bajo arquillos, sobre fondo oscuro."""
        liston(M, x0, x1, z, z + h, 0, f, "verdeosc"); liston(M, x0, x1, z - .22, z, 0, f + .12); liston(M, x0, x1, z + h, z + h + .16, 0, f + .12); liston(M, x0, x1, z + h + .16, z + h + .32, 0, f + .24)
        k = max(2, round((x1-x0)/(.6 if lejos else .23)))
        for i in range(k):
            c = x0 + (x1-x0)*(i + .5)/k; w = (x1-x0)/k*.36
            if lejos: poli(m, M, [(c-w, z+.1), (c+w, z+.1), (c+w, z+h-.1), (c-w, z+h-.1)], f + .02, "dorado"); continue
            extruido(m, M, [(c-w, z+.08), (c+w, z+.08), (c+w*.55, z+h*.55), (c+w*.8, z+h*.68), (c-w*.8, z+h*.68), (c-w*.55, z+h*.55)], f, f + .06, "dorado"); extruido(m, M, [(c + w*.62*math.cos(2*Z*e/6), z + h*.80 + w*.62*math.sin(2*Z*e/6)) for e in range(6)], f, f + .07, "dorado")
    def cenefa(M, x0, x1, z, h, f, torres=(), hueco=1.75):
        liston(M, x0, x1, z, z + h, 0, f); liston(M, x0, x1, z - .22, z, 0, f + .12); liston(M, x0, x1, z + h, z + h + .16, 0, f + .12); liston(M, x0, x1, z + h + .16, z + h + .32, 0, f + .24)
        k = max(1, int((x1-x0)/.72))
        xs = [x for x in (x0 + (x1-x0)*(i + .5)/k for i in range(k)) if all(abs(abs(x) - t) > hueco for t in torres)]
        for x in xs or [(x0 + x1)/2]: estrella(M, x, z + h/2, f + .02)
    def mensulas(M, x0, x1, z, h, f, paso=.5):
        """Fila de mensulas escalonadas de ladrillo."""
        if lejos: liston(M, x0, x1, z + h*.5, z + h, 0, f*.8); return
        k = max(1, round((x1-x0)/paso))
        for i in range(k):
            c = x0 + (x1-x0)*(i + .5)/k; a = paso*.24
            for e in range(3): extruido(m, M, [(c-a, z + h*e/3), (c+a, z + h*e/3), (c+a, z + h*(e+1)/3), (c-a, z + h*(e+1)/3)], 0, f*(e+1)/3, LA)
        liston(M, x0, x1, z + h, z + h + .14, 0, f + .08)
    def aro(M, x, z, a, b, f, zona="ladrillo", g=.11):
        """Anillo cuadrado de esquinas cortadas, como los de la base."""
        O = lambda A, B, c: [(x-A+c, z-B), (x+A-c, z-B), (x+A, z-B+c), (x+A, z+B-c), (x+A-c, z+B), (x-A+c, z+B), (x-A, z+B-c), (x-A, z-B+c)]
        e, i = O(a, b, a*.5), O(a-g, b-g, a*.4)
        for q in range(8):
            w = (q + 1) % 8
            m.cara([M(*e[q], f), M(*e[w], f), M(*i[w], f), M(*i[q], f)], zona); m.cara([M(*e[q], f), M(*e[q], 0), M(*e[w], 0), M(*e[w], f)], zona); m.cara([M(*i[q], 0), M(*i[q], f), M(*i[w], f), M(*i[w], 0)], zona)
    def talud(M, x0, x1, sal=.62):
        """Zocalo de piedra y pie de ladrillo inclinado."""
        q = lambda za, fa, zb, fb, zo: m.cara([M(x0, za, fa), M(x1, za, fa), M(x1, zb, fb), M(x0, zb, fb)], zo)
        q(.2, sal, .75, sal, PI); q(.75, sal, 2.8, .12, LA); q(2.8, .12, 4.55, .12, LA); q(4.55, .12, 4.7, 0, LA)
    def franjas(M, x0, x1):
        """Panos de ladrillo a rayas entre la base y la imposta."""
        for e in range(5):
            z = 5.0 + e*.92
            liston(M, x0, x1, z, z + .13, 0, .13); liston(M, x0, x1, z + .43, z + .56, 0, .13)
            if lejos: poli(m, M, [(x0, z + .13), (x1, z + .13), (x1, z + .43), (x0, z + .43)], .04, "yeso"); continue
            poli(m, M, [(x0, z + .13), (x1, z + .13), (x1, z + .43), (x0, z + .43)], .015, "terracota")
            k = max(4, round((x1-x0)/.115))
            for i in range(k):                                 # ladrillos amarillentos puestos de canto
                a = x0 + (x1-x0)*(i + .2)/k; b = x0 + (x1-x0)*(i + .8)/k
                poli(m, M, [(a, z + .14), (b, z + .14), (b, z + .42), (a, z + .42)], .10, "yeso")
                m.cara([M(b, z + .14, .10), M(b, z + .14, .015), M(b, z + .42, .015), M(b, z + .42, .10)], "yeso"); m.cara([M(a, z + .14, .015), M(a, z + .14, .10), M(a, z + .42, .10), M(a, z + .42, .015)], "yeso")
    frentes = [Marco((0, -Y, 0), -Z/2), Marco((0, Y, 0), Z/2)]
    curva = lambda r: [(r*math.cos(Z*i/n), SP + r*math.sin(Z*i/n)) for i in range(n + 1)]
    ESC = [(5.55, 0, -.55), (5.32, -.55, -1.0), (5.09, -1.0, -1.45), (RI, -1.45, -Y)]      # el arco se estrecha a escalones
    for M in frentes:
        for s in (-1, 1):
            a, b = sorted((s*5.55, s*X)); muro(M, a, b, .2, SP)
            a, b = sorted((s*RE, s*X)); muro(M, a, b, SP, H)
        c0, c1 = curva(5.55), curva(RE)
        for i in range(n):
            pa, pb = c1[i], c1[i+1]; poli(m, M, [c0[i], pa, pb, c0[i+1]], 0, LA); [poli(m, M, [(pa[0], pa[1] + (18.6 - pa[1])*e/5), (pb[0], pb[1] + (18.6 - pb[1])*e/5), (pb[0], pb[1] + (18.6 - pb[1])*(e + 1)/5), (pa[0], pa[1] + (18.6 - pa[1])*(e + 1)/5)][::-1], 0, LA) for e in range(5) if abs(18.6 - pa[1]) > .01]
        muro(M, -RE, RE, 18.6, H)
        # paso: boveda y jambas escalonadas
        for e, (r, f1, f0) in enumerate(ESC):
            A = curva(r); zo = PI if e < 3 else LA
            for i in range(n): m.cara([M(*A[i], f0), M(*A[i], f1), M(*A[i+1], f1), M(*A[i+1], f0)], zo)
            if e: 
                B = curva(ESC[e-1][0])
                for i in range(n): m.cara([M(*A[i], f1), M(*B[i], f1), M(*B[i+1], f1), M(*A[i+1], f1)], zo)
            for s in (-1, 1):
                for q in range(4):
                    za, zb = .2 + (SP-.2)*q/4, .2 + (SP-.2)*(q+1)/4; c = [M(s*r, za, f0), M(s*r, za, f1), M(s*r, zb, f1), M(s*r, zb, f0)]; m.cara(c if s > 0 else c[::-1], LA)
                if e: a, b = sorted((s*r, s*ESC[e-1][0])); muro(M, a, b, .2, SP, f1)
        for s in (-1, 1):
            a, b = sorted((s*5.5, s*7.3)); talud(M, a, b, .35); arquillos(M, a, b, 9.85, .85, .2); franjas(M, a + .1, b - .1)
            u, v = sorted((s*9.3, s*11.1)); talud(M, u, v, .35); cenefa(M, u, v, 9.85, .85, .2, TX); franjas(M, u, v)
            if not lejos:
                for q in range(4): aro(M, (a + b)/2 - .66 + q*.44, 3.7, .25, .30, .26)
                for q in (-.25, .25): aro(M, (u + v)/2 + q, 3.7, .32, .22, .26)
            mensulas(M, u, v, 20.55, .7, .3); mensulas(M, u, v, 23.9, .75, .35); cenefa(M, u, v, 24.9, .72, .25, TX); liston(M, u, v, H, 25.6, 0, .25)
        # 25 dovelas de piedra gris (contadas en la foto), cada una con un escudo distinto que cuelga hacia el paso
        k = 25; pol = lambda r_, w: (r_*math.cos(w), SP + r_*math.sin(w)); nn = 26 if lejos else 75
        def moldura(perfil, zona):
            """Moldura que recorre el arco. perfil: [(radio, saliente)] de dentro a fuera."""
            for i in range(nn):
                a, b = Z*i/nn, Z*(i+1)/nn
                for (r0, f0), (r1, f1) in zip(perfil, perfil[1:]): m.cara([M(*pol(r0, a), f0), M(*pol(r1, a), f1), M(*pol(r1, b), f1), M(*pol(r0, b), f0)], zona)
        moldura([(5.55, 0), (5.55, .16), (6.80, .20), (6.80, 0)], PI)
        moldura([(6.72, .18), (6.72, .40), (6.80, .50), (6.90, .50), (6.97, .40), (6.99, .26), (7.06, .26), (7.10, .38), (7.20, .42), (7.27, .34), (7.30, 0)][::2 if lejos else 1], "suelo")
        moldura([(5.28, -.30), (5.28, .06), (5.33, .20), (5.42, .27), (5.52, .24), (5.58, .14), (5.60, 0)][::2 if lejos else 1], "cornisa")
        for i in range(k):
            a, b = Z*i/k, Z*(i + 1)/k; c = (a + b)/2; u, v = math.cos(c), math.sin(c)
            E = lambda p, q: (q*u + p*v, SP + q*v - p*u)       # p: a la derecha del escudo; q: radio
            w = .335; con = [E(-w, 6.70), E(-w*1.0, 5.98), E(-w*.86, 5.84), E(0, 5.60), E(w*.86, 5.84), E(w*1.0, 5.98), E(w, 6.70)]
            clave_ = i == k//2
            if clave_: con = [E(-.56, 6.95), E(-.50, 5.80), E(0, 5.42), E(.50, 5.80), E(.56, 6.95)]
            f = .62 if clave_ else .36; extruido(m, M, con, .1, f, "cornisa")
            if lejos: continue
            ce = (sum(p[0] for p in con)/len(con), sum(p[1] for p in con)/len(con)); den = [(ce[0] + (p[0]-ce[0])*.84, ce[1] + (p[1]-ce[1])*.88) for p in con]      # filete del borde
            for e in range(len(con)):
                e1 = (e + 1) % len(con); m.cara([M(*con[e], f + .05), M(*con[e1], f + .05), M(*den[e1], f + .05), M(*den[e], f + .05)], "cornisa"); m.cara([M(*den[e], f + .05), M(*den[e1], f + .05), M(*den[e1], f), M(*den[e], f)], "cornisa"); m.cara([M(*con[e], f), M(*con[e1], f), M(*con[e1], f + .05), M(*con[e], f + .05)], "cornisa")
            R = lambda p0, q0, p1, q1, g=.07: extruido(m, M, [E(p0, q0), E(p1, q0), E(p1, q1), E(p0, q1)], f, f + g, "piedra")
            D = lambda p, q, r_, g=.07, n_=7: extruido(m, M, [E(p + r_*math.cos(2*Z*e/n_), q + r_*math.sin(2*Z*e/n_)) for e in range(n_)], f, f + g, "piedra")
            t = 0 if clave_ else (i*7 + i//3) % 10
            if clave_:
                for q in (-.36, -.12, .12, .36): R(q - .06, 5.85 + abs(q)*-.1 + .05, q + .06, 6.35)
                R(-.05, 6.42, .05, 6.84); R(-.40, 6.58, .40, 6.68)
            elif t == 0:
                for q in (-.18, -.06, .06, .18): R(q - .03, 5.92, q + .03, 6.60)
            elif t == 1:
                for q in (6.0, 6.16, 6.32, 6.48): R(-.24, q, .24, q + .07)
            elif t == 2: R(-.05, 5.86, .05, 6.62); R(-.24, 6.24, .24, 6.34)
            elif t == 3:
                R(-.20, 5.98, .20, 6.28)
                for q in (-.15, 0, .15): R(q - .05, 6.28, q + .05, 6.46 + .08*(q == 0))
            elif t == 4: D(0, 6.28, .20); D(0, 6.28, .10, .12)
            elif t == 5: R(-.24, 6.28, -.03, 6.60); R(.03, 5.96, .24, 6.24); D(.13, 6.44, .09); D(-.13, 6.10, .09)
            elif t == 6: extruido(m, M, [E(-.24, 6.02), E(-.12, 5.94), E(.24, 6.50), E(.12, 6.60)], f, f + .07, "piedra"); D(-.14, 6.46, .07); D(.14, 6.06, .07)
            elif t == 7: R(-.03, 5.92, .03, 6.22); D(0, 6.40, .19, .08, 6); D(-.13, 6.24, .09); D(.13, 6.24, .09)
            elif t == 8:
                for p, q in ((-.14, 6.48), (.14, 6.48), (-.14, 6.24), (.14, 6.24), (0, 6.02)): D(p, q, .085)
            else: D(-.02, 6.22, .15, .09); D(.10, 6.42, .09, .11); R(-.20, 5.98, -.12, 6.30); R(.02, 5.92, .10, 6.12); R(-.24, 6.30, -.17, 6.52)      # un leon
        for i in range(1, k):                                   # en cada junta, un taco y un floron
            c = Z*i/k; u, v = math.cos(c), math.sin(c); E = lambda p, q: (q*u + p*v, SP + q*v - p*u)
            if not lejos: extruido(m, M, [E(-.09, 6.74), E(-.09, 7.24), E(.09, 7.24), E(.09, 6.74)][::-1], .2, .58, "piedra")
            if abs(i - k/2) > 1: poner(m, molde_floron(lejos), M, *pol(7.26, c), 1.0, .16, "cornisa", giro=c - Z/2)
        p = M(0, 0, .30); corona(m, p[0], p[1], 17.98, .66, .85, lejos, "cornisa")
        for s in (-1, 1): poner(m, molde_aguila(lejos), M, s*6.35, 9.0, 1.15, .22, "cornisa")
        # lazos de ladrillo en las enjutas, unidos por diagonales, con centro de ceramica verde
        for s in (-1, 1):
            nudos = [(s*4.9, 19.55), (s*6.6, 19.55), (s*6.6, 17.75)]
            for x, z in nudos:
                if lejos: extruido(m, M, [(x-.35, z-.35), (x+.35, z-.35), (x+.35, z+.35), (x-.35, z+.35)], 0, .13, "ladrillo"); elipse(m, M, x, z, .15, .15, .14, "verdecont", 6); continue
                aro(M, x, z, .36, .36, .17, "ladrillo", .13); elipse(m, M, x, z, .15, .15, .08, "verdecont", 8)
                for dx, dz in ((.62, 0), (-.62, 0), (0, .62), (0, -.62)): poli(m, M, [(x+dx-.14, z+dz), (x+dx, z+dz-.14), (x+dx+.14, z+dz), (x+dx, z+dz+.14)], .10, "ladrillo")
            if lejos: d_ = [(nudos[0][0] - .13, nudos[0][1]), (nudos[2][0] - .13, nudos[2][1]), (nudos[2][0] + .13, nudos[2][1]), (nudos[0][0] + .13, nudos[0][1])]; poli(m, M, d_, .07, "ladrillo")
            else:
                for (x0, z0), (x1, z1) in ((nudos[0], nudos[2]), ((s*3.7, 20.4), nudos[0]), (nudos[1], (s*7.2, 18.65)), (nudos[1], (s*5.75, 20.4)), (nudos[0], (s*3.9, 18.9))):
                    L = int(math.hypot(x1-x0, z1-z0)/.26)
                    for e in range(2, L - 1):
                        x, z = x0 + (x1-x0)*e/L, z0 + (z1-z0)*e/L; extruido(m, M, [(x-.12, z-.10), (x+.12, z-.10), (x+.12, z+.10), (x-.12, z+.10)], 0, .11, "ladrillo")
        # friso
        mensulas(M, -7.1, 7.1, 20.55, .7, .4); liston(M, -7.0, 7.0, 21.35, 23.55, 0, .14, ESCULTURA); liston(M, -7.1, 7.1, 21.25, 21.4, 0, .5, PI)
        # Grupos sacados de sus fotos del friso: reina en el centro, dos sentados a los lados, el rey con capa y el buey a la derecha
        F = [(-6.5, "jarra", 0, 1), (-5.95, "reza", 1, .97), (-5.0, "frente", 0, 1), (-4.5, "saluda", 1, .98), (-4.0, "manto", 0, .96), (-3.42, "nu", 0, 1), (-2.95, "saluda", 0, 1), (-1.98, "nu", 0, .98), (-1.62, "reza", 1, .95), (-1.14, "frente", 1, .93),
             (-.74, "sentado", 0, 1.05), (.76, "sentada", 0, 1.02), (1.04, "nu", 1, .86), (1.45, "frente", 0, .97), (1.98, "rodillas", 1, 1.05), (2.36, "nu", 0, .55), (2.92, "rey", 0, 1.03), (3.78, "buey", 0, .74), (4.42, "jarra", 1, 1), (4.85, "saluda", 1, .98), (5.32, "reza", 0, .97), (6.3, "frente", 1, 1)]
        if M is frentes[1]: F = [(-x_, t, 1 - e_, k_) for x_, t, e_, k_ in F]      # la cara norte repite la composicion en espejo (la real es otra escena)
        for x, t, e_, k_ in F:
            t = "frente" if t == "manto" else t
            poner(m, molde_buey(lejos) if t == "buey" else molde_persona(t, lejos), M, x, 21.42, 1.93*k_, .24, ESCULTURA, espejo=bool(e_), fondo=1.15)
        nl = 12 if lejos else 28
        elipse(m, M, 0, 23.72, .74, .74, .23, ESCULTURA, nl); extruido(m, M, [(.60*math.cos(2*Z*e/nl), 23.72 + .60*math.sin(2*Z*e/nl)) for e in range(nl)], .23, .28, ESCULTURA)
        p = M(0, 0, .05); torno(m, p[0], p[1], [(19.75, .08), (20.0, .35), (20.3, .55), (20.3, .72), (20.7, .82), (20.7, 1.0), (21.1, 1.08), (21.45, 1.12)], 8 if lejos else 20, LA)
        torno(m, p[0], p[1], [(21.45, 1.02), (21.62, 1.0), (21.64, .84), (21.86, .82)], 8 if lejos else 20, ESCULTURA)
        if not lejos:
            for q in range(24):                                 # dientes de la peana
                a = 2*Z*q/24; T = Marco((p[0], p[1], 0), a); extruido(m, T, [(-.07, 20.78), (.07, 20.78), (.07, 21.02), (-.07, 21.02)], 1.0, 1.13, LA)
                if q % 2 == 0: extruido(m, T, [(-.09, 20.36), (.09, 20.36), (.09, 20.62), (-.09, 20.62)], .7, .92, LA)
        poner(m, molde_persona("reina", lejos), M, 0, 21.84, 2.5, .38, ESCULTURA)
        # cornisa de arriba, interrumpida en el centro por el escudo
        for s in (-1, 1):
            a, b = sorted((s*2.05, s*7.1)); mensulas(M, a, b, 23.9, .75, .5); cenefa(M, a, b, 24.9, .72, .35, TX)
            a, b = sorted((s*.92, s*1.92)); liston(M, a, b, 24.62, 25.02, -.02, .80); m.cara([M(a, 25.02, .80), M(b, 25.02, .80), M(b, 25.02, -.02), M(a, 25.02, -.02)], LA); m.cara([M(b, 24.62, .8), M(a, 24.62, .8), M(a, 24.62, 0), M(b, 24.62, 0)], LA); mensulas(M, a, b, 23.85, .7, .60)
        extruido(m, M, [(-.80, 24.0), (.80, 24.0), (.80, 24.62), (0, 24.98), (-.80, 24.62)], 0, .2, LA); extruido(m, M, [(-.85, 24.60), (0, 24.96), (.85, 24.60), (.85, 24.74), (0, 25.10), (-.85, 24.74)], 0, .42, LA)
        poli(m, M, [(-2.05, H), (2.05, H), (2.05, H + .02), (-2.05, H + .02)], .02, LA)
        liston(M, -7.1, 7.1, H, 25.94, -.5, -.02); m.cara([M(7.1, H, -.5), M(-7.1, H, -.5), M(-7.1, 25.94, -.5), M(7.1, 25.94, -.5)], LA); m.cara([M(-7.1, 25.94, -.02), M(7.1, 25.94, -.02), M(7.1, 25.94, -.5), M(-7.1, 25.94, -.5)], LA)
        es = lambda g: [(0, 25.32 + g*1.3), (.26, 25.50 + g*.9), (.46 - g*.7, 25.80 + g*.3), (.52 - g, 26.15), (.52 - g, 26.95 - g), (-.52 + g, 26.95 - g), (-.52 + g, 26.15), (-.46 + g*.7, 25.80 + g*.3), (-.26, 25.50 + g*.9)]
        extruido(m, M, es(0), .05, .50, "crema"); m.cara([M(a, b, .05) for a, b in reversed(es(0))], "lisa")
        if not lejos:
            A, B = es(0), es(.06)
            for e in range(9): e1 = (e + 1) % 9; m.cara([M(*A[e], .57), M(*A[e1], .57), M(*B[e1], .57), M(*B[e], .57)], "lisa"); m.cara([M(*B[e], .57), M(*B[e1], .57), M(*B[e1], .50), M(*B[e], .50)], "lisa"); m.cara([M(*A[e], .50), M(*A[e1], .50), M(*A[e1], .57), M(*A[e], .57)], "lisa")
            R = lambda a, b, c, d, zo="yeso": extruido(m, M, [(a, c), (b, c), (b, d), (a, d)], .50, .545, zo)
            for q in range(5): R(-.43 + .055*q, -.405 + .055*q, 26.56, 26.86)             # palos
            R(-.12, .13, 26.56, 26.60); R(-.03, .03, 26.60, 26.86); R(-.12, .12, 26.70, 26.75)      # cruz
            for q in range(3): R(.18, .43, 26.58 + .10*q, 26.63 + .10*q)                 # barras
            R(-.45, .45, 26.49, 26.53); R(-.16, -.13, 25.98, 26.49); R(.13, .16, 25.98, 26.49); R(-.45, .45, 25.95, 25.98)
            for s in (-1, 1):
                for q in range(6): c_ = (s*(.23 + .14*(q % 2)), 26.08 + .15*(q//2)); extruido(m, M, [(c_[0] + .045*math.cos(Z*e/3), c_[1] + .045*math.sin(Z*e/3)) for e in range(6)], .50, .55, "yeso")
            R(-.07, .07, 26.10, 26.30); 
            for q in (-.055, 0, .055): R(q - .02, q + .02, 26.30, 26.40)
            for a, b in (((0, 25.95), (0, 25.78)), ((0, 25.78), (-.30, 25.62)), ((0, 25.78), (.30, 25.62))): viga(m, M(*a, .51), M(*b, .51), .025, .025, "yeso", 5)
            # cadena con el toison y tarjas laterales
            for s in (-1, 1):
                for e in range(12): t = e/11; bola(m, *M(s*.62*(1 - t)**.8, 25.72 - .72*t**.75, .56), .055, .055, "lisa", 6, 4)
                t = [(s*.50, 24.86), (s*1.02, 24.80), (s*1.12, 25.10), (s*.86, 25.36), (s*.55, 25.20)]; extruido(m, M, t if s > 0 else t[::-1], .10, .42, "lisa")
                bola(m, *M(s*.80, 25.60, .30), .17, .20, "lisa", 9, 6); viga(m, M(s*.80, 25.52, .32), M(s*.64, 25.42, .56), .11, .06, "lisa", 7)
                for q in range(3): bola(m, *M(s*(.66 + .14*q), 24.98 + .02*q, .42), .045, .045, "yeso", 6, 4)
            viga(m, M(0, 24.98, .56), M(0, 24.72, .54), .10, .13, "lisa", 8); viga(m, M(-.08, 24.75, .54), M(-.10, 24.50, .54), .06, .03, "lisa", 6); viga(m, M(.08, 24.75, .54), M(.10, 24.50, .54), .06, .03, "lisa", 6)
        p = M(0, 0, .27); corona(m, p[0], p[1], 26.97, .54, .88, lejos, "lisa")
        for s in (-1, 1):
            p = M(s*.70, 0, .28); torno(m, p[0], p[1], [(26.0, .13), (26.06, .14), (26.10, .105), (26.50, .10), (26.53, .125), (26.60, .125), (26.63, .095), (27.22, .09), (27.25, .13), (27.36, .14)], 6 if lejos else 14, "lisa"); m.cara(anillo(p[0], p[1], 26.0, .13, 8)[::-1], "lisa")
            p = M(s*1.42, 0, .33); torno(m, p[0], p[1], [(25.02, .42), (25.24, .42), (25.27, .36), (25.36, .33)], 8 if lejos else 18, "lisa")
            poner(m, molde_leon(lejos), M, s*1.42, 25.30, 1.0, .33, "lisa", espejo=s > 0)
    # puertas con reja dentro del paso
    for s in (-1, 1):
        M = Marco((s*RI, 0, 0), Z if s > 0 else 0)
        cenefa(M, -Y + 1.5, Y - 1.5, 9.85, .85, .08)
        for y in (-2.0, 0, 2.0):
            p = [(y + a, .2 + b) for a, b in arco(.95, 2.7, 1.0, 5 if lejos else 8)]; poli(m, M, p, .03, "negro")
            if not lejos:
                for q in (-.3, -.1, .1, .3): extruido(m, M, [(y+q-.02, .3), (y+q+.02, .3), (y+q+.02, 2.7), (y+q-.02, 2.7)], .03, .08, "hierro")
            for q in (-.62, .62): extruido(m, M, [(y+q-.13, .2), (y+q+.13, .2), (y+q+.13, 2.5), (y+q-.13, 2.5)], 0, .12, "ladrillo")
        liston(M, -3.1, 3.1, 3.2, 3.45, 0, .16); liston(M, -3.1, 3.1, 4.9, 5.1, 0, .12)
    # costados
    for s in (-1, 1):
        M = Marco((s*X, 0, 0), 0 if s > 0 else Z); L = 3.3
        muro(M, -Y, Y, .2, H); talud(M, -L, L, .45); cenefa(M, -L, L, 9.85, .85, .2, (TY,)); mensulas(M, -L, L, 20.55, .7, .4); mensulas(M, -L, L, 23.9, .75, .45); cenefa(M, -L, L, 24.9, .72, .3, (TY,))
        liston(M, -L, L, 21.25, 21.4, 0, .5, PI); liston(M, -L, L, 21.35, 23.55, 0, .14, ESCULTURA); franjas(M, -L + .3, L - .3); liston(M, -L, L, H, 25.94, -.5, 0)
        m.cara([M(L, H, -.5), M(-L, H, -.5), M(-L, 25.94, -.5), M(L, 25.94, -.5)], LA)
        for i, t in enumerate(("jarra", "reza", "frente", "sentado", "saluda", "nu", "rodillas", "frente", "saluda", "jarra")): poner(m, molde_persona(t, lejos), M, -2.85 + .63*i, 21.42, 1.9 - .07*(i % 3), .24, ESCULTURA, espejo=(i + (s > 0)) % 2 == 0, fondo=1.15)
        if not lejos:
            for q in range(7): aro(M, -2.4 + .8*q, 3.7, .32, .32, .26)
            for x in (-1.8, 0, 1.8):
                for a, b in ((-.6, -.45), (.45, .6)): liston(M, x + a, x + b, 12.0, 19.6, 0, .16)
                liston(M, x - .6, x + .6, 19.6, 19.85, 0, .16); liston(M, x - .6, x + .6, 11.8, 12.0, 0, .16)
    losa_poligono(m, [(-X, -Y), (X, -Y), (X, Y), (-X, Y)], [], H, "suelo", 4)
    # las ocho torrecillas
    G = Z/8
    def seccion(cx, cy, z, r, g):
        """Fuste con nervios: octogono con un resalte vertical en cada cara."""
        p = []
        for i in range(8):
            a = Z/4*i
            for w, rr in ((-.27, r), (-.17, r), (-.17, r + g), (.17, r + g), (.17, r), (.27, r)): p.append((cx + rr*math.cos(a + w), cy + rr*math.sin(a + w), z))
        return p
    for sx in (-1, 1):
        for it, tx in enumerate(TX):
            for sy in (-1, 1):
                cx, cy = sx*tx, sy*TY; k = 8
                torno(m, cx, cy, [(.2, 1.75), (.75, 1.75), (2.8, 1.40), (4.55, 1.40), (4.7, 1.2)], k, LA, fase=G, zonas=[PI, LA, LA, LA], tapa=False)
                torno(m, cx, cy, [(9.4, 1.2), (9.6, 1.48), (9.85, 1.52), (9.85, 1.40), (10.7, 1.40), (10.7, 1.52), (11.0, 1.62), (11.15, 1.62), (11.5, 1.0)], k, LA, fase=G, tapa=False)
                for z0, z1, r, g in ((4.6, 9.5, 1.10, .20), (11.3, 20.6, .92, .20)):
                    if lejos: torno(m, cx, cy, [(z0 + (z1-z0)*e/7, r + .15) for e in range(8)], k, LA, fase=G, tapa=False); continue
                    A, B = seccion(cx, cy, z0, r, g), seccion(cx, cy, z1, r, g); cor = max(1, math.ceil((z1-z0)/.75))
                    for i in range(len(A)):
                        j = (i + 1) % len(A)
                        if math.dist(A[i], A[j]) < .01: continue
                        for e in range(cor):
                            za, zb = z0 + (z1-z0)*e/cor, z0 + (z1-z0)*(e+1)/cor; m.cara([(*A[i][:2], za), (*A[j][:2], za), (*A[j][:2], zb), (*A[i][:2], zb)], LA)
                torno(m, cx, cy, [(20.45, .95), (20.5, 1.18), (20.8, 1.18), (20.8, 1.32), (21.1, 1.32), (21.1, 1.46), (21.4, 1.46), (21.4, 1.0), (22.15, 1.0), (22.9, 1.0), (23.7, 1.0), (23.7, 1.18), (24.0, 1.18), (24.0, 1.36), (24.3, 1.36), (24.3, 1.54), (24.6, 1.54), (24.6, 1.66), (24.8, 1.66), (24.8, 1.56), (25.6, 1.56), (25.6, 1.70), (25.85, 1.78), (26.0, 1.78)],
                      k, LA, fase=G, zonas=[LA]*22 + ["ladrillo"])
                # cupula: cascaron, ventanas con celosia, nervios gruesos y tacos al pie
                pc = [(26.0, 1.36), (26.5, 1.38), (27.1, 1.24), (27.6, .98), (28.0, .66), (28.25, .40)]; torno(m, cx, cy, pc, k, LA, fase=G, tapa=False)
                torno(m, cx, cy, [(28.2, .40), (28.7, .34), (28.7, .48), (28.8, .48), (28.85, .40), (29.05, .62), (29.2, .64)], k, LA, fase=G, zonas=[LA]*3 + ["ladrillo"]*3)
                for i in range(8):
                    a = 2*Z*i/8; T = Marco((cx, cy, 0), a); cf = math.cos(Z/8)
                    rr = lambda z: next(r0 + (r1-r0)*(z - z0)/(z1 - z0) for (z0, r0), (z1, r1) in zip(pc, pc[1:]) if z <= z1)*cf + .03
                    v = [(26.2, .27), (26.85, .27), (27.4, .17), (27.85, .02)]
                    for (za, wa), (zb, wb) in zip(v, v[1:]): m.cara([T(-wa, za, rr(za)), T(wa, za, rr(za)), T(wb, zb, rr(zb)), T(-wb, zb, rr(zb))], "luz" if LUCES else "vidrio")
                    if not lejos:
                        for w in (-.09, .09): cinta(m, [T(w, 26.2, rr(26.2) + .03), T(w, 26.85, rr(26.85) + .03), T(w*.6, 27.4, rr(27.4) + .03)], .03, "verdeosc", (-T.n[1], T.n[0], 0))
                        for zz in (26.4, 26.62, 26.84, 27.06, 27.28): cinta(m, [T(-.22, zz, rr(zz) + .03), T(.22, zz, rr(zz) + .03)], .03, "verdeosc")
                        for w in (-.33, .33): estrella(T, w, 25.2, 1.56*cf + .02)
                    b = a + G; d = (math.cos(b), math.sin(b))
                    for (z0, r0), (z1, r1) in zip(pc, pc[1:]): viga(m, (cx + r0*d[0], cy + r0*d[1], z0), (cx + r1*d[0], cy + r1*d[1], z1), .15, .15 if z1 < 28 else .10, "yeso", 5)
                    if not lejos:
                        for r, h, w in ((1.52, .55, .15), ): torno(m, cx + r*d[0], cy + r*d[1], [(26.0, w*1.4), (26.0 + h, w*1.4)], 4, LA, fase=b + Z/4)
                    p, q = [(cx + r*math.cos(a), cy + r*math.sin(a), z) for r, z in ((.56, 29.1), (.92, 29.66))]; viga(m, p, q, .10, .05, "ladrillo", 4)
                    bola(m, *q, .13, .13, "ladrillo", 5 if lejos else 6, 2 if lejos else 4)
                    if not lejos:                              # anillos de la base y tarjas doradas de la imposta
                        T2 = Marco((cx + (1.40*cf)*math.cos(a), cy + (1.40*cf)*math.sin(a), 0), a); aro(T2, 0, 3.7, .32, .36, .12); estrella(T2, -.28, 10.28, .02, .22); estrella(T2, .28, 10.28, .02, .22)
                    else: [estrella(T, w, 25.2, 1.56*cf + .02) for w in (-.33, .33)]; [estrella(T, w, 10.28, 1.40*cf + .02, .22) for w in (-.28, .28)]
                nA = it*2 + (sx > 0) + (sy > 0)
                angel(m, cx, cy + sy*1.20, 21.90, sy*Z/2, lejos, nA)
                if it: angel(m, cx + sx*1.20, cy, 21.90, 0 if sx > 0 else Z, lejos, nA + 1)
    # suelo de 5x3 cuadros y focos
    b = [(-15, -9), (15, -9), (15, 9), (-15, 9)]
    losa_poligono(m, b, [], .2, "suelo", 4); zocalo(m, b, -.9, .2, "piedra")
    for sx in (-1, 1):
        for sy in (-1, 1):
            for x in (6.4, 14.0): caja(m, sx*x - .3, sx*x + .3, sy*8.3 - .2, sy*8.3 + .2, .2, .5, "hierro", tapa="luz" if LUCES else "vidrio")
    return m

# ================================================================== LA PEDRERA (Casa Mila)
# Publicado: fachadas de 21,15 m (Passeig de Gracia), 20,10 (chaflan) y 43,35 (Provenca); 30 m de alto; 32 balcones; 29 chimeneas.
# Seccion y planta tipo publicadas: alturas de forjado, patios, pozos, retranqueo trasero. Foto aerea: sitio de cada torre de la azotea.
# Huecos: chaflan medido en fotos de frente; Passeig de Gracia y Provenca, planta tipo mas foto en escorzo (reparto por plantas aproximado).
# Parcela de 36 x 60 m con el chaflan en la esquina (+X, -Y): a la izquierda la calle corta y a la derecha la larga.
PE_ZF = [0.2, 6.1, 10.5, 14.15, 17.7, 21.2, 25.0]        # suelo de cada planta (seccion) y cornisa
PE_X, PE_Y = 18.0, 30.0                                  # medios lados de la parcela
PE_FX, PE_FY, PE_FIN, PE_TR, PE_RY = 17.35, -28.4, 30.0, -11.5, -1.7   # lineas de fachada, medianera, trasera retranqueada
PE_L = (21.15, 20.10, 58.4 - 20.10/math.sqrt(2))              # Provenca se alarga un 2 % para llegar a ras de la medianera
PE_K = PE_L[2]/43.35
PE_A, PE_B = PE_L[0], PE_L[0] + PE_L[1]                  # donde empiezan el chaflan y Provenca
PE_BULTO = [(9.8, 1), (21.15, 1.2), (31.9, .8), (41.25, 1.2), (51.9, 1), (62.4, .8), (73.0, .8), (80.2, 1)]     # cuerpos salientes

# Huecos (inicio, fin) y balcones de cada planta, en metros desde el inicio de cada fachada
def pe_junta(g, c, p):
    return [(a, b) for a, b in g] + [(PE_A + a, PE_A + b) for a, b in c] + [(PE_B + a*PE_K, PE_B + b*PE_K) for a, b in p]
PE_HUECOS = [
    pe_junta([(2.4, 5.0), (6.6, 9.0), (10.8, 13.4), (15.0, 17.6)], [(-1.2, 1.2), (3.6, 6.4), (9.0, 12.2), (13.5, 16.0), (18.2, 19.6)],
             [(1.6, 3.8), (5.6, 8.0), (9.8, 12.2), (14.2, 16.6), (18.2, 21.4), (23.2, 25.6), (27.4, 29.8), (31.6, 34.0), (35.8, 38.2), (39.6, 41.6)]),
    pe_junta([(1.8, 3.6), (4.8, 7.2), (8.2, 11.2), (12.2, 14.8), (16.0, 18.4)], [(-1.8, 2.2), (3.4, 6.6), (8.2, 9.2), (9.8, 13.0), (14.3, 17.0), (18.9, 21.0)],
             [(2.6, 5.0), (5.9, 7.6), (9.0, 12.2), (13.6, 16.0), (17.0, 18.6), (19.6, 22.6), (24.2, 26.8), (28.4, 31.0), (32.2, 34.6), (36.8, 40.4)]),
    pe_junta([(1.7, 3.2), (4.6, 6.4), (8.4, 11.0), (13.0, 14.8), (15.4, 17.0)], [(-1.4, 1.6), (4.5, 6.4), (8.9, 10.5), (11.3, 12.7), (14.1, 16.0), (18.9, 21.0)],
             [(3.4, 5.2), (6.0, 7.2), (9.0, 12.0), (13.2, 15.2), (16.0, 17.4), (19.8, 22.0), (24.6, 26.8), (28.6, 31.0), (32.0, 34.2), (37.3, 40.3)]),
    pe_junta([(1.7, 3.2), (4.6, 6.2), (8.4, 11.0), (11.8, 13.4), (14.0, 15.0), (16.4, 18.0)], [(-1.4, 1.4), (3.9, 5.6), (7.4, 9.7), (10.5, 11.5), (13.6, 16.0), (18.9, 21.0)],
             [(3.2, 5.0), (5.7, 6.9), (9.0, 12.0), (14.4, 16.8), (19.3, 21.3), (22.0, 23.1), (25.4, 27.6), (29.0, 31.2), (33.0, 35.2), (37.3, 40.3)]),
    pe_junta([(1.7, 3.2), (4.6, 6.2), (8.4, 11.0), (11.8, 13.6), (14.8, 16.3), (17.3, 18.1)], [(-1.4, 1.4), (3.2, 4.1), (5.3, 7.5), (9.75, 11.0), (12.3, 14.7), (16.8, 17.5), (18.9, 21.0)],
             [(3.4, 5.4), (6.4, 7.2), (9.0, 12.0), (13.2, 15.2), (16.0, 17.4), (19.8, 22.0), (24.6, 26.8), (28.6, 31.0), (32.0, 34.2), (37.3, 40.3)]),
    pe_junta([(1.7, 3.2), (4.9, 6.2), (7.2, 10.1), (10.7, 11.4), (12.6, 13.9), (15.8, 17.2)], [(-1.3, 1.2), (4.6, 6.7), (8.4, 9.7), (10.3, 12.0), (14.3, 15.9), (18.7, 21.0)],
             [(3.2, 5.0), (5.7, 6.9), (9.0, 12.0), (14.4, 16.8), (19.3, 21.3), (22.0, 23.1), (25.4, 27.6), (29.0, 31.2), (33.0, 35.2), (37.3, 40.3)])]
PE_BALC = [[],
    pe_junta([(4.2, 7.8)], [(3.0, 6.2), (13.5, 18.5)], [(2.2, 8.0), (19.0, 23.2), (27.8, 35.2)]),
    pe_junta([(4.1, 7.0), (12.5, 17.6)], [(7.3, 14.4)], [(2.9, 7.6), (12.7, 18.0), (28.0, 35.0)]),
    pe_junta([(4.1, 6.8), (11.2, 15.5)], [(6.9, 13.0)], [(2.7, 7.4), (18.8, 23.6), (32.4, 35.9)]),
    pe_junta([(4.1, 6.8), (11.2, 14.2)], [(8.4, 12.1)], [(2.9, 5.9), (12.7, 18.0), (28.0, 35.0)]),
    pe_junta([(3.6, 6.7), (10.3, 14.8)], [(7.4, 13.4), (18.2, 21.6)], [(2.7, 7.4), (18.8, 23.6), (32.4, 35.9), (37.0, 40.6)])]

def pe_camino():
    """Linea de fachada: puntos con su normal, cada 0,5 m, con las esquinas redondeadas."""
    q = PE_L[1]/math.sqrt(2); x1 = PE_FX - q; y1 = PE_FY + q
    P = [(x1 - PE_L[0], PE_FY), (x1, PE_FY), (PE_FX, y1), (PE_FX, y1 + PE_L[2])]
    tr = [math.dist(a, b) for a, b in zip(P, P[1:])]; total = sum(tr)
    def en(s):
        s = min(max(s, 0), total)
        for (a, b), L in zip(zip(P, P[1:]), tr):
            if s <= L or b is P[-1]: return (a[0] + (b[0]-a[0])*s/L, a[1] + (b[1]-a[1])*s/L)
            s -= L
    n = round(total/.5); r = []
    for i in range(n + 1):
        s = total*i/n; q = [en(s + k*.5) for k in range(-5, 6)] if 3 < s < total - 3 else [en(s)]
        r.append((sum(p[0] for p in q)/len(q), sum(p[1] for p in q)/len(q)))
    nn = []
    for i in range(n + 1):
        a, b = r[max(i-1, 0)], r[min(i+1, n)]; L = math.dist(a, b)
        nn.append(((b[1]-a[1])/L, -(b[0]-a[0])/L))
    return r, nn, total, tr

def badalot(m, x, y, z, h, zona, giro, lejos, cruz_=True):
    """Salida de escalera. giro != 0: caracola con cruz de cuatro brazos; giro 0: cuerpo de escamas."""
    n, k = (9, 8) if lejos else (24, 30)
    perfil = [(0, 1.05), (.18, 1.0), (.36, .84), (.5, .66), (.62, .56), (.72, .36), (.80, .26), (.84, .24)]
    ant = None
    for j in range(k + 1):
        t = .84*j/k; r0 = 1.95*interpolar(perfil, t); an = []
        for i in range(n):
            a = 2*Z*i/n
            if giro: r = r0*(.88 + .24*((a/(2*Z)*(1 if giro > 0 else -1) + t*6.5) % 1.0)*(1 if t < .7 else .3))
            else: r = r0*(1 + .11*math.cos(5*a)*math.cos(t*15)*(1 if t < .7 else 0))
            an.append((x + r*math.cos(a), y + r*math.sin(a), z + h*t))
        if ant:
            for i in range(n):
                q = (i + 1) % n; m.cara([ant[i], ant[q], an[q], an[i]], zona)
        ant = an
    m.cara(ant, zona)
    if not cruz_:                                          # casco
        torno(m, x, y, [(z + h*.82, .5), (z + h*.86, .72), (z + h*.95, .78), (z + h, .6), (z + h*1.05, .08)], 6 if lejos else 9, zona, tapa=False)
        if not lejos:
            for q in range(3): elipse(m, Marco((x, y, 0), 2*Z*q/3 - 1.2), 0, z + h*.91, .22, .20, .77, "negro", 8)
        return
    v = [(0, .30, 0), (.25, .34, .10), (.6, .40, .55), (.95, .44, .80), (1.25, .42, .62), (1.55, .44, .84), (1.9, .40, .72), (2.2, .34, .35), (2.4, .16, .08)]
    n = 12 if lejos else 24; ant = None; z0 = z + h*.80       # remate: cruz gorda de brazos abocinados
    for hh, r0, ala in v:
        an = []
        for i in range(n):
            a = 2*Z*i/n; r = r0 + ala*1.25*abs(math.cos(2*a))**3; an.append((x + r*math.cos(a), y + r*math.sin(a), z0 + hh + .10*ala*math.cos(4*a)))
        if ant:
            for i in range(n): q = (i + 1) % n; m.cara([ant[i], ant[q], an[q], an[i]], zona)
        ant = an
    m.cara(ant, zona)

def chimenea(m, x, y, z, lejos, i, zona="yeso"):
    """Chimenea con el casco de guerrero."""
    h = 3.4 + .7*azar(i, 21); n = 5 if lejos else 6; g = azar(i, 22)*2
    torno(m, x, y, [(z, .46), (z + h*.3, .36), (z + h*.62, .34), (z + h*.68, .52), (z + h*.86, .56), (z + h, .12)], n, zona, fase=g, giro=0 if lejos else .35, tapa=False)
    if not lejos:
        for k in range(2):                                # ojos del casco
            a = g + 1.6 + Z*k; M = Marco((x, y, z), a)
            elipse(m, M, 0, h*.77, .16, .24, .55, "negro", 6)

def hoja(m, F, pts, w, zona):
    """Cinta de hierro que nace y muere en punta, visible por las dos caras. pts: (s, h, fuera)."""
    n = len(pts); L = []
    for i, p in enumerate(pts):
        a, b = pts[max(i-1, 0)], pts[min(i+1, n-1)]; ds, dh = b[0]-a[0], b[1]-a[1]; q = math.hypot(ds, dh) or 1
        t = w*(.25 + .75*math.sin(Z*(i + .3)/(n - .4)))/2; gira = .035*math.sin(i*1.3 + w*30)
        L.append((F(p[0] - dh/q*t, p[1] + ds/q*t, p[2] + gira), F(p[0] + dh/q*t, p[1] - ds/q*t, p[2] - gira)))
    for (a, b), (c, d) in zip(L, L[1:]):
        m.cara([b, d, c, a], zona); m.cara([a, c, d, b], zona)

def reja(m, F, s0, s1, i, lejos):
    """Barandilla de chatarra forjada, como algas. F(s, h, fuera) da un punto sobre el borde ondulado del balcon."""
    La = s1 - s0; k = max(6, int(La/(.55 if lejos else .3)))
    S = [s0 + La*t/k for t in range(k + 1)]
    alto = lambda s: .98 + .13*math.sin(s*2.3 + i) + .10*math.sin(s*5.1 + i*2) + .30*abs(2*(s - s0)/La - 1)**7 - (.22 if lejos else 0)
    if lejos:
        for a, b in zip(S, S[1:]):
            m.cara([F(a, .06, 0), F(b, .06, 0), F(b, alto(b), .06), F(a, alto(a), .06)], "hierro"); m.cara([F(b, .06, -.07), F(a, .06, -.07), F(a, alto(a), -.01), F(b, alto(b), -.01)], "hierro")
        return
    cinta(m, [F(s, alto(s), .02) for s in S], .09, "hierro"); cinta(m, [F(s, .12, 0) for s in S], .07, "hierro")
    for s in S[::2]: cinta(m, [F(s, 0, 0), F(s, alto(s), .02)], .045, "hierro", (1, .3, 0))
    for q in range(int(La*8)):                          # hojas largas y onduladas, casi tumbadas
        c = s0 + La*azar(i, q, 32); h = .22 + .72*azar(i, q, 33); l = .55 + .9*azar(i, q, 34); g = azar(i, q, 35)*6; v = (azar(i, q, 38) - .5)*.9
        pts = []
        for e in range(7):
            t = e/6 - .5; s = min(max(c + l*t, s0 + .02), s1 - .02)
            pts.append((s, min(max(h + v*t + .17*math.sin(g + e*1.25), .06), alto(s) + .06), .09*math.cos(g + e*1.6)))
        hoja(m, F, pts, .11 + .26*azar(i, q, 36)**2, "hierro" if azar(i, q, 37) < .72 else "marino")
    for q in range(max(2, int(La*.9))):                   # planchas arrugadas, como mascaras o medusas
        c = s0 + .3 + (La - .6)*(q + .2 + .6*azar(i, q, 61))/max(2, int(La*.9)); h = .42 + .25*azar(i, q, 62); R = .20 + .12*azar(i, q, 63); n = 8
        b = [(c + R*(1 + .35*azar(i, q, 70 + e))*math.cos(2*Z*e/n), h + R*(1.1 + .4*azar(i, q, 80 + e))*math.sin(2*Z*e/n), .02 + .08*(e % 2)) for e in range(n)]
        for e in range(n):
            u, w = b[e], b[(e+1) % n]; o = (c, h, .17)
            m.cara([F(*o), F(*u), F(*w)], "hierro" if q % 3 else "marino"); m.cara([F(*o), F(*w), F(*u)], "hierro")

def la_pedrera(lejos):
    m = Malla(); PI = "lisa"
    cam, nor, total, tr = pe_camino(); N = len(cam) - 1
    fin = lambda s: max(0, min(1, s/2.2, (total - s)/2.2))        # las ondas mueren en las medianeras
    suav = lambda t: t*t*(3 - 2*t)
    bulto = lambda s, w: sum(h*math.exp(-((s - c)/w)**2) for c, h in PE_BULTO)
    onda = lambda s: 1.30*bulto(s, 2.7) - .60 + .16*math.sin(2*Z*s/5.6 + 1)
    CREST = [(8.0, 1.5), (21.15, 1.7), (31.9, .55), (41.25, 1.7), (52, .9), (62.4, 1.0), (73, .5), (79.2, 1.5)]
    def pies(s):                                           # sitio libre entre la fachada y el borde de la acera
        return 99 if PE_A < s < PE_B else PE_Y + PE_FY if s <= PE_A else PE_X - PE_FX
    BAL = PE_BALC + [[]]
    def barriga(k, s):
        """Cuanto participa este punto en el vientre de un balcon de la planta k (0 a 1, con entrada y salida suaves)."""
        r = 0
        for a, b in BAL[k]:
            x = abs(s - (a + b)/2)/((b - a)/2 + .75)
            if x < 1: r = max(r, suav(1 - x**2.4))
        return r
    def linea(k, s):                                       # cota ondulada de cada forjado; la cornisa sube en cada cuerpo saliente
        if k == 0: return PE_ZF[0]
        if k == 6: return PE_ZF[6] + .35 + sum(h*math.exp(-((s - c)/3.0)**2) for c, h in CREST)
        return PE_ZF[k] + (.82*bulto(s, 3.1) - .30 + .13*math.sin(s*.93 + k*1.9) - .26*barriga(k, s))*fin(s)
    def labio(k, s):                                       # vuelo de la ola de piedra en cada forjado
        if k == 0: return 0.0
        if k == 6: return (.62 + .30*bulto(s, 3.0))*max(.3, fin(s))
        return (.50 + .42*bulto(s, 3.0) + 1.05*barriga(k, s) + .13*math.sin(s*1.21 + k*1.7))*max(.25, fin(s))
    def base(s):
        i = max(0, min(int(s/total*N), N - 1)); t = s/total*N - i
        a, b, u, v = cam[i], cam[i+1], nor[i], nor[i+1]
        return a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, u[0]+(v[0]-u[0])*t, u[1]+(v[1]-u[1])*t
    def P(s, z, fuera=0.0):
        x, y, nx, ny = base(s); o = onda(s)*fin(s); t = suav(max(0, min(1, z/6))); f = fuera + o*t + min(o, pies(s) - .22)*(1 - t)
        return (x + nx*f, y + ny*f, z)
    ARRIBA = [(0, 1), (.12, .985), (.3, .88), (.55, .62), (.85, .30), (1.2, .08), (1.6, 0)]       # perfil de la ola por encima del canto...
    ABAJO = [(0, 1), (.10, .97), (.25, .82), (.5, .52), (.8, .26), (1.2, .07), (1.6, 0)]          # ...y por debajo
    def relieve(k, s, z):
        """Cuanto sobresale el muro de la planta k en ese punto."""
        h, H = z - linea(k, s), linea(k+1, s) - z; w = barriga(k, s)
        r = labio(k, s)*interpolar(ARRIBA, max(h, 0)*(1 + 2.2*w)) if k else .10*interpolar(ARRIBA, h)
        return r + labio(k+1, s)*interpolar(ABAJO, max(H, 0)*(.62 if k == 0 else 1)) - .10*math.sin(Z*max(0, min(1, h/(h + H + 1e-6))))
    # muro: columnas de puntos que siguen los huecos; entre hueco y hueco, alfeizar y dintel se funden
    paso = 1.0 if lejos else .42
    fb, fm, fa = ((0, .16, .45, 1), (0, .14, .32, .6, 1), (0, .35, .7, 1)) if lejos else ((0, .10, .26, .5, .75, 1), (0, .33, .67, 1), (0, .3, .55, .75, .9, 1))
    for k in range(6):
        H = sorted(PE_HUECOS[k]); puertas = (PE_A + 10.6, PE_B + 19.8*PE_K); V = []
        for it, (a, b) in enumerate(H):
            c = (a + b)/2; bal = any(u < c < v for u, v in BAL[k]); por = k == 0 and any(abs(c - p) < .2 for p in puertas)
            V.append(dict(a=a, b=b, it=it, bal=bal, por=por, sh=.10 if bal else (.05 if por else .75 if k == 0 else .98 if k == 1 else .92), hd=1.05 if k == 0 else .74 if k == 1 else .60, r=min(.5, (b - a)*.32), rb=0 if bal or por else .16))
        def cota(v, s):
            """Alfeizar y dintel del hueco v en s, con las esquinas redondas."""
            d = min(s - v["a"], v["b"] - s); r = v["r"]; q = 0 if d >= r else r - math.sqrt(max(0, r*r - (r - d)**2)); rb = v["rb"]
            t = 0 if not rb or d >= rb else rb - math.sqrt(max(0, rb*rb - (rb - d)**2))
            return linea(k, s) + v["sh"] + t, (linea(5, s) + (3.0 if v["bal"] else 2.85) if k == 5 else linea(k+1, s) - v["hd"]) - q*.9
        S = []; s = 0.0
        def tramo(a, b, v):
            n = max(1, round((b - a)/paso)); xs = [a + (b - a)*i/n for i in range(n + 1)]
            if v:
                g = (0, .16, .5, 1) if lejos else (0, .04, .16, .36, .65, 1); r = v["r"]; xs = [a + r*t for t in g]; n = max(1, round((b - a - 2*r)/paso)); xs += [a + r + (b - a - 2*r)*i/n for i in range(1, n)] + [b - r*t for t in g[::-1]]
            S.append((xs, v))
        for v in V: tramo(s, v["a"], None); tramo(v["a"], v["b"], v); s = v["b"]
        tramo(s, total, None)
        for q, (xs, v) in enumerate(S):
            if v is None:                                  # del borde de un hueco al del siguiente
                i0, i1 = S[q-1][1] if q else None, S[q+1][1] if q + 1 < len(S) else None; i0 = i0 or i1; i1 = i1 or i0
                e0, e1 = xs[0] if q else xs[-1], xs[-1] if q + 1 < len(S) else xs[0]
                rel = lambda w, x: (cota(w, x)[0] - linea(k, x), linea(k+1, x) - cota(w, x)[1])
                r0 = rel(i0, i0["b"] if q else i0["a"]); r1 = rel(i1, i1["a"] if q + 1 < len(S) else i1["b"])
                def cot(x, xs=xs, r0=r0, r1=r1):
                    t = suav((x - xs[0])/(xs[-1] - xs[0])); return linea(k, x) + r0[0] + (r1[0] - r0[0])*t, linea(k+1, x) - r0[1] - (r1[1] - r0[1])*t
            else: cot = lambda x, v=v: cota(v, x)
            col = []
            for x in xs:
                z0, z1 = cot(x); l0, l1 = linea(k, x), linea(k+1, x)
                zs = [l0 + (z0 - l0)*t for t in fb] + [z0 + (z1 - z0)*t for t in fm[1:]] + [z1 + (l1 - z1)*t for t in fa[1:]]
                hin = .16*math.sin(Z*(x - xs[0])/(xs[-1] - xs[0])) if v is None else 0       # los machones son gordos y redondos
                col.append([P(x, z, relieve(k, x, z) + hin*max(0, math.sin(Z*(z - l0)/(l1 - l0)))) for z in zs])
            n0, n1 = len(fb) - 1, len(fb) + len(fm) - 2
            for A, B in zip(col, col[1:]):
                for j in range(len(A) - 1):
                    if v and n0 <= j < n1: continue
                    m.cara([A[j], B[j], B[j+1], A[j+1]], PI)
            if not v: continue
            # hueco: jambas, cristal, carpinteria y persiana a medio bajar
            it = v["it"]; a, b = v["a"], v["b"]; log = k == 1 and abs((a + b)/2 - PE_A - 11.4) < .3
            fo = -1.7 if log or v["por"] else -.75 if v["bal"] else -.42
            zo = "negro" if log else "luz" if LUCES and not v["por"] and azar(k, it, 43) < .5 else "vidrio"
            pe = 0 if lejos and azar(k, it, 47) < .5 or k == 0 or log or zo == "luz" else elegir(azar(k, it, 46), [(0, 5), (.35, 3), (.6, 2), (.95, 1.5)])
            G = [cot(x) for x in xs]
            for i in range(len(xs) - 1):
                x, y = xs[i], xs[i+1]; (za, wa), (zb, wb) = G[i], G[i+1]
                m.cara([P(x, za, fo), P(y, zb, fo), P(y, wb, fo), P(x, wa, fo)], zo)
                m.cara([P(x, za, relieve(k, x, za)), P(y, zb, relieve(k, y, zb)), P(y, zb, fo), P(x, za, fo)], PI)
                m.cara([P(x, wa, fo), P(y, wb, fo), P(y, wb, relieve(k, y, wb)), P(x, wa, relieve(k, x, wa))], PI)
                if pe: m.cara([P(x, wa - (wa - za)*pe, fo + .10), P(y, wb - (wb - zb)*pe, fo + .10), P(y, wb, fo + .10), P(x, wa, fo + .10)], "marino")
            for x, e in ((a, 1), (b, -1)):
                z0, z1 = cot(x); zs = [z0 + (z1 - z0)*t for t in fm]
                for u, w in zip(zs, zs[1:]):
                    c = [P(x, u, fo), P(x, w, fo), P(x, w, relieve(k, x, w)), P(x, u, relieve(k, x, u))]; m.cara(c if e > 0 else c[::-1], PI)
            if lejos or log: continue
            g = .07; n = max(2, round((b - a)/.85)); f = fo + .05
            for q in range(n + 1):                         # montantes
                x = a + g + (b - a - 2*g)*q/n; z0, z1 = cot(x); m.cara([P(x - g, z0, f), P(x + g, z0, f), P(x + g, z1, f), P(x - g, z1, f)], "marino")
            for i in range(len(xs) - 1):
                x, y = xs[i], xs[i+1]; (za, wa), (zb, wb) = G[i], G[i+1]
                for t in (.035, .70 if b - a > 1.3 and not pe else .965, .965): m.cara([P(x, za + (wa - za)*(t - .03), f), P(y, zb + (wb - zb)*(t - .03), f), P(y, zb + (wb - zb)*(t + .03), f), P(x, za + (wa - za)*(t + .03), f)], "marino")
            if k and not v["bal"]:                          # antepecho bajo de hierro retorcido
                Fv = lambda x, h, e: P(x, cot(x)[0] + h, -.08 + e); xx = [a + .05 + (b - a - .1)*i/6 for i in range(7)]
                for h in (.05, .30): cinta(m, [Fv(x, h, 0) for x in xx], .05, "hierro")
                for q in range(max(2, int((b - a)*1.6))):
                    c = a + (b - a)*(q + .5)/max(2, int((b - a)*1.6)); hoja(m, Fv, [(c + .22*(e/4 - .5)*1.6, .17 + .11*math.sin(e*1.6 + q), 0) for e in range(5)], .07, "hierro")
        for it, (a, b) in enumerate(BAL[k]):
            reja(m, lambda s, h, e, k=k: P(s, linea(k, s) + h, labio(k, s) - .10 + .10*h + e), a, b, 100*k + it, lejos)
    # columnas exentas de la planta baja, en el chaflan
    for u in (PE_A + 3.0, PE_A + 7.6, PE_A + 13.0, PE_A + 17.0, 5.8, 9.9, 14.2, PE_B + 4.7*PE_K, PE_B + 13.2*PE_K, PE_B + 17.4*PE_K, PE_B + 22.3*PE_K, PE_B + 26.5*PE_K, PE_B + 34.9*PE_K):
        x, y, _ = P(u, 0, min(.45, pies(u) - .84 - min(onda(u)*fin(u), pies(u) - .22))); torno(m, x, y, [(.2, .80), (.45, .74), (.9, .62), (2.6, .56), (3.9, .57), (4.6, .72), (5.1, .98), (5.5, 1.30), (5.8, 1.6)][::2 if lejos else 1], 8 if lejos else 14, PI, tapa=False)
    # desvan: retranqueado, blanco, con ventanillas y coronacion ondulada
    alto = lambda s: 28.9 + .95*math.cos(2*Z*(s - 23)/31)*max(0, fin(s)) + .3*math.sin(2*Z*s/13)*max(0, fin(s))
    k = round(total/(2.4 if lejos else 1.2))
    for i in range(k):
        a, b = total*i/k, total*(i+1)/k; c = (a + b)/2
        R = lambda s, t: (linea(6, s) + (alto(s) - linea(6, s))*t, -1.0 - .55*t - .25*math.sin(Z*t))
        q0, q1 = [P(s, linea(6, s), labio(6, s)) for s in (a, b)]; d0, d1 = [P(s, linea(6, s) + .1, -1.0) for s in (a, b)]
        m.cara([q0, q1, d1, d0], PI)
        ts = (0, .33, .66, 1)
        for t0, t1 in zip(ts, ts[1:]):
            m.cara([P(a, *R(a, t0)), P(b, *R(b, t0)), P(b, *R(b, t1)), P(a, *R(a, t1))], "lisa")
        m.cara([P(a, *R(a, 1)), P(b, *R(b, 1)), P(b, alto(b), -2.05), P(a, alto(a), -2.05)], "lisa")
        m.cara([P(b, 25.5, -2.05), P(a, 25.5, -2.05), P(a, alto(a), -2.05), P(b, alto(b), -2.05)], "lisa")
        if i % (1 if lejos else 2) == 0 and 1.5 < c < total - 1.5:
            t = .26 if i % (2 if lejos else 4) else .60; w = .34; z, f = R(c, t); z1, f1 = R(c, t + .16)
            m.cara([P(c - w, z, f + .1), P(c + w, z, f + .1), P(c + w, z1, f1 + .1), P(c - w, z1, f1 + .1)], "luz" if LUCES and azar(i, 45) < .3 else "negro")
            if not lejos: m.cara([P(c - w*1.6, z1, f1 + .02), P(c - w*1.6, z1, f1 + .3), P(c + w*1.6, z1, f1 + .3), P(c + w*1.6, z1, f1 + .02)], "lisa")
    for u in (8.0, PE_A, PE_B, PE_B + 38.0*PE_K):                 # los 4 cupulines del desvan
        z = linea(6, u); x, y, _ = P(u, 0, -.75); torno(m, x, y, [(z - 1, 1.45), (z + .5, 1.42), (z + 1.4, 1.2), (z + 2.1, .78), (z + 2.5, .34), (z + 2.95, .03)], 8 if lejos else 14, "lisa", tapa=False)
    # azotea ondulada con los dos patios y los dos pozos
    XR, XT, YR, YE = PE_FX - PE_L[1]/math.sqrt(2) - PE_L[0], PE_TR, PE_RY, PE_FIN
    dentro = [P(total*i/60, 0, -2.0)[:2] for i in range(61)]
    dentro[0] = (XR + .3, dentro[0][1]); dentro[-1] = (dentro[-1][0], YE - .3)
    borde = dentro + [(XT + .3, YE - .3), (XT + .3, YR - .3), (XR + .3, YR - .3)]
    ov = lambda cx, cy, a, b, n=20: [(cx + a*math.cos(2*Z*i/n), cy + b*math.sin(2*Z*i/n)) for i in range(n)]
    patios = [(-4.4, -14.2, 5.3, 5.3), (2.9, 10.0, 5.4, 8.9), (-2.0, -3.3, 2.0, 2.1), (7.0, -8.8, 1.9, 2.0)]   # centro y semiejes (planta y foto aerea)
    techo = lambda x, y: 27.3 + .5*math.sin(x*.33 + 1) + .6*math.sin(y*.27)
    losa_poligono(m, borde, [ov(*p) for p in patios], techo, "ladrillo", 3.2 if lejos else 2.0)
    for cx, cy, a, b in patios:
        p = ov(cx, cy, a, b)
        for i in range(20):
            u, v = p[(i+1) % 20], p[i]                       # mira hacia dentro
            for z0, z1 in zip(PE_ZF, PE_ZF[1:]):
                m.cara([(*u, z0), (*v, z0), (*v, z1), (*u, z1)], "yeso")
                if i % (2 if a > 3 else 5) == 0:
                    w = [(u[0] + (v[0]-u[0])*t + (cx - u[0])*.012, u[1] + (v[1]-u[1])*t + (cy - u[1])*.012) for t in (.22, .78)]
                    m.cara([(*w[0], z0 + 1.0), (*w[1], z0 + 1.0), (*w[1], z1 - .7), (*w[0], z1 - .7)], cristal(.5))
            m.cara([(*u, 25.0), (*v, 25.0), (*v, techo(*v) + .9), (*u, techo(*u) + .9)], "lisa")
            U, V = [(q[0] + (q[0]-cx)*.05, q[1] + (q[1]-cy)*.05) for q in (u, v)]
            m.cara([(*u, techo(*u) + .9), (*v, techo(*v) + .9), (*V, techo(*V) + .9), (*U, techo(*U) + .9)], "lisa")
            m.cara([(*V, techo(*V) - .1), (*U, techo(*U) - .1), (*U, techo(*U) + .9), (*V, techo(*V) + .9)], "lisa")
    for x, y, zo, g, cz in ((-12.0, -22.6, "crema", 0, False), (-11.3, -6.6, "yeso", 0, False), (5.6, -18.2, "lisa", 1, True), (10.2, -3.6, "lisa", -1, True), (-5.6, 21.2, "lisa", 0, False), (11.0, 20.8, "lisa", -1, True)):
        badalot(m, x, y, techo(x, y) - .4, 7.6, zo, g, lejos, cz)     # las 6 salidas de escalera
    for x, y in ((-14.3, -14.6), (-8.0, 5.5)): badalot(m, x, y, techo(x, y) - .3, 5.4, "yeso", 0, lejos, False)     # torres de ventilacion
    i = 0
    for x, y, n in ((2.6, -11.6, 4), (4.6, -2.6, 4), (11.2, 9.0, 5), (-1.0, 22.6, 4), (-13.4, -18.6, 3), (-8.6, -1.4, 3), (10.8, -12.0, 3), (-7.4, 14.0, 3)):
        for q in range(n):
            a = 2*Z*q/n; r = .62 if n < 5 else .95
            chimenea(m, x + r*math.cos(a), y + r*math.sin(a), techo(x, y) - .3, lejos, i); i += 1
    # medianeras, y fachada trasera al patio de manzana (retranqueada, con ventanas)
    def muro(p, q, zona, vent):
        L = math.dist(p, q); M = Marco((p[0], p[1], 0), math.atan2(-(q[0]-p[0]), q[1]-p[1]) if False else math.atan2(q[1]-p[1], q[0]-p[0]) - Z/2)
        a, zs = max(1, round(L/5)), [.2, 6.1, 10.5, 14.15, 17.7, 21.2, 25.0, 28.4]
        for i in range(a):
            for z0, z1 in zip(zs, zs[1:]): poli(m, M, [(L*i/a, z0), (L*(i+1)/a, z0), (L*(i+1)/a, z1), (L*i/a, z1)], 0, zona)
        m.cara([M(0, 28.4), M(L, 28.4), M(L, 28.4, -.35), M(0, 28.4, -.35)], "lisa"); m.cara([M(L, 26.0, -.35), M(0, 26.0, -.35), M(0, 28.4, -.35), M(L, 28.4, -.35)], "lisa")
        n = int(L/3.1) if vent else 0
        for z0 in zs[:6] if vent else ():
            for q in range(n):
                x = L*(q + .5)/n; poli(m, M, [(x - .95, z0 + .5), (x + .95, z0 + .5), (x + .95, z0 + 2.9), (x - .95, z0 + 2.9)], .06, cristal(.5))
                if not lejos:
                    for u in (-.95, -.05, .85): extruido(m, M, [(x + u, z0 + .5), (x + u + .1, z0 + .5), (x + u + .1, z0 + 2.9), (x + u, z0 + 2.9)], .06, .14, "blanco")
                    extruido(m, M, [(x - 1.2, z0 + .3), (x + 1.2, z0 + .3), (x + 1.2, z0 + .5), (x - 1.2, z0 + .5)], 0, .7, "lisa"); cinta(m, [M(x - 1.2, z0 + 1.35, .66), M(x + 1.2, z0 + 1.35, .66)], .06, "hierro")
                    for u in range(13): cinta(m, [M(x - 1.2 + .2*u, z0 + .5, .66), M(x - 1.2 + .2*u, z0 + 1.35, .66)], .035, "hierro", (0, 1, 0))
    muro((P(total, 0, 0)[0], YE), (XT, YE), "hormigon", False); muro((XT, YE), (XT, YR), "lisa", True)
    muro((XT, YR), (XR, YR), "lisa", True); muro((XR, YR), (XR, P(0, 0, 0)[1]), "hormigon", False)
    X, Y = PE_X, PE_Y;
    for q in range(4): arbol(m, -14.8, 3.0 + q*7.4, lejos, 6.5)
    # acera de la parcela
    b = [(-X, -Y), (X, -Y), (X, Y), (-X, Y)]                # rectangulo entero: la esquina del chaflan tambien va enlosada
    losa_poligono(m, b, [], .2, "suelo", 5); zocalo(m, b, -.9, .2, "piedra")
    # el juego mide la parcela con los vertices a menos de 0,3 m del suelo: el pie no puede salirse de los 6x10 cuadros
    m.v = [(max(-X, min(X, x)), max(-Y, min(Y, y)), z) if z < .32 else (x, y, z) for x, y, z in m.v]
    return m

# ================================================================== CASA BATLLO
# Publicado: 14,5 m de ancho y 32 m de alto con la cruz. Alzado de Gaudi de 1904 a 1:100 (Fundacio Antoni Gaudi): suelos a 4,5 y 8,7 m.
# Medido en fotos de frente de las dos fachadas: ventanas, balcones, curva de la cima, lomo, torre, galerias y azotea.
BA_K = ANCHO/14.5                                       # escala entera: 18 m = 3 cuadros, a ras de los vecinos
BA_FONDO = max(24, round(24*BA_K/6)*6)/BA_K
BA_CIMA = [(-7.25, 22.7), (-5.4, 23.9), (-4.3, 24.3), (-2.6, 24.7), (-1.9, 25.2), (-.6, 25.75), (.2, 25.8), (1.4, 25.4), (2.6, 24.6), (4.3, 24.2), (5.4, 23.85), (6.35, 23.4), (7.25, 22.9)]    # borde de la fachada
BA_LOMO = [(-7.25, 25.0), (-6.5, 25.5), (-4.6, 26.3), (-3.7, 26.8), (-3.0, 28.2), (-2.4, 29.4), (-1.7, 30.0), (-.15, 30.3), (1.1, 29.95), (1.9, 29.6), (2.2, 28.9), (2.55, 28.2), (2.95, 27.6), (3.65, 27.9), (4.65, 27.4), (5.9, 26.5), (6.8, 25.2), (7.25, 23.8)]   # lomo del dragon
BA_ALERO = [(-7.25, 8.3), (-6.6, 8.3), (-5.5, 8.75), (-4.1, 8.25), (-2.2, 8.7), (-1.1, 8.5), (0, 9.05), (1.1, 8.5), (2.2, 8.7), (4.1, 8.25), (5.5, 8.75), (6.6, 8.3), (7.25, 8.3)]   # onda que corona la tribuna

BA_CIMA = [(x, z + .65) for x, z in BA_CIMA]; BA_LOMO = [(x, z + 1.0) for x, z in BA_LOMO]     # corregido al comparar con la foto de frente, a la misma anchura

def casa_batllo(lejos):
    m = Malla(); W = 7.25
    YF = -BA_FONDO/2 + 2.1                                   # plano de la fachada (la tribuna sobresale)
    PIE = "crema"
    cima = lambda x: interpolar(BA_CIMA, x); lomo = lambda x: interpolar(BA_LOMO, x); alero = lambda x: interpolar(BA_ALERO, x)
    lado = lambda x: abs(x) > 3.85                            # cuerpos laterales de piedra, un piso mas altos
    def d(x, z):                                             # relieve: ondas suaves arriba, tribuna abajo
        b = max(0, 1 - abs(x/7.4)**6)
        tri = 1.05*interpolar([(3.4, .12), (4.5, .9), (6.5, 1), (8.4, .95), (8.9, .5), (9.6, .05), (10, 0)], z)
        lat = .55*interpolar([(8.4, 0), (9.2, .9), (11, 1), (12.6, .9), (13.0, .25), (14.2, .15), (14.4, 0)], z)*min(1, max(0, (abs(x) - 3.7)/.5))
        return b*(max(tri, lat) + (.12*math.sin(x*1.1 + z*.35) + .09*math.sin(z*.8 - x*.5))*(1 if z > 9 else .4))
    F = lambda x, z, f=0.0: (x, YF - d(x, z) - f, z)
    class Fach:                                              # con la misma forma que Marco
        n, d = (0.0, -1.0, 0.0), (1.0, 0.0, 0.0)
        def __call__(s, x, z, f=0.0): return F(x, z, f)
    M = Fach()
    class Fijo(Fach):                                         # igual, pero a plomo: el vuelo es siempre el de la altura zf
        def __init__(s, zf): s.zf = zf
        def __call__(s, x, z, f=0.0): return (x, YF - d(x, s.zf) - f, z)
    def tallo(G, ps, zona, n=12, plano=1.0):
        """Piedra modelada: anillos (x, z, vuelo, radio) unidos en una sola piel cerrada."""
        an = [[(p[0] + rr*math.cos(2*Z*i/n), p[1] + rr*plano*math.sin(2*Z*i/n), p[2]) for i in range(n)] for p, rr in ((G(x, z, f), rr) for x, z, f, rr in ps)]
        for (_, z0, _, a), (_, z1, _, b), A, B in zip(ps, ps[1:], an, an[1:]):
            for i in range(n):
                u, v = 2*Z*i/n*max(a, b), 2*Z*(i+1)/n*max(a, b); j = (i + 1) % n; m.cara([A[i], A[j], B[j], B[i]], zona, [(u, z0), (v, z0), (v, z1), (u, z1)])
        m.cara(an[-1], zona); m.cara(an[0][::-1], zona)
    # --- muro: arenisca abajo y en los cuerpos laterales; trencadis en el resto
    LUZ, NOL = ("s_calida" if LUCES else "s_vidrio"), "s_vidrio"
    cris = lambda p: LUZ if LUCES and _azar.random() < p else NOL
    COL = (-5.43, -2.2, 2.15, 5.43)
    VENT = [(COL[1], 9.0, 2.7, 1.0), (COL[2], 9.0, 2.7, 1.0), (-5.3, 19.9, 2.05, .54), (COL[3], 19.75, 2.2, 1.0)] + [(x, 12.9 if abs(x) < 4 else 13.0, 2.2, 1.0) for x in COL] + [(x, 16.4, 2.1, 1.0) for x in COL] + [(x, 20.0, 1.8, 1.0) for x in COL[1:3]]
    def nube(x, z, k):                                        # manchas de color grandes, con el borde deshilachado
        a, b = x + 3.7*k, z - 2.9*k
        return math.sin(a*1.05 + 1.3*math.sin(b*.62 + k)) + math.sin(b*.88 + 1.5*math.sin(a*.71 + 2*k)) + .55*math.sin(a*2.9 + b*1.7)*math.sin(b*2.6 - a*.8 + k)
    NUBES = [[("s_anil", 2), ("s_marino", 1), ("s_lavanda", 2.6), ("s_agua", 2.2)], [("s_verde", 3), ("s_musgo", 1.1), ("s_oliva", 2), ("s_botella", .5)],
             [("s_ocre", 2), ("s_arena", 1.7), ("dorado", .12), ("p_marron", .5), ("s_vino", .4), ("s_naranja", .25)], [("s_agua", 3), ("s_turq", 1), ("s_petrol", 1)]]
    def trenca(x, z, i, j):
        """Trozos de ceramica: fondo claro y nubes azules, verdes, tierra y turquesa que se funden (fotos de frente)."""
        q = azar(i, j, 51)
        for k, paleta in enumerate(NUBES):
            p = min(.66, max(.03, (nube(x, z, k) - .42)*.52))
            if q < p: return elegir(azar(i, j, 54), paleta)
            q -= p
        return elegir(azar(i, j, 53), [("p_claro", 4), ("s_blanco", 2.4), ("s_marfil", 2), ("s_piedra", .8), ("s_agua", 1.4), ("s_lavanda", .6)])
    # --- huecos de la tribuna (fotos de perfil): la piedra se redondea y entra hacia dentro; el vidrio queda al fondo
    GOTAS = ((-5.4, 4.60, 8.30, 1.16, 1), (0, 4.60, 8.12, 3.74, 4), (5.42, 4.60, 8.30, 1.16, 1), (-5.43, 8.96, 12.26, 1.08, 1), (5.43, 8.96, 12.26, 1.08, 1))
    ARCOS = ((-5.7, 1.2, 3.75), (-2.35, .80, 3.45), (.07, .92, 3.6), (2.45, .80, 3.45), (5.72, 1.2, 3.75)); CAP = (-2.2, -.43, .42, 2.17)
    def gota(x, zb, zt, a, vanos):
        """Contorno del hueco: los de un vano, en gota con la punta arriba; el grande, con un arco entre cada dos columnas."""
        k = (14 if vanos == 1 else 30) if lejos else (48 if vanos == 1 else 120); z, b = (zb + zt)/2, (zt - zb)/2; c = []
        for w in [2*Z*i/k for i in range(k)]:
            C, S = math.cos(w), math.sin(w)
            if vanos == 1: c.append((x + a*math.copysign(abs(C)**.92, C)*(1 - .20*S - .06*S*S), z + b*math.copysign(abs(S)**(.92 if S > 0 else .80), S)))
            else:
                u = a*math.copysign(abs(C)**.62, C); h = b*math.copysign(abs(S)**.80, S)
                if S > .2: h += -.22*sum(math.exp(-((u - q)/.27)**2) for q in CAP) + .20*math.exp(-(u/.26)**2)
                c.append((x + u, z + h))
        return c
    def fuera_de(c, g, abierto=False):                         # el mismo contorno, g metros mas grande
        n = len(c); o = []
        for i in range(n):
            p, q = c[i-1], c[(i+1) % n]; L = math.dist(p, q) or 1; o.append((c[i][0] + (q[1]-p[1])/L*g, c[i][1] - (q[0]-p[0])/L*g))
        if abierto: o[0], o[1] = (c[0][0] - g, c[0][1] - 1), (c[1][0] + g, c[1][1] - 1)
        return o
    def dentro(p, c):
        t = False
        for (x0, z0), (x1, z1) in zip(c, c[1:] + c[:1]):
            if (z0 > p[1]) != (z1 > p[1]) and p[0] < x0 + (p[1] - z0)*(x1 - x0)/(z1 - z0): t = not t
        return t
    def cerca(p, c):                                           # dentro del hueco o a menos de 11 cm de su borde
        if dentro(p, c): return True
        for a, b in zip(c, c[1:] + c[:1]):
            vx, vz = b[0]-a[0], b[1]-a[1]; t = max(0, min(1, ((p[0]-a[0])*vx + (p[1]-a[1])*vz)/((vx*vx + vz*vz) or 1)))
            if math.hypot(p[0] - a[0] - vx*t, p[1] - a[1] - vz*t) < .11: return True
        return False
    def puerta(c, a, h): return [(c + x, .2 + z) for x, z in arco(a*2, h, .95, 6 if lejos else 20)]
    HUECO = [] if lejos else [gota(*q) for q in GOTAS] + [puerta(*q) for q in ARCOS]
    CAJA = [(min(p[0] for p in c) - .4, max(p[0] for p in c) + .4, min(p[1] for p in c) - .4, max(p[1] for p in c) + .4, c) for c in HUECO]
    def abierto_(q): return any(all(x0 < x < x1 and z0 < z < z1 for x, z in q) and any(cerca(p, c) for p in q) for x0, x1, z0, z1, c in CAJA)
    nx = 30 if lejos else 112
    nz = 9 if lejos else 44
    for i in range(nx):
        x0, x1 = -W + 14.5*i/nx, -W + 14.5*(i+1)/nx
        for j in range(nz):
            q = lambda x, t: .2 + (alero(x) - .1)*t/nz
            c = [(x0, q(x0, j)), (x1, q(x1, j)), (x1, q(x1, j+1)), (x0, q(x0, j+1))]
            if not abierto_(c): m.cara([F(*p) for p in c], PIE, c)
    TES = .31 if lejos else .118                              # lado de cada tesela
    def tras(x, z):                                           # detras de las persianas (planas) el muro sigue, sin asomar ni dejar rendija
        for c, h0, h, w in VENT:
            if abs(x - c) < w + .06 and h0 - .05 < z < h0 + h + .05:
                t = max(0, min(1, (z - h0)/h)); return F(x, z, min(0, d(x, h0)*(1-t) + d(x, h0 + h)*t - d(x, z)))
        return F(x, z)
    def pano(x0, x1, z0, z1, piedra=False):
        """Trozo de muro entre dos curvas z0(x) y z1(x), en teselas irregulares."""
        t = (.55 if lejos else .17) if piedra else TES; a = round((x1 - x0)/t); b = round((max(z1(x0), z1(x1), z1((x0+x1)/2)) - z0((x0+x1)/2))/t); g = int(x0*10)
        def P(i, j):
            x, v = x0 + (x1-x0)*i/a, j/b
            if not piedra:
                if 0 < i < a: x += t*.6*(azar(i, j, g, 57) - .5)
                if 0 < j < b: v += .6*(azar(i, j, g, 58) - .5)/b
            return x, z0(x) + (z1(x) - z0(x))*v
        for i in range(a):
            for j in range(b):
                q = [P(i, j), P(i+1, j), P(i+1, j+1), P(i, j+1)]
                if any(all(abs(x - c) < min(w, .56) and h0 < z < h0 + h for x, z in q) for c, h0, h, w in VENT): continue      # tapado por una ventana
                if piedra and abierto_(q): continue
                cx, cz = sum(p[0] for p in q)/4, sum(p[1] for p in q)/4; e = azar(i, j, g, 59)
                T = [q] if piedra or e > .4 else ([q[:3], [q[0], q[2], q[3]]] if e < .2 else [[q[0], q[1], q[3]], q[1:]])
                for k, c in enumerate(T): m.cara([tras(*p) for p in c], PIE if piedra else trenca(cx, cz, 2*i + k + g*977, j), c if piedra else None)
    H142 = lambda x: 14.2
    for q in range(12 if lejos else 40):                      # canto lateral: cierra la rendija con la medianera
        for x in (-W, W):
            h0, h1 = [.2 + (cima(x) - .2)*e/(12 if lejos else 40) for e in (q, q+1)]; e_ = x*.9993; c = [(e_, *F(x, h0)[1:]), (e_, YF + .6, h0), (e_, YF + .6, h1), (e_, *F(x, h1)[1:])]; m.cara(c if x > 0 else c[::-1], PIE if h0 < 14 else "hormigon")
    for x0, x1 in ((-W, -3.85), (3.85, W)):
        pano(x0, x1, lambda x: alero(x) - .1, H142, True); pano(x0, x1, H142, cima)
    pano(-3.85, 3.85, lambda x: alero(x) - .1, cima)
    if not lejos:                                             # discos de ceramica, con el centro de otro color
        def disco(x, z, r, q):                                # cristal abombado: amarillo a un lado, azul al otro
            N = 10; g = int(azar(q, 74)*N); P = lambda i, e, f: M(x + r*e*math.cos(2*Z*i/N), z + r*e*math.sin(2*Z*i/N), f)
            T = (("s_marfil", "s_oliva", "s_agua", "s_agua"), ("s_oliva", "s_oliva", "s_agua", "s_turq"), ("p_claro", "s_agua", "s_agua", "s_lavanda"), ("s_arena", "s_oliva", "s_agua", "s_petrol"))[int(azar(q, 75)*4)]
            for i in range(N):
                h = min((i - g) % N, (g - i) % N); c = T[min(3, h*4//(N//2 + 1))]
                m.cara([P(i, 1, .0), P(i+1, 1, .0), P(i+1, .72, .035), P(i, .72, .035)], c); m.cara([P(i, .72, .035), P(i+1, .72, .035), P(0, 0, .045)], T[min(3, (h + 1)*4//(N//2 + 1))])
        for q in range(430):
            x, z = -6.9 + 13.8*azar(q, 71), 9.6 + 15.6*azar(q, 72); r = (.08, .10, .13, .16, .20)[q % 5]
            if z > cima(x) - .4 or (lado(x) and z < 14.6) or math.hypot(x + 3.48, max(0, 21 - z)) < 1.05: continue
            if any(abs(x - c) < 1.3 and a - .5 < z < a + h + .5 for c, a, h, w in VENT) or (abs(x) < .85 and 21.6 < z < 24.7): continue
            disco(x, z, r, q)
    def labio(c, perfil, zona, abierto=False):
        """Moldura redondeada alrededor de un contorno: perfil = [(separacion, vuelo)] de dentro a fuera."""
        n = len(c); nor = []
        for i in range(n):
            a, b = c[i-1], c[(i+1) % n]; L = math.dist(a, b) or 1; nor.append(((b[1]-a[1])/L, -(b[0]-a[0])/L))
        if abierto: nor[0], nor[1] = (-1, 0), (1, 0)
        an = [0]
        for i in range(n): an.append(an[-1] + math.dist(c[i], c[(i+1) % n]))
        w = 0
        for (g0, f0), (g1, f1) in zip(perfil, perfil[1:]):
            w1 = w + math.hypot(g1 - g0, f1 - f0)
            for i in range(1 if abierto else 0, n):
                j = (i + 1) % n; P = lambda k, g, f: M(c[k][0] + nor[k][0]*g, c[k][1] + nor[k][1]*g, f)
                m.cara([P(i, g0, f0), P(i, g1, f1), P(j, g1, f1), P(j, g0, f0)], zona, [(an[i], w), (an[i], w1), (an[i+1], w1), (an[i+1], w)] if len(perfil) < 10 else [(c[e][0] + nor[e][0]*(g + min(0, f)*.8), c[e][1] + nor[e][1]*(g + min(0, f)*.8)) for e, g, f in ((i, g0, f0), (i, g1, f1), (j, g1, f1), (j, g0, f0))])
            w = w1
    LAB = [(0, 0), (0, .34), (.04, .46), (.12, .53), (.23, .50), (.36, .36), (.48, .16), (.58, 0)] if not lejos else [(0, 0), (.08, .4), (.45, 0)]
    def BOCA(hondo): return [(-.05, -hondo), (-.045, -hondo*.72), (-.03, -hondo*.45), (0, -.20), (.045, -.09), (.10, -.01), (.16, .025), (.23, .03), (.29, .012), (.36, -.03)]
    # --- planta baja: dos portales a los lados y tres arcos al centro
    n = 6 if lejos else 16
    for c, a, h in ARCOS:
        pts = puerta(c, a, h); G = Fijo(2.0)
        if lejos: relleno(m, M, pts, .10, LUZ); labio(pts, LAB, PIE, True); continue
        relleno(m, G, fuera_de(pts, .06), -.42, LUZ); labio(pts, BOCA(.95), PIE, True)
        if a > 1:                                             # rejas de los portales
            for q in range(-4, 5): cinta(m, [G(c + q*a*.22, .22, -.12), G(c + q*a*.22, .2 + h*(.98 - .025*q*q), -.12)], .06, "lisa", (0, 1, 0))
            cinta(m, [G(c - a, 2.75, -.10), G(c, 2.95, -.10), G(c + a, 2.75, -.10)], .12, "lisa", (0, 1, 0))
        else:
            extruido(m, G, [(c-a, 2.35), (c+a, 2.35), (c+a, 2.5), (c-a, 2.5)], -.42, -.32, "s_oliva")
            extruido(m, G, [(c-.04, 2.5), (c+.04, 2.5), (c+.04, .2+h), (c-.04, .2+h)], -.42, -.34, "s_oliva")
    for x in (-4.05, -1.2, 1.32, 4.1):                        # patas de elefante
        p = M(x, .2, .12); torno(m, p[0], p[1], [(.2, .48), (.34, .43), (.6, .35), (1.3, .29), (2.3, .27), (2.8, .30), (3.2, .37), (3.6, .5), (4.0, .72)], 6 if lejos else 16, PIE, tapa=False)
    # --- vidrieras: contorno ovalado, montantes verdes, discos de color arriba y ojos abajo
    def oval(x, zb, zt, a, vanos):
        """Vidriera de la tribuna: hojas planas plegadas en planta (el centro delante y los lados hacia atras), al fondo del hueco."""
        c = gota(x, zb, zt, a, vanos); z, b = (zb + zt)/2, (zt - zb)/2; V = "s_oliva"
        def corte(u):                                         # base y techo del hueco a u metros del centro
            h = [p[1] + (q[1]-p[1])*((x + u) - p[0])/(q[0]-p[0]) for p, q in zip(c, c[1:] + c[:1]) if (p[0] > x + u) != (q[0] > x + u)]
            return (min(h), max(h)) if len(h) > 1 else (z, z)
        if lejos:
            relleno(m, M, c, .10, LUZ); labio(c, LAB, PIE); K = 12 if vanos > 2 else 6; us = [-a*.93 + 1.86*a*i/K for i in range(K+1)]
            for u0, u1 in zip(us, us[1:]):
                for h0, h1, co in ((-1.2, -.5, V), (.16, .26, V), (.26, .74, "s_marino"), (.74, 1.2, V)):
                    A = [(x+u, max(corte(u)[0] + .05, min(corte(u)[1] - .05, z + b*h))) for u, h in ((u0, h0), (u1, h0), (u1, h1), (u0, h1))]
                    if A[3][1] - A[0][1] > .02 and A[2][1] - A[1][1] > .02: m.cara([M(*p, .16) for p in A], co)
            return
        alto = zb > 8.5; h0_, pl = (-.34, .20) if alto else (-.46, .26)
        nodos = [(-a + a*i/vanos) for i in range(vanos*2 + 1)]; fn = [h0_ + pl*(1 - (abs(q)/a)**(1 if vanos == 1 else 2)) - (.05 if vanos > 1 and i % 2 else 0) for i, q in enumerate(nodos)]
        class Vid(Fach):                                      # a plomo y plegada: recta entre montante y montante
            def __call__(s, xx, zz, f=0.0):
                u = max(-a, min(a, xx - x)); k = min(vanos*2 - 1, int((u + a)/(a/vanos) + 1e-9)); e = (u - nodos[k])/(a/vanos)
                y0, y1 = [YF - d(x + nodos[q]*.96, z) - fn[q] for q in (k, k+1)]; return (xx, y0 + (y1 - y0)*e - f, zz)
        N_ = Vid(); labio(c, BOCA(1.05 if not alto else .85), PIE)
        us = [-a + 2*a*i/(vanos*12) for i in range(vanos*12 + 1)]; us[0] += .002; us[-1] -= .002
        lim = [corte(u) for u in us]; col = lambda h, k: max(lim[k][0] - .02, min(lim[k][1] + .02, h))
        alta = lambda u: z + b*.13 + (.12*math.cos(2*Z*(abs(u) - 1.3)/2.6) if vanos > 1 else .13 - .20*(abs(u)/a)**1.5)
        baja = lambda u: z - b*.46 + (.05*math.cos(2*Z*(abs(u) - 1.3)/2.6) if vanos > 1 else .06 + .09*(abs(u)/a)**1.5)
        ceja = lambda u: z + b*.70 + (.15*math.cos(2*Z*(abs(u) - 1.3)/2.6) if vanos > 1 else .06 - .42*(abs(u)/a)**1.6)
        def franja(lo, hi, f, zona):
            for k, (u0, u1) in enumerate(zip(us, us[1:])):
                A = [(x+u0, col(lo(u0), k)), (x+u1, col(lo(u1), k+1)), (x+u1, col(hi(u1), k+1)), (x+u0, col(hi(u0), k))]
                if A[3][1] - A[0][1] > .004 or A[2][1] - A[1][1] > .004:
                    if A[3][1] - A[0][1] < .004: A = A[:3]
                    elif A[2][1] - A[1][1] < .004: A = [A[0], A[1], A[3]]
                    m.cara([N_(*p, f) for p in A], zona)
        def liston(cu, g, f):                                 # travesano ondulado, con canto, cortado justo en la piedra
            ok = lambda u: abs(u) < a - .004 and corte(u)[0] + g*.6 < cu(u) < corte(u)[1] - g*.6
            D = [u for u in us if ok(u)]
            if len(D) < 2: return
            for e, u in ((0, D[0] - 2*a/(vanos*12)), (-1, D[-1] + 2*a/(vanos*12))):
                p, q = D[e], u
                for _ in range(12): w = (p + q)/2; p, q = (w, q) if ok(w) else (p, w)
                D = [p] + D if e == 0 else D + [p]
            for u0, u1 in zip(D, D[1:]):
                if u1 - u0 < .004: continue
                m.cara([N_(x+u0, cu(u0)-g, f), N_(x+u1, cu(u1)-g, f), N_(x+u1, cu(u1)+g, f), N_(x+u0, cu(u0)+g, f)], V)
                for e in (1, -1): A = [N_(x+u0, cu(u0)+g*e, f), N_(x+u1, cu(u1)+g*e, f), N_(x+u1, cu(u1)+g*e, 0), N_(x+u0, cu(u0)+g*e, 0)]; m.cara(A if e > 0 else A[::-1], V)
        franja(lambda u: baja(u), lambda u: alta(u), 0, LUZ)   # cristal grande del medio
        franja(lambda u: -99, lambda u: baja(u), .03, V)       # zocalo de madera con los ojos
        franja(lambda u: ceja(u), lambda u: 99, .05, V)        # cejas de arriba
        liston(alta, .06, .10); liston(baja, .045, .08); liston(ceja, .025, .075)
        for i in range(vanos*2 + 1):                           # montantes, en los pliegues
            u = nodos[i]; w = .055 if i % 2 == 0 else .04
            if abs(u) > a*.97: continue
            lo, hi = corte(u); T = [lo - .03 + (min(hi, ceja(u)) - lo + .06)*q/3 for q in range(4)]
            for h0, h1 in zip(T, T[1:]): extruido(m, N_, [(x+u-w, h0), (x+u+w, h0), (x+u+w, h1), (x+u-w, h1)], 0, .10, V)
        TON = [("s_lavanda", 3), ("s_marino", 2.2), ("s_petrol", 1.8), ("s_anil", 1.2), ("s_malva", .8), ("s_ambar" if LUCES else "s_ocre", .5)]
        franja(alta, ceja, 0, "s_arena")                        # red de plomo clara; encima, trozos de color y rulos cortados por el marco
        def trozo(P, f, zona, p0, p1, lo=lambda u: alta(u) + .05, hi=lambda u: min(ceja(u) - .015, corte(u)[1] - .01)):
            Q = []
            for u, h in P:
                u = max(p0, min(p1, u)); q = (u, max(lo(u), min(hi(u), h)))
                if hi(u) - lo(u) > .02 and (not Q or math.dist(q, Q[-1]) > .008): Q.append(q)
            if len(Q) > 2 and math.dist(Q[0], Q[-1]) < .008: Q.pop()
            if len(Q) < 3: return
            if sum(a[0]*b[1] - b[0]*a[1] for a, b in zip(Q, Q[1:] + Q[:1])) < .0035: return
            cu, ch = sum(p[0] for p in Q)/len(Q), sum(p[1] for p in Q)/len(Q)
            for a, b in zip(Q, Q[1:] + Q[:1]):
                if (a[0]-cu)*(b[1]-ch) - (b[0]-cu)*(a[1]-ch) > 2e-5: m.cara([N_(x + cu, ch, f), N_(x + a[0], a[1], f), N_(x + b[0], b[1], f)], zona)
        R_ = .20
        for i in range(vanos*2):
            p0, p1 = nodos[i] + .03, nodos[i+1] - .03; an = p1 - p0; nn = max(2, round(an/(2*R_))); paso = an/nn; fila = 0; zz = min(alta(p0), alta(p1), alta((p0+p1)/2)) + .06
            while zz < z + b*1.1:
                for q in range(nn + 1):
                    u = p0 + paso*(q + (.5 if fila % 2 else 0)); w = azar(i, fila, q, 87 + int(x*3)); h_ = zz + .02*(w - .5)
                    if u > p1 + .05: continue
                    hx = [(u + paso*.562*math.cos(Z/3*e + Z/6), h_ + paso*.562*math.sin(Z/3*e + Z/6)) for e in range(6)]
                    hx = [(hx[e][0] + (hx[(e+1) % 6][0] - hx[e][0])*t, hx[e][1] + (hx[(e+1) % 6][1] - hx[e][1])*t) for e in range(6) for t in (0, .5)]
                    trozo(hx, .012, elegir(w, [("s_petrol", 2), ("s_marino", 1.6), ("s_lavanda", 1), ("p_pizarra", 1.2), ("s_botella", .8), (LUZ, 1.2)]), p0, p1)
                    if azar(i, fila, q, 93) < .14: continue
                    t = elegir(azar(i, fila, q, 88 + int(x)), TON); o_ = elegir(azar(i, fila, q, 91), [(LUZ, 3), ("s_marino", 2), ("s_petrol", 1), ("s_ambar" if LUCES else "s_ocre", .6)]); rr = paso*(.43 + .05*w)
                    for e, f, co, nl in ((1, .020, "s_arena", 16), (.93, .028, t, 16), (.58, .036, o_ if o_ != t else LUZ, 10), (.20, .044, "s_marfil" if o_ != LUZ else t, 6)):
                        trozo([(u + rr*e*math.cos(2*Z*k/nl), h_ + rr*e*math.sin(2*Z*k/nl)) for k in range(nl)], f, co, p0, p1)
                zz += paso*.866; fila += 1
            u = (p0 + p1)/2; hi = baja(u) - .08; lo = min(corte(p0 + .06)[0], corte(p1 - .06)[0], corte(u)[0]) + .08     # ojos de abajo, cortados por el marco
            for g, f, co in ((.0, .045, "s_botella"), (.035, .055, LUZ)):
                trozo([(u + (an*.47 - g)*math.copysign(abs(math.cos(2*Z*k/20))**.85, math.cos(2*Z*k/20)), (lo + hi)/2 + ((hi - lo)/2 - g)*math.sin(2*Z*k/20)) for k in range(20)], f, co, p0 + .02 + g, p1 - .02 - g, lambda u: corte(u)[0] + .07 + g, lambda u: baja(u) - .07 - g)
        if vanos > 1 or not alto:                              # respiradero redondo en lo alto
            zv = corte(0)[1] - .22; elipse(m, N_, x, zv, .15, .15, .115, "s_botella", 12)
            for q in range(4): elipse(m, N_, x + .075*math.cos(Z/2*q + .4), zv + .075*math.sin(Z/2*q + .4), .045, .025, .125, "p_pizarra", 7, Z/2*q + 1.6)
    for q in GOTAS[:3]: oval(*q)
    def hueso(x, z0, z1, f=.40, g=1.0):
        """Columna de hueso: metida bajo la cornisa, de la misma piedra que el resto."""
        H = z1 - z0; ps = [(0, .30), (.08, .17), (.34, .11), (.44, .21), (.52, .20), (.60, .11), (.88, .14), (1, .34)]
        if not lejos: ps = [(0, .31), (.03, .27), (.07, .20), (.13, .15), (.24, .12), (.33, .115), (.37, .15), (.40, .145), (.44, .19), (.48, .21), (.51, .18), (.54, .20), (.57, .15), (.62, .12), (.74, .11), (.84, .12), (.87, .155), (.90, .15), (.93, .17), (.97, .22), (1, .30)]
        tallo(M, [(x, z0 + H*a, f, rr*g) for a, rr in ps], PIE, 5 if lejos else 14)
    for x in (-5.5, -2.2, -.43, .42, 2.17, 5.46): hueso(x, 4.5, alero(x) - .22)
    def onda(curva, x0, x1, per, zona, k, pl=lambda x: 1.0, cae=lambda x: 0.0):      # cornisa que sigue una curva; cae: lenguas que cuelgan
        def Q(x, h, f): return M(x, curva(x) + h*(1 + (cae(x) if h < 0 else 0)), f*pl(x))
        for i in range(k):
            a, b = x0 + (x1-x0)*i/k, x0 + (x1-x0)*(i+1)/k; w = 0
            for (h0, f0), (h1, f1) in zip(per, per[1:]):
                w1 = w + math.dist((h0, f0), (h1, f1)); m.cara([Q(a, h0, f0), Q(b, h0, f0), Q(b, h1, f1), Q(a, h1, f1)], zona, [(a, w), (b, w), (b, w1), (a, w1)]); w = w1
        for x, sg in ((x0, -1), (x1, 1)):                     # tapas de los extremos
            c = [(x*.9999, YF + .01, h) for h in (curva(x) + per[-1][0], curva(x) + per[0][0]*(1 + cae(x)))] + [Q(x, h, f) for h, f in per]; c = c if sg < 0 else c[::-1]; m.cara(c, zona, [(p[1] - YF + 1.4, p[2] - curva(x) + 1) for p in c])
    k = 14 if lejos else 84
    bajo = lambda x: 4.32 + .13*math.cos(x*2.5)
    lengua = lambda x: sum(p*math.exp(-((x - c)/.24)**2) for c, p in ((-4.75, .9), (-3.75, .55), (-1.75, .7), (-.75, 1.0), (.85, 1.0), (1.85, .7), (3.75, .55), (4.75, .9)))
    onda(bajo, -7.25, 7.25, [(-.35, 0), (-.1, .6), (.12, .72), (.26, .5), (.34, 0)] if lejos else [(-.50, .02), (-.40, .14), (-.30, .34), (-.19, .54), (-.06, .69), (.06, .75), (.16, .73), (.24, .62), (.29, .45), (.31, .2), (.32, 0)], PIE, k, lambda x: .92 + .16*math.cos(x*2.5), lengua)
    onda(alero, -7.25, 7.25, [(-.5, .05), (-.22, .7), (0, .95), (.12, .75), (.16, 0)] if lejos else [(-.62, .02), (-.52, .20), (-.40, .42), (-.27, .64), (-.13, .82), (0, .93), (.10, .95), (.17, .88), (.21, .7), (.22, .4), (.22, 0)], PIE, k, lambda x: .94 + .10*math.cos(x*2.9))
    # --- primer piso: miradores laterales de un hueso, con balaustrada encima
    def balaustrada(x0, x1, z, f, n):
        G = Fijo(z)
        for q in range(n):
            p = G(x0 + (x1-x0)*q/(n-1), z, f - .1); torno(m, p[0], p[1], [(z, .10), (z+.3, .05), (z+.63, .10)] if lejos else [(z, .085), (z+.05, .06), (z+.13, .085), (z+.22, .05), (z+.42, .042), (z+.52, .065), (z+.63, .085)], 4 if lejos else 8, "lisa")
        k = 1 if lejos else 6
        for h0, h1, f0, f1, zo in ((z+.62, z+.76, f - .23, f + .03, "lisa"), (z-.14, z, 0, f + .08, PIE)):
            for i in range(k): a, b = [x0 - .1 + (x1 - x0 + .2)*e/k for e in (i, i+1)]; extruido(m, G, [(a, h0), (b, h0), (b, h1), (a, h1)], f0, f1, zo)
    def nudo(x, z, f):                                        # pieza de piedra de dos cuernos en medio de la balaustrada
        G = Fijo(z); T = 8 if lejos else 14
        tallo(G, [(x, z + h, f - .02, rr) for h, rr in ((-.14, .50), (.10, .44), (.34, .39), (.56, .37), (.70, .33), (.78, .20), (.80, .02))], PIE, T + 4, .52)
        for q in (-1, 1): tallo(G, [(x + q*e, z + h, f - .02 - fo, rr) for h, rr, e, fo in ((.20, .30, .12, 0), (.46, .30, .16, .01), (.66, .27, .215, .02), (.82, .22, .27, .03), (.93, .165, .315, .04), (1.0, .10, .345, .045), (1.03, .045, .355, .05), (1.035, .01, .355, .05))], PIE, T, .80)
    def cuerno(x, z, f, q, k=1.0):                            # cuerno de piedra en la punta de la balaustrada, inclinado hacia q
        tallo(Fijo(z), [(x + q*e*k, z + h*k, f - fo, rr*k) for h, rr, e, fo in ((-.15, .50, -.16, .1), (.10, .42, -.12, .08), (.34, .335, -.05, .08), (.56, .265, .02, .09), (.74, .205, .08, .10), (.87, .15, .12, .11), (.95, .085, .145, .12), (.975, .035, .15, .12), (.98, .01, .15, .12))], PIE, 8 if lejos else 14, .75)
    for s in (-1, 1):
        x = 5.43*s; oval(*GOTAS[3 if s < 0 else 4]); hueso(x, alero(x) + .05, 12.38, .30, .9)
        onda(lambda u: 12.68 - .72*abs((u - x)/1.35)**1.35, x - 1.45, x + 1.45, [(-.5, .05), (-.15, .5), (.05, .6), (.15, 0)] if lejos else [(-.5, .05), (-.36, .24), (-.2, .45), (-.05, .57), (.05, .6), (.12, .5), (.16, 0)], PIE, 5 if lejos else 26)
        balaustrada(x - .85, x + .85, 12.75, .55, 4 if lejos else 10)
        for q in (-1, 1):                                     # orejas de piedra a los lados, modeladas y con la punta hacia fuera
            tallo(Fijo(12.4), [(x + q*(1.16 + e), h, f, rr) for h, rr, e, f in ((12.15, .54, -.08, .10), (12.45, .48, -.05, .16), (12.75, .42, -.02, .20), (13.02, .345, .02, .22), (13.24, .275, .07, .23), (13.43, .205, .11, .22), (13.57, .14, .145, .21), (13.65, .07, .16, .20), (13.67, .01, .16, .20))], PIE, 6 if lejos else 14, .55)
        if not lejos: nudo(x, 12.75, .47)
    def rect(x, z0, h, luz=.6, contra=(1, 1), re=.5):
        """Ventana de dos hojas con cuarterones arriba, persianas de lamas abiertas a los lados y marco de piedra."""
        a, V, PE = .56, "s_oliva", "s_botella"; R = lambda u0, u1, h0, h1, f0, f1, c=V: extruido(m, M, [(x+u0, z0+h0), (x+u1, z0+h0), (x+u1, z0+h1), (x+u0, z0+h1)], f0, f1, c)
        poli(m, M, [(x-a, z0), (x+a, z0), (x+a, z0+h), (x-a, z0+h)], .06, cris(luz))
        R(-a-.5, a+.5, h, h+.24, 0, .15, PIE); R(-a-re, a+re, -.25, 0, 0, .2 if re > .3 else .06, PIE)
        if not lejos: R(-a-.56, a+.56, h+.2, h+.28, .15, .22, PIE); (R(-a-.56, a+.56, -.08, 0, .2, .27, PIE) if re > .3 else None)
        for u, v in ((-a, -a+.075), (a-.075, a), (-.055, .055)): R(u, v, 0, h, .06, .15)
        R(-a, a, h-.08, h, .06, .15); R(-a, a, 0, .09, .06, .15)
        for s, si in zip((-1, 1), contra):
            if not si: continue
            u, v = sorted((s*a, s*(a + .46)))
            if lejos: R(u, v, -.03, h, 0, .13, PE); [R(u+.06, v-.06, h*(.06 + .23*w), h*(.18 + .23*w), .13, .14, "s_verde") for w in range(4)]; continue
            poli(m, M, [(x+u, z0), (x+v, z0), (x+v, z0+h), (x+u, z0+h)], .055, "s_botella")
            for g0, g1, h0, h1 in ((u, u+.06, -.03, h), (v-.06, v, -.03, h), (u+.06, v-.06, -.03, .07), (u+.06, v-.06, h-.08, h), (u+.06, v-.06, h*.5-.04, h*.5+.04)): R(g0, g1, h0, h1, .03, .15, PE)
            N = round(h/.105)
            for w in range(N):                                # lamas inclinadas
                c = .07 + (h - .15)*w/N; L = lambda h0, h1, co: m.cara([M(x+g, z0+c+h, .13 - .6*h) for g, h in ((u+.06, h0), (v-.06, h0), (v-.06, h1), (u+.06, h1))], co); L(0, .062, "s_verde"); L(.062, .10, "p_pizarra")
        if not lejos:
            for w in (.70, .845): R(-a+.075, a-.075, h*w, h*w+.05, .06, .13)
            for u in (-.32, .32): R(u-.02, u+.02, h*.7, h, .06, .125)
            for u in (-.075, .055): R(u, u+.02, .09, h*.7, .06, .12, "s_botella")
    for x in COL[1:3]: rect(x, 9.0, 2.7); balaustrada(x - 1.15, x + 1.25, 8.85, .75, 5 if lejos else 14)
    # piedra modelada sobre la cornisa (fotos de cerca): un cuerno en cada punta, la pieza doble en medio y el monton de flores en el centro
    for x in (-2.17, 2.22): nudo(x, 8.85, .66)
    for q in (-1, 1): cuerno(3.62*q, 8.85, .60, q, .85); cuerno(.74*q, 8.80, .66, q, 1.0)
    tallo(Fijo(8.9), [(0, h, f, rr) for h, rr, f in ((8.6, .62, .42), (8.85, .60, .46), (9.1, .52, .46), (9.32, .42, .44), (9.46, .28, .42), (9.52, .02, .42))], PIE, 10 if lejos else 18, .62)
    if not lejos:
        G = Fijo(8.9)
        for e, al, g, ff in ((-.52, .30, .9, .50), (-.26, .50, 1.0, .56), (.02, .62, 1.1, .46), (.29, .47, 1.0, .56), (.54, .27, .9, .50)):      # hojas de piedra abiertas en abanico
            tallo(G, [(e*(.45 + .55*t), 9.22 + (al + .1)*t, ff + .05*math.sin(Z*t), g*rr) for t, rr in ((0, .13), (.25, .15), (.5, .17), (.7, .165), (.86, .12), (.96, .06), (1, .008))], PIE, 12, .7)
    # --- balcones de mascara (ojos: 2, o 3 en el doble de arriba a la izquierda)
    def mascara(x, z, a=1.16, ojos=2):
        """Balcon de calavera (fotos en perspectiva): la planta es una proa con la nariz por delante, dos cuencas grandes que miran
        hacia los lados, visera que vuela arriba, calados con volutas abajo y una repisa de piedra que se recoge hacia el muro."""
        G = Fijo(z); fo = .98 if ojos == 2 else .80; NB = 400; g = lambda v, c, w: math.exp(-((v - c)/w)**2)
        if ojos == 2: fy = lambda u: fo*(.80*max(0, 1 - u**1.7)**.80 + .20*math.exp(-(u/.30)**2)*(1 - u*u))
        else: fy = lambda u: fo*max(0, 1 - u**4)**.55*(.86 + .14*math.cos(3*Z*u)**2)
        pl = [(a*u, fy(u)) for u in [1 - (1 - i/NB)**1.6 for i in range(NB + 1)]]; S = [0]
        for p, q in zip(pl, pl[1:]): S.append(S[-1] + math.dist(p, q))
        LT = S[-1]
        def planta(l):                                        # punto y normal de la planta a l metros de la nariz
            t = min(abs(l), LT); lo, hi = 1, NB
            while lo < hi:
                k = (lo + hi)//2
                if S[k] >= t - 1e-9: hi = k
                else: lo = k + 1
            k = lo; e = (t - S[k-1])/((S[k] - S[k-1]) or 1); p, q = pl[k-1], pl[k]
            u, v = pl[max(0, k - 14)], pl[min(NB, k + 14)]; nx_, ny_ = u[1] - v[1], v[0] - u[0]
            if k < 15: nx_ *= t/S[15]                          # en la nariz mira de frente
            L = math.hypot(nx_, ny_); sg = 1 if l >= 0 else -1
            return sg*(p[0] + (q[0] - p[0])*e), p[1] + (q[1] - p[1])*e, sg*nx_/L, ny_/L
        if ojos == 2: OJ = [(q*LT*.515, .555, LT*.325, .285, -.10*q) for q in (-1, 1)]
        else: OJ = [(0, .56, .36, .235, 0)] + [(q*LT*.60, .56, .38, .24, -.06*q) for q in (-1, 1)]
        nar = [0] if ojos == 2 else [-LT*.30, LT*.30]           # narices: una entre cada dos ojos
        borde = lambda l: 1.0 + (.13*g(l, 0, .55) if ojos == 2 else .06*sum(g(l, c, .3) for c in nar)) - .09*max(0, abs(l)/LT - .72)/.28
        def ro(l, h, o): u, v = l - o[0], h - o[1]; v2 = v - u*o[4]*1.0; return math.hypot(u/o[2], v2/o[3])
        def bulto(l, h):                                      # relieve suave: visera, barbilla recogida y puente de la nariz
            t = max(0, (h/borde(l) - .80)/.20); e = .19*t**1.5 - .05*max(0, 1 - h/.30)**1.5
            for c in nar: e += .05*g(l, c, .16)*g(h, .42, .30) - .03*g(l, c, .22)*g(h, .78, .12)
            for o in OJ: e += .022*g(ro(l, h, o), 1.10, .16)
            return e
        def P(l, h, e=0.0, s_=1.0):
            px, py, nx_, ny_ = planta(l); lob = .12*(g(h, .47, .085) + g(h, .10, .08))*g(abs(l), LT, .16) if s_ == 1 else 0
            return G(x + px*s_ + nx_*e + (lob if l > 0 else -lob), z + h, max(0, py*s_ + ny_*e))
        NL, NH = (12 if ojos == 2 else 18, 4) if lejos else (52 if ojos == 2 else 66, 18); V = {}
        for i in range(NL + 1):
            for j in range(NH + 1):
                l = -LT + 2*LT*i/NL; h = j/NH*borde(l)
                if not lejos and 0 < j < NH:
                    for o in OJ:
                        q = ro(l, h, o)
                        if abs(q - 1) < .13: l, h = o[0] + (l - o[0])/q, o[1] + (h - o[1])/q; break
                V[i, j] = (l, h)
        for i in range(NL):
            for j in range(NH):
                q = [V[i, j], V[i+1, j], V[i+1, j+1], V[i, j+1]]; c0 = min(OJ, key=lambda o: abs(q[0][0] - o[0]))
                T = [q] if lejos else [[q[0], q[1], q[2]], [q[0], q[2], q[3]]] if (q[0][0] - c0[0])*(q[0][1] - c0[1]) < 0 else [[q[0], q[1], q[3]], [q[1], q[2], q[3]]]
                for c in T:
                    if not lejos and any(all(ro(*p, o) < 1.002 for p in c) for o in OJ): continue
                    p3 = [P(l, h, bulto(l, h)) for l, h in c]
                    if normal_area(p3[:3]) > 1e-5: m.cara(p3, "lisa", [(l + x*1.7, h*.75 + .3) for l, h in c])
            l0, l1 = V[i, 0][0], V[i+1, 0][0]; b0, b1 = borde(l0), borde(l1)      # canto y cara de dentro (plancha fina)
            A, C = [P(l, b, bulto(l, b)) for l, b in ((l0, b0), (l1, b1))]; D, E_ = [P(l, b - .015, bulto(l, b) - .05) for l, b in ((l0, b0), (l1, b1))]
            m.cara([A, C, E_, D], "lisa", [(l0, .1), (l1, .1), (l1, .15), (l0, .15)])
            if lejos:
                for h0, h1 in ((.985, .75), (.75, .03)): m.cara([P(l, h*borde(l), bulto(l, h*borde(l)) - .06) for l, h in ((l1, h0), (l1, h1), (l0, h1), (l0, h0))], "lisa")
                continue
            for h0, h1 in ((1, .9), (.9, .8), (.8, .5), (.5, .03)):
                c = [(l1, h0*b1), (l1, h1*b1), (l0, h1*b0), (l0, h0*b0)]
                if h1 >= .8 or h0 <= .5 or not any(abs((l0 + l1)/2 - o[0]) < o[2] for o in OJ):
                    if h0 > .5 or not any(abs((l0 + l1)/2 - o[0]) < o[2] for o in OJ): m.cara([P(l, h - .015*(h0 == 1 and h > .95*borde(l)), bulto(l, h) - .05) for l, h in c], "lisa", [(l, h*.75) for l, h in c])
        def W_(o, w, k, e): u, v = o[2]*k*math.cos(w), o[3]*k*math.sin(w); l, h = o[0] + u, o[1] + v + u*o[4]; return P(l, h, bulto(l, h) + e)
        for o in OJ:
            K = 10 if lejos else 32
            if lejos:
                for i in range(4):
                    a0, a1 = [Z - Z*q/4 for q in (i, i+1)]; c = [W_(o, t, .80, .07) for t in (-a0, -a1, a1, a0)]; c = c[1:] if i == 0 else [c[0], c[1], c[3]] if i == 3 else c
                    m.cara(c, "s_musgo")
                continue
            for i in range(K):                                 # filo de la cuenca
                w0, w1 = 2*Z*i/K, 2*Z*(i+1)/K
                for (k0, e0), (k1, e1) in (((.965, -.06), (.965, .0)), ((.965, .0), (.985, .012)), ((.985, .012), (1.05, .008)), ((1.05, .008), (1.09, -.004))): m.cara([W_(o, w0, k0, e0), W_(o, w0, k1, e1), W_(o, w1, k1, e1), W_(o, w1, k0, e0)], "lisa", [(w0*.4, k0), (w0*.4, k1), (w1*.4, k1), (w1*.4, k0)])
            nb = 9 if ojos == 2 else 7; sg = 1 if o[0] >= 0 else -1; pt = planta(o[0]); T3 = (pt[3], pt[2], 0)
            for i in range(nb):                                # pletinas de bronce retorcidas
                u = -1 + 2*(i + .5)/nb; hh = math.sqrt(1 - u*u)*.985; N = 7; ps = []; an = []
                for q in range(N):
                    v = -1 + 2*q/(N - 1); l = o[0] + o[2]*(u*.97 + sg*.10*v*hh + .035*math.sin(v*4)); hz = o[1] + o[3]*v*hh + (l - o[0])*o[4]; ps.append((l, hz)); an.append(.6 + 1.1*v)
                for (l0, h0), (l1, h1), a0, a1 in zip(ps, ps[1:], an, an[1:]):
                    B4 = lambda l, h, a_, q: P(l + q*.024*math.cos(a_), h, -.02 + q*.024*math.sin(a_)); c = [B4(l0, h0, a0, -1), B4(l0, h0, a0, 1), B4(l1, h1, a1, 1), B4(l1, h1, a1, -1)]
                    m.cara(c, "s_ocre"); m.cara(c[::-1], "dorado")
        if not lejos:
            def hueco(l0, l1, ba, al, k=10):                   # calado oscuro pegado a la piel
                for i in range(k):
                    u, v = l0 + (l1-l0)*i/k, l0 + (l1-l0)*(i+1)/k; c = [(u, ba(u)), (v, ba(v)), (v, al(v)), (u, al(u))]; m.cara([P(l, h, bulto(l, h) + .012) for l, h in c], "p_pizarra")
            def voluta(l, h, rr, sg, zona="lisa"):              # rizo en espiral
                ps = []
                for i in range(12):
                    w = -Z/2 + sg*2*Z*1.35*i/11; q = rr*(1 - .78*i/11); ps.append(P(l + q*math.cos(w), h + q*math.sin(w), bulto(l, h) + .025 + .012*i/11))
                for i, (p, q) in enumerate(zip(ps, ps[1:])): viga(m, p, q, .021 - .0009*i, .0201 - .0009*i, zona, 6)
            for c in nar:                                      # nariz: arco apuntado con dos rizos
                hueco(c - .19, c + .19, lambda l: .0, lambda l: .10 + .15*max(0, 1 - abs(l - c)/.19)**.55); voluta(c - .095, .075, .062, 1); voluta(c + .095, .075, .062, -1)
            for q in (-1, 1):                                  # calados de la barbilla, con su pletina dorada
                for f_, an_ in (((.36, .15), (.70, .14)) if ojos == 2 else ((.62, .15), (.86, .10))):
                    c = q*LT*f_; hueco(c - an_, c + an_, lambda l: .0, lambda l: .02 + .085*max(0, 1 - ((l - c)/an_)**2)**.6); voluta(c + q*an_*.8, .055, .045, -q)
                    ps = [P(c + an_*t, .035 + .035*math.cos(t*2.2), bulto(c, .04) + .03) for t in (-.9, -.4, .1, .6)]; cinta(m, ps, .02, "dorado", (0, 1, 0))
        # repisa: canto redondo y ondulado; debajo, una concha que se recoge hacia el muro, y el asiento de piedra
        K = 10 if lejos else 40; PZ = "crema"
        R = [(.02, .5), (.03, 1.05), (-.11, 1.06), (-.24, .72), (-.52, .30)] if lejos else [(.02, .45), (.03, 1.0), (.015, 1.04), (-.03, 1.065), (-.09, 1.06), (-.13, 1.02), (-.145, .96), (-.17, .86), (-.23, .74), (-.31, .62), (-.40, .50), (-.48, .40), (-.53, .33)]
        def Q(i, h, sc):
            l = -LT + 2*LT*i/K; px, py, _, _ = planta(l); u = px/a; con = (0 if lejos or not .3 < sc < .95 else .045*(1 - abs(u))*math.cos(9*Z*u)*math.sin(Z*(sc - .3)/.65))
            hom = 1 - .13*g(abs(u), .62, .16)*(sc > .9)          # hombros metidos: planta de tres lobulos
            return G(x + px*(min(sc, 1.03) if sc > .95 else .62 + .4*sc), z + h - .05*g(u, 0, .3)*(sc < .95) + .03*math.cos(2*Z*u)*(sc > .9), max(0, py*sc*hom + con))
        a1 = 0
        for (h0, s0), (h1, s1) in zip(R, R[1:]):
            a0 = a1; a1 = a0 + math.hypot(h1 - h0, (s1 - s0)*.8)
            for i in range(K): sc = .55 + .45*min(1, (s0 + s1)/2); u, v = 2*LT*i/K*sc, 2*LT*(i+1)/K*sc; m.cara([Q(i, h1, s1), Q(i+1, h1, s1), Q(i+1, h0, s0), Q(i, h0, s0)], PZ, [(u, a1), (v, a1), (v, a0), (u, a0)])
        extruido(m, G, [(x - a*.80, z - .64), (x + a*.80, z - .64), (x + a*.76, z - .50), (x - a*.76, z - .50)], 0, .30, PZ)
    for x in COL: rect(x, 12.9 if abs(x) < 4 else 13.0, 2.2, re=.1 if abs(x) < 4 else .5); rect(x, 16.4, 2.1, re=.1); mascara(x, 15.75)
    for x in COL[1:3]: mascara(x, 12.25); rect(x, 20.0, 1.8)
    rect(COL[3], 19.75, 2.2, re=.1); rect(-5.3, 19.9, 2.05, .6, (0, 0), .1); mascara(COL[3], 19.15); mascara(-5.5, 19.5, 1.68, 3)
    # --- balcon de tulipan con sus dos brazos, bajo la cima
    marco = [(px, 22.9 + pz) for px, pz in arco(.66, 1.45, 1.3, n)]; poli(m, M, marco, .06, "negro"); labio(marco, [(0, .06), (0, .3), (.25, .3), (.3, 0)], PIE, True)
    p = M(0, 22.6, .40)
    if lejos: torno(m, p[0], p[1], [(21.75, .06), (22.0, .40), (22.2, .5), (22.6, .46), (23.0, .56), (23.45, .72), (23.45, .60), (22.8, .4)], 6, "lisa", tapa=False)
    else:                                                     # petalos: el borde sube y baja y cada uno se abre hacia fuera
        K = 48; R = [(21.55, .03, 0), (21.66, .13, 0), (21.74, .10, 0), (21.88, .27, 0), (22.0, .40, .2), (22.15, .49, .5), (22.35, .50, .7), (22.6, .47, .8), (22.85, .50, .9), (23.1, .60, 1), (23.32, .73, 1), (23.36, .68, 1), (23.0, .48, .6)]
        an = [[(p[0] + rr*(1 + .10*g*math.cos(8*w))*math.cos(w), p[1] + rr*(1 + .10*g*math.cos(8*w))*math.sin(w), h + (.13*math.cos(8*w) if h > 23.2 else 0)) for w in [2*Z*i/K for i in range(K)]] for h, rr, g in R]
        for A, B in zip(an, an[1:]):
            for i in range(K): m.cara([A[i], A[(i+1) % K], B[(i+1) % K], B[i]], "lisa")
        for q in range(8):                                    # rendijas entre petalos
            a = Z/8 + 2*Z*q/8 + Z; N = Marco((p[0], p[1], 0), a); G = [(-.02, 22.3, .475), (.02, 22.3, .475), (.055, 22.6, .455), (.045, 22.9, .49), (0, 23.1, .56), (-.045, 22.9, .49), (-.055, 22.6, .455)]; m.cara([N(x, h, g) for x, h, g in G], "p_pizarra")
    if not lejos:
        for s in (-1, 1):
            Q = lambda x, z: M(s*x, z, .28)
            for a, b in ((Q(2.15, 22.5), Q(2.15, 24.1)), (Q(.6, 23.6), Q(1.3, 23.3)), (Q(1.3, 23.3), Q(2.15, 24.1)), (Q(.6, 23.7), Q(1.4, 23.05)), (Q(1.4, 23.05), Q(2.15, 22.6))): viga(m, a, b, .06, .06, "lisa", 4)
    # --- cubierta: escamas del dragon
    YC, YB = YF + 3.0, YF + 6.6                               # lomo y pie trasero
    def piel(x, t):                                           # t: 0 borde de fachada, 1 lomo, 2 pie trasero
        if t <= 1: return (x, YF + .15 + (YC - YF - .15)*t, cima(x) + .1 + (lomo(x) - cima(x) - .1)*math.sin(t*Z/2)**.8)
        u = t - 1; return (x, YC + (YB - YC)*u, lomo(x) + (22.0 - lomo(x))*(1 - math.cos(u*Z/2)))
    # la ventanita ojival de la cola: un tunel que atraviesa el tejado, con repisa naranja y reja (fotos de frente)
    VX, VZ = 3.72, 26.7; ojo = [(VX + a, VZ + b) for a, b in arco(.98, 1.38, 1.45, 14)]
    def y_del(x, z): f = min(1, max(0, (z - cima(x) - .1)/(lomo(x) - cima(x) - .1))); return YF + .15 + (YC - YF - .15)*math.asin(f**1.25)*2/Z
    def y_tras(x, z): return YC + (YB - YC)*math.acos(max(-1, min(1, 1 - (z - lomo(x))/(22.0 - lomo(x)))))*2/Z
    def en_ojo(x, z, g): return abs(x - VX) < .49 + g and VZ - g < z < VZ + 1.38 + g and (z < VZ + .67 or ((x - VX)/(.49 + g))**2 + ((z - VZ - .67)/(.71 + g))**2 < 1)
    def tono(x, i, j, a):
        """Color de cada escama: rosa a la izquierda, lila en lo alto del lomo, azul debajo y de turquesa a verde en la cola."""
        e = azar(i, j, 62)
        if j >= 50: return elegir(e, [("s_naranja", 1.3), ("s_ocre", 2.4), ("s_arena", 1.8), ("dorado", .6), ("s_vino", .5), ("s_marfil", .7)] if azar(i, j, 64) > (a - .30)/.35 else [("s_marfil", 3), ("s_blanco", 2), ("s_piedra", 1.2), ("s_arena", .4)])
        t = (x + W)/14.5 + .05*(azar(i, j, 61) - .5); b = a + .16*(azar(i, j, 60) - .5)
        if t < .27: return elegir(e, [("s_malva", 4), ("s_rosa", 5), ("s_piedra", .5)])
        if t < .58 and b > .33 + 1.1*max(0, t - .46): return elegir(e, [("s_rosa", 3.2), ("s_malva", 2), ("s_lavanda", 2.6), ("p_claro", .9)] if b > .50 else [("s_lavanda", 4), ("s_malva", 1.3), ("s_marino", .8)])
        if t < .38: return elegir(e, [("s_lavanda", 3), ("s_malva", 1.4), ("s_marino", 2)])
        if t < .60: return elegir(e, [("s_marino", 4), ("s_turq", 1.8)])
        if t < .76: return elegir(e, [("s_turq", 4), ("s_petrol", 2), ("s_marino", 1)])
        if t < .87: return elegir(e, [("s_petrol", 4), ("s_turq", 1), ("s_botella", 1.6)])
        return elegir(e, [("s_botella", 3), ("s_verde", 2.4), ("s_musgo", .8)])
    if not lejos:
        NX, NT = 38, 26; dx = 14.5/NX                         # delante: escamas en rombo, abombadas y con la punta levantada
        for j in range(-1, NT):
            for i in range(-1, NX + 1):
                xm = -W + dx*(i + (1 if j % 2 else .5)); lim = lambda v, a, b: max(a, min(b, v))
                L, B, R, T = [(lim(xm + u*dx/2, -W, W), lim((j + v)/NT, 0, 1)) for u, v in ((-1, 1), (0, 0), (1, 1), (0, 2))]
                if R[0] - L[0] < .02: continue
                C = ((L[0] + R[0])/2, (B[1] + T[1])/2); p = piel(*C)
                if en_ojo(p[0], p[2], .15): continue
                n1 = normal([piel(*q) for q in (L, B, R, T)]); H = lambda q, h: suma(piel(*q), n1, h)
                l, b, r_, t_, c = H(L, .035), H(B, .13), H(R, .035), H(T, .0), H(C, .115); z = tono(xm, i, j, C[1])
                for q in ((l, b, c), (b, r_, c), (r_, t_, c), (t_, l, c)):
                    if normal_area(q) > 1e-4: m.cara(list(q), z)
                b0 = H(B, 0)                                   # canto de la escama: da sombra a la de abajo
                for q in ((H(L, 0), b0, b, l), (b0, H(R, 0), r_, b)):
                    if normal_area(q[:3]) > 1e-4: m.cara(list(q), z)
        NX, NT = 84, 28                                       # detras: trencadis menudo, tierra arriba y blanco abajo
        def PT2(i, j): return piel(-W + 14.5*(i + (.55*(azar(i, j, 68) - .5) if 0 < i < NX else 0))/NX, 2 - (j + (.55*(azar(i, j, 69) - .5) if 0 < j < NT else 0))/NT)
        for j in range(NT):
            for i in range(NX):
                A, B, C, D = PT2(i, j), PT2(i+1, j), PT2(i+1, j+1), PT2(i, j+1)
                if not en_ojo((A[0] + C[0])/2, (A[2] + C[2])/2, .12): m.cara([B, A, D, C], tono(A[0], i, j + 50, 1 - j/NT))
    for lado in (0, 1) if lejos else ():
        nx, nt = 26, 8
        for j in range(nt):
            for i in range(-1, nx):
                c0 = -W + 14.5*(i + (.5 if j % 2 else 0))/nx; c1 = c0 + 14.5/nx
                c0, c1 = max(c0, -W), min(c1, W)
                if c1 - c0 < .02: continue
                t0, t1 = j/nt, (j + 1)/nt
                if lado: t0, t1 = 2 - t0, 2 - t1
                A, B, C, D = piel(c0, t0), piel(c1, t0), piel(c1, t1), piel(c0, t1); sube = 0 if lejos else (.085 if not lado else .06); xm = (c0 + c1)/2
                if not lejos and en_ojo(xm, (A[2] + C[2])/2, .13 if not lado else .2): continue
                if not lejos: m.cara([A, B, C, D] if not lado else [B, A, D, C], ("s_marino" if xm < 1.5 else "s_botella") if not lado and xm > -3.4 else ("s_vino" if not lado else "s_piedra"))      # fondo bajo las escamas: sin rendijas
                n1 = normal([A, B, C, D] if not lado else [B, A, D, C])
                A2, B2 = suma(A, n1, sube), suma(B, n1, sube)
                e = suma(tuple((A2[k] + B2[k])/2 for k in range(3)), unidad(resta(A, D)), .0 if lejos else .11)      # punta redonda
                q = [A2, B2, C, D] if lejos else [A2, e, B2, C, D]
                z = tono(xm, i, j + 50*lado, j/nt if not lado else 1 - j/nt); m.cara(q if not lado else q[::-1], z)
    # borde de la cima: canutos de ceramica; lomo: bolas de color
    k = 14 if lejos else 33
    for i in range(k):
        a, b = -W + 14.5*i/k, -W + 14.5*(i+1)/k; c = (a + b)/2; p, q = [F(x, cima(x) - .02, .16) for x in (a, b)]
        z = elegir(azar(i, 63), [("s_malva", 3), ("s_rosa", 2), ("s_lavanda", 2), ("s_botella", .9), ("s_vino", .3)] if abs(c + .3) > 1.9 else [("s_botella", 2), ("s_verde", 1), ("s_anil", 1.3), ("s_malva", 1.2)]); c = tuple((p[e] + q[e])/2 for e in range(3))
        
        if lejos: viga(m, p, c, .27, .17, z, 5); viga(m, c, q, .17, .27, z, 5); continue
        T = lambda t: tuple(p[e] + (q[e] - p[e])*t for e in range(3)); g = (.24, .30)[i % 2]
        for (t0, r0), (t1, r1) in zip([(.03, .05), (.03, g), (.14, g), (.22, g*.72), (.5, g*.58), (.78, g*.72), (.86, g), (.97, g)], [(.03, g), (.14, g), (.22, g*.72), (.5, g*.58), (.78, g*.72), (.86, g), (.97, g), (.971, .05)]): viga(m, T(t0), T(t1 if t1 > t0 else t0 + .001), r0, r1, z, 10)
    s, i = -W + .15, 0
    while s < W - .1:
        z = "s_anil" if s < -4.6 else ("s_botella" if s < -.6 else ("s_oliva" if s < 1.6 else ("s_ocre" if s < 3.9 else "s_naranja")))
        r = .2; bola(m, s, YC, lomo(s) + .1, r, r, z, 5 if lejos else 10, 3 if lejos else 6); i += 1
        g = abs(lomo(s + .1) - lomo(s))/.1; s += (.85 if lejos else .46)/math.sqrt(1 + g*g)
    MOS = [("s_ocre", 3), ("s_arena", 2), ("s_naranja", 1.5), ("s_vino", .7), ("s_malva", .8)]
    if lejos: m.cara([(x, y_del(x, z) - .22, z + .05) for x, z in ojo[::4] + [ojo[-1]]], "p_pizarra")
    else:
        N = len(ojo); OR = [("s_petrol", 1.6), ("s_marino", 1.4), ("s_agua", 1), ("s_ocre", 1.6), ("s_arena", 1), ("s_lavanda", .8), ("s_vino", .4)]
        fino = []                                             # contorno partido en trocitos
        for a, b in zip(ojo, ojo[1:] + ojo[:1]):
            k = max(1, round(math.dist(a, b)/.08)); fino += [(a[0] + (b[0]-a[0])*i/k, a[1] + (b[1]-a[1])*i/k) for i in range(k)]
        K = len(fino); cx, cz = VX, VZ + .65
        def fuera(p, g):
            dx, dz = p[0] - cx, p[1] - cz; L = math.hypot(dx, dz); return p[0] + dx/L*g, p[1] + dz/L*g
        for i in range(K):
            A, B = fino[i], fino[(i+1) % K]
            for s, y, g in ((-1, y_del, .42), (1, y_tras, .42)):   # cerco de trencadis sobre las escamas, delante y detras
                Q = lambda p, e, o: (*(lambda r: (r[0], y(*r) + s*o))(fuera(p, e)), fuera(p, e)[1] + o*.4)
                for q, (e0, o0, e1, o1) in enumerate(((0, .10, .11, .16), (.11, .16, .22, .15), (.22, .15, g, .0))):
                    c = [Q(A, e0, o0), Q(A, e1, o1), Q(B, e1, o1), Q(B, e0, o0)]; m.cara(c if s < 0 else c[::-1], elegir(azar(i, q, s + 5, 91), MOS if q == 0 or A[1] < VZ + .02 else OR))
            y0, y1 = [(y_del(*p) - .10, y_tras(*p) + .10) for p in (A, B)]; T = 16                # paredes del tunel
            for q in range(T):
                f = lambda y, t: y[0] + (y[1] - y[0])*t/T
                m.cara([(A[0], f(y0, q), A[1] + (.04 if q == 0 else 0)), (B[0], f(y1, q), B[1] + (.04 if q == 0 else 0)), (B[0], f(y1, q+1), B[1]), (A[0], f(y0, q+1), A[1])], elegir(azar(i, q, 92), MOS if A[1] < VZ + .1 else [("s_marfil", 3), ("s_piedra", 1.5), ("s_arena", 1.5), ("s_ocre", .6), ("s_naranja", .5)]))
        yb = y_del(VX, VZ) - .12; RX = .66                    # repisa del balconcito
        for i in range(12):
            for q in range(4):
                xa, xb = VX - RX + 2*RX*i/12, VX - RX + 2*RX*(i+1)/12; fo = lambda x: .36*(1 - ((x - VX)/RX)**4*.6); ya = lambda x, t: yb + .1 - (fo(x) + .1)*t/4
                m.cara([(xa, ya(xa, q+1), VZ + .03), (xb, ya(xb, q+1), VZ + .03), (xb, ya(xb, q), VZ + .03), (xa, ya(xa, q), VZ + .03)], elegir(azar(i, q, 93), MOS))
            for (h0, k0), (h1, k1) in (((-.13, .97), (.03, 1)), ((-.34, .35), (-.13, .97))): m.cara([(xa, yb - fo(xa)*k0, VZ + h0), (xb, yb - fo(xb)*k0, VZ + h0), (xb, yb - fo(xb)*k1, VZ + h1), (xa, yb - fo(xa)*k1, VZ + h1)], elegir(azar(i, int(h0*50), 94), MOS))
        G = lambda t, h: (VX + .58*t, yb - .30*(1 - t**4*.6), VZ + .03 + h); al = lambda t: .50 + .16*math.sqrt(max(0, 1 - t*t))   # reja
        for i in range(-5, 6): cinta(m, [G(i/5, 0), G(i/5, al(i/5))], .026, "hierro", (0, 1, 0))
        for h in (.05, .16, .27, .38, .49): cinta(m, [G(i/5, h) for i in range(-5, 6)], .022, "hierro")
        cinta(m, [G(i/5, al(i/5)) for i in range(-5, 6)], .05, "hierro")
    # --- torre con bulbo y cruz
    tx, ty = -3.48, YF + .30; k = 8 if lejos else 16
    PT = [(20.5, .06), (20.62, .2), (21.0, .5), (21.5, .76), (22.0, .84), (26.85, .84)]; K = 12 if lejos else 40; NF = 14 if lejos else 46
    for q in range(NF):
        a, b = [20.5 + 6.35*t/NF for t in (q, q+1)]; A, B = [[(tx + interpolar(PT, h)*math.cos(w), ty + interpolar(PT, h)*math.sin(w), h) for w in [2*Z*(i + .5*(q % 2) + (0 if s else 0))/K for i in range(K)]] for s, h in enumerate((a, b))]
        for i in range(K):
            c = 2*Z*i/K*.84; m.cara([A[i], A[(i+1) % K], B[(i+1) % K], B[i]], trenca(c*1.6 + 20, a, i + 7000, q) if azar(i, q, 66) < (.55 if -.6 < c/.84 - 3*Z/2 - .9 < .6 and a > 23 else .16) else elegir(azar(i, q, 67), [("s_blanco", 2), ("s_marfil", 2.4), ("p_claro", 2), ("s_piedra", .8)]))
    if not lejos:
        for i in range(16): p = anillo(tx, ty, 26.7, .88, 16)[i]; elipse(m, Marco((tx, ty, 0), 2*Z*i/16), 0, 26.62, .14, .14, .87, ("s_anil", "s_ocre", "s_botella", "s_vino")[i % 4], 9); elipse(m, Marco((tx, ty, 0), 2*Z*i/16), 0, 26.62, .06, .06, .885, ("s_agua", "s_vino", "s_oliva", "s_marfil")[i % 4], 7)
        def letra(h, *trazos):                                # anagramas en relieve
            for tr in trazos:
                q = [(tx + .87*math.cos(-Z/2 + u/.84), ty + .87*math.sin(-Z/2 + u/.84), h + v) for u, v in tr]
                for a, b in zip(q, q[1:]): viga(m, a, b, .045, .045, "s_arena", 5)
        letra(25.3, [(.02, .3), (.02, -.2), (-.08, -.3), (-.2, -.2)], [(-.12, .3), (.16, .3)], [(.1, .1), (.3, .1)])
        letra(24.1, [(-.32, -.25), (-.28, .2), (-.12, .0), (0, .25), (.12, .0), (.28, .2), (.32, -.25)], [(0, .25), (0, -.25)])
        letra(22.95, [(-.05, .3), (-.05, -.2), (-.15, -.3), (-.28, -.18)], [(.3, .2), (.12, .25), (.1, .05), (.28, -.05), (.26, -.25), (.08, -.22)])
    # remate (fotos de cerca): bulbo de ocho gajos con surcos hondos, cuello con nudo y cruz de cuatro brazos con capullos
    BU = [(26.80, .84), (26.84, 1.03), (26.95, 1.13), (27.12, 1.20), (27.30, 1.20), (27.50, 1.13), (27.75, 1.01), (28.05, .83), (28.4, .64), (28.75, .49), (29.1, .385), (29.4, .335), (29.52, .34), (29.6, .41), (29.72, .43), (29.86, .37), (30.1, .28), (30.4, .215), (30.75, .18)]
    K = 12 if lejos else 64; an = []
    for h, rr in (BU[:-1][::3] + [BU[-1]] if lejos else BU):
        g = 0 if lejos else (.17 if h < 28 else max(.10, .17 - .06*(h - 28))); an.append([(tx + rr*(1 + g*(abs(math.cos(4*w))**.7 - .75))*math.cos(w), ty + rr*(1 + g*(abs(math.cos(4*w))**.7 - .75))*math.sin(w), h - (.06*(1 - abs(math.cos(4*w))) if 26.82 < h < 27 else 0)) for w in [2*Z*i/K for i in range(K)]])
    for e, (A, B) in enumerate(zip(an, an[1:])):
        for i in range(K): u, v = i/K*6.0, (i + 1)/K*6.0; m.cara([A[i], A[(i+1) % K], B[(i+1) % K], B[i]], "lisa", [(u, e*.22), (v, e*.22), (v, e*.22 + .22), (u, e*.22 + .22)])
    c = (tx, ty, 31.05); PB = [(.02, .15), (.12, .145), (.22, .19), (.34, .255), (.44, .285), (.52, .27), (.58, .20), (.62, .10), (.70, .015)]
    for dd, k in (((0, 0, 1), 1.22), ((1, 0, 0), 1), ((-1, 0, 0), 1), ((0, 1, 0), 1), ((0, -1, 0), 1)):
        a_ = (1, 0, 0) if dd[2] else (0, 0, 1); b_ = cruz(dd, a_); N = 6 if lejos else 32; an = []
        for o, rr in (PB[::2] if lejos else PB):               # capullo: ocho aristas suaves y punta
            an.append([suma(suma(suma(c, dd, o*k), a_, rr*q*math.cos(w)), b_, rr*q*math.sin(w)) for w, q in [(2*Z*i/N, 1 if lejos else 1 + .20*(abs(math.cos(4*(2*Z*i/N)))**.8 - .7)*min(1, o/.3)) for i in range(N)]])
        for e, (A, B) in enumerate(zip(an, an[1:])):
            for i in range(N): u, v = i/N*1.6, (i + 1)/N*1.6; m.cara([A[i], A[(i+1) % N], B[(i+1) % N], B[i]], "lisa", [(u, e*.1), (v, e*.1), (v, e*.1 + .1), (u, e*.1 + .1)])
    bola(m, c[0], c[1], c[2], .19, .19, "lisa", 6 if lejos else 12, 3 if lejos else 8)
    # --- medianeras lisas, con el perfil del tejado
    def liso(M, x0, x1, z0, z1, zona, f=0.0, paso=4.0):
        a, b = max(1, round((x1-x0)/paso)), max(1, round((z1-z0)/paso))
        for i in range(a):
            for j in range(b):
                xa, xb, za, zb = x0+(x1-x0)*i/a, x0+(x1-x0)*(i+1)/a, z0+(z1-z0)*j/b, z0+(z1-z0)*(j+1)/b
                poli(m, M, [(xa, za), (xb, za), (xb, zb), (xa, zb)], f, zona)
    YT = BA_FONDO/2 - 1.2
    for s in (-1, 1):
        L = Marco((s*W, 0, 0), 0 if s > 0 else Z)
        a, b = sorted((s*YF, s*YT)); liso(L, a, b, .2, 22.0, "hormigon")
        per = [piel(s*W, t/6) for t in range(13)]; q = [(s*W, YF, 22.0)] + per
        for u, v in zip(q, q[1:]):
            c = [(s*W, u[1], 22.0), (s*W, v[1], 22.0), v, u]
            m.cara(c if s > 0 else c[::-1], "hormigon")
        caja(m, *sorted((s*W, s*(W - .25))), YB, YT, 22.0, 22.9, "lisa")
    # --- terrado: patio de luces con claraboya y chimeneas de trencadis
    losa_poligono(m, [(-W, YB - .4), (W, YB - .4), (W, YT), (-W, YT)], [], 22.0, "ladrillo", 3)
    # patio de luces: claraboya doble de vidrio, partida por un paso de obra (foto aerea)
    cy = YT - 7.4; LA, LL = 2.0, 4.3
    pl = [(x, cy + y) for x, y in [(-1.0, -LL), (1.0, -LL), (LA, -LL + 1.3), (LA, LL - 1.3), (1.0, LL), (-1.0, LL), (-LA, LL - 1.3), (-LA, -LL + 1.3)]]; zocalo(m, pl, 22.0, 22.75, "lisa", 9)
    for e in (-1, 1):
        B = [(LA, .45), (LA, LL - 1.3), (1.0, LL), (-1.0, LL), (-LA, LL - 1.3), (-LA, .45)]; r0, r1 = 1.15, LL - 1.5
        cum = lambda p: (0.0, cy + e*max(r0, min(r1, p[1])), 23.75); pie_ = lambda p: (p[0], cy + e*p[1], 22.75)
        for q, (a, b) in enumerate(zip(B, B[1:] + B[:1])):
            k = 1 if lejos else max(2, round(math.dist(a, b)/.5))
            for i in range(k):
                u, v = [tuple(a[w] + (b[w] - a[w])*t/k for w in (0, 1)) for t in (i, i+1)]; c = [pie_(u), pie_(v), cum(v), cum(u)]
                if math.dist(c[2], c[3]) < .02: c = c[:3]
                m.cara(c if e > 0 else c[::-1], LUZ if (i + q) % 3 == 0 else "s_agua")
                if not lejos: viga(m, suma(pie_(u), (0, 0, 1), .03), suma(cum(u), (0, 0, 1), .03), .035, .035, "s_blanco", 4)
        caja(m, -.16, .16, *sorted((cy + e*r0, cy + e*r1)), 23.66, 23.86, "s_blanco")
    caja(m, -LA, LA, cy - .45, cy + .45, 22.0, 23.1, "lisa")
    CER = [("s_rosa", 1.4), ("s_malva", 1), ("p_claro", 1.6), ("s_anil", 1.2), ("s_agua", 1.2), ("s_vino", .8), ("dorado", .7), ("s_marfil", 1.8), ("s_verde", .6), ("s_naranja", .5)]
    def fumeral(x, y, n, filas, base=1.35):
        """Grupo de chimeneas: pedestal blanco, faldon y cuellos de trencadis, banda de flores, caperuza y bola de vidrio."""
        w = n*.27; d = filas*.30; zf = 22.0 + base
        caja(m, x - w - .15, x + w + .15, y - d - .1, y + d + .1, 22.0, zf, "lisa")
        K = 12 if lejos else 40; F = 2 if lejos else 6         # faldon que se abre abajo, redondeado
        def fal(i, t):
            a = 2*Z*i/K; g = 1 - .25*t**.7 + (0 if lejos else .06*math.cos(5*a)*(1 - t)); ex = lambda v: math.copysign(abs(v)**.55, v); return (x + (w + .1)*g*ex(math.cos(a)), y + (d + .06)*g*ex(math.sin(a)), zf + .75*t)
        for i in range(K):
            for j in range(F): m.cara([fal(i, j/F), fal(i+1, j/F), fal(i+1, (j+1)/F), fal(i, (j+1)/F)], elegir(azar(i, j, int(x*7 + y*3), 95), CER))
            m.cara([fal(i, 1), fal(i+1, 1), (x, y, zf + .75)], "s_marfil")
        for f in range(filas):
            for q in range(n):
                u, v = x + (q - (n-1)/2)*.50, y + (f - (filas-1)/2)*.54; z = zf; k = 4 if lejos else 8; H = [.7, 1.75] if lejos else [.6 + .165*i for i in range(8)]
                forma = lambda h: (u + .10*math.sin(h*3.2 + q), interpolar([(.6, .30), (1.0, .21), (1.4, .20), (1.75, .25)], h))
                for h0, h1 in zip(H, H[1:]):
                    (a, ra), (b, rb) = forma(h0), forma(h1); A, B = anillo(a, v, z + h0, ra, k, Z/4), anillo(b, v, z + h1, rb, k, Z/4)
                    for i in range(k): m.cara([A[i], A[(i+1) % k], B[(i+1) % k], B[i]], elegir(azar(q, f, i, int(h0*9), int(x*7)), CER))
                a = forma(1.75)[0]; torno(m, a, v, [(z + 1.74, .24), (z + 1.78, .30), (z + 2.12, .29), (z + 2.2, .24), (z + 2.95, .06)], k, "s_marfil", Z/4, False)
                if not lejos:
                    for e in range(4): elipse(m, Marco((a, v, 0), Z/2*e), 0, z + 1.95, .115, .115, .30, ("dorado", "s_anil", "s_verde", "s_naranja")[(q + f + e) % 4], 7)
                    bola(m, a, v, z + 3.04, .12, .12, ("s_agua", "s_oliva", "s_arena")[(q + f) % 3], 8, 5)
    fumeral(-.2, YB + 1.0, 4, 2); fumeral(.2, YT - 1.75, 4, 2); fumeral(-5.7, YT - 5.6, 4, 1, .9); fumeral(5.7, YT - 5.2, 4, 1, .9)
    # --- fachada de atras: galerias corridas con baranda de malla, cenefas y remate de trencadis (medida en foto y dibujo de frente)
    A = Marco((0, YT, 0), Z/2); liso(A, -W, W, .2, 19.6, "crema"); SU = (.2, 4.0, 7.8, 11.65, 15.5)
    def hoja(x0, x1, z0, h, n, luz=.5):
        poli(m, A, [(x0, z0), (x1, z0), (x1, z0+h), (x0, z0+h)], .05, cris(luz)); V = "s_verde"
        for i in range(n + 1): u = x0 + (x1-x0)*i/n; extruido(m, A, [(u-.05, z0), (u+.05, z0), (u+.05, z0+h), (u-.05, z0+h)], .05, .13, V)
        if lejos: return
        for w in (0, .28, .62, .97): extruido(m, A, [(x0, z0+h*w), (x1, z0+h*w), (x1, z0+h*w+.07), (x0, z0+h*w+.07)], .05, .11, V)
        for i in range(n):                                     # persianas de esparto a distinta altura
            u0, u1 = x0 + (x1-x0)*i/n + .05, x0 + (x1-x0)*(i+1)/n - .05; q = azar(int(z0*10), int(x0*10), i, 68)
            if q < .75: b = h*(.15 + .5*q); extruido(m, A, [(u0, z0+h-b), (u1, z0+h-b), (u1, z0+h), (u0, z0+h)], .13, .17, "yeso")
    vue = lambda x: (.95 + .28*math.cos(x*1.3))*max(.35, 1 - abs(x/7.6)**8)
    for k, z in enumerate(SU[1:]):
        hoja(-6.0, -4.85, z + .05, 2.75, 2); hoja(-3.85, -.4, z + .05, 2.95, 5); hoja(.3, 3.75, z + .05, 2.95, 5); hoja(4.75, 5.95, z + .05, 2.75, 2)
        N = 13 if lejos else 26; X = lambda i: -6.85 + 13.7*i/N
        for i in range(N):
            a, b = X(i), X(i+1)
            m.cara([A(a, z, vue(a)), A(b, z, vue(b)), A(b, z, 0), A(a, z, 0)], "ladrillo"); m.cara([A(a, z-.32, vue(a)-.1), A(b, z-.32, vue(b)-.1), A(b, z, vue(b)), A(a, z, vue(a))], trenca(a, 4 + k, i, k + 90))
            m.cara([A(a, z-.32, 0), A(b, z-.32, 0), A(b, z-.32, vue(b)-.1), A(a, z-.32, vue(a)-.1)], "crema")
        if lejos:
            for i in range(N): cinta(m, [A(X(i), z+1.05, vue(X(i))), A(X(i+1), z+1.05, vue(X(i+1)))], .14, "hierro")
            continue
        for i in range(13):                                    # panos de malla con la punta en alto
            a, b = X(2*i), X(2*i+2); G = lambda t, h: A(a + (b-a)*t, z + h, vue(a + (b-a)*t) - .03); alto = 1.35 if i % 3 else 1.0
            cinta(m, [G(.04, 0), G(.04, alto*.72), G(.3, alto), G(.7, alto), G(.96, alto*.72), G(.96, 0)], .045, "hierro", (0, 1, .01))
            for q in range(1, 7): cinta(m, [G(q/7, 0), G(q/7, alto*(.98 if .25 < q/7 < .75 else .85))], .022, "hierro", (0, 1, 0))
            for q in range(1, 6): cinta(m, [G(.05, alto*q/7), G(.5, alto*q/7), G(.95, alto*q/7)], .022, "hierro")
            p, q = A(a, z - .1, vue(a)), A(a, z + .95, vue(a)); viga(m, p, q, .05, .05, "hierro", 4)
    # bajos: puerta en arco, dos ventanales curvos y dos puertas
    for c, a, z0, h in ((0, .95, .2, 3.0), (-2.2, 1.15, 1.0, 2.35), (2.2, 1.15, 1.0, 2.35)):
        p = [(c + x, z0 + z) for x, z in arco(2*a, h, .7, n)]; poli(m, A, p, .06, LUZ)
        for e, u in zip(p[1:], p[2:] + p[:1]): viga(m, A(*e, .1), A(*u, .1), .08, .08, "yeso", 4)
        for u in (-.33, .33): extruido(m, A, [(c+u*a-.04, z0), (c+u*a+.04, z0), (c+u*a+.04, z0+h*.9), (c+u*a-.04, z0+h*.9)], .06, .14, "yeso")
        extruido(m, A, [(c-a, z0+h*.62), (c+a, z0+h*.62), (c+a, z0+h*.62+.09), (c-a, z0+h*.62+.09)], .06, .14, "yeso")
    for x in (-5.4, 5.35): hoja(x - .6, x + .6, .2, 2.9, 2)
    if not lejos:
        for x in (-6.2, -2.0, 2.0, 6.2): torno(m, x, YT + .75, [(.2, .22), (.7, .32)], 8, "blanco", tapa=False); bola(m, x, YT + .75, 1.0, .42, .40, "verde", 7, 4)
    # cenefas laterales y remate: banda ondulada, pared del desvan y cresta con ovalo
    alza = [(0, 24.3), (1.5, 24.0), (3.2, 23.4), (3.6, 23.45), (4.7, 22.85), (5.2, 23.05), (6.0, 22.95), (6.6, 23.3), (7.25, 23.2)]; cre = lambda x: interpolar(alza, abs(x))
    P2 = .7 if lejos else .27
    def mosaico(x0, x1, zb, zt, f, pal, sem):                   # trencadis entre dos curvas
        a, b = max(1, round((x1-x0)/P2)), max(1, round((zt((x0+x1)/2) - zb((x0+x1)/2))/P2))
        def V(i, j):
            x = x0 + (x1-x0)*i/a + (P2*.5*(azar(i, j, sem) - .5) if 0 < i < a else 0); t = j/b + (.5/b*(azar(i, j, sem + 1) - .5) if 0 < j < b else 0); return x, zb(x) + (zt(x) - zb(x))*t
        for i in range(a):
            for j in range(b):
                q = [V(i, j), V(i+1, j), V(i+1, j+1), V(i, j+1)]
                for e, T in enumerate((q[:3], [q[0], q[2], q[3]])): m.cara([A(*p, f(p[0]) if callable(f) else f) for p in T], elegir(azar(2*i + e, j, sem + 2), pal))
    ct = lambda v: (lambda x: v)
    for s in (-1, 1):
        u, v = sorted((s*W, s*6.8)); mosaico(u, v, ct(3.9), ct(19.4), .10, [("celeste", 2), ("verdeclaro", 1.6), ("rosa", .8), ("blanco", 1.5), ("gris", 1), ("dorado", .4)], 200 + s)
        if not lejos:
            for q in range(18): elipse(m, A, s*7.02, 4.4 + q*.84, .19, .19, .14, ("dorado", "azulon", "rosa", "verdecont", "agua")[q % 5], 8)
    zb, zt = lambda x: 19.35 + .10*math.cos(x*1.2), lambda x: 20.9 + .16*math.cos(x*.9); fb = lambda x: vue(x)*.8
    mosaico(-6.85, 6.85, zb, zt, fb, [("yeso", 2), ("verdeclaro", 1.6), ("dorado", 1.2), ("naranja", .8), ("blanco", 1.2), ("gravilla", 1), ("ladrillo", .8)], 210)
    N = 12 if lejos else 26
    for i in range(N):
        a, b = -6.85 + 13.7*i/N, -6.85 + 13.7*(i+1)/N
        m.cara([A(a, zb(a), 0), A(b, zb(b), 0), A(b, zb(b), fb(b)), A(a, zb(a), fb(a))], "crema"); m.cara([A(a, zt(a), fb(a)), A(b, zt(b), fb(b)), A(b, zt(b), 0), A(a, zt(a), 0)], "lisa")
    liso(A, -W, W, 19.6, 21.7, "crema")
    if not lejos:
        for q in range(12): x = -6.0 + 12*q/11; elipse(m, A, x, 20.3, .25, .27, fb(x) + .03, "lisa", 10); elipse(m, A, x, 20.3, .19, .21, fb(x) + .05, "azul" if q % 3 else "vidrio", 9)
        for q in range(20): x = -6.4 + 12.8*q/19; elipse(m, A, x, 19.72, .17, .17, fb(x) + .03, "blanco", 6, q)
        for x in (-5.9, -1.2, 1.2, 5.9): poli(m, A, [(x + a, 20.9 + b) for a, b in arco(.8, .75, 1, 6)], .04, "negro")
    mosaico(-W, W, ct(21.6), cre, .12, [("gris", 2), ("celeste", 2.4), ("rosa", 1), ("blanco", 1.5), ("verdeclaro", .8), ("agua", 1)], 220)
    N = 20 if lejos else 40
    for i in range(N):
        a, b = -W + 14.5*i/N, -W + 14.5*(i+1)/N
        m.cara([A(b, 21.9, -.3), A(a, 21.9, -.3), A(a, cre(a), -.3), A(b, cre(b), -.3)], "lisa"); m.cara([A(a, cre(a), .12), A(b, cre(b), .12), A(b, cre(b), -.3), A(a, cre(a), -.3)], "lisa")
    if not lejos:
        for q in range(31): x = -6.6 + 13.2*q/30; elipse(m, A, x, cre(x) - .32, .12, .12, .15, "rojo" if q % 3 else "naranja", 7)
        for x, z, c in ((-6.8, 21.9, "azulon"), (-5.9, 22.35, "dorado"), (-4.6, 22.2, "verdecont"), (-3.2, 22.4, "rojo"), (-1.8, 22.9, "dorado"), (1.8, 22.9, "dorado"), (3.2, 22.4, "rojo"), (4.6, 22.2, "verdecont"), (5.9, 22.35, "dorado"), (6.8, 21.9, "azulon")): elipse(m, A, x, z, .26, .26, .15, c, 4, Z/4)
        elipse(m, A, 0, 23.1, 1.0, .55, .15, "lisa", 16); elipse(m, A, 0, 23.1, .82, .42, .17, "negro", 16)
        for q in range(7): x = -.6 + .2*q; h = .42*math.sqrt(1 - (x/.82)**2); cinta(m, [A(x, 23.1 - h, .22), A(x, 23.1 + h, .22)], .035, "hierro", (0, 1, 0))
    # --- parcela: la casa llega a los dos lados; todo crece por igual
    X, Y = W, BA_FONDO/2; b = [(-X, -Y), (X, -Y), (X, Y), (-X, Y)]
    losa_poligono(m, b, [], .2, "suelo", 4); zocalo(m, b, -.9, .2, "piedra")
    m.v = [(max(-W, min(W, x))*BA_K, y*BA_K, z*BA_K if z > 0 else z) for x, y, z in m.v]
    return m

def normal_area(q):
    """Superficie de un triangulo: para saltar los que quedan en nada."""
    u, v = resta(q[1], q[0]), resta(q[2], q[0]); return .5*math.dist((u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]), (0, 0, 0))

def relleno(m, M, c, f, zona):
    """Rellena un contorno siguiendo la curva del muro (dos anillos), para que la pared no asome."""
    cx, cz = sum(p[0] for p in c)/len(c), sum(p[1] for p in c)/len(c)
    g = lambda p, t: (cx + (p[0]-cx)*t, cz + (p[1]-cz)*t)
    for a, b in zip(c, c[1:] + c[:1]):
        for t0, t1 in ((1, .66), (.66, .33)):
            q = [g(a, t0), g(b, t0), g(b, t1), g(a, t1)]; m.cara([M(*p, f) for p in q], zona, q)
        q = [g(a, .33), g(b, .33), (cx, cz)]; m.cara([M(*p, f) for p in q], zona, q)

def marco_curvo(m, M, c, g, f, zona, abierto=False):
    """Marco en relieve alrededor de un contorno antihorario (abierto = sin la base)."""
    n = len(c); cx, cz = sum(p[0] for p in c)/n, sum(p[1] for p in c)/n
    e = []
    for i in range(n):
        a, b = c[i-1], c[(i+1) % n]; L = math.dist(a, b) or 1; e.append((c[i][0] + (b[1]-a[1])/L*g, c[i][1] - (b[0]-a[0])/L*g))
    if abierto: e[0], e[1] = (c[0][0] - g, c[0][1]), (c[1][0] + g, c[1][1])
    for i in range(n):
        j = (i + 1) % n
        if abierto and i == 0: continue
        A, B, C, D = c[i], e[i], e[j], c[j]
        m.cara([M(*A, f), M(*B, f), M(*C, f), M(*D, f)], zona)
        m.cara([M(*A, 0), M(*A, f), M(*D, f), M(*D, 0)], zona)
        m.cara([M(*B, f), M(*B, 0), M(*C, 0), M(*C, f)], zona)

# ================================================================== montaje
MONUMENTOS = {k: f for k, f in (("TorreAgbar", "torre_agbar"), ("ArcDeTriomf", "arc_de_triomf"), ("LaPedrera", "la_pedrera"), ("CasaBatllo", "casa_batllo"))}

SUAVE = {"LaPedrera": 50, "ArcDeTriomf": 42, "TorreAgbar": .5, "CasaBatllo": 56}           # grados: por debajo, la union entre caras se ve curva

def crear(nombre, m, material):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(m.v, [], m.f)
    uv = me.uv_layers.new(name="UVMap")
    for p, c in zip(me.polygons, m.uv):
        for li, t in zip(p.loop_indices, c):
            uv.data[li].uv = t
    me.materials.append(material); me.update()
    if nombre.split("_")[0] in SUAVE: suavizar(me, m, SUAVE[nombre.split("_")[0]])
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    return o

def material():
    mt = bpy.data.materials.new("Prop_0")
    if hasattr(mt, "use_nodes"): mt.use_nodes = True
    if ATLAS and os.path.exists(os.path.join(ATLAS, "Prop_0_albedo.png")):
        nt = mt.node_tree
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(ATLAS, "Prop_0_albedo.png"))
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.85
    return mt

def exportar(o, ruta):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=ruta, use_selection=True)

def principal():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material(); hechos = []
    for nombre in (MONUMENTOS if CUAL == "todos" else [CUAL]):
        par = []
        for lejos in (False, True):
            random.seed(1882); _azar.seed(7)
            m = globals()[MONUMENTOS[nombre]](lejos)
            if nombre != "ArcDeTriomf": m.v = [(x, y, z + .1 if z > -.8 else z) for x, y, z in m.v]     # el suelo, 10 cm mas alto: que no asome el cesped
            o = crear(nombre + ("_far" if lejos else ""), m, mat); par.append(o)
            zs = [v[2] for v in m.v]
            print("%-18s %7d triangulos   %.1f x %.1f m, de %.2f a %.1f m" % (o.name, m.tris(), o.dimensions.x, o.dimensions.y, min(zs), max(zs)))
            if not bandera("--sin-exportar"):
                os.makedirs(SALIDA, exist_ok=True)
                exportar(o, os.path.join(SALIDA, o.name + ".fbx"))
        hechos.append(par)
    return hechos

if __name__ == "__main__":
    principal()
