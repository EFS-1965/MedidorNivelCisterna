"""Gera modelos 3D (STEP + WRL) dos componentes no referencial do footprint KiCad
(X = x do footprint, Y = -y do footprint, Z para cima a partir da face da placa)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc_common import *
import Part
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kicad', 'lib', '3d')
CD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'case')

def leads(pads, r=0.4, z0=-3.0, z1=0.5):
    return [cyl(r, z0, z1, x, -y) for x, y in pads]

# 1) HLK-PM01 (34 x 20 x 15 mm)
p = [(box(-2.3, 31.7, -12.5, 7.5, 0, 15), BLACK)]
p += [(s, SILVER) for s in leads([(0, 0), (0, 5), (29.4, -5.2), (29.4, 10.2)], 0.5)]
p += [(box(3, 26, -9, 4, 14.9, 15.05), WHITE)]
export(p, D + '/HLK-PM01')

# 2) Borne Phoenix MKDS 1,5/2 - 5,08 (entrada do fio em -Y do modelo = +y do footprint)
body = box(-2.54, 7.62, -4.6, 5.2, 0, 10.0)
for x in (0, 5.08):
    body = body.cut(cyl(1.6, 6.5, 10.1, x, 1.0))            # acesso aos parafusos
    body = body.cut(box(x - 1.6, x + 1.6, -4.7, 0.5, 1.5, 5.0))  # entrada do fio
p = [(body, GREEN)]
p += [(cyl(1.4, 8.0, 9.0, x, 1.0), SILVER) for x in (0, 5.08)]
p += [(s, SILVER) for s in leads([(0, 0), (5.08, 0)], 0.5)]
export(p, D + '/Terminal_MKDS_2P_5.08')

# 3) Porta-fusível TR5 + fusível
p = [(cyl(4.9, 0, 3.5, 2.54, 0), BLACK), (cyl(4.2, 3.5, 11.5, 2.54, 0), (0.35, 0.22, 0.12))]
p += [(s, SILVER) for s in leads([(0, 0), (5.08, 0)])]
export(p, D + '/Fuse_TR5')

# 4) Varistor 10D (disco 12 mm em pé, espessura 4,2)
disc = Part.makeCylinder(6.0, 4.2, V(3.75, -0.82 + 2.1, 8.5), V(0, -1, 0))
p = [(disc, BLUE)]
p += [(s, SILVER) for s in leads([(0, 0), (7.5, 1.63)], 0.4, -3, 3.5)]
export(p, D + '/Varistor_10D')

# 5) Eletrolítico 6,3 x 11
p = [(cyl(3.15, 0.3, 10.8, 1.25, 0), DBLUE), (cyl(2.9, 10.8, 11.3, 1.25, 0), SILVER)]
p += [(box(-1.9, -1.2, -0.6, 0.6, 0.3, 10.81).common(cyl(3.16, 0.3, 10.8, 1.25, 0)) if False else box(3.8, 4.45, -1.2, 1.2, 0.3, 10.8), (0.8, 0.8, 0.85))]
p += [(s, SILVER) for s in leads([(0, 0), (2.5, 0)], 0.3)]
export(p, D + '/CP_D6.3_H11')

# 6) SMD 0805
for name, col, h in (('R_0805', BLACK, 0.45), ('C_0805', TAN, 0.8)):
    p = [(box(-0.6, 0.6, -0.62, 0.62, 0, h), col), (box(-1.0, -0.6, -0.62, 0.62, 0, h), SILVER), (box(0.6, 1.0, -0.62, 0.62, 0, h), SILVER)]
    export(p, D + '/' + name)

# 7) Barra de pinos 1x4 vertical
p = [(box(-1.27, 1.27, -8.89, 1.27, 0, 2.54), BLACK)]
p += [(box(-0.32, 0.32, -2.54 * i - 0.32, -2.54 * i + 0.32, -3.0, 8.54), GOLD) for i in range(4)]
export(p, D + '/PinHeader_1x04')

def header_pins(pads, zmod):
    out = []
    for x, y in pads:
        out.append((box(x - 1.27, x + 1.27, -y - 1.27, -y + 1.27, 0, 2.5), BLACK))
        out.append((box(x - 0.32, x + 0.32, -y - 0.32, -y + 0.32, -3.0, zmod + 0.6), GOLD))
    return out

# 8) Mini360 sobre barra de pinos (placa 17,2 x 11,2)
pads = [(-8.89, -3.81), (-8.89, 3.81), (8.11, -3.81), (8.11, 3.81)]
z = 2.5
p = header_pins(pads, z + 1.0)
pcb = box(-9.0, 8.2, -5.6, 5.6, z, z + 1.0)
for x, y in pads:
    pcb = pcb.cut(cyl(0.5, z - 1, z + 2, x, -y))
p += [(pcb, PCBG), (box(-4.0, 1.5, -2.75, 2.75, z + 1, z + 4), GRAY), (box(2.5, 4.5, -1.5, 1.5, z + 1, z + 2), BLACK),
      (box(-7.2, -4.6, -4.0, -1.0, z + 1, z + 3), BLUE), (cyl(0.6, z + 3, z + 3.3, -5.9, -2.5), WHITE)]
export(p, D + '/Mini360_header')

# 9) ESP32-C3 SuperMini (modelo SnapEDA reorientado) sobre barra de pinos
sm = Part.read(os.path.join(D, 'src', 'ESP32-C3_SuperMini.step'))
z = 2.5
p = []
for i, so in enumerate(sm.Solids):
    s = so.copy(); s.rotate(V(0, 0, 0), V(1, 0, 0), 90); s.translate(V(0, 0, z))
    v = so.Volume
    col = BLACK if v > 300 else (SILVER if v > 90 else (GOLD if v < 2 else (WHITE if i == 24 else GRAY)))
    p.append((s, col))
ys = [-9.9, -7.36, -4.82, -2.28, 0.26, 2.8, 5.34, 7.88]
p += header_pins([(7.62, y) for y in ys] + [(-7.62, y) for y in ys], z + 1.0)
export(p, D + '/ESP32-C3_SuperMini_header')

# 10) HC-SR04 (para o case): placa no plano XY, face dos transdutores para -Z,
#     barra de pinos (90 graus) na borda y = -10 apontando para -Y.
p = [(box(-22.5, 22.5, -10, 10, 0, 1.6), PCBB)]
for x in (-13, 13):
    can = cyl(8.0, -12.0, 0, x, 0).cut(cyl(6.8, -12.1, -11.0, x, 0))
    p += [(can, SILVER), (cyl(6.8, -11.2, -11.0, x, 0), (0.3, 0.3, 0.3))]
p += [(box(-2.5, 2.5, 5, 8, -3.5, 0), SILVER)]                     # cristal (frente)
p += [(box(-6, 6, -4, 4, 1.6, 3.0), BLACK)]                          # CIs (verso)
p += [(box(-5.08, 5.08, -10, -7.46, 1.6, 4.14), BLACK)]              # corpo do conector
p += [(box(x - 0.32, x + 0.32, -16.0, -8.4, 2.55, 3.19), GOLD) for x in (-3.81, -1.27, 1.27, 3.81)]
export(p, CD + '/HC-SR04')
# 11) Resistor 1/4 W deitado (passo 7,62) e em pé (passo 2,54); cerâmico disco (passo 2,54)
BEGE = (0.85, 0.75, 0.55)
p = [(Part.makeCylinder(1.25, 6.3, V(0.66, 0, 1.4), V(1, 0, 0)), BEGE)]
p += [(Part.makeCylinder(1.3, 0.5, V(x, 0, 1.4), V(1, 0, 0)), c) for x, c in ((1.4, (0.55, 0.3, 0.1)), (2.4, BLACK), (3.4, (0.8, 0.1, 0.1)), (5.6, GOLD))]
p += [(Part.makeCylinder(0.3, 0.7, V(-0.04, 0, 1.4), V(1, 0, 0)), SILVER), (Part.makeCylinder(0.3, 0.7, V(6.96, 0, 1.4), V(1, 0, 0)), SILVER)]
p += [(cyl(0.3, -3, 1.4, 0, 0), SILVER), (cyl(0.3, -3, 1.4, 7.62, 0), SILVER)]
export(p, D + '/R_Axial_P7.62')
p = [(cyl(1.25, 0.8, 7.1, 0, 0), BEGE), (cyl(1.3, 5.6, 6.1, 0, 0), GOLD), (cyl(1.3, 2.0, 2.5, 0, 0), BLACK)]
p += [(cyl(0.3, -3, 8.0, 0, 0), SILVER), (cyl(0.3, -3, 8.0, 2.54, 0), SILVER),
      (Part.makeCylinder(0.3, 2.54, V(0, 0, 8.0), V(1, 0, 0)), SILVER)]
export(p, D + '/R_Vertical_P2.54')
p = [(Part.makeCylinder(2.5, 2.5, V(1.27, 1.25, 4.5), V(0, -1, 0)), (0.85, 0.55, 0.15))]
p += [(cyl(0.3, -3, 2.5, 0, 0), SILVER), (cyl(0.3, -3, 2.5, 2.54, 0), SILVER)]
export(p, D + '/C_Disc_P2.54')
# 12) Fonte WX-DC12003 (12 V) em pé: placa ~25 x 19 mm no plano x = 0, componentes para -x,
#     linguetas para baixo com pernas de fio. Medidas estimadas por foto.
WXY = (0.0, 5.08, 17.78, 20.32)
p = [(box(-0.8, 0.8, -23.5, 1.5, 2.8, 21.8), (0.10, 0.25, 0.70))]                       # placa
p += [(box(-0.8, 0.8, -y - 1.0, -y + 1.0, 0.3, 2.8), SILVER) for y in WXY]             # linguetas
p += [(cyl(0.4, -3.0, 2.2, 0, -y), SILVER) for y in WXY]                                # pernas
p += [(box(-13.0, -0.8, -20.6, -6.0, 4.0, 20.5), BLACK),                               # carretel do trafo
      (box(-13.3, -3.0, -17.0, -9.6, 7.5, 17.5), (0.20, 0.25, 0.85))]                  # fita azul
p += [(cyl(4.25, 3.5, 20.0, -5.1, -1.2), (0.10, 0.40, 0.28))]                           # eletrolítico de entrada
p += [(Part.makeTorus(2.4, 0.8, V(0, -26.0, 12.0), V(1, 0, 0)), (0.10, 0.40, 0.28))]    # anel no lado DC
export(p, D + '/WX-DC12003_Vertical')
# 13) Porta-fusível 5x20 de painel (base laranja ~29,7 x 9 mm, 20 mm de altura) com fusível de vidro.
#     Linguetas horizontais a ~6 mm de altura, cortadas curtas, com perna de fio até o furo. Medidas por foto.
ORANGE = (0.95, 0.42, 0.10); GLASS = (0.80, 0.88, 0.92)
FP, FB, FL = 33.02, 1.66, 29.7
xb = lambda d: FB + d
p = [(box(xb(0), xb(FL), -4.5, 4.5, 0, 6.5), ORANGE),
     (box(xb(3.3), xb(11.3), -4.0, 4.0, 6.5, 12.0), ORANGE), (box(xb(19.8), xb(28.1), -4.0, 4.0, 6.5, 12.0), ORANGE),
     (box(xb(11.3), xb(19.8), -3.0, 3.0, 6.5, 7.7), ORANGE)]
for x0, x1 in ((4.4, 11.3), (21.0, 27.9)):
    ring = Part.makeCylinder(3.3, x1 - x0, V(xb(x0), 0, 15.3), V(1, 0, 0)).cut(
        Part.makeCylinder(2.7, x1 - x0 + 0.2, V(xb(x0) - 0.1, 0, 15.3), V(1, 0, 0)))
    p += [(ring.fuse(box(xb(x0), xb(x1), -2.0, 2.0, 12.0, 13.0)), SILVER)]
p += [(Part.makeCylinder(2.5, 9.6, V(xb(10.05), 0, 15.3), V(1, 0, 0)), GLASS)]
p += [(Part.makeCylinder(2.6, 5.2, V(xb(x), 0, 15.3), V(1, 0, 0)), SILVER) for x in (4.85, 19.65)]
p += [(box(-0.5, xb(0.3), -0.8, 0.8, 5.8, 6.5), SILVER), (box(xb(FL - 0.3), FP + 0.5, -0.8, 0.8, 5.8, 6.5), SILVER)]
p += [(cyl(0.4, -3.0, 6.2, x, 0), SILVER) for x in (0, FP)]
export(p, D + '/Fuseholder_5x20_Painel')

# 14) Varistor 14D (disco ~15 mm em pé, espessura ~6 mm, pernas em linha 7,62 mm)
p = [(Part.makeCylinder(7.5, 6.0, V(3.81, 3.0, 10.8), V(0, -1, 0)), BLUE)]
p += [(s, SILVER) for s in leads([(0, 0), (7.62, 0)], 0.4, -3, 4.5)]
export(p, D + '/Varistor_14D')
print('modelos ok')
