"""Gera a placa (KiCad 6) a partir de design.py: posicionamento, trilhas, planos de GND, borda e serigrafia."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbnew import FromMM, wxPointMM
from design import *

HERE = os.path.dirname(os.path.abspath(__file__))
KDIR = os.path.abspath(os.path.join(HERE, '..', 'kicad'))
PCB = os.path.join(KDIR, PROJ + '.kicad_pcb')
STD = '/usr/share/kicad/footprints/'
OX, OY = 100.0, 100.0          # origem da placa na folha
W, H = 70.0, 90.0              # dimensões da placa (mm)
P = lambda x, y: wxPointMM(OX + x, OY + y)

# posição (x, y, rotação) no referencial da placa (x direita, y para baixo)
PLACE = {
    'J1': (17.08, 7.0, 180), 'F1': (25.0, 7.0, 0), 'RV1': (38.0, 7.0, 270), 'PS1': (56.0, 12.0, 270),
    'C1': (45.8, 47.5, 270), 'U2': (22.0, 33.0, 180), 'C2': (13.89, 44.0, 180), 'C3': (61.67, 73.6, 270),
    'JP1': (67.2, 50.0, 270), 'U1': (56.85, 62.0, 270), 'R1': (52.0, 78.0, 0), 'R2': (55.0, 78.91, 270),
    'J2': (40.0, 84.0, 90), 'H1': (4.5, 4.5, 0), 'H2': (65.5, 4.5, 0), 'H3': (4.5, 85.5, 0), 'H4': (65.5, 85.5, 0),
}
MODELS = {'J1': 'Terminal_MKDS_2P_5.08', 'F1': 'Fuse_TR5', 'RV1': 'Varistor_10D', 'PS1': 'HLK-PM01',
          'C1': 'CP_D6.3_H11', 'C2': 'CP_D6.3_H11', 'C3': 'C_0805', 'R1': 'R_0805', 'R2': 'R_0805',
          'J2': 'PinHeader_1x04'}
W_AC, W_PWR, W_SIG = 1.0, 0.8, 0.4
ROUTES = [  # (rede, camada, largura, [pontos])
    ('AC_L', 'F', W_AC, [(17.08, 7), (25, 7)]),
    ('AC_L_F', 'F', W_AC, [(30.08, 7), (38, 7), (56, 7), (56, 12)]),
    ('AC_N', 'F', W_AC, [(12, 7), (12, 14.5), (36.37, 14.5), (51, 14.5), (51, 12)]),
    ('+5V', 'F', W_PWR, [(45.8, 41.4), (45.8, 47.5)]),
    ('+5V', 'F', W_PWR, [(45.8, 44.5), (64.5, 44.5), (67.2, 47.2), (67.2, 49.35)]),
    ('+5V', 'F', W_PWR, [(45.8, 41.4), (35.48, 41.4), (30.89, 36.81)]),
    ('+5V', 'F', W_PWR, [(30.89, 36.81), (30.89, 81.5), (33.39, 84), (40, 84)]),
    ('5V_USB', 'F', 0.6, [(67.2, 50.65), (67.2, 51.5), (68.6, 52.9), (68.6, 68.2), (66.75, 69.62)]),
    ('+3V3', 'F', W_PWR, [(13.89, 36.81), (13.89, 44)]),
    ('+3V3', 'B', W_PWR, [(13.89, 44), (13.89, 75), (56.29, 75), (61.67, 69.62)]),
    ('+3V3', 'F', W_PWR, [(61.67, 69.62), (61.67, 72.65)]),
    ('TRIG', 'F', W_SIG, [(56.59, 69.62), (56.59, 74), (42.54, 74), (42.54, 84)]),
    ('ECHO', 'F', W_SIG, [(59.13, 69.62), (59.13, 76), (57.13, 78), (52.91, 78)]),
    ('ECHO_5V', 'F', W_SIG, [(51.09, 78), (49, 78), (45.08, 81.92), (45.08, 84)]),
]
GND_VIAS = [(63.5, 75.5), (55, 81.6), (25, 26), (36, 30), (6, 50), (24, 60), (24, 70), (8, 80), (36, 88), (66, 80),
            (52, 26), (40, 30), (66, 40), (18, 88), (56, 88)]
GND_TOP = 23.5                 # >= 8 mm da cobre de rede (AC_N em y = 14,5)
KEEPOUT = (40.0, 52.0, 48.2, 72.0)   # sob a antena do ESP32-C3

board = pcbnew.NewBoard(PCB)
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
ds.m_TrackMinWidth = FromMM(0.25); ds.m_ViasMinSize = FromMM(0.6); ds.m_MinThroughDrill = FromMM(0.3)
ds.m_CopperEdgeClearance = FromMM(0.5); ds.m_MinClearance = FromMM(0.2); ds.m_HoleClearance = FromMM(0.25)

nets = {}
def net(name):
    if name not in nets:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni
    return nets[name]

# ---------- componentes ----------
fps = {}
for ref, lib_id, value, fp_id, _, pinnets in COMPONENTS:
    lib, name = fp_id.split(':')
    path = os.path.join(KDIR, 'lib', 'MedidorNivel.pretty') if lib == 'MedidorNivel' else STD + lib + '.pretty'
    fp = pcbnew.FootprintLoad(path, name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref); fp.SetValue(value)
    fp.SetPath(pcbnew.KIID_PATH('/' + uid('sym', ref)))
    x, y, rot = PLACE[ref]
    board.Add(fp)
    fp.SetPosition(P(x, y)); fp.SetOrientationDegrees(rot)
    fp.Value().SetVisible(False)
    if ref in MODELS:
        fp.Models().clear()
        m = pcbnew.FP_3DMODEL(); m.m_Filename = '${KIPRJMOD}/lib/3d/%s.wrl' % MODELS[ref]
        fp.Models().push_back(m)
    for pad in fp.Pads():
        n = pinnets.get(pad.GetNumber())
        if n: pad.SetNet(net(n))
    fps[ref] = fp

# posição das referências na serigrafia
REFPOS = {'J1': (6.5, 12.0), 'F1': (27.5, 1.2), 'RV1': (41.2, 16.5), 'PS1': (53.0, 27.0), 'C1': (41.0, 50.0),
          'U2': (22.0, 39.6), 'C2': (8.0, 44.0), 'C3': (64.3, 73.6), 'JP1': (64.6, 51.4), 'U1': (57.0, 51.2),
          'R1': (52.0, 76.4), 'R2': (57.0, 80.6), 'J2': (36.6, 81.0)}
for ref, (x, y) in REFPOS.items():
    t = fps[ref].Reference(); t.SetPosition(P(x, y)); t.SetTextAngle(0)
    t.SetTextSize(pcbnew.wxSizeMM(1.0, 1.0)); t.SetTextThickness(FromMM(0.15))
for h in ('H1', 'H2', 'H3', 'H4'):
    fps[h].Reference().SetVisible(False)

# ---------- verificação dos pads usados nas rotas ----------
padpos = {}
for ref, fp in fps.items():
    for pad in fp.Pads():
        q = pad.GetPosition()
        padpos[(ref, pad.GetNumber())] = (round(pcbnew.ToMM(q.x) - OX, 2), round(pcbnew.ToMM(q.y) - OY, 2), pad.GetNetname())

# ---------- trilhas ----------
for name, layer, w, pts in ROUTES:
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(FromMM(w))
        t.SetLayer(pcbnew.F_Cu if layer == 'F' else pcbnew.B_Cu); t.SetNet(net(name))
        board.Add(t)
for x, y in GND_VIAS:
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(x, y)); v.SetDrill(FromMM(0.4)); v.SetWidth(FromMM(0.8))
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(net('GND'))
    board.Add(v)

# ---------- borda (retângulo de cantos arredondados r = 3) ----------
R = 3.0
def seg(a, b, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(layer); s.SetWidth(FromMM(w)); board.Add(s)
def arc(c, start, mid, end):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetArcGeometry(P(*start), P(*mid), P(*end)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1)); board.Add(s)
k = R * (1 - 0.70710678)
seg((R, 0), (W - R, 0)); seg((W, R), (W, H - R)); seg((W - R, H), (R, H)); seg((0, H - R), (0, R))
arc(None, (W - R, 0), (W - k, k), (W, R)); arc(None, (W, H - R), (W - k, H - k), (W - R, H))
arc(None, (R, H), (k, H - k), (0, H - R)); arc(None, (0, R), (k, k), (R, 0))

# ---------- zonas ----------
def poly(z, pts):
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        o.Append(FromMM(OX + x), FromMM(OY + y))
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(net('GND'))
    poly(z, [(0.3, GND_TOP), (W - 0.3, GND_TOP), (W - 0.3, H - 0.3), (0.3, H - 0.3)])
    z.SetMinThickness(FromMM(0.25)); z.SetLocalClearance(FromMM(0.4))
    z.SetThermalReliefGap(FromMM(0.4)); z.SetThermalReliefSpokeWidth(FromMM(0.5))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    board.Add(z)
ka = pcbnew.ZONE(board)
ka.SetIsRuleArea(True)
ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); ka.SetLayerSet(ls)
ka.SetDoNotAllowCopperPour(True); ka.SetDoNotAllowTracks(True); ka.SetDoNotAllowVias(True)
ka.SetDoNotAllowPads(False); ka.SetDoNotAllowFootprints(False)
x0, y0, x1, y1 = KEEPOUT
poly(ka, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
ka.SetZoneName('antena')
board.Add(ka)

# ---------- serigrafia ----------
def txt(s, x, y, size=1.0, layer=pcbnew.F_SilkS, bold=False, just=0):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.wxSizeMM(size, size)); t.SetTextThickness(FromMM(size * (0.2 if bold else 0.15)))
    if just < 0: t.SetHorizJustify(pcbnew.GR_TEXT_HJUSTIFY_LEFT)
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    board.Add(t)
seg((1.0, 20.0), (42.5, 20.0), pcbnew.F_SilkS, 0.2)
txt('PERIGO 127/220 VAC', 21.0, 18.0, 1.1, bold=True)
txt('N', 12.0, 1.3, 1.0); txt('L', 17.08, 1.3, 1.0)
txt('T500mA', 27.54, 13.0, 0.8)
txt('AJUSTAR 3,30 V', 22.0, 25.6, 0.9)
txt('USB-C', 66.0, 77.5, 0.8)
txt('JP1: USB->5V', 57.0, 46.6, 0.7)
for x, s in zip((40, 42.54, 45.08, 47.62), ('5V', 'TRG', 'ECH', 'GND')):
    txt(s, x, 86.6, 0.7)
txt('HC-SR04', 43.81, 88.4, 0.8)
txt('MEDIDOR DE NIVEL v1.0', 8.0, 78.0, 1.1, bold=True, just=-1)
txt('ESP32-C3 + HC-SR04', 8.0, 80.0, 0.9, just=-1)
txt('2026-12', 8.0, 81.8, 0.9, just=-1)
txt('ALTA TENSAO NA METADE SUPERIOR', 35.0, 12.0, 1.0, layer=pcbnew.B_SilkS, bold=True)
txt('Medidor de nivel - cisterna', 35.0, 60.0, 1.2, layer=pcbnew.B_SilkS)

pcbnew.SaveBoard(PCB, board)
json.dump(padpos, open(os.path.join(HERE, '..', 'kicad', 'padpos.json'), 'w'), indent=0, default=list) if False else None
for key in sorted(padpos):
    print(key, padpos[key])
print('placa salva')
