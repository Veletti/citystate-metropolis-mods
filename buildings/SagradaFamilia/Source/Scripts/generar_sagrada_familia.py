# -*- coding: utf-8 -*-
"""
Sagrada Familia para Citystate Metropolis (prop gigante).

Uso (Blender 4.x o 5.x):
  blender --background --python generar_sagrada_familia.py -- --salida "C:\\ruta\\Source"
Opciones:
  --atlas carpeta   carpeta con Prop_0_albedo.png (solo para verla con textura en Blender)
  --escala 1.0      1.0 = 20x16 cuadros (120 x 96 m); 0.5 = 10x8 cuadros (60 x 48 m)
  --sin-luces       ventanas sin luz de noche
  --sin-plazas      quita las plazas laterales: 20x12 cuadros en vez de 20x16
  --nombre X        nombre de los FBX (X.fbx y X_far.fbx)
  --sin-exportar    solo crea la escena

Ejes: el frente (fachada de la Gloria) mira a -Y; el Nacimiento a +X; la Pasion a -X.
El origen es el centro de la base, a ras de suelo. 1 unidad = 1 metro.
"""
import bpy, math, random, sys, os

# ------------------------------------------------------------------ opciones
def opcion(nombre, defecto=None):
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return a[a.index(nombre) + 1] if nombre in a else defecto
def bandera(nombre):
    return "--" in sys.argv and nombre in sys.argv[sys.argv.index("--") + 1:]

SALIDA = opcion("--salida", os.path.dirname(os.path.abspath(__file__)))
ATLAS  = opcion("--atlas")
ESCALA = float(opcion("--escala", "1.0"))
NOMBRE = opcion("--nombre", "SagradaFamilia")
LUCES  = not bandera("--sin-luces")
PLAZAS = not bandera("--sin-plazas")

