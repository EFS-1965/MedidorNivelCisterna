"""Case em PETG para o medidor de nível (FreeCAD, headless).
Referencial: X largura, Y profundidade (0 = face interna do fundo/parede, + para a tampa), Z vertical (0 = piso interno).
Visto pela frente (pela tampa), a direita do observador é -X."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc_common import *
import Part, Mesh, MeshPart

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
OUT = os.path.join(ROOT, 'case')

# ---------------- parâmetros (mm) ----------------
T = 2.5                 # parede
WI, DI, HI = 72.0, 30.0, 120.0      # cavidade interna (X, Y, Z)
PCB_W, PCB_H, PCB_T = 70.0, 90.0, 1.6
PCB_Y = 4.5             # face traseira da placa (altura dos espaçadores)
PCB_ZTOP = 108.0        # borda superior da placa
PERF = os.environ.get('VARIANT', 'pcb') == 'perf'   # VARIANT=perf -> placa perfurada 7x9 cm
SUF = '_perfurada' if PERF else ''
if PERF:
    # furos de canto da placa perfurada: MEDIR a sua placa (típico Ø2 mm a 2-2,5 mm das bordas)
    PERF_HOLE_IN = 2.5
    HOLES = [(PERF_HOLE_IN, PERF_HOLE_IN), (PCB_W - PERF_HOLE_IN, PERF_HOLE_IN),
             (PERF_HOLE_IN, PCB_H - PERF_HOLE_IN), (PCB_W - PERF_HOLE_IN, PCB_H - PERF_HOLE_IN)]
    PILOT = 0.8         # furo-piloto p/ parafuso M2 autoatarraxante (1,6 mm)
    STANDOFF_R = 2.6
else:
    HOLES = [(4.5, 4.5), (65.5, 4.5), (4.5, 85.5), (65.5, 85.5)]
    PILOT = 1.35        # raio do furo-piloto p/ parafuso M3 autoatarraxante (2,7 mm)
    STANDOFF_R = 3.2
# HC-SR04
CAN_R, CAN_DX, CAN_H = 8.0, 13.0, 12.0
HOLE_R = 8.4            # folga radial 0,4 mm (PETG fecha ~0,1-0,2 mm)
SR_YC = 11.5            # centro dos transdutores em Y
SR_Z = CAN_H - T        # face da placa do sensor (transdutor rente à face externa do piso)
SR_L, SR_W, SR_T = 45.0, 20.0, 1.6
# aberturas
GLAND_X, GLAND_R = 18.0, 6.3        # prensa-cabo PG7 (rosca 12,5 mm) sobre o borne J1
USB_Z = PCB_ZTOP - (74.21 if PERF else 62.0)   # centro do USB-C (placa y)
USB_SIDE = 1 if PERF else -1        # perfurada: USB na parede +X (esquerda de quem olha pela tampa)
USB_Y0, USB_Y1, USB_DZ = 6.5, 21.0, 6.5
BOSS_R, BOSS_IN = 3.8, 3.6          # torres dos parafusos da tampa

def pcb2w(xb, yb):
    return 35.0 - xb, PCB_ZTOP - yb

def rbox(x0, x1, y0, y1, z0, z1, r, axis='y'):
    """Caixa com as arestas paralelas ao eixo `axis` arredondadas."""
    b = box(x0, x1, y0, y1, z0, z1)
    k = 'xyz'.index(axis)
    def par(e):
        a, c = e.Vertexes[0].Point, e.Vertexes[1].Point
        d = [abs(a.x - c.x), abs(a.y - c.y), abs(a.z - c.z)]
        return d[k] > 1e-6 and sum(d) - d[k] < 1e-6
    return b.makeFillet(r, [e for e in b.Edges if par(e)])

def cylY(r, y0, y1, x, z):
    return Part.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))

def cylZ(r, z0, z1, x, y):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))

XO, ZO = WI / 2 + T, T
BOSS = [(sx * (WI / 2 - BOSS_IN), z) for sx in (-1, 1) for z in (BOSS_IN, HI - BOSS_IN)]

# ---------------- BASE ----------------
base = rbox(-XO, XO, -T, DI, -T, HI + T, 4.0)
base = base.cut(box(-WI / 2, WI / 2, 0, DI + 1, 0, HI))
# orelhas de fixação na parede (4), espessura 5 mm, furo p/ parafuso 4 mm cabeça chata
EAR_W, EAR_H = 13.0, 18.0
for sx in (-1, 1):
    for zc in (14.0, HI - 14.0):
        x0 = XO - 2 if sx > 0 else -XO - EAR_W
        x1 = XO + EAR_W if sx > 0 else -XO + 2
        ear = rbox(x0, x1, -T, 2.5, zc - EAR_H / 2, zc + EAR_H / 2, 3.0)
        base = base.fuse(ear)
        hx = sx * (XO + EAR_W / 2)
        base = base.cut(cylY(2.25, -T - 1, 4, hx, zc))
        base = base.cut(Part.makeCone(2.25, 4.3, 2.0, V(hx, 0.5, zc), V(0, 1, 0)))   # escareado
# torres dos parafusos da tampa
for x, z in BOSS:
    base = base.fuse(cylY(BOSS_R, 0, DI, x, z))
    sxv = 1 if x > 0 else -1
    base = base.fuse(box(x, sxv * WI / 2, 0, DI, z - BOSS_R, z + BOSS_R) if sxv > 0 else box(sxv * WI / 2, x, 0, DI, z - BOSS_R, z + BOSS_R))
    base = base.cut(cylY(PILOT, DI - 14, DI + 1, x, z))
# espaçadores da PCB
for xb, yb in HOLES:
    x, z = pcb2w(xb, yb)
    base = base.fuse(cylY(STANDOFF_R, -0.5, PCB_Y, x, z)).cut(cylY(PILOT, -0.2, PCB_Y + 1, x, z))
# guias laterais da PCB (apoio da borda inferior) - batentes finos
for sx in (-1, 1):
    base = base.fuse(box(sx * 34.0 - 1.0, sx * 34.0 + 1.0, 0, PCB_Y, PCB_ZTOP - PCB_H - 2.0, PCB_ZTOP - PCB_H))  if False else base
# ---- sensor HC-SR04: furos, colares de apoio e travas de encaixe ----
for sx in (-1, 1):
    x = sx * CAN_DX
    base = base.fuse(cylZ(HOLE_R + 1.5, 0, SR_Z, x, SR_YC).cut(cylZ(HOLE_R, -1, SR_Z + 1, x, SR_YC)))
    base = base.cut(cylZ(HOLE_R, -T - 1, SR_Z, x, SR_YC))
    base = base.cut(Part.makeCone(HOLE_R + 0.8, HOLE_R, 0.8, V(x, SR_YC, -T - 0.01), V(0, 0, 1)))  # chanfro externo
HOOK_T, HOOK_GAP, LIP = 1.8, 0.3, 1.0
Z_TOP = SR_Z + SR_T                 # face superior da placa do sensor
for sx in (-1, 1):
    xi = sx * (SR_L / 2 + HOOK_GAP)  # face interna da trava
    xo = sx * (SR_L / 2 + HOOK_GAP + HOOK_T)
    y0, y1 = 0.0, SR_YC + 3.0
    beam = box(min(xi, xo), max(xi, xo), y0, y1, 0, Z_TOP + 1.6)
    # dente com rampa de entrada
    pts = [V(xi, 0, Z_TOP + 0.2), V(xi - sx * LIP, 0, Z_TOP + 0.2), V(xi, 0, Z_TOP + 1.6), V(xi, 0, Z_TOP + 0.2)]
    tooth = Part.Face(Part.makePolygon(pts)).extrude(V(0, y1, 0))
    base = base.fuse(beam).fuse(tooth)
# ---- aberturas ----
base = base.cut(cylZ(GLAND_R, HI - 1, HI + T + 1, GLAND_X, DI / 2))                       # prensa-cabo
usb = rbox(-XO - 1, -WI / 2 + 1, USB_Y0, USB_Y1, USB_Z - USB_DZ, USB_Z + USB_DZ, 2.0, 'x')
if USB_SIDE > 0: usb = usb.mirror(V(0, 0, 0), V(1, 0, 0))
base = base.cut(usb)                                                                      # USB-C
base = base.removeSplitter()

# ---------------- TAMPA ----------------
LIP_T, LIP_D, CLR = 1.4, 3.0, 0.25
lid = rbox(-XO, XO, DI, DI + T, -T, HI + T, 4.0)
ring = box(-WI / 2 + CLR, WI / 2 - CLR, DI - LIP_D, DI, CLR, HI - CLR).cut(
       box(-WI / 2 + CLR + LIP_T, WI / 2 - CLR - LIP_T, DI - LIP_D - 1, DI + 1, CLR + LIP_T, HI - CLR - LIP_T))
for x, z in BOSS:
    ring = ring.cut(cylY(BOSS_R + 3.5, DI - LIP_D - 1, DI + 1, x, z))
lid = lid.fuse(ring)
for x, z in BOSS:
    lid = lid.cut(cylY(1.7, DI - 1, DI + T + 1, x, z))
    lid = lid.cut(Part.makeCone(1.7, 3.3, 1.6, V(x, DI + T - 1.6 + 0.01, z), V(0, 1, 0)))
# texto em baixo-relevo na tampa
try:
    import Draft
except Exception:
    Draft = None
lid = lid.removeSplitter()

# ---------------- TAMPÃO DO USB ----------------
c = 0.2
plug = rbox(-WI / 2 - T, -WI / 2 + 0.6, USB_Y0 + c, USB_Y1 - c, USB_Z - USB_DZ + c, USB_Z + USB_DZ - c, 1.8, 'x')
flange = rbox(-XO - 1.2, -XO, USB_Y0 - 2, USB_Y1 + 2, USB_Z - USB_DZ - 2, USB_Z + USB_DZ + 2, 3.0, 'x')
plug = plug.fuse(flange).removeSplitter()
if USB_SIDE > 0: plug = plug.mirror(V(0, 0, 0), V(1, 0, 0))

# ---------------- exporta ----------------
def save(shape, name, rot=None):
    shape.exportStep(os.path.join(OUT, name + '.step'))
    s = shape.copy()
    if rot: 
        for axis, ang in rot: s.rotate(V(0, 0, 0), V(*axis), ang)
    bb = s.BoundBox; s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    m = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.2, Relative=False)
    m.write(os.path.join(OUT, name + '.stl'))
    return s
# orientação de impressão: base com o fundo (costas) na mesa; tampa com a face externa na mesa
save(base, 'case_base' + SUF, [((1, 0, 0), -90)])
save(lid, 'case_tampa' + SUF, [((1, 0, 0), 90)])
save(plug, 'case_tampao_usb' + SUF, [((0, 1, 0), -90 if PERF else 90)])

# ---------------- montagem e verificação de interferência ----------------
pcb = Part.read(os.path.join(ROOT, 'docs', 'MedidorNivel_perfurada_PCB.step' if PERF else 'MedidorNivel_PCB.step'))
M = App.Matrix(-1, 0, 0, 35.0, 0, 0, 1, PCB_Y, 0, 1, 0, PCB_ZTOP, 0, 0, 0, 1)
pcbw = pcb.transformShape(M) or pcb; pcbw = pcb
sr = Part.read(os.path.join(OUT, 'HC-SR04.step'))
sr.rotate(V(0, 0, 0), V(0, 0, 1), 180); sr.translate(V(0, SR_YC, SR_Z))
print('PCB bbox', pcbw.BoundBox)
print('SR bbox', sr.BoundBox)
tot = 0
for nm, sh in (('pcb', pcbw), ('hc-sr04', sr)):
    for i, so in enumerate(sh.Solids):
        for pn, part in (('base', base), ('tampa', lid)):
            if so.BoundBox.intersect(part.BoundBox):
                v = so.common(part).Volume
                if v > 1e-3:
                    tot += v; print('INTERFERENCIA', nm, i, pn, round(v, 3), so.BoundBox)
print('interferencia total mm3:', round(tot, 3))
Part.makeCompound([base, lid, plug, pcbw, sr]).exportStep(os.path.join(OUT, 'montagem' + SUF + '.step'))
# malhas coloridas para renderização
import json
parts = {'base': base, 'tampa': lid, 'tampao': plug}
for k, s in parts.items():
    MeshPart.meshFromShape(Shape=s, LinearDeflection=0.05, AngularDeflection=0.3, Relative=False).write(os.path.join(ROOT, 'docs', 'render', k + SUF + '.stl'))
MeshPart.meshFromShape(Shape=sr, LinearDeflection=0.05, AngularDeflection=0.3, Relative=False).write(os.path.join(ROOT, 'docs', 'render', 'hcsr04.stl'))
print('case ok')
