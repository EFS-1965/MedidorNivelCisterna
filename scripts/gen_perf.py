"""Versão em PLACA PERFURADA 7 x 9 cm (24 x 30 furos, passo 2,54 mm, cobre em uma face só).
Representação no KiCad: componentes em F, ligações (pontes de solda / fio nu sobre as ilhas) em B.Cu,
sempre ao longo das linhas da grade. Gera placa, lista de ligações e posicionamento."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbnew import FromMM, wxPointMM
from design import *

HERE = os.path.dirname(os.path.abspath(__file__))
KDIR = os.path.abspath(os.path.join(HERE, '..', 'kicad_perfurada'))
NAME = PROJ + '_perfurada'
PCB = os.path.join(KDIR, NAME + '.kicad_pcb')
LIBDIR = os.path.abspath(os.path.join(HERE, '..', 'kicad', 'lib'))
STD = '/usr/share/kicad/footprints/'
OX, OY, W, H = 100.0, 100.0, 70.0, 90.0
G = PERF_GRID
def hole(c, r):
    return G['x0'] + c * G['pitch'], G['y0'] + r * G['pitch']
P = lambda x, y: wxPointMM(OX + x, OY + y)
def lbl(c, r):
    return '%s%d' % (chr(65 + c), r + 1)

# ref: (rotação, pad âncora, (coluna, linha) 0-based)
PLACE = {
    'J1': (180, '1', (4, 1)), 'F1': (0, '1', (2, 6)), 'RV1': (180, '1', (12, 2)), 'PS1': (0, '1', (21, 1)),
    'U2': (180, '1', (22, 17)), 'C1': (180, '1', (22, 19)), 'U3': (180, '1', (22, 24)),
    'C2': (180, '1', (2, 19)), 'C3': (180, '1', (2, 21)), 'U1': (90, '5V', (0, 23)),
    'R1': (180, '1', (13, 28)), 'R2': (270, '1', (10, 28)), 'J2': (0, '1', (15, 26)),
}
MHOLES = {'H1': (2.5, 2.5), 'H2': (67.5, 2.5), 'H3': (2.5, 87.5), 'H4': (67.5, 87.5)}
MODELS = {'J1': 'Terminal_MKDS_2P_5.08', 'F1': 'Fuseholder_5x20_Painel', 'RV1': 'Varistor_14D', 'PS1': 'WX-DC12003_Vertical',
          'C1': 'CP_D6.3_H11', 'C2': 'CP_D6.3_H11', 'C3': 'C_Disc_P2.54', 'R1': 'R_Vertical_P2.54',
          'R2': 'R_Vertical_P2.54', 'J2': 'PinHeader_1x04', 'U1': 'ESP32-C3_SuperMini_header',
          'U2': 'Mini360_header', 'U3': 'Mini360_header'}
# ligações no lado do cobre (polilinhas na grade: (coluna, linha) 0-based)
ROUTES = [
    ('AC_L', 1.0, [(2, 1), (2, 6)]),
    ('AC_L_F', 1.0, [(15, 6), (15, 3), (21, 3)]),
    ('AC_L_F', 1.0, [(12, 2), (12, 3), (15, 3)]),
    ('AC_N', 1.0, [(4, 1), (4, 0), (21, 0), (21, 1)]),
    ('AC_N', 1.0, [(9, 2), (9, 0)]),
    ('+12V', 0.8, [(21, 8), (23, 8), (23, 24), (22, 24)]),
    ('+12V', 0.8, [(22, 17), (23, 17)]),
    ('+12V', 0.8, [(22, 19), (23, 19)]),
    ('GND', 0.8, [(21, 9), (21, 14)]),
    ('GND', 0.8, [(15, 14), (22, 14)]),
    ('GND', 0.8, [(18, 14), (18, 21)]),
    ('GND', 0.8, [(21, 19), (21, 21)]),
    ('GND', 0.8, [(22, 21), (8, 21), (8, 24)]),
    ('GND', 0.8, [(1, 19), (1, 24), (8, 24)]),
    ('GND', 0.8, [(17, 21), (17, 29), (10, 29)]),
    ('+3V3', 0.8, [(15, 17), (2, 17), (2, 23)]),
    ('+5V', 0.8, [(15, 24), (15, 26)]),
    ('TRIG', 0.8, [(2, 29), (2, 27), (15, 27)]),
    ('ECHO', 0.8, [(5, 29), (5, 28), (12, 28)]),
    ('ECHO_5V', 0.8, [(13, 28), (15, 28)]),
]
# zona de rede em "L": colunas A-P (0-15) até a linha 7 (r6); colunas Q-X até a linha 5 (r4).
# isolação (ilhas removidas) logo abaixo: A-P linhas 8-10, Q-X linhas 6-8. Baixa tensão só depois disso.
MAINS = ('AC_L', 'AC_L_F', 'AC_N')
ISOL = dict(split=15, left=[7, 9], right=[5, 7])
def zone_last(c, key):            # última linha (0-based) da zona: 'mains' ou 'isol'
    a, b = ISOL['left'] if c <= ISOL['split'] else ISOL['right']
    return a - 1 if key == 'mains' else b
MIN_ISO = 4.0                     # distância mínima rede <-> baixa tensão (em passos de 2,54 mm)

board = pcbnew.NewBoard(PCB)
ds = board.GetDesignSettings(); ds.SetCopperLayerCount(2)
ds.m_TrackMinWidth = FromMM(0.25); ds.m_CopperEdgeClearance = FromMM(0.5); ds.m_MinClearance = FromMM(0.2)
nets = {}
def net(name):
    if name not in nets:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni
    return nets[name]

comps = {c[0]: c for c in perf_components()}
fps, bends, holes_used = {}, [], {}
for ref, (rot, anchor, (c, r)) in PLACE.items():
    _, lib_id, value, fp_id, _, pinnets = comps[ref]
    lib, name = fp_id.split(':')
    path = os.path.join(LIBDIR, 'MedidorNivel.pretty') if lib == 'MedidorNivel' else STD + lib + '.pretty'
    fp = pcbnew.FootprintLoad(path, name); fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref); fp.SetValue(value); fp.SetPath(pcbnew.KIID_PATH('/' + uid('sym', ref)))
    board.Add(fp)
    fp.SetOrientationDegrees(rot); fp.SetPosition(P(0, 0))
    a = [p for p in fp.Pads() if p.GetNumber() == anchor][0].GetPosition()
    hx, hy = hole(c, r)
    fp.SetPosition(P(hx - (pcbnew.ToMM(a.x) - OX), hy - (pcbnew.ToMM(a.y) - OY)))
    fp.Value().SetVisible(False)
    if ref in MODELS:
        fp.Models().clear(); m = pcbnew.FP_3DMODEL(); m.m_Filename = '${KIPRJMOD}/../kicad/lib/3d/%s.wrl' % MODELS[ref]
        fp.Models().push_back(m)
    for pad in fp.Pads():
        q = pad.GetPosition(); px, py = pcbnew.ToMM(q.x) - OX, pcbnew.ToMM(q.y) - OY
        cc = round((px - G['x0']) / G['pitch']); rr = round((py - G['y0']) / G['pitch'])
        sx, sy = hole(cc, rr); d = ((sx - px) ** 2 + (sy - py) ** 2) ** 0.5
        if d > 0.05:
            bends.append((ref, pad.GetNumber(), lbl(cc, rr), round(d, 2)))
            pad.SetPosition(P(sx, sy))           # pad na ilha da placa perfurada
        key = (cc, rr)
        assert key not in holes_used, (ref, pad.GetNumber(), lbl(cc, rr), holes_used.get(key))
        holes_used[key] = (ref, pad.GetNumber())
        n = pinnets.get(pad.GetNumber())
        if n: pad.SetNet(net(n))
    fps[ref] = fp
for ref, (x, y) in MHOLES.items():
    fp = pcbnew.FootprintLoad(STD + 'MountingHole.pretty', 'MountingHole_2.2mm_M2')
    fp.SetFPID(pcbnew.LIB_ID('MountingHole', 'MountingHole_2.2mm_M2'))
    fp.SetReference(ref); fp.SetValue('M2'); fp.SetPath(pcbnew.KIID_PATH('/' + uid('sym', ref)))
    board.Add(fp); fp.SetPosition(P(x, y)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)

# conferência: cada vértice de rota sobre ilha livre ou pad da mesma rede
occupied = {}
for name, w, pts in ROUTES:
    for (c0, r0), (c1, r1) in zip(pts, pts[1:]):
        assert c0 == c1 or r0 == r1, 'rota nao ortogonal'
        n = max(abs(c1 - c0), abs(r1 - r0))
        for k in range(n + 1):
            cell = (c0 + (c1 - c0) * k // n, r0 + (r1 - r0) * k // n)
            if cell in holes_used:
                ref, pn = holes_used[cell]
                pad_net = comps[ref][5].get(pn)
                assert pad_net == name, ('curto', name, lbl(*cell), ref, pn, pad_net)
            assert occupied.get(cell, name) == name, ('cruzamento', name, lbl(*cell), occupied[cell])
            occupied[cell] = name
            if name in MAINS:
                assert cell[1] <= zone_last(cell[0], 'mains'), ('rede fora da zona de rede', name, lbl(*cell))
            else:
                assert cell[1] > zone_last(cell[0], 'isol'), ('baixa tensao na zona de isolacao', name, lbl(*cell))
        t = pcbnew.PCB_TRACK(board); t.SetStart(P(*hole(c0, r0))); t.SetEnd(P(*hole(c1, r1)))
        t.SetWidth(FromMM(w)); t.SetLayer(pcbnew.B_Cu); t.SetNet(net(name)); board.Add(t)

# conferência: pads de rede dentro da zona; distância rede <-> baixa tensão
cells = {}
for cell, (ref, pn) in holes_used.items():
    n = comps[ref][5].get(pn)
    if n: cells[cell] = n
cells.update(occupied)
mains_c = [k for k, n in cells.items() if n in MAINS]; lv_c = [k for k, n in cells.items() if n not in MAINS]
for k in mains_c:
    assert k[1] <= zone_last(k[0], 'mains'), ('pino de rede fora da zona', lbl(*k), cells[k])
for k in lv_c:
    assert k[1] > zone_last(k[0], 'isol'), ('pino de baixa tensao na isolacao', lbl(*k), cells[k])
dmin = min(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a in mains_c for b in lv_c)
assert dmin >= MIN_ISO, dmin
print('menor distancia rede <-> baixa tensao: %.2f mm' % (dmin * G['pitch']))

# borda (placa perfurada: cantos retos com raio pequeno)
def seg(a, b, layer=pcbnew.Edge_Cuts, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(layer); s.SetWidth(FromMM(w)); board.Add(s)
for a, b in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
    seg(a, b)
def txt(s, x, y, size=1.0, bold=False, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.wxSizeMM(size, size)); t.SetTextThickness(FromMM(size * (0.2 if bold else 0.15)))
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    board.Add(t)
for c in range(G['cols']):
    x, _ = hole(c, 0); txt(chr(65 + c), x, H - 2.6, 0.9)
for r in range(G['rows']):
    _, y = hole(0, r); txt(str(r + 1), 1.5, y, 0.7); txt(str(r + 1), W - 1.4, y, 0.7)
ye = hole(0, ISOL['left'][1])[1] + 1.27
seg((3.0, ye), (hole(ISOL['split'], 0)[0] + 1.27, ye), pcbnew.F_SilkS, 0.2)
txt('REMOVER ILHAS ATE LINHA 10 (ISOLACAO)', 24.0, ye - 2.3, 0.8, True)
txt('PERIGO 127/220 VAC', 30.0, 2.0, 0.9, True)
txt('MEDIDOR NIVEL perf v2.0 (12V)', 57.0, 79.3, 0.8)
REFPOS = {'J1': (13.4, 17.2), 'F1': (7.6, 23.4), 'RV1': (32.5, 9.2), 'PS1': (55.0, 5.8), 'C1': (55.0, 56.4),
          'U2': (52.8, 47.5), 'U3': (52.8, 65.3), 'C2': (15.0, 56.4), 'C3': (15.0, 61.5), 'U1': (16.0, 74.0),
          'R1': (37.6, 76.0), 'R2': (31.2, 76.0), 'J2': (47.6, 78.0)}
for ref, (x, y) in REFPOS.items():
    t = fps[ref].Reference(); t.SetPosition(P(x, y)); t.SetTextAngle(0)
    t.SetTextSize(pcbnew.wxSizeMM(1.0, 1.0)); t.SetTextThickness(FromMM(0.15))
pcbnew.SaveBoard(PCB, board)

# dados para guias de montagem e renderização
pl = []
for ref, fp in fps.items():
    p = fp.GetPosition()
    pl.append(dict(ref=ref, x=pcbnew.ToMM(p.x) - OX, y=pcbnew.ToMM(p.y) - OY, rot=fp.GetOrientationDegrees(),
                   models=[MODELS[ref]] if ref in MODELS else [], value=fp.GetValue(),
                   pads=[[pd.GetNumber(), pcbnew.ToMM(pd.GetPosition().x) - OX, pcbnew.ToMM(pd.GetPosition().y) - OY,
                          pd.GetNetname()] for pd in fp.Pads()]))
json.dump(dict(placement=pl, routes=ROUTES, holes={k: v for k, v in MHOLES.items()}, grid=G, bends=bends,
               isol=ISOL), open(os.path.join(KDIR, 'perf_layout.json'), 'w'), indent=1)
print('placa perfurada salva; pinos fora da grade (precisam dobrar):')
for b in bends: print('  ', b)