# ------------------------------------------------------------------ zonas del atlas Prop_0
# (columna0, fila0, columna1, fila1) en celdas de 8x8, fila 0 arriba; metros que cubre el ancho.
# Elegidas mirando el atlas real del juego (diciembre de 2026).
ZONAS = {
    "piedra":   (3.03, 5.03, 3.97, 5.97, 6.0),    # silleria beis: naves, claustro
    "vieja":    (5.03, 1.05, 5.97, 1.30, 6.0),    # arenisca tostada: Nacimiento
    "clara":    (4.04, 4.64, 4.96, 4.96, 6.0),    # piedra crema: torres, naves, Pasion y Gloria
    "lisa":     (4.10, 4.655, 4.90, 4.765, 8.0),  # la parte limpia de la crema: linternas de la Gloria
    "luz":      (4.365, 6.12, 4.455, 6.36, 2.0),  # cristal que brilla en el mapa de emision (farol del juego)
    "hueco":    (6.10, 3.30, 6.90, 3.90, 6.0),    # hueco de los campanarios lejanos: torres, Pasion y Gloria
    "tejado":   (7.03, 4.05, 7.97, 4.97, 6.0),
    "suelo":    (2.03, 5.52, 2.97, 5.97, 5.0),
    "oscuro":   (6.10, 3.30, 6.90, 3.90, 6.0),
    "vidrio":   (7.03, 0.52, 7.95, 0.97, 4.0),
    "blanco":   (2.04, 1.56, 2.28, 1.80, 4.0),
    "rojo":     (3.53, 4.53, 3.72, 4.68, 3.0),
    "dorado":   (3.80, 4.73, 3.95, 4.84, 3.0),
    "verde":    (4.05, 7.05, 4.95, 7.95, 5.0),
    "canto":    (6.04, 4.06, 6.96, 4.34, 5.0),    # canto oscuro de los escalones
    "bronce":   (4.03, 2.05, 4.45, 2.45, 3.0),
    "lamas":    (4.03, 2.05, 4.45, 2.45, 3.0),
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
        s.v, s.f, s.uv, s.z = [], [], [], []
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
    c0, r0, c1, r1, metros = ZONAS[zona]
    ancho, alto = (c1 - c0) / 8, (r1 - r0) / 8
    mu, mv = metros, metros * alto / ancho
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

def fruta(m, x, y, z, k, i, lejos=False):
    """Remate de frutas de mosaico de los hastiales."""
    zona = ("rojo", "dorado", "verde", "dorado")[i % 4]
    torno(m, x, y, [(z, 0.35*k), (z + 0.9*k, 0.55*k)], 6, "clara")
    if lejos:
        torno(m, x, y, [(z + 0.9*k, 0.6*k), (z + 2.0*k, 0.9*k), (z + 3.4*k, 0.0)], 5, zona)
    else:
        for a in range(3):
            w = 2*Z*a/3 + i
            bola(m, x + 0.5*k*math.cos(w), y + 0.5*k*math.sin(w), z + 1.4*k, 0.55*k, 0.6*k, zona, 6, 3)
        bola(m, x, y, z + 2.3*k, 0.62*k, 0.85*k, zona, 6, 4)

def pinaculo(m, x, y, z, r, h, zona="piedra", punta="blanco", n=6):
    torno(m, x, y, [(z, r), (z + h*0.45, r*0.85), (z + h*0.5, r*1.15), (z + h*0.92, r*0.12)], n, zona, tapa=False)
    bola(m, x, y, z + h*0.95, r*0.38, h*0.06 + r*0.2, punta, 5, 3)

# ------------------------------------------------------------------ campanarios (12)
def radio_campanario(t, r):
    """t: 0 en el arranque, 1 en la base del pinaculo: silueta parabolica."""
    return r * (1.0 - 0.62 * t ** 2.1)

def campanario(m, x, y, alto, r, zona="vieja", lejos=False, color="rojo", z0=0.0):
    zp = alto * 0.80                       # donde empieza el pinaculo
    zb = 34.0 + (alto - 98) * 0.25         # donde empiezan los huecos
    zs1 = zb + 12.0                        # hasta aqui, ranuras altas; despues, reja de huecos
    n = 12
    R = lambda z: radio_campanario(max(0.0, (z - 20.0) / (zp - 20.0)), r)
    if lejos:
        zs = [z0, 20, zb] + [zb + (zp - zb) * k / 6 for k in range(1, 7)]
        torno(m, x, y, [(z, R(z)) for z in zs], 8, zona)
        k = max(8, round((zp - zs1) / 2.15)); paso = (zp - zs1) / k
        for i in range(8):                     # huecos pintados sobre cada cara, fila a fila
            M8 = Marco((x, y, 0), 2*Z*(i + .5)/8)
            for za, zc, w, n8 in [(zb + .5, zs1 - 1.2, .11, 2)] + [(zs1 + paso*(q + .45), zs1 + paso*(q + 1.0), .10, 2) for q in range(k)]:
                cosa = math.cos(Z/8)
                for c in ((-.17, .17) if n8 == 2 else (0,)):
                    f0, f1 = R(za)*cosa + .10, R(zc)*cosa + .10
                    r0, r1 = R(za), R(zc)
                    m.cara([M8(r0*(c - w), za, f0), M8(r0*(c + w), za, f0), M8(r1*(c + w), zc, f1), M8(r1*(c - w), zc, f1)], "hueco")
    else:
        zs = [z0 + (zb - z0) * k / 7 for k in range(8)]
        torno(m, x, y, [(z, R(z)) for z in zs], n, zona)
        k = max(8, round((zp - zs1) / 2.15)); paso = (zp - zs1) / k
        # nucleo oscuro; delante, fajas horizontales y nervios que dejan huecos cuadrados
        nuc = [zb, zb + 6] + [zs1 + paso*i for i in range(0, k, 4)] + [zp]
        torno(m, x, y, [(z, R(z) * 0.74) for z in nuc], n, "oscuro", fase=Z/n)
        for za in [zs1 - 0.9] + [zs1 + paso*i for i in range(1, k)]:
            h = paso * 0.42 if za >= zs1 else 1.5
            torno(m, x, y, [(za, R(za)*0.72), (za + 0.02, R(za)*0.99), (za + h, R(za + h)*0.97), (za + h + 0.25, R(za + h)*0.72)], n, zona, tapa=False)
        for i in range(n):
            a = 2*Z*i/n + Z/n
            c, s = math.cos(a), math.sin(a)
            pasos = 11
            for q in range(pasos):
                A, B = zb + (zp-zb)*q/pasos, zb + (zp-zb)*(q+1)/pasos
                def pt(z, f, lado):
                    rr = R(z) * f; w = R(z) * 0.105
                    return (x + c*rr - s*w*lado, y + s*rr + c*w*lado, z)
                m.cara([pt(A,1.06,-1), pt(A,1.06,1), pt(B,1.06,1), pt(B,1.06,-1)], zona)
                m.cara([pt(A,1.06,1), pt(A,0.72,1), pt(B,0.72,1), pt(B,1.06,1)], zona)
                m.cara([pt(A,0.72,-1), pt(A,1.06,-1), pt(B,1.06,-1), pt(B,0.72,-1)], zona)
    # pinaculo de mosaico: cuello, cuerpo nudoso, disco con cruz y bolas blancas
    H = alto - zp; q = R(zp); f = 6 if lejos else 8
    torno(m, x, y, [(zp, q*1.15), (zp + H*0.05, q*1.15), (zp + H*0.09, q*0.80), (zp + H*0.24, q*0.66), (zp + H*0.29, q*0.95), (zp + H*0.35, q*0.62),
                    (zp + H*0.44, q*0.52), (zp + H*0.49, q*0.80), (zp + H*0.55, q*0.46), (zp + H*0.68, q*0.34)], f, zona,
          zonas=[zona, zona, "clara", "clara", color, "clara", "clara", "dorado", "clara"], giro=0.0 if lejos else Z/f)
    a = 0.0 if abs(x) > abs(y) and abs(x) > 20 else Z/2      # el disco mira hacia la calle
    M = Marco((x, y, zp + H*0.80), a if (x > 0 or a) else Z)
    D = 2.05
    nn = 8 if lejos else 12
    disco = [(D*math.cos(2*Z*i/nn), D*math.sin(2*Z*i/nn)) for i in range(nn)]
    extruido(m, M, disco, -0.6, 0.6, color, "blanco")
    m.cara([M(px, pz, -0.6) for px, pz in reversed(disco)], color)
    if True:
        for sg in (1, -1):
            for w, h, e in ((D*0.18, D*0.8, 0.0), (D*0.8, D*0.18, 0.03)):
                pts = [(-w, -h), (w, -h), (w, h), (-w, h)]
                poli(m, M, pts, 0.65 + e, "dorado") if sg > 0 else m.cara([M(px, pz, -0.65 - e) for px, pz in reversed(pts)], "dorado")
        for i in range(0 if lejos else 8):
            w = 2*Z*(i + .5)/8
            p = M(D*1.1*math.cos(w), D*1.1*math.sin(w))
            bola(m, p[0], p[1], p[2], 0.6, 0.6, "blanco", 5, 3)
    torno(m, x, y, [(zp + H*0.68, q*0.34), (alto - 0.9, 0.3)], 5, "dorado", tapa=False)
    bola(m, x, y, alto - 0.65, 0.7, 0.7, "blanco", 6, 3)

# ------------------------------------------------------------------ torres centrales
def torre_facetada(m, x, y, z0, z1, r0, r1, n, pisos, zona="clara", lejos=False, curva=1.5):
    """Panos triangulares alternos, con ventanas triangulares, como las torres centrales."""
    R = lambda t: r1 + (r0 - r1) * (1 - t ** curva)
    niveles = []
    for k in range(pisos + 1):
        t = k / pisos
        niveles.append((z0 + (z1 - z0) * (t ** 0.93), R(t), (k % 2) * Z / n))
    for k in range(pisos):
        za, ra, fa = niveles[k]; zb, rb, fb = niveles[k+1]
        A, B = anillo(x, y, za, ra, n, fa), anillo(x, y, zb, rb, n, fb)
        for i in range(n):
            j = (i + 1) % n
            sube = (i if k % 2 == 0 else j)
            # triangulo con la base abajo y triangulo con la base arriba
            T1 = [A[i], A[j], B[sube]]
            T2 = [A[j], B[(sube + 1) % n], B[sube]]
            for T, vent in ((T1, True), (T2, False)):
                m.cara(T, zona)
                if vent and not lejos and k > 0:
                    c = tuple(sum(p[q] for p in T) / 3 for q in range(3)); nn = normal(T)
                    chico = [suma(c, resta(p, c), 0.56) for p in T]; medio = [suma(c, resta(p, c), 0.74) for p in T]
                    m.cara([suma(p, nn, 0.05) for p in chico], cristal(.55))
                    for a in range(3):
                        b = (a + 1) % 3
                        m.cara([suma(chico[a], nn, 0.3), suma(medio[a], nn, 0.3), suma(medio[b], nn, 0.3), suma(chico[b], nn, 0.3)], zona)
                        m.cara([suma(medio[a], nn, 0.3), suma(medio[a], nn, -0.1), suma(medio[b], nn, -0.1), suma(medio[b], nn, 0.3)], zona)
                        m.cara([suma(chico[a], nn, 0.0), suma(chico[a], nn, 0.3), suma(chico[b], nn, 0.3), suma(chico[b], nn, 0.0)], zona)
                elif vent and lejos and k > 0:
                    c = tuple(sum(p[q] for p in T) / 3 for q in range(3)); nn = normal(T)
                    m.cara([suma(suma(c, resta(p, c), 0.56), nn, 0.15) for p in T], cristal(.55))
    if not lejos:                                    # cornisas
        for k in range(2, pisos, 3):
            z, r, f = niveles[k]
            torno(m, x, y, [(z - 0.5, r*0.96), (z - 0.2, r*1.05), (z + 0.3, r*1.05), (z + 0.7, r*0.94)], n, zona, fase=f, tapa=False)
    return niveles[-1]

def cruz_jesus(m, z, alto, lejos=False):
    """Cruz de cuatro brazos: 17 m de alto y 13,5 de ancho en la real."""
    w = 1.55
    torno(m, 0, 0, [(z - 2.2, 3.3), (z - 1.4, 3.6), (z, 2.0)], 12 if not lejos else 8, "clara", tapa=False)
    k = 8 if not lejos else 6
    torno(m, 0, 0, [(z, w*1.05), (z + alto*0.42, w*0.85), (z + alto*0.8, w*0.95), (z + alto - 0.6, w*1.35), (z + alto, w*0.9)], k, "blanco")
    zc = z + alto * 0.62
    for d in ((1,0,0), (-1,0,0), (0,1,0), (0,-1,0)):
        viga(m, (0, 0, zc), (d[0]*5.6, d[1]*5.6, zc), w*0.85, w*0.95, "blanco", k)
        viga(m, (d[0]*5.6, d[1]*5.6, zc), (d[0]*6.75, d[1]*6.75, zc), w*0.95, w*1.35, "blanco", k)
        # tapa del brazo
        a = math.atan2(d[1], d[0]); M = Marco((d[0]*6.75, d[1]*6.75, zc), a)
        r = w*1.35
        poli(m, M, [(r*math.cos(2*Z*i/k), r*math.sin(2*Z*i/k)) for i in range(k)], 0.0, "blanco")
        poli(m, M, [(r*.55*math.cos(2*Z*i/k), r*.55*math.sin(2*Z*i/k)) for i in range(k)], 0.06, "luz" if LUCES else "vidrio")

def estrella(m, x, y, z, r, lejos=False):
    """Estrella de la torre de la Virgen: 12 puntas."""
    dirs = []
    g = (1 + 5 ** 0.5) / 2
    for a in (-1, 1):
        for b in (-g, g):
            dirs += [(0, a, b), (a, b, 0), (b, 0, a)]
    bola(m, x, y, z, r*0.42, r*0.42, "blanco", 8, 4)
    for d in dirs:
        d = unidad(d)
        viga(m, (x + d[0]*r*.25, y + d[1]*r*.25, z + d[2]*r*.25), (x + d[0]*r, y + d[1]*r, z + d[2]*r), r*0.24, 0.02, "blanco", 4)

def evangelista(m, x, y, alto, lejos=False):
    torno(m, x, y, [(29, 6.0), (42, 5.8), (44.2, 5.8)], 8, "clara", tapa=False)
    z, r, f = torre_facetada(m, x, y, 44, alto - 17, 5.6, 2.1, 8, 20, "clara", lejos)
    torno(m, x, y, [(z, r*1.2), (z + 1.0, r*1.3), (z + 2.0, r*0.8), (z + 6.5, r*0.6), (z + 7.5, r*1.0)], 8, "clara")
    # tetramorfo: cuerpo blanco con dos alas levantadas
    bola(m, x, y, z + 11.0, r*0.72, 4.0, "blanco", 8, 5)
    bola(m, x, y, z + 14.4, r*0.36, 1.4, "blanco", 6, 4)
    a = math.atan2(y - 15, x)
    M = Marco((x, y, z + 8), a)
    for s in (1, -1):
        ala = [(0.5*s, 0.5), (2.6*s, 2.6), (3.6*s, 6.0), (3.1*s, 9.0), (2.1*s, 6.8), (0.6*s, 5.0)]
        if s < 0: ala = ala[::-1]
        extruido(m, M, ala, -0.7, 0.3, "blanco")
        m.cara([M(px, pz, -0.7) for px, pz in reversed(ala)], "blanco")

# ------------------------------------------------------------------ naves
def hastial(m, M, x, ancho, z, h, zona, i, lejos, fondo=1.0):
    """Fronton triangular con ventana y remate de frutas."""
    a = ancho / 2
    extruido(m, M, [(x-a, z), (x+a, z), (x, z+h)], -fondo, 0.25, zona)
    m.cara([M(x, z+h, -fondo), M(x+a, z, -fondo), M(x-a, z, -fondo)], zona)
    if not lejos:
        p = M(0, 0, 0.25); F = Marco(p, math.atan2(M.n[1], M.n[0]))
        roseton(m, F, x, z + h*0.34, ancho*0.14, zona, 0.35, 8)
    else:
        poli(m, M, [(x + ancho*0.16*math.cos(Z*k/3), z + h*0.34 + ancho*0.16*math.sin(Z*k/3)) for k in range(6)], 0.32, "vidrio")
    p = M(x, z + h - 0.3, -fondo*0.4)
    fruta(m, p[0], p[1], p[2], 1.0, i, lejos)

def pano(m, M, x, ancho, z0, z1, zona, lejos, bajo=True):
    """Tramo de muro con ventanal y roseton."""
    a = ancho / 2; h = z1 - z0
    k = max(1, math.ceil(h / 5)); q = 2
    for r in range(k):
        for c in range(q):
            xa, xb = x - a + ancho*c/q, x - a + ancho*(c+1)/q
            za, zb = z0 + h*r/k, z0 + h*(r+1)/k
            poli(m, M, [(xa, za), (xb, za), (xb, zb), (xa, zb)], 0.0, zona)
    if lejos:
        disco = lambda zc, r: [(x + r*math.cos(2*Z*i/8), zc + r*math.sin(2*Z*i/8)) for i in range(8)]
        if h > 14 and bajo:
            for s in (-1, 1):
                poli(m, M, [(x + s*ancho*.17 + px, z0 + h*.24 + pz) for px, pz in arco(ancho*.22, h*.38, n=4)], 0.14, cristal(.6))
            poli(m, M, disco(z0 + h*.80, ancho*.25), 0.14, cristal(.6))
        else:
            poli(m, M, [(x + px, z0 + h*0.12 + pz) for px, pz in arco(ancho*0.42, h*0.78, n=4)], 0.14, cristal(.6))
        return
    if h > 14:
        for s in (-1, 1):
            ventana(m, M, x + s*ancho*0.17, z0 + h*0.24, ancho*0.22, h*0.38, zona)
        roseton(m, M, x, z0 + h*0.80, ancho*0.25, zona)
        extruido(m, M, [(x-a, z0+h*0.65), (x+a, z0+h*0.65), (x+a, z0+h*0.67), (x-a, z0+h*0.67)], 0, 0.35, zona)
    else:
        ventana(m, M, x, z0 + h*0.12, ancho*0.42, h*0.78, zona)

def contrafuerte(m, M, x, z0, z1, zona, lejos, w=0.75, f=1.9):
    zm = z0 + (z1 - z0)*0.6
    for za, zb, ff in ((z0, zm, f), (zm, z1, f*0.7)):
        extruido(m, M, [(x-w, za), (x+w, za), (x+w, zb), (x-w, zb)], 0.0, ff, zona)
    p = M(x, z1, f*0.3)
    pinaculo(m, p[0], p[1], p[2] - 0.2, 0.75, 7.0, zona, "blanco", 4 if lejos else 6)

def agua(m, A, B, C, D, zona, k=4):
    """Faldon de cubierta partido en trozos: A-B alero, D-C cumbrera."""
    L = math.sqrt(punto(resta(B, A), resta(B, A)))
    n = max(1, round(L / 4.0)); q = max(1, math.ceil(math.sqrt(punto(resta(D, A), resta(D, A))) / k))
    P = lambda s, t: tuple((A[i]*(1-s)+B[i]*s)*(1-t) + (D[i]*(1-s)+C[i]*s)*t for i in range(3))
    for i in range(n):
        for j in range(q):
            m.cara([P(i/n, j/q), P((i+1)/n, j/q), P((i+1)/n, (j+1)/q), P(i/n, (j+1)/q)], zona)

def brazo(m, tramos, lado, largo, centro, eje, medio_bajo, medio_alto, zona, lejos, z_bajo=30.0, z_alto=48.0):
    """Nave: dos muros bajos con hastiales, cubierta de las laterales, claristorio y cubierta alta con linternas.
    eje 'y': la nave corre en Y; eje 'x': corre en X. lado: inicio del brazo; centro: eje de la nave."""
    paso = largo / tramos
    for s in (1, -1):
        ang = (0 if s > 0 else Z) if eje == "y" else (Z/2 if s > 0 else -Z/2)
        for nivel, medio, z0, z1 in ((0, medio_bajo, 1.6, z_bajo), (1, medio_alto, z_bajo + 5.5, z_alto)):
            for t in range(tramos):
                c = lado + paso*(t + .5)
                o = (centro + s*medio, c, 0) if eje == "y" else (c, centro + s*medio, 0)
                M = Marco(o, ang)
                pano(m, M, 0, paso, z0, z1, zona, lejos)
                hastial(m, M, 0, paso*0.92, z1, 11.0 if nivel == 0 else 9.5, zona, t + nivel, lejos)
            for t in range(tramos + 1):
                c = lado + paso*t
                o = (centro + s*medio, c, 0) if eje == "y" else (c, centro + s*medio, 0)
                contrafuerte(m, Marco(o, ang), 0, z0, z1 + 1.0, zona, lejos, 0.7, 1.9 if nivel == 0 else 1.1)
        a, b = lado, lado + largo
        W = (lambda q, c, z: (centro + q, c, z)) if eje == "y" else (lambda q, c, z: (c, centro + q, z))
        orden = (s > 0) == (eje == "y")
        ini, fin = (a, b) if orden else (b, a)
        agua(m, W(s*medio_bajo, ini, z_bajo), W(s*medio_bajo, fin, z_bajo), W(s*medio_alto, fin, z_bajo + 5.5), W(s*medio_alto, ini, z_bajo + 5.5), "tejado")
        agua(m, W(s*medio_alto, ini, z_alto), W(s*medio_alto, fin, z_alto), W(0, fin, z_alto + 6.5), W(0, ini, z_alto + 6.5), "tejado")
    for t in range(tramos):                                          # linternas piramidales de la cumbrera
        c = lado + paso*(t + .5)
        x, y = (centro, c) if eje == "y" else (c, centro)
        torno(m, x, y, [(z_alto + 4, 2.6), (z_alto + 7.5, 2.3), (z_alto + 8.0, 2.7), (z_alto + 15, 0.35)], 6 if lejos else 8, "clara")
        bola(m, x, y, z_alto + 15.4, 0.55, 0.75, "dorado", 5, 3)

def testero(m, M, bajo, alto, z_bajo, z_alto, zona, lejos):
    """Cierra el extremo de una nave por encima de la fachada."""
    for x0, x1, za, zb, zc, zd in ((-bajo, -alto, z_bajo - 8, z_bajo - 8, z_bajo + 5.5, z_bajo), (alto, bajo, z_bajo - 8, z_bajo - 8, z_bajo, z_bajo + 5.5)):
        poli(m, M, [(x0, za), (x1, zb), (x1, zc), (x0, zd)], 0.0, zona)
    k = 5
    for i in range(k):
        for c in range(2):
            xa, xb = -alto + alto*c, alto*c
            za, zb = z_bajo - 8 + (z_alto - z_bajo + 8)*i/k, z_bajo - 8 + (z_alto - z_bajo + 8)*(i+1)/k
            poli(m, M, [(xa, za), (xb, za), (xb, zb), (xa, zb)], 0.0, zona)
    poli(m, M, [(-alto, z_alto), (alto, z_alto), (0, z_alto + 6.5)], 0.0, zona)
    if not lejos:
        roseton(m, M, 0, z_alto - 5.0, 2.6, zona, 0.5, 12)

def abside(m, cx, cy, zona, lejos):
    """Siete capillas en semicirculo y girola alta."""
    n = 7
    for r, z0, z1, h in ((19.0, 1.6, 27.0, 8.0), (11.5, 27.0, 50.0, 7.0)):
        lado = 2 * r * math.tan(Z / n / 2)
        for i in range(n):
            a = Z * (i + .5) / n
            M = Marco((cx + r*math.cos(a), cy + r*math.sin(a), 0), a)
            pano(m, M, 0, lado, z0, z1, zona, lejos)
            hastial(m, M, 0, lado*0.9, z1, h, zona, i, lejos)
        for i in range(n + 1):
            a = Z * i / n; q = r / math.cos(Z / n / 2)
            contrafuerte(m, Marco((cx + q*math.cos(a), cy + q*math.sin(a), 0), a), 0, z0, z1 + 3, zona, lejos, 0.8, 1.6)
    q0, q1 = 19.0/math.cos(Z/n/2), 11.5/math.cos(Z/n/2)
    for i in range(n):
        a, b = Z*i/n, Z*(i+1)/n
        P = lambda q, w, z: (cx + q*math.cos(w), cy + q*math.sin(w), z)
        agua(m, P(q0, a, 27), P(q0, b, 27), P(q1, b, 34), P(q1, a, 34), "tejado")
        m.cara([P(q1, a, 50), P(q1, b, 50), (cx, cy, 60)], "tejado")

def agujas_abside(m, cx, cy, lejos):
    """Haz de agujas finas que rodea la cabecera, al pie de la torre de la Virgen."""
    for i in range(8):
        for r, z0, z1, g, d in ((19.6, 27.0, 45.0 + 3*(i % 2), 1.05, 0.0), (14.6, 32.0, 60.0 + 4*(i % 2), 1.35, .5)):
            a = Z*(i + d)/7
            if a > Z + .01: continue
            x, y = cx + r*math.cos(a), cy + r*math.sin(a); h = z1 - z0
            torno(m, x, y, [(z0, g), (z0 + h*.35, g*.92), (z0 + h*.37, g*1.3), (z0 + h*.42, g*.95), (z0 + h*.93, g*.2)], 5 if lejos else 8, "clara", tapa=False)
            bola(m, x, y, z0 + h*.95, .42, .7, "blanco", 5, 3)

# ------------------------------------------------------------------ fachadas
def portal(m, M, x, ancho, alto, fondo, zona, lejos, z=1.6):
    """Arquivoltas concentricas que se hunden hacia la puerta."""
    k = 2 if lejos else 5
    n = 6 if lejos else 10
    for q in range(k):
        f0, f1 = fondo * (1 - q/k), fondo * (1 - (q+1)/k)
        A = [(x + px, z + pz) for px, pz in arco(ancho*(1 - .09*q), alto*(1 - .06*q), 1.9, n)]
        B = [(x + px, z + pz) for px, pz in arco(ancho*(1 - .09*(q+1)), alto*(1 - .06*(q+1)), 1.9, n)]
        for i in range(1, len(A)):
            j = (i + 1) % len(A)
            m.cara([M(*B[i], f0), M(*A[i], f0), M(*A[j], f0), M(*B[j], f0)], zona)
            m.cara([M(*B[i], f1), M(*B[i], f0), M(*B[j], f0), M(*B[j], f1)], zona)
    F = [(x + px, z + pz) for px, pz in arco(ancho*(1 - .09*k), alto*(1 - .06*k), 1.9, n)]
    poli(m, M, F, 0.05, "oscuro")
    w = ancho * (1 - .09*k) * 0.44
    for s in (-1, 1):
        poli(m, M, sorted_ccw([(x + s*0.15, z), (x + s*w, z), (x + s*w, z + alto*0.34), (x + s*0.15, z + alto*0.34)]), 0.12, "bronce")

def sorted_ccw(p):
    cx = sum(q[0] for q in p)/len(p); cz = sum(q[1] for q in p)/len(p)
    return sorted(p, key=lambda q: math.atan2(q[1]-cz, q[0]-cx))

def fachada_nacimiento(m, lejos):
    zona = "vieja"
    xf = 27.0; cy = 15.0
    M = Marco((xf, cy, 0), 0.0)
    # cuerpo macizo entre campanarios
    cuerpo(m, M, 18.5, 31.0, zona)
    for y, an, al in ((0, 9.0, 21), (-10.5, 7.0, 15.5), (10.5, 7.0, 15.5)):
        portal(m, M, y, an, al, 3.0 if y == 0 else 2.6, zona, lejos)
        gablete(m, M, y, an*1.25, 1.6, al*1.02, 46.0 if y == 0 else 28.5, 3.0 if y == 0 else 2.6, zona, lejos)
    # arbol de la vida: cipres verde con palomas
    p = M(0, 45, 1.5)
    torno(m, p[0], p[1], [(p[2] - 4, 0.8), (p[2], 1.0)], 6, zona)
    torno(m, p[0], p[1], [(p[2], 1.0), (p[2] + 2.5, 2.0), (p[2] + 9, 1.5), (p[2] + 18, 0.15)], 6 if lejos else 9, "verde", tapa=False)
    if not lejos:
        for i in range(14):
            h = 2 + 11.5 * i / 14; w = i * 2.4; r = 2.0 - 1.1 * (h - 2) / 13
            bola(m, p[0] + r*math.cos(w), p[1] + r*math.sin(w), p[2] + h, 0.32, 0.24, "blanco", 5, 3)
        relieve(m, M, -17, 17, 4, 40, 2.9, zona, 900)
        for x in (-14.7, -6.2, 6.2, 14.7):
            ventana(m, M, x, 21.5, 1.7, 7.0, zona, 0.6, 8)
    for x, h in ((-17.6, 9), (-14.4, 12), (-7.6, 11), (-5.2, 15), (5.2, 15), (7.6, 11), (14.4, 12), (17.6, 9)):    # agujas del coronamiento
        q = M(x, 29.5, -0.6); pinaculo(m, q[0], q[1], q[2], 1.05, h, zona, "dorado", 4 if lejos else 6)
    for x in (-18.2, -5.6, 5.6, 18.2):                   # pilares redondeados entre portales
        q = M(x, 0, .6); torno(m, q[0], q[1], [(1.6, 1.7), (12, 1.35), (22, 1.2), (26, 1.5), (30, .25)], 5 if lejos else 8, zona, tapa=False)
    bloque(m, M, [(-5, 62), (5, 62), (5, 63.8), (-5, 63.8)], -6.2, -3.2, zona)      # puente entre torres
    cruz_t(m, M, 0, 62.4, 1.5, "rojo")

def cruz_t(m, M, x, z, f, zona):
    extruido(m, M, [(x-.3, z), (x+.3, z), (x+.3, z+3.2), (x-.3, z+3.2)], f-.3, f+.3, zona)
    extruido(m, M, [(x-1.4, z+3.2), (x+1.4, z+3.2), (x+1.4, z+3.8), (x-1.4, z+3.8)], f-.3, f+.3, zona)

def cuerpo(m, M, a, z1, zona, f=0.0):
    """Muro frontal en cuadros de 5 m, con cantos y tapa."""
    k, q = math.ceil(z1/5), math.ceil(2*a/5)
    for r in range(k):
        for c in range(q):
            xa, xb = -a + 2*a*c/q, -a + 2*a*(c+1)/q
            poli(m, M, [(xa, z1*r/k), (xb, z1*r/k), (xb, z1*(r+1)/k), (xa, z1*(r+1)/k)], f, zona)
        for s in (-1, 1):
            e = [M(s*a, z1*r/k, f), M(s*a, z1*r/k, f-6), M(s*a, z1*(r+1)/k, f-6), M(s*a, z1*(r+1)/k, f)]
            m.cara(e if s > 0 else e[::-1], zona)
    for c in range(q):
        xa, xb = -a + 2*a*c/q, -a + 2*a*(c+1)/q
        m.cara([M(xa, z1, f), M(xb, z1, f), M(xb, z1, f-6), M(xa, z1, f-6)], zona)

def gablete(m, M, x, ancho, z0, zi, zt, f, zona, lejos):
    """Aguja triangular calada sobre cada portal; deja libre el hueco del portal."""
    a = ancho/2; n = 6 if lejos else 10
    hueco = [(x + px, z0 + pz) for px, pz in arco(ancho/1.25, zi/1.02, 1.9, n)]
    izq = [(x-a, z0), hueco[0]]; fuera = [(x+a, z0), (x+a, z0 + zi*0.55), (x, zt), (x-a, z0 + zi*0.55), (x-a, z0)]
    # contorno exterior repartido en los mismos puntos que el hueco
    der = hueco[1:]
    L = len(der)
    def ext(t):
        lens = [math.dist(fuera[i], fuera[i+1]) for i in range(4)]; tot = sum(lens); d = t*tot
        for i, l in enumerate(lens):
            if d <= l + 1e-6: return tuple(fuera[i][k] + (fuera[i+1][k]-fuera[i][k])*d/l for k in (0, 1))
            d -= l
        return fuera[-1]
    E = [ext(i/(L-1)) for i in range(L)]
    der[-1] = hueco[0]
    for i in range(L-1):
        m.cara([M(*der[i], f), M(*E[i], f), M(*E[i+1], f), M(*der[i+1], f)], zona)
        m.cara([M(*E[i], f), M(*E[i], 0), M(*E[i+1], 0), M(*E[i+1], f)], zona)
    zc = max(z0 + zi*.55, 30.0); w = a*(zt - zc)/(zt - z0 - zi*.55)
    m.cara([M(x + w, zc, 0), M(x - w, zc, 0), M(x, zt, 0)], zona)       # espalda de lo que sobresale del muro
    if not lejos:                                    # crestas de follaje por los bordes del gablete
        for s in (-1, 1):
            for q in range(1, 12):
                t = q/12; b = M(x + s*(a*(1 - t) + .1), z0 + zi*.55 + (zt - z0 - zi*.55)*t, f - .5)
                bola(m, b[0], b[1], b[2], .42, .62, zona, 5, 3)
        p = M(x, zt - 0.5, f*0.5); pinaculo(m, p[0], p[1], p[2], 0.8, 6, zona, "dorado")

def relieve(m, M, x0, x1, z0, z1, f, zona, n):
    """Bultos de piedra que sugieren las esculturas del Nacimiento."""
    for i in range(n):
        x = random.uniform(x0, x1); z = random.uniform(z0, z1)
        dentro = any(abs(x - c) < a*0.5 and z < h for c, a, h in ((0, 9.4, 22), (-10.5, 7.4, 16.5), (10.5, 7.4, 16.5)))
        if dentro: continue
        lim = max(44 - abs(x)*5.6, 27.5 - abs(abs(x) - 10.5)*4.2)
        if z > lim: continue
        p = M(x, z, f)
        r = random.uniform(0.28, 0.72)
        bola(m, p[0], p[1], p[2], r, r*random.uniform(1.2, 2.6), zona, 5, 4)

def bloque(m, M, pts, f0, f1, zona):
    """Como extruido, pero cerrado tambien por detras."""
    extruido(m, M, pts, f0, f1, zona)
    m.cara([M(x, z, f0) for x, z in reversed(pts)], zona)

def fachada_pasion(m, lejos):
    zona = "clara"
    M = Marco((-27.0, 15.0, 0), Z)
    cuerpo(m, M, 18.5, 38.0, zona)
    for y, an, al in ((0, 7.5, 15), (-9.5, 5.5, 11), (9.5, 5.5, 11)):
        portal(m, M, y, an, al, 1.6, zona, lejos)
    W = 19.5
    bajo = lambda x: 29.0 - 10.0*abs(x)/W           # intrados de la visera
    alto = lambda x: 42.5 - 13.5*abs(x)/W           # intrados del fronton
    # seis columnas inclinadas, como huesos, abiertas hacia los lados
    for y in (-16.6, -10.2, -3.6, 3.6, 10.2, 16.6):
        a = M(y*1.10, 1.6, 6.6); t = y*0.80; b = M(t, bajo(t) + 0.8, 4.4)
        c = tuple((a[i] + b[i])/2 for i in range(3)); g = 5 if lejos else 8
        viga(m, a, c, 1.25, 0.8, zona, g); viga(m, c, b, 0.8, 1.15, zona, g)
        torno(m, a[0], a[1], [(a[2]-1.4, 1.7), (a[2], 1.7), (a[2] + 1.2, 1.2)], 8, zona, tapa=False)
    for s in (-1, 1):                                # visera y fronton, dos aguas cada uno
        for f, g0, g1, hondo in ((bajo, 1.7, 2.1, 7.0), (alto, 1.6, 2.2, 4.6)):
            P = [(0, f(0)), (s*W, f(W)), (s*W, f(W) + g0), (0, f(0) + g1)]
            bloque(m, M, P if s > 0 else P[::-1], 0.0, hondo, zona)
        k = 6 if lejos else 11                       # cresta escalonada
        for i in range(k):
            xa = W*(i + .12)/k; xb = W*(i + .80)/k; zc = alto(xa) + 1.4
            P = [(s*xa, zc - 1.2), (s*xb, zc - 1.2), (s*xb, zc + 1.9), (s*xa, zc + 1.9)]
            bloque(m, M, P if s > 0 else P[::-1], 0.5, 4.2, zona)
    k = 10 if lejos else 18                          # galeria de dieciocho columnillas
    for i in range(k):
        x = -17.8 + 35.6*i/(k-1)
        viga(m, M(x, bajo(x) + 1.6, 4.6), M(x*0.95, alto(x*0.95) + 0.5, 3.4), 0.62, 0.48, zona, 4 if lejos else 6)
    bloque(m, M, [(-.5, 45.5), (.5, 45.5), (.5, 55), (-.5, 55)], 1.4, 2.4, "dorado")
    bloque(m, M, [(-2.6, 51), (2.6, 51), (2.6, 52), (-2.6, 52)], 1.35, 2.45, "dorado")
    # puente entre las torres centrales (la Ascension)
    bloque(m, M, [(-5, 62), (5, 62), (5, 63.8), (-5, 63.8)], -6.2, -3.2, zona)

def gota(m, x, y, z0, z1, r, zona, lejos, d=0.0):
    """Linterna de la Gloria: bulbo abajo que se afila en una aguja, con rombos calados."""
    H = z1 - z0
    perfil = [(0, 0), (.025, .48), (.065, .80), (.12, .98), (.18, 1.0), (.26, .90), (.36, .70), (.48, .53), (.62, .43), (.78, .37), (.79, .46), (1, 0)]
    if lejos: perfil = [(0, 0), (.06, .80), (.16, 1.0), (.36, .70), (.60, .44), (.79, .42), (1, 0)]
    torno(m, x, y, [(z0 + t*H, r*q) for t, q in perfil], 7 if lejos else 16, zona, tapa=False)
    def radio(z):
        t = (z - z0)/H
        for (a, p), (b, q) in zip(perfil, perfil[1:]):
            if a <= t <= b: return r*(p + (q-p)*(t-a)/(b-a))
    for centro, g in ((.53, .20), (.33, .24)):
        zc = z0 + centro*H; w = r*g*0.62; h = w*1.9
        for px, pz in ((0, h*1.15), (0, -h*1.15), (w*1.15, 0), (-w*1.15, 0)):
            for ang in ((-Z/2, 0.0 if x > 0 else Z) if lejos else (-Z/2, -Z/2 + 2*Z/3, -Z/2 - 2*Z/3)):
                M = Marco((x, y, 0), ang)
                poli(m, M, [(px, zc+pz-h), (px+w, zc+pz), (px, zc+pz+h), (px-w, zc+pz)], max(radio(zc+pz-h), radio(zc+pz)) + (0.14 if lejos else 0.06), "oscuro")

def fachada_gloria(m, lejos):
    zona = "clara"
    M = Marco((0, -38.0, 0), -Z/2)
    cuerpo(m, M, 22.7, 34.0, zona)
    for x, an, al in ((0, 9, 20), (-10.5, 6, 14.5), (10.5, 6, 14.5), (-18, 4.2, 11), (18, 4.2, 11)):
        portal(m, M, x, an, al, 1.8, zona, lejos)
    # nubes: dos filas de linternas en forma de gota, colgadas sobre columnas finas
    filas = [(0, 7.6, 27, 86, 3.7)]
    for s in (-1, 1):
        filas += [(s*7.9, 7.6, 25.0, 57, 3.35), (s*15.2, 7.3, 24.0, 52, 3.1), (s*21.8, 6.6, 23.0, 47, 2.8),
                  (s*4.0, 3.0, 31.0, 74, 2.7), (s*11.6, 2.8, 30.0, 70, 2.7), (s*18.6, 2.6, 29.0, 61, 2.5)]
    for x, f, z0, z1, r in filas:
        p = M(x, 0, f); gota(m, p[0], p[1], z0, z1, r, "lisa", lejos)
    cols = [(s*x, f, z) for s in (-1, 1) for x, f, z in ((4.0, 3.8, 31.2), (7.9, 7.6, 25.3), (11.6, 3.6, 30.2), (15.2, 7.3, 24.3), (21.8, 6.6, 23.3), (18.6, 3.4, 29.2))]
    for x, f, z in cols:
        p = M(x, 0, f); h = z - 1.6
        torno(m, p[0], p[1], [(1.6, 1.25), (2.6, 1.2), (3.0, 0.8), (1.6 + h*.80, 0.62), (1.6 + h*.84, 1.15), (1.6 + h*.90, 1.25), (1.6 + h*.94, 0.75), (z + 1.0, 1.3)], 6 if lejos else 8, zona, tapa=False)
    # porche que ata las columnas al muro, escondido entre las gotas
    extruido(m, M, [(-22.7, 26), (22.7, 26), (22.7, 34), (-22.7, 34)], 0, 3.0, zona)
    m.cara([M(-22.7, 26, 0), M(22.7, 26, 0), M(22.7, 26, 3.0), M(-22.7, 26, 3.0)][::-1], zona)
    if not lejos:
        roseton(m, M, 0, 24.0, 1.7, zona, 0.6, 12)

# ------------------------------------------------------------------ claustro, sacristias y capillas
def claustro(m, p, q, lejos, tapas="if", fondo=4.5, z1=12.5):
    """Tramo recto de p a q (el exterior queda a la derecha del avance).
    tapas: 'i' cierra el inicio y 'f' el final; en las esquinas no hace falta."""
    zona = "clara"
    L = math.dist(p, q); n = max(1, round(L / 4.6)); paso = L / n
    d = ((q[0]-p[0])/L, (q[1]-p[1])/L); ang = math.atan2(-d[0], d[1])
    for t in range(n):
        c = paso * (t + .5)
        M = Marco((p[0] + d[0]*c, p[1] + d[1]*c, 0), ang)
        a = paso / 2
        for za, zb in ((0.2, 6.5), (6.5, z1)):
            poli(m, M, [(-a, za), (a, za), (a, zb), (-a, zb)], 0.0, zona)
        m.cara([M(a, 0.2, -fondo), M(-a, 0.2, -fondo), M(-a, z1, -fondo), M(a, z1, -fondo)], zona)
        m.cara([M(-a, z1, 0), M(a, z1, 0), M(a, z1 + 1.6, -fondo/2), M(-a, z1 + 1.6, -fondo/2)], "tejado")
        m.cara([M(-a, z1 + 1.6, -fondo/2), M(a, z1 + 1.6, -fondo/2), M(a, z1, -fondo), M(-a, z1, -fondo)], "tejado")
        bloque(m, M, [(-a*.94, z1 - .4), (a*.94, z1 - .4), (0, z1 + 5.6)], -0.55, 0.3, zona)
        if lejos:
            for s in (-1, 1): poli(m, M, [(s*paso*.17 + px, 3.6 + pz) for px, pz in arco(paso*.22, 5.4, n=3)], 0.14, cristal(.6))
        else:
            for s in (-1, 1):
                ventana(m, M, s*paso*.17, 3.6, paso*.22, 5.4, zona, 0.35, 4, parteluz=False)
            roseton(m, M, 0, 11.0, paso*.13, zona, 0.35, 8)
            extruido(m, M, [(-a, 2.4), (a, 2.4), (a, 2.9), (-a, 2.9)], 0, 0.3, zona)
            roseton(m, Marco(M(0, 0, 0.3), ang), 0, z1 + 1.5, paso*.09, zona, 0.25, 6)
            b = M(0, z1 + 5.2, -.15); bola(m, b[0], b[1], b[2] + .4, .32, .6, "blanco", 5, 3)
    for t in range(n + 1):
        M = Marco((p[0] + d[0]*paso*t, p[1] + d[1]*paso*t, 0), ang)
        extruido(m, M, [(-.4, .2), (.4, .2), (.4, z1 + .8), (-.4, z1 + .8)], 0, 0.75, zona)
        b = M(0, z1 + .6, .15); pinaculo(m, b[0], b[1], b[2], 0.52, 4.6, zona, "blanco", 4 if lejos else 5)
    for t, s, cual in ((0, 1, 'i'), (n, -1, 'f')):
        if cual not in tapas: continue
        M = Marco((p[0] + d[0]*paso*t, p[1] + d[1]*paso*t, 0), ang)
        c = [M(0, .2, 0), M(0, .2, -fondo), M(0, z1, -fondo), M(0, z1 + 1.6, -fondo/2), M(0, z1, 0)]
        m.cara(c[::-1] if s > 0 else c, zona)

def sacristia(m, x, y, lejos):
    """Cupula apuntada de las esquinas del abside, sobre cuerpo octogonal con hastiales."""
    n, r = 8, 6.0
    lado = 2*r*math.tan(Z/n)
    for i in range(n):
        a = 2*Z*i/n; M = Marco((x + r*math.cos(a), y + r*math.sin(a), 0), a)
        pano(m, M, 0, lado, 0.2, 16.0, "clara", True, bajo=False)
        bloque(m, M, [(-lado*.47, 15.6), (lado*.47, 15.6), (0, 23.5)], -.7, .3, "clara")
        if not lejos:
            roseton(m, Marco(M(0, 0, .3), a), 0, 18.2, .75, "clara", .3, 8)
        q = r/math.cos(Z/n); b = a + Z/n
        extruido(m, Marco((x + q*math.cos(b), y + q*math.sin(b), 0), b), [(-.5, .2), (.5, .2), (.5, 16.5), (-.5, 16.5)], -.5, .6, "clara")
        pinaculo(m, x + q*math.cos(b), y + q*math.sin(b), 16.3, .7, 8.5, "clara", "blanco", 4 if lejos else 6)
    torno(m, x, y, [(15.8, 6.4), (16.0, 5.8)], 12, "clara", tapa=False)
    z, q, f = torre_facetada(m, x, y, 16, 36, 5.8, .9, 12, 9, "clara", lejos, 2.3)
    torno(m, x, y, [(z, q*1.1), (z + .8, q*1.35), (z + 1.6, q*.8), (z + 5.0, q*.45), (z + 5.6, q*.8), (z + 6.6, .1)], 6 if lejos else 8, "clara", tapa=False)

def capilla(m, x, y, lejos, z0=12.0, alto=47.0, r=3.8):
    """Aguja con cruz de las capillas que flanquean la Gloria."""
    torno(m, x, y, [(z0, r*1.05), (z0 + 4, r*1.05), (z0 + 4.6, r)], 8, "clara", tapa=False)
    for i in range(8):
        a = 2*Z*(i + .5)/8; M = Marco((x + r*math.cos(a), y + r*math.sin(a), 0), a)
        bloque(m, M, [(-1.4, z0 + 3.4), (1.4, z0 + 3.4), (0, z0 + 9.5)], -.5, .25, "clara")
    z, q, f = torre_facetada(m, x, y, z0 + 4.6, alto - 5, r, .55, 8, 9, "clara", lejos, 1.2)
    bola(m, x, y, z + .5, .8, .8, "blanco", 6, 4)
    for w, g, h0, h1 in ((.22, .22, .8, 4.6), (1.3, .27, 2.8, 3.3)):
        caja(m, x - w, x + w, y - g, y + g, z + h0, z + h1, "dorado", sin="B")

def escalinata(m, lejos):
    """Terraza de la Gloria con dos tramos de escalera entre baluartes redondos."""
    pasos = 4 if lejos else 8
    for i in range(pasos):                          # y de -54 a -65,3; el rellano queda entre tramos
        z1 = 1.6 - 1.4*(i + 1)/(pasos + 1); z0 = .2
        ancho = 14.5 + (0 if i < pasos/2 else 2.5)
        y1 = -54 - 9.0*i/pasos - (0 if i < pasos/2 else 2.0)
        y0 = -54 - 9.0*(i + 1)/pasos - (0 if i + 1 < pasos/2 else 2.0)
        for t in range(6):
            xa, xb = -ancho + ancho*t/3, -ancho + ancho*(t + 1)/3
            m.cara([(xa, y0, z1), (xb, y0, z1), (xb, y1, z1), (xa, y1, z1)], "suelo")
            m.cara([(xa, y0, z0), (xb, y0, z0), (xb, y0, z1), (xa, y0, z1)], "canto")
            m.cara([(xa, y0, z1 + .02), (xb, y0, z1 + .02), (xb, y0 + .28, z1 + .02), (xa, y0 + .28, z1 + .02)], "canto")
    for s in (-1, 1):
        g = 10 if lejos else 20
        torno(m, s*19.2, -57.0, [(.2, 4.9), (2.6, 4.9), (2.6, 4.4), (1.7, 4.4), (1.7, 2.2), (4.0, 2.2), (4.3, 1.8)], g, "piedra", zonas=["piedra", "piedra", "piedra", "suelo", "piedra", "piedra"])
        a, b = sorted((s*14.5, s*15.6)); caja(m, a, b, -61.5, -54, .2, 2.45, "piedra")
        a, b = sorted((s*17.0, s*18.1)); caja(m, a, b, -65.4, -60.5, .2, 1.9, "piedra")

# ------------------------------------------------------------------ base
def base(m, lejos):
    X, Y0, Y1 = 48.0 if PLAZAS else 36.0, -66.0, 54.0
    n, k = (8, 10) if lejos else (24, 30)
    libre = lambda x, y: not (abs(x) < 28 and -44 < y < 46)
    for i in range(n):
        for j in range(k):
            a, b = -X + 2*X*i/n, -X + 2*X*(i+1)/n
            c, d = Y0 + (Y1-Y0)*j/k, Y0 + (Y1-Y0)*(j+1)/k
            if libre((a+b)/2, (c+d)/2):
                m.cara([(a,c,.2),(b,c,.2),(b,d,.2),(a,d,.2)], "suelo")
    P = [(-X,Y0),(X,Y0),(X,Y1),(-X,Y1)]
    for i in range(4):
        a, b = P[i], P[(i+1) % 4]
        q = 15
        for t in range(q):
            f = lambda s: (a[0]+(b[0]-a[0])*s, a[1]+(b[1]-a[1])*s)
            u, v = f(t/q), f((t+1)/q)
            m.cara([(*u,-0.9),(*v,-0.9),(*v,.2),(*u,.2)], "piedra")
    # plataforma del templo con escalones
    for e in range(1 if lejos else 4):
        z0 = 0.2 + 0.35*e if not lejos else 0.2; z1 = z0 + 0.35 if not lejos else 1.6
        g = 0.0 if lejos else 0.4*(3 - e)
        losa(m, contorno(g), z0, z1, "suelo", None if e == 3 or lejos else contorno(g - 0.4))
    escalinata(m, lejos)
    for s in (-1, 1) if PLAZAS else (): plaza_lateral(m, s, lejos)
    for s in (-1, 1):                                                # setos a lo largo del claustro
        for y0, y1 in ((-44, -8), (37.5, 51)):
            a, b = sorted((s*33.0, s*35.2))
            q = max(2, round((y1-y0)/4))
            caja(m, a, b, y0, y1, 0.2, 0.6, "piedra")
            for t in range(q):
                caja(m, a+.3, b-.3, y0+.3+(y1-y0-.6)*t/q, y0+.3+(y1-y0-.6)*(t+1)/q, 0.6, 1.4, "verde")

def plaza_lateral(m, s, lejos):
    """Plaza ante el Nacimiento (s=1) o la Pasion (s=-1): pasarela central y dos alas escalonadas."""
    def P(t, f, z): return (s*(35.3 + f), 15 + t, z)
    def losa_z(q, z0, z1, zona, canto="piedra"):       # poligono (t, f) con sus cantos
        q = [P(t, f, 0) for t, f in q]
        if sum(a[0]*b[1] - b[0]*a[1] for a, b in zip(q, q[1:] + q[:1])) < 0: q = q[::-1]
        m.cara([(x, y, z1) for x, y, _ in q], zona)
        for a, b in zip(q, q[1:] + q[:1]):
            m.cara([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], canto)
    losa_z([(-7, -.2), (7, -.2), (7, 3.0), (-7, 3.0)], .2, 1.55, "suelo")
    losa_z([(-4.2, 3.0), (4.2, 3.0), (5.6, 6.5), (3.4, 11.6), (-3.4, 11.6), (-5.6, 6.5)], .2, 1.35, "suelo")
    n = 6 if lejos else 15
    for g in (-1, 1):
        A = lambda q: (g*(7.6 + 15.5*q), .6 + 1.2*q)       # borde junto a la fachada
        B = lambda q: (g*(8.6 + 19.5*q), 11.9 - 2.4*q)     # borde de la calle
        for i in range(n):
            q0, q1 = i/n, (i + 1)/n; z = 1.55 - 1.15*i/n
            losa_z([A(q0), B(q0), B(q1), A(q1)], .2, z, "suelo")
            if not lejos:
                qm = q1 - .018
                losa_z([A(qm), B(qm), B(q1), A(q1)], z, z + .05, "canto", "canto")
    for y in (-42, -34, -26, -18, 47):                       # arboles
        x = s*42.5; k = 5 if lejos else 7
        torno(m, x, y, [(.2, .28), (3.2, .2)], 5, "bronce", tapa=False)
        torno(m, x, y, [(2.6, .3), (3.4, 1.9), (5.2, 2.3), (6.9, 1.6), (7.9, .0)], k, "verde", fase=y, tapa=False)
        caja(m, x - 1.1, x + 1.1, y - 1.1, y + 1.1, .2, .5, "piedra")

def contorno(g):
    """Planta de la plataforma, agrandada g metros (poligono de angulos rectos)."""
    h = [(24.6,-54.0),(24.6,-46.0),(31.2,-46.0),(31.2,-5.0),(34.0,-5.0),(34.0,35.0),(31.2,35.0),(31.2,52.6)]
    P = h + [(-x, y) for x, y in reversed(h)]
    r = []
    for i, (x, y) in enumerate(P):
        for a, b in ((P[i-1], P[i]), (P[i], P[(i+1) % len(P)])):
            L = math.dist(a, b); x += (b[1]-a[1])/L*g; y -= (b[0]-a[0])/L*g
        r.append((x, y))
    return r

def losa(m, P, z0, z1, zona, dentro):
    """dentro: contorno del escalon siguiente; None = es el piso de arriba."""
    n = len(P)
    for i in range(n):
        a, b = P[i], P[(i+1) % n]
        q = max(1, round(math.dist(a, b)/5))
        for t in range(q):
            f = lambda s: (a[0]+(b[0]-a[0])*s, a[1]+(b[1]-a[1])*s)
            u, v = f(t/q), f((t+1)/q)
            m.cara([(*u,z0),(*v,z0),(*v,z1),(*u,z1)], zona)
            if dentro:                                               # huella del escalon
                a2, b2 = dentro[i], dentro[(i+1) % n]
                h = lambda s: (a2[0]+(b2[0]-a2[0])*s, a2[1]+(b2[1]-a2[1])*s)
                m.cara([(*u,z1),(*v,z1),(*h((t+1)/q),z1),(*h(t/q),z1)], zona)
    if not dentro:
        for x0, x1, y0, y1 in ((-31.2, 31.2, -46.0, 52.6), (31.2, 34, -5, 35), (-34, -31.2, -5, 35), (-24.6, 24.6, -54, -46)):
            nx, ny = max(1, round((x1-x0)/5)), max(1, round((y1-y0)/5))
            for i in range(nx):
                for j in range(ny):
                    a, b, c, d = x0+(x1-x0)*i/nx, x0+(x1-x0)*(i+1)/nx, y0+(y1-y0)*j/ny, y0+(y1-y0)*(j+1)/ny
                    if max(abs(a), abs(b)) < 21 and c > -37 and d < 40: continue      # bajo el templo, no se ve
                    m.cara([(a,c,z1),(b,c,z1),(b,d,z1),(a,d,z1)], zona)

# ------------------------------------------------------------------ montaje
def templo(lejos):
    random.seed(1882)
    m = Malla()
    base(m, lejos)
    brazo(m, 5, -38.0, 38.0, 0.0, "y", 22.0, 8.0, "clara", lejos)          # naves
    brazo(m, 2, 8.0, 17.0, 15.0, "x", 14.5, 7.5, "clara", lejos)           # crucero, lado Nacimiento
    brazo(m, 2, -25.0, 17.0, 15.0, "x", 14.5, 7.5, "clara", lejos)         # crucero, lado Pasion
    testero(m, Marco((0, -37.4, 0), -Z/2), 22.0, 8.0, 30, 48, "clara", lejos)
    testero(m, Marco((25.0, 15, 0), 0.0), 14.5, 7.5, 30, 48, "clara", lejos)
    testero(m, Marco((-25.0, 15, 0), Z), 14.5, 7.5, 30, 48, "clara", lejos)
    abside(m, 0, 26.0, "clara", lejos); agujas_abside(m, 0, 26.0, lejos)
    # tambor del cimborrio, bajo las torres centrales
    torno(m, 0, 15, [(28, 17), (44, 16.5), (50, 14.5), (56, 11)], 12 if lejos else 16, "clara", tapa=False)
    fachada_nacimiento(m, lejos); fachada_pasion(m, lejos); fachada_gloria(m, lejos)
    # claustro perimetral, sacristias del abside y capillas de la Gloria
    for p, q, tapas in (((30, -44), (30, -4), "f"), ((30, 34), (30, 51.5), "i"), ((30, 51.5), (-30, 51.5), ""), ((-30, 51.5), (-30, 34), "f"),
                        ((-30, -4), (-30, -44), "i"), ((23.2, -44), (30, -44), "i"), ((-30, -44), (-23.2, -44), "f")):
        claustro(m, p, q, lejos, tapas)
    for s in (-1, 1):
        sacristia(m, s*21.2, 43.2, lejos); capilla(m, s*26.0, -34.5, lejos)
    # campanarios de los doce apostoles (98,5 a 120 m)
    for d, h in ((-14.3, 98.5), (-4.9, 107), (4.9, 107), (14.3, 98.5)):
        campanario(m, 22.3, 15 + d, h, 4.65, "vieja", lejos, "rojo")
    for d, h in ((-14.3, 102), (-4.9, 112), (4.9, 112), (14.3, 102)):
        campanario(m, -22.3, 15 + d, h, 4.65, "clara", lejos, "dorado")
    for d, h in ((-15.6, 112), (-5.3, 120), (5.3, 120), (15.6, 112)):
        campanario(m, d, -32.8, h, 4.9, "clara", lejos, "rojo")
    # evangelistas (135), Virgen Maria (138) y Jesucristo (172,5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            evangelista(m, sx*12.4, 15 + sy*12.0, 135.0, lejos)
    torno(m, 0, 33.0, [(28, 9.0), (44.2, 8.6)], 12, "clara", tapa=False)
    z, r, f = torre_facetada(m, 0, 33.0, 44, 124, 8.4, 1.8, 12, 22, "clara", lejos)
    torno(m, 0, 33.0, [(z, r*1.3), (z + 1.2, r*1.3), (z + 2.4, r*0.7), (z + 8.5, r*0.35)], 8, "clara", tapa=False)
    estrella(m, 0, 33.0, 134.2, 3.75, lejos)
    j = Malla()
    torre_facetada(j, 0, 0, 48, 152.5, 11.6, 3.0, 14, 26, "clara", lejos, 1.35)
    cruz_jesus(j, 155.0, 17.5, lejos)
    m += j.movida(0, 15.0, 0)
    return m.movida(0, 6.0, 0)                       # centra la base: 96 x 120 m

def crear(nombre, m, material):
    k = ESCALA
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([(x*k, y*k, z*k) for x, y, z in m.v], [], m.f)
    uv = me.uv_layers.new(name="UVMap")
    for p, c in zip(me.polygons, m.uv):
        for li, t in zip(p.loop_indices, c):
            uv.data[li].uv = t
    me.materials.append(material)
    me.update()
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

ZONAS.setdefault("lamas", ZONAS["vieja"])
ZONAS.setdefault("bronce", ZONAS["oscuro"])

def principal():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = material()
    cerca, lejos = templo(False), templo(True)
    a = crear(NOMBRE, cerca, mat); b = crear(NOMBRE + "_far", lejos, mat)
    for o, m in ((a, cerca), (b, lejos)):
        print("%-24s %7d triangulos   %.1f x %.1f x %.1f m" % (o.name, m.tris(), *o.dimensions))
    if not bandera("--sin-exportar"):
        os.makedirs(SALIDA, exist_ok=True)
        exportar(a, os.path.join(SALIDA, NOMBRE + ".fbx"))
        exportar(b, os.path.join(SALIDA, NOMBRE + "_far.fbx"))
        print("Exportado en", SALIDA)
    return a, b

if __name__ == "__main__":
    principal()
