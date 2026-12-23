"""Case em PETG da versão v3 (placa perfurada cortada 54 x 100 mm + carregador Samsung 5 V de 27 mm de altura).
FreeCAD headless:  freecadcmd scripts/fc_case5v.py
Referencial (igual ao fc_case.py): X largura, Y profundidade (0 = face interna do fundo, + para a tampa),
Z vertical (0 = piso interno). Visto pela tampa, a direita do observador é -X.
A placa fica paralela ao fundo, cobre para trás, presa entre espaçadores do fundo e pinos da tampa (sem parafusos).
Placa DEITADA (girada 90 graus, 22/12/2026): a borda do borne (coluna R) fica para cima, com as entradas de fio do borne
viradas para o prensa-cabo do teto; a borda cortada (USB do ESP32) fica para baixo, com a janela do USB no piso.
Coordenadas da placa (x, y) continuam as do guia (vista pelos componentes, x da borda cortada, y da borda de cima do guia)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc_common import *
import Part, MeshPart

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
OUT = os.path.join(ROOT, 'case'); RD = os.path.join(ROOT, 'docs', 'render'); M3D = os.path.join(ROOT, 'kicad', 'lib', '3d')
SUF = '_v3'
P = 2.54

# ---------------- placa v3 (mesmas coordenadas de scripts/perf5v_guide.py) ----------------
BX0, BX1, BY0, BY1 = -1.0, 20.4, -3.4, 35.9
PCB_W, PCB_H, PCB_T = (BX1 - BX0) * P, (BY1 - BY0) * P, 1.6
bx = lambda c: (c - BX0) * P            # coluna -> mm a partir da borda cortada (esquerda, vista pelos componentes)
by = lambda r: (r - BY0) * P            # linha  -> mm a partir da borda de cima
CHG_H = 27.0                            # altura do carregador sobre a placa (medida pelo usuário)
TERM_H = 10.5                           # altura estimada do borne

# ---------------- parâmetros do case (mm) ----------------
T = 2.5
CLR_X = 0.5                             # folga da placa para as paredes laterais
WI = PCB_H + 2 * CLR_X                  # placa deitada: os 100 mm ficam na horizontal
PCB_Y = 4.0                             # face do cobre (altura dos espaçadores)
DI = 38.0                               # profundidade interna: 4 + 1,6 + 27 + folga 2 + aba da tampa 3
PCB_ZB = 0.3                            # borda de baixo da placa (borda cortada) apoiada no piso: USB-C perto da janela
PCB_ZTOP = PCB_ZB + PCB_W               # borda de cima (lado do borne)
HI = PCB_ZTOP + 22.0                    # 22 mm acima da placa para o porta-fusível e o prensa-cabo
XL = WI / 2 - CLR_X                     # X da borda y = 0 do guia (à esquerda de quem olha pela tampa)
def b2w(x, y, yy=0.0):                  # placa (x, y do guia, yy acima da face do cobre) -> mundo
    return V(XL - y, PCB_Y + yy, PCB_ZB + x)
# HC-SR04 (mesmas medidas da versão anterior)
CAN_DX, CAN_H, HOLE_R = 13.0, 12.0, 8.4
SR_X, SR_YC, SR_Z, SR_L, SR_T = XL - 32.0, 18.0, CAN_H - T, 45.0, 1.6   # à frente da parte livre da placa
# porta-fusível 5x20 deitado no fundo, acima da placa
FUSE_ZC = HI - 14.0
FUSE_X0 = XL - 21.66                    # X da ponta da base (o borne fica à esquerda, sob o prensa-cabo)
# prensa-cabo PG7 no teto, sobre o borne
GLAND_X, GLAND_Y, GLAND_R = XL - (by(-2.5) + by(2.1)) / 2, DI / 2, 6.3   # sobre o centro do borne
# USB-C do ESP32 (U1 com USB para a borda cortada): centro na linha 25, ~5 mm acima da face dos componentes
USB_X = XL - by(25.0)                   # USB virado para baixo: janela no piso
USB_YC = PCB_Y + PCB_T + 5.1
USB_DY, USB_DX = 4.8, 7.5            # janela 9,6 (Y) x 15 (X): livra a borda da placa (Y <= 5,6)
# parafusos da tampa: torres por fora das paredes laterais (livram o interior)
LOBE_R, LOBE_DX = 4.2, 3.2
XO, ZO = WI / 2 + T, T
LOBES = [(sx * (XO + LOBE_DX), z) for sx in (-1, 1) for z in (12.0, HI - 12.0)]
def web(x, z, y0, y1):                  # liga a torre à parede
    xa, xb = (XO - 0.5, x) if x > 0 else (x, -XO + 0.5)
    return box(xa, xb, y0, y1, z - LOBE_R, z + LOBE_R)

def rbox(x0, x1, y0, y1, z0, z1, r, axis='y'):
    b = box(x0, x1, y0, y1, z0, z1); k = 'xyz'.index(axis)
    def par(e):
        a, c = e.Vertexes[0].Point, e.Vertexes[1].Point
        d = [abs(a.x - c.x), abs(a.y - c.y), abs(a.z - c.z)]
        return d[k] > 1e-6 and sum(d) - d[k] < 1e-6
    return b.makeFillet(r, [e for e in b.Edges if par(e)])
cylY = lambda r, y0, y1, x, z: Part.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))
cylZ = lambda r, z0, z1, x, y: Part.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))

# ======================= placa montada (para conferência e renderização) =======================
def bmodel(shape):
    """Modelo no referencial da placa (X = x, Y = -y, Z a partir da face do cobre) -> mundo."""
    m = App.Matrix(0, 1, 0, XL, 0, 0, 1, PCB_Y, 1, 0, 0, PCB_ZB, 0, 0, 0, 1)   # X = XL - y, Z = ZB + x
    return shape.transformGeometry(m)
def bbox_part(x0, x1, y0, y1, z0, z1):
    return bmodel(box(x0, x1, -y1, -y0, z0, z1))
def bcyl(r, x, y, z0, z1):
    return bmodel(cyl(r, z0, z1, x, -y))
asm = {}
asm['placa'] = [bbox_part(0, PCB_W, 0, PCB_H, 0, PCB_T)]
asm['carregador'] = [bbox_part(bx(7.6), bx(20.3), by(2.9), by(19.2), PCB_T, PCB_T + CHG_H)]
asm['borne'] = [bbox_part(bx(16.0), bx(19.4), by(-2.5), by(2.1), PCB_T, PCB_T + TERM_H)]
esp = Part.read(os.path.join(M3D, 'ESP32-C3_SuperMini_header.step'))
cx, cy = bx(1) + 9.9, by(22) + 7.62     # centro do módulo (pino 5V em B23)
asm['esp32'] = []
for so in esp.Solids:
    s = so.copy(); s.rotate(V(0, 0, 0), V(0, 0, 1), 90); s.translate(V(cx, -cy, PCB_T)); asm['esp32'].append(bmodel(s))
asm['c1'] = [bcyl(3.15, bx(4.5), by(17), PCB_T + 0.3, PCB_T + 11.5)]
asm['d1'] = [bmodel(Part.makeCylinder(1.35, 5.2, V(bx(1), -(by(18.5) - 2.6), PCB_T + 1.35), V(0, -1, 0)))]   # 1N4007 deitado
asm['resistores'] = [bcyl(1.25, bx(4), by(29), PCB_T + 0.8, PCB_T + 7.1),
                     bcyl(1.25, bx(6), by(30), PCB_T + 0.8, PCB_T + 7.1)]
asm['j2'] = [bbox_part(bx(1.5), bx(5.5), by(30.5), by(31.5), PCB_T, PCB_T + 2.5)] + \
            [bbox_part(bx(c) - 0.32, bx(c) + 0.32, by(31) - 0.32, by(31) + 0.32, PCB_T, PCB_T + 8.5) for c in (2, 3, 4, 5)]
fz = Part.read(os.path.join(M3D, 'Fuseholder_5x20_Painel.step'))
FM = App.Matrix(-1, 0, 0, FUSE_X0 + 1.66, 0, 0, 1, 0, 0, 1, 0, FUSE_ZC, 0, 0, 0, 1)
asm['fusivel'] = [so.transformGeometry(FM) for so in fz.Solids if so.BoundBox.ZMin > -0.1]   # sem as pernas de fio (montado no case)
asm['prensa_cabo'] = [cylZ(7.5, HI - 5.0, HI, GLAND_X, GLAND_Y), cylZ(6.2, HI - 8.0, HI - 5.0, GLAND_X, GLAND_Y),
                      cylZ(7.5, HI + T, HI + T + 4.0, GLAND_X, GLAND_Y), cylZ(5.5, HI + T + 4.0, HI + T + 12.0, GLAND_X, GLAND_Y)]
sr = Part.read(os.path.join(OUT, 'HC-SR04.step'))
sr.rotate(V(0, 0, 0), V(0, 0, 1), 180); sr.translate(V(SR_X, SR_YC, SR_Z))
asm['hcsr04'] = list(sr.Solids)

# pontos livres da placa (mm, a partir do canto de cima/esquerda) - conferidos contra o guia v3
STANDOFFS = [(4.0, 4.0), (50.4, 4.0), (4.0, 96.5), (50.4, 96.5), (51.5, 50.0)]     # lado do cobre
POSTS = [(4.0, 3.0), (4.0, 96.5), (50.4, 96.5)]                                     # lado dos componentes
CHG_PAD = (bx(10.5), bx(18.5), by(7.0), by(16.0))                                   # apoio da tampa sobre o carregador
PAD_GAP = 1.0                                                                        # folga p/ espuma EVA de 2-3 mm

# ======================= BASE =======================
base = rbox(-XO, XO, -T, DI, -T, HI + T, 4.0)
base = base.cut(box(-WI / 2, WI / 2, 0, DI + 1, 0, HI))
# torres dos parafusos da tampa (por fora das paredes)
for x, z in LOBES:
    base = base.fuse(cylY(LOBE_R, -T, DI, x, z)).fuse(web(x, z, -T, DI))
    base = base.cut(cylY(1.35, DI - 14, DI + 1, x, z))       # piloto p/ parafuso M3 autoatarraxante
# orelhas de fixação na parede (em cima e embaixo), furo Ø4,5 escareado
EAR_W, EAR_H = 16.0, 13.0
EARS = []
for sx in (-1, 1):
    for top in (True, False):
        xc = sx * 35.0
        z0, z1 = (HI + T - 2, HI + T + EAR_H) if top else (-T - EAR_H, -T + 2)
        base = base.fuse(rbox(xc - EAR_W / 2, xc + EAR_W / 2, -T, 2.5, z0, z1, 3.0))
        zc = (HI + T + EAR_H / 2 + 1) if top else (-T - EAR_H / 2 - 1)
        base = base.cut(cylY(2.25, -T - 1, 4, xc, zc))
        base = base.cut(Part.makeCone(2.25, 4.3, 2.0, V(xc, 0.5, zc), V(0, 1, 0)))
        EARS.append((xc, zc))
# espaçadores da placa (lado do cobre)
for x, y in STANDOFFS:
    p = b2w(x, y)
    base = base.fuse(cylY(2.5, -0.5, PCB_Y, p.x, p.z))
# trilhos do porta-fusível (base 29,7 x 9 mm; prender com cola quente)
for s in (-1, 1):
    z = FUSE_ZC + s * (4.5 + 0.3 + 0.75)
    base = base.fuse(box(FUSE_X0 - 29.7, FUSE_X0, -0.5, 3.0, z - 0.75, z + 0.75))
# HC-SR04: furos, colares e travas (como na versão anterior)
for sx in (-1, 1):
    x = SR_X + sx * CAN_DX
    base = base.fuse(cylZ(HOLE_R + 1.5, 0, SR_Z, x, SR_YC).cut(cylZ(HOLE_R, -1, SR_Z + 1, x, SR_YC)))
    base = base.cut(cylZ(HOLE_R, -T - 1, SR_Z, x, SR_YC))
    base = base.cut(Part.makeCone(HOLE_R + 0.8, HOLE_R, 0.8, V(x, SR_YC, -T - 0.01), V(0, 0, 1)))
HOOK_T, HOOK_GAP, LIP = 1.8, 0.3, 1.0
Z_TOP = SR_Z + SR_T
for sx in (-1, 1):
    xi = SR_X + sx * (SR_L / 2 + HOOK_GAP); xo = SR_X + sx * (SR_L / 2 + HOOK_GAP + HOOK_T)
    y0, y1 = SR_YC - 7.0, SR_YC + 3.0
    beam = box(min(xi, xo), max(xi, xo), y0, y1, 0, Z_TOP + 1.6)
    pts = [V(xi, y0, Z_TOP + 0.2), V(xi - sx * LIP, y0, Z_TOP + 0.2), V(xi, y0, Z_TOP + 1.6), V(xi, y0, Z_TOP + 0.2)]
    base = base.fuse(beam).fuse(Part.Face(Part.makePolygon(pts)).extrude(V(0, y1 - y0, 0)))
# aberturas: prensa-cabo (teto) e USB-C (piso)
base = base.cut(cylZ(GLAND_R, HI - 1, HI + T + 1, GLAND_X, GLAND_Y))
usb = rbox(USB_X - USB_DX, USB_X + USB_DX, USB_YC - USB_DY, USB_YC + USB_DY, -T - 1, 1.0, 2.0, 'z')
base = base.cut(usb).removeSplitter()

# ======================= TAMPA =======================
LIP_T, LIP_D, CLR = 1.4, 3.0, 0.25
lid = rbox(-XO, XO, DI, DI + T, -T, HI + T, 4.0)
for x, z in LOBES:
    lid = lid.fuse(cylY(LOBE_R, DI, DI + T, x, z)).fuse(web(x, z, DI, DI + T))
ring = box(-WI / 2 + CLR, WI / 2 - CLR, DI - LIP_D, DI, CLR, HI - CLR).cut(
       box(-WI / 2 + CLR + LIP_T, WI / 2 - CLR - LIP_T, DI - LIP_D - 1, DI + 1, CLR + LIP_T, HI - CLR - LIP_T))
lid = lid.fuse(ring)
# pinos que apertam a placa contra os espaçadores + apoio sobre o carregador
for x, y in POSTS:
    p = b2w(x, y)
    lid = lid.fuse(cylY(3.0, PCB_Y + PCB_T + 0.1, DI, p.x, p.z))
x0, x1, y0, y1 = CHG_PAD
pa, pb = b2w(x0, y0), b2w(x1, y1)
lid = lid.fuse(box(min(pa.x, pb.x), max(pa.x, pb.x), PCB_Y + PCB_T + CHG_H + PAD_GAP, DI, min(pa.z, pb.z), max(pa.z, pb.z)))
for x, z in LOBES:
    lid = lid.cut(cylY(1.7, DI - 1, DI + T + 1, x, z))
    lid = lid.cut(Part.makeCone(1.7, 3.3, 1.6, V(x, DI + T - 1.6 + 0.01, z), V(0, 1, 0)))
lid = lid.removeSplitter()

# ======================= TAMPÃO DO USB =======================
c = 0.2
plug = rbox(USB_X - USB_DX + c, USB_X + USB_DX - c, USB_YC - USB_DY + c, USB_YC + USB_DY - c, -T, 0.6, 1.8, 'z')
plug = plug.fuse(rbox(USB_X - USB_DX - 2, USB_X + USB_DX + 2, USB_YC - USB_DY - 2, USB_YC + USB_DY + 2, -T - 1.2, -T, 3.0, 'z')).removeSplitter()

# ======================= conferências =======================
tot = 0.0
for nm, sols in asm.items():
    for i, so in enumerate(sols):
        for pn, part in (('base', base), ('tampa', lid), ('tampao', plug)):
            if nm == 'prensa_cabo':
                continue
            if so.BoundBox.intersect(part.BoundBox):
                v = so.common(part).Volume
                if v > 1e-3:
                    tot += v; print('INTERFERENCIA', nm, i, pn, round(v, 3))
names = list(asm)
for i, a in enumerate(names):                     # peças entre si (placa x componentes é contato esperado)
    for b in names[i + 1:]:
        if 'placa' in (a, b):
            continue
        for sa in asm[a]:
            for sb in asm[b]:
                if sa.BoundBox.intersect(sb.BoundBox):
                    v = sa.common(sb).Volume
                    if v > 1e-3:
                        tot += v; print('INTERFERENCIA', a, b, round(v, 3))
def gap(a, b):
    return min(sa.distToShape(sb)[0] for sa in asm[a] for sb in asm[b])
print('folgas: fusivel-prensa_cabo %.1f, fusivel-borne %.1f, hcsr04-placa %.1f, esp32-carregador %.1f, c1-carregador %.1f mm' % (
      gap('fusivel', 'prensa_cabo'), gap('fusivel', 'borne'), gap('hcsr04', 'placa'), gap('esp32', 'carregador'), gap('c1', 'carregador')))
usbw = min(so.distToShape(box(-WI / 2, WI / 2, 0, DI, -0.01, 0))[0] for so in asm['esp32'])
print('USB-C ate a face interna do piso: %.1f mm' % usbw)
print('folga borne-teto: %.1f mm; prensa-cabo-borne: %.1f mm' % (HI - max(s.BoundBox.ZMax for s in asm['borne']), gap('prensa_cabo', 'borne')))
print('interferencia total mm3:', round(tot, 3))
bb = base.BoundBox
print('base externa: %.1f x %.1f x %.1f mm (sem orelhas: %.1f x %.1f x %.1f)' % (bb.XLength, bb.YLength + T, bb.ZLength,
      2 * XO, DI + 2 * T, HI + 2 * T))

# ======================= exporta =======================
def save(shape, name, rot):
    shape.exportStep(os.path.join(OUT, name + '.step'))
    s = shape.copy()
    for axis, ang in rot: s.rotate(V(0, 0, 0), V(*axis), ang)
    b = s.BoundBox; s.translate(V(-b.XMin, -b.YMin, -b.ZMin))
    MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.2, Relative=False).write(os.path.join(OUT, name + '.stl'))
save(base, 'case_base' + SUF, [((1, 0, 0), 90)])           # costas na mesa (abertura para cima)
save(lid, 'case_tampa' + SUF, [((1, 0, 0), -90)])          # face externa na mesa (pinos para cima)
save(plug, 'case_tampao_usb' + SUF, [])                     # aba externa na mesa
allsol = [base, lid, plug] + [s for v in asm.values() for s in v]
Part.makeCompound(allsol).exportStep(os.path.join(OUT, 'montagem' + SUF + '.step'))
mesh = lambda s, path: MeshPart.meshFromShape(Shape=s, LinearDeflection=0.05, AngularDeflection=0.3, Relative=False).write(path)
for k, s in (('base', base), ('tampa', lid), ('tampao', plug)):
    mesh(s, os.path.join(RD, k + SUF + '.stl'))
for k, sols in asm.items():
    if k == 'esp32':
        continue
    mesh(Part.makeCompound(sols), os.path.join(RD, 'v3_' + k + '.stl'))
# ESP32 separado por cor (o modelo tem muitas peças)
groups = {}
for so, src in zip(asm['esp32'], esp.Solids):
    v = src.Volume
    k = 'preto' if v > 300 else ('metal' if v > 90 else ('dourado' if v < 2 else 'cinza'))
    groups.setdefault(k, []).append(so)
for k, sols in groups.items():
    mesh(Part.makeCompound(sols), os.path.join(RD, 'v3_esp32_' + k + '.stl'))
json.dump(dict(lid_open_dy=70, sr=(0, SR_YC, SR_Z), parts=list(asm) + ['esp32_' + k for k in groups]),
          open(os.path.join(RD, 'v3_scene.json'), 'w'))
print('case v3 ok')
