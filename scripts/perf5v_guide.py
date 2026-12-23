"""Versão v3 da placa perfurada: fonte = carregador Samsung adaptado (5 V), já montado pelo usuário em 22/12/2026.
Posições medidas nas fotos da placa do usuário (perfurada 10x10 cm, 34 x 34 furos, passo 2,54 mm).
A placa é cortada e ficam só as 18 colunas do lado do carregador (A-R, vistas pelo lado dos componentes).
Gera: docs/perfurada5v_lado_componentes.png, docs/perfurada5v_lado_cobre.png,
      docs/guia_montagem_perfurada_5v.pdf (escala 1:1) e docs/perfurada5v_ligacoes.md."""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
DOC = os.path.join(ROOT, 'docs')
P = 2.54                          # passo (mm)
COLS, ROWS = 18, 34               # colunas A-R depois do corte, linhas 1-34
# borda da placa em unidades de passo, a partir do furo A1 (corte passa pelo centro da 19ª coluna)
BX0, BX1, BY0, BY1 = -1.0, 20.4, -3.4, 35.9
lbl_c = lambda c: chr(65 + c)
lbl = lambda c, r: '%s%d' % (lbl_c(c), r + 1)

# ---------------- o que já está montado (medido nas fotos) ----------------
CHARGER = (7.6, 2.9, 20.3, 19.2)           # contorno do carregador (col0, lin0, col1, lin1)
TERMINAL = (16.0, -2.5, 19.4, 2.1)         # borne de entrada AC
MAINS = [[(17, 0), (8, 0), (8, 4)], [(17, 3), (14, 3), (14, 10), (8, 10)]]   # trilhas de rede já soldadas
MAINS_DOT = [(13, 9)]                       # ponto de solda já existente sob o carregador
OUT = {'+5V': (12, 18), 'GND': (9, 18)}     # fios de saída do carregador (marcas + e - no cobre)

# ---------------- componentes novos ----------------
# ref: (valor, {pino: ((col, lin), rede)})
U1_TOP = ['5V', 'G', '3.3', '4', '3', '2', '1', '0']
U1_BOT = ['5', '6', '7', '8', '9', '10', '20', '21']
U1NET = {'5V': '5V_ESP', 'G': 'GND', '7': 'TRIG', '10': 'ECHO'}
PARTS = {
    'U1': ('ESP32-C3 SuperMini (USB para a esquerda)',
           {**{p: ((1 + i, 22), U1NET.get(p)) for i, p in enumerate(U1_TOP)},
            **{p: ((1 + i, 28), U1NET.get(p)) for i, p in enumerate(U1_BOT)}}),
    'D1': ('1N4007 deitado na coluna B - faixa (catodo) do lado de B22',
           {'A': ((1, 16), '+5V'), 'K': ((1, 21), '5V_ESP')}),
    'C1': ('100uF 16-25V eletrolitico', {'+': ((4, 17), '+5V'), '-': ((5, 17), 'GND')}),
    'R1': ('1k 1/4W em pe', {'1': ((4, 30), 'ECHO_5V'), '2': ((4, 29), 'ECHO')}),
    'R2': ('2,2k 1/4W em pe', {'1': ((6, 29), 'ECHO'), '2': ((6, 30), 'GND')}),
    'J2': ('Barra 4 pinos -> cabo do HC-SR04', {'1 VCC': ((2, 31), '+5V'), '2 TRIG': ((3, 31), 'TRIG'),
                                                '3 ECHO': ((4, 31), 'ECHO_5V'), '4 GND': ((5, 31), 'GND')}),
}
# ligações novas no lado do cobre (polilinhas ortogonais na grade)
ROUTES = [
    ('+5V', [(12, 18), (12, 16), (0, 16), (0, 30), (2, 30), (2, 31)]),
    ('+5V', [(4, 16), (4, 17)]),
    ('5V_ESP', [(1, 21), (1, 22)]),
    ('GND', [(9, 18), (9, 20), (2, 20), (2, 22)]),
    ('GND', [(5, 20), (5, 17)]),
    ('GND', [(9, 20), (10, 20), (10, 31), (5, 31)]),
    ('GND', [(6, 31), (6, 30)]),
    ('TRIG', [(3, 28), (3, 31)]),
    ('ECHO', [(6, 28), (6, 29), (4, 29)]),
    ('ECHO_5V', [(4, 30), (4, 31)]),
]
MIN_ISO = 4.0     # distância mínima rede <-> baixa tensão, em passos


def cells(pts):
    out = []
    for (c0, r0), (c1, r1) in zip(pts, pts[1:]):
        assert c0 == c1 or r0 == r1, 'rota nao ortogonal'
        n = max(abs(c1 - c0), abs(r1 - r0))
        out += [(c0 + (c1 - c0) * k // n, r0 + (r1 - r0) * k // n) for k in range(n + 1)]
    return out


# ---------------- conferências ----------------
pads = {}
for ref, (_, pins) in PARTS.items():
    for pn, (cell, net) in pins.items():
        assert cell not in pads, ('furo repetido', ref, pn, lbl(*cell))
        pads[cell] = (ref, pn, net)
for net, cell in OUT.items():
    pads[cell] = ('CARREG', '+' if net == '+5V' else '-', net)
occ = {}
for net, pts in ROUTES:
    for cell in cells(pts):
        assert 0 <= cell[0] < COLS and 0 <= cell[1] < ROWS, ('fora da placa', lbl(*cell))
        if cell in pads:
            assert pads[cell][2] == net, ('curto', net, lbl(*cell), pads[cell])
        assert occ.get(cell, net) == net, ('cruzamento', net, lbl(*cell), occ[cell])
        occ[cell] = net
# todo pino com rede precisa estar ligado a uma rota
for cell, (ref, pn, net) in pads.items():
    if net:
        assert cell in occ, ('pino sem ligacao', ref, pn, lbl(*cell))
# cada rede forma um único grupo conectado
for net in {n for n in occ.values()}:
    cs = {c for c, n in occ.items() if n == net}
    seen, stack = set(), [next(iter(cs))]
    while stack:
        c = stack.pop()
        if c in seen: continue
        seen.add(c)
        stack += [(c[0] + dx, c[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if (c[0] + dx, c[1] + dy) in cs]
    assert seen == cs, ('rede partida', net)
mains_cells = [c for pts in MAINS for c in cells(pts)] + MAINS_DOT
lv_cells = list(occ) + [c for c in pads]
dmin = min(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a in mains_cells for b in lv_cells)
assert dmin >= MIN_ISO, dmin
# componentes novos fora do contorno do carregador (com 1 mm de folga)
FOOT = {   # contorno de cada componente no lado dos componentes (col0, lin0, col1, lin1) ou círculo (cc, rc, raio)
    'U1': ('rect', (0.43, 21.46, 9.37, 28.54)), 'C1': ('circ', (4.5, 17.0, 3.15 / P)),
    'D1': ('rect', (0.47, 17.48, 1.53, 19.52)), 'R1': ('circ', (4.0, 29.0, 1.25 / P)),
    'R2': ('circ', (6.0, 30.0, 1.25 / P)), 'J2': ('rect', (1.5, 30.5, 5.5, 31.5)),
}
def bbox(f):
    k, v = f
    return v if k == 'rect' else (v[0] - v[2], v[1] - v[2], v[0] + v[2], v[1] + v[2])
gap = 1.0 / P
for ref, f in FOOT.items():
    x0, y0, x1, y1 = bbox(f)
    cx0, cy0, cx1, cy1 = CHARGER
    assert x1 < cx0 - gap or y0 > cy1 + gap or y1 < cy0 - gap, ('encosta no carregador', ref)
    assert x0 > BX0 and x1 < BX1 and y1 < BY1, ('fora da placa', ref)
print('menor distancia rede <-> baixa tensao: %.1f mm (%.1f furos)' % (dmin * P, dmin))

# ---------------- desenho ----------------
PX, M = 14, 12.0
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; FONTB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
fnt = lambda s, b=False: ImageFont.truetype(FONTB if b else FONT, int(s * PX))
NETCOL = {'+5V': (230, 110, 0), '5V_ESP': (240, 170, 40), 'GND': (25, 25, 25), 'TRIG': (0, 140, 60),
          'ECHO': (0, 150, 170), 'ECHO_5V': (130, 120, 0), 'MAINS': (200, 30, 30)}
WMM, HMM = (BX1 - BX0) * P, (BY1 - BY0) * P
IMW, IMH = int((WMM + 2 * M + 30) * PX), int((HMM + 2 * M + 40) * PX)


def canvas(title, sub, mirror):
    im = Image.new('RGB', (IMW, IMH), 'white'); d = ImageDraw.Draw(im)
    def X(c):
        mm = (c - BX0) * P
        return (M + (WMM - mm if mirror else mm)) * PX
    Y = lambda r: (M + 14 + (r - BY0) * P) * PX
    d.multiline_text((M * PX, 1.0 * PX), title, fill='black', font=fnt(2.8, True), spacing=4)
    d.multiline_text((M * PX, 8.5 * PX), sub, fill='black', font=fnt(2.0), spacing=4)
    xa, xb = sorted((X(BX0), X(BX1)))
    d.rectangle([xa, Y(BY0), xb, Y(BY1)], fill=(222, 190, 140) if not mirror else (205, 170, 120), outline='black', width=3)
    # linha de corte (borda nova)
    xc = X(BX0)
    for yy in range(int(Y(BY0)), int(Y(BY1)), 24):
        d.line([xc, yy, xc, yy + 12], fill=(200, 0, 0), width=5)
    for c in range(COLS):
        d.text((X(c), Y(BY0) - 1.2 * PX), lbl_c(c), fill='black', font=fnt(2.3, True), anchor='mb')
        d.text((X(c), Y(BY1) + 1.0 * PX), lbl_c(c), fill='black', font=fnt(2.3, True), anchor='mt')
    for r in range(ROWS):
        xl, xr = (X(BX0), X(BX1)) if not mirror else (X(BX1), X(BX0))
        d.text((xl - 1.0 * PX, Y(r)), str(r + 1), fill='black', font=fnt(2.0), anchor='rm')
        d.text((xr + 1.0 * PX, Y(r)), str(r + 1), fill='black', font=fnt(2.0), anchor='lm')
    return im, d, X, Y


def rect(d, X, Y, box, **kw):
    x0, y0, x1, y1 = box
    xa, xb = sorted((X(x0), X(x1)))
    d.rectangle([xa, Y(y0), xb, Y(y1)], **kw)


def circ(d, X, Y, c, r, rad_mm, **kw):
    rr = rad_mm * PX
    d.ellipse([X(c) - rr, Y(r) - rr, X(c) + rr, Y(r) + rr], **kw)


# ---------- lado dos componentes ----------
im, d, X, Y = canvas('Placa perfurada v3 (carregador 5 V)\nLADO DOS COMPONENTES - escala 1:1',
                     'Colunas A-R contadas a partir do corte (A) ate o lado do borne (R).\nLinha 1 = linha da trilha de rede de cima.', False)
for c in range(COLS):
    for r in range(ROWS):
        circ(d, X, Y, c, r, 0.5, fill=(20, 20, 20) if (c, r) in pads else (95, 72, 50))
rect(d, X, Y, CHARGER, outline=(60, 60, 60), width=4)
d.text(((X(CHARGER[0]) + X(CHARGER[2])) / 2, Y(10.5)), 'CARREGADOR\n(ja montado)\n2,7 cm de altura', fill=(60, 60, 60),
       font=fnt(2.4, True), anchor='mm', align='center')
rect(d, X, Y, TERMINAL, outline=(30, 60, 180), width=4)
d.text((X(17.7), Y(-0.2)), 'BORNE\nAC', fill=(30, 60, 180), font=fnt(1.9, True), anchor='mm', align='center')
for net, cell in OUT.items():
    circ(d, X, Y, cell[0], cell[1], 1.0, outline=NETCOL[net], width=4)
    d.text((X(cell[0]), Y(cell[1]) + 1.3 * PX), '+' if net == '+5V' else '-', fill=NETCOL[net], font=fnt(2.6, True), anchor='mt')
# componentes
k, (x0, y0, x1, y1) = FOOT['U1']
rect(d, X, Y, (x0, y0, x1, y1), outline='black', width=4)
rect(d, X, Y, (-0.08, 23.7, 0.43, 26.3), fill=(150, 150, 150), outline='black', width=2)   # USB-C
d.text((X(5.4), Y(25.0)), 'U1  ESP32-C3\nSuperMini', fill='black', font=fnt(2.3, True), anchor='mm', align='center')
d.text((X(0.7), Y(25.0)), 'USB', fill='black', font=fnt(1.5, True), anchor='lm')
circ(d, X, Y, 4.5, 17.0, 3.15, outline='black', width=4); d.text((X(4.5), Y(15.4)), 'C1', fill='black', font=fnt(1.9, True), anchor='mb')
d.text((X(3.9), Y(18.4)), '+', fill='black', font=fnt(1.9, True), anchor='mm')
rect(d, X, Y, FOOT['D1'][1], outline='black', width=4)
d.line([X(0.47), Y(19.2), X(1.53), Y(19.2)], fill='black', width=7)      # faixa do catodo
d.line([X(1), Y(16), X(1), Y(17.48)], fill='black', width=3); d.line([X(1), Y(19.52), X(1), Y(21)], fill='black', width=3)
d.text((X(2.3), Y(18.5)), 'D1', fill='black', font=fnt(1.8, True), anchor='lm')
for ref, (c, r) in (('R1', (4.0, 29.0)), ('R2', (6.0, 30.0))):
    circ(d, X, Y, c, r, 1.25, outline='black', width=4)
d.text((X(3.4), Y(29.6)), 'R1', fill='black', font=fnt(1.7, True), anchor='rm')
d.text((X(7.0), Y(30.0)), 'R2', fill='black', font=fnt(1.7, True), anchor='lm')
rect(d, X, Y, FOOT['J2'][1], outline='black', width=4)
d.text((X(3.5), Y(32.0)), 'J2  VCC TRIG ECHO GND', fill='black', font=fnt(1.7, True), anchor='mt')
for cell, (ref, pn, net) in pads.items():
    if net:
        circ(d, X, Y, cell[0], cell[1], 0.85, outline=NETCOL[net], width=3)
y0 = Y(BY1) + 6 * PX
notes = ['Quadro cinza = carregador e borne ja montados (medidos nas fotos, +-1 furo).',
         'Circulos "+" e "-" = fios de saida do carregador (suas marcas + e - no cobre).',
         'Furo preto = usado. Tracejado vermelho = corte (centro da 19a coluna).',
         'D1 (1N4007) deitado: anodo B17, faixa (catodo) em B22.',
         'C1: perna + (mais longa) em E18.',
         'No case a placa fica deitada: borda do borne (R) para cima, USB para baixo.']
for i, t in enumerate(notes):
    d.text((M * PX, y0 + i * 3.2 * PX), t, fill='black', font=fnt(2.0))
im.save(os.path.join(DOC, 'perfurada5v_lado_componentes.png'), dpi=(PX * 25.4, PX * 25.4))
comp = im

# ---------- lado do cobre ----------
im, d, X, Y = canvas('Placa perfurada v3 (carregador 5 V)\nLADO DO COBRE (espelhado) - escala 1:1',
                     'Visto pelo cobre as colunas ficam R ... A\n(trilhas de rede a esquerda, como na sua foto).', True)
rect(d, X, Y, CHARGER, outline=(150, 120, 90), width=3)
for c in range(COLS):
    for r in range(ROWS):
        circ(d, X, Y, c, r, 1.0, fill=(200, 120, 60))
        circ(d, X, Y, c, r, 0.45, fill=(60, 40, 30))
def draw_route(pts, col, w=1.1):
    xy = [(X(c), Y(r)) for c, r in pts]
    d.line(xy, fill=col, width=int(w * PX), joint='curve')
    for x, y in xy:
        rr = 0.55 * w * PX; d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
for pts in MAINS:
    draw_route(pts, (160, 160, 165), 1.3)
for c, r in MAINS_DOT:
    circ(d, X, Y, c, r, 0.9, fill=(160, 160, 165))
d.text((X(12.5), Y(6.6)), 'REDE (ja feito)', fill=(200, 30, 30), font=fnt(2.0, True), anchor='mm')
for net, pts in ROUTES:
    draw_route(pts, NETCOL[net])
for cell, (ref, pn, net) in pads.items():
    if net:
        x, yv = X(cell[0]), Y(cell[1])
        t = ref if ref != 'CARREG' else ('+5V' if pn == '+' else 'GND')
        d.text((x, yv - 1.15 * PX), t, fill='white', font=fnt(1.3, True), anchor='mb', stroke_width=2, stroke_fill='black')
legend = [('+5V (carregador)', '+5V'), ('5V do ESP32 (depois do D1)', '5V_ESP'), ('GND', 'GND'),
          ('TRIG (GPIO7)', 'TRIG'), ('ECHO 3,3 V (GPIO10)', 'ECHO'), ('ECHO 5 V (do sensor)', 'ECHO_5V')]
y0 = Y(BY1) + 6 * PX
for i, (t, n) in enumerate(legend):
    xx = (M + (i % 2) * 30) * PX; yy = y0 + (i // 2) * 3.4 * PX
    d.rectangle([xx, yy, xx + 3 * PX, yy + 2 * PX], fill=NETCOL[n])
    d.text((xx + 4 * PX, yy + PX), t, fill='black', font=fnt(2.0), anchor='lm')
d.multiline_text((M * PX, y0 + 11 * PX), 'Cinza = trilhas de rede que voce ja soldou (nao mexer).\nLigacoes novas = ponte de solda ou fio nu estanhado.',
       fill='black', font=fnt(2.0))
im.save(os.path.join(DOC, 'perfurada5v_lado_cobre.png'), dpi=(PX * 25.4, PX * 25.4))
comp.save(os.path.join(DOC, 'guia_montagem_perfurada_5v.pdf'), save_all=True, append_images=[im], resolution=PX * 25.4)

# ---------- roteiro ----------
L = ['# Placa perfurada v3 - carregador Samsung 5 V', '',
     'Coordenadas pelo **lado dos componentes**: colunas **A-R** (A = nova borda cortada, R = lado do borne) e '
     'linhas **1-34** (1 = linha da trilha de rede de cima). No lado do cobre a ordem das colunas fica invertida. '
     'Imprima `guia_montagem_perfurada_5v.pdf` em 100 %.', '',
     '## 0. Corte da placa', '',
     'Pelo lado do cobre, conte as colunas a partir da borda onde estão as trilhas de rede (borda do borne). '
     'Mantenha **18 colunas** e corte pelo centro da **19ª coluna** de furos (riscar com estilete dos dois lados e quebrar). '
     'A placa fica com ~53 x 100 mm. A saída **+** do carregador fica na 6ª coluna e a **-** na 9ª, contando a partir da borda do borne, '
     'na linha 19: são os furos **M19 (+)** e **J19 (-)** deste guia.', '',
     '## 1. Componentes', '', '| Ref | Valor | Pinos (pino: furo) |', '|---|---|---|']
for ref, (val, pins) in PARTS.items():
    L.append('| %s | %s | %s |' % (ref, val, ', '.join('%s: %s%s' % (pn, lbl(*c), (' (%s)' % n) if n else '')
                                                       for pn, (c, n) in pins.items())))
L += ['', '## 2. Ligações no lado do cobre', '']
for net, pts in ROUTES:
    L.append('- **%s**: %s' % (net, ' -> '.join(lbl(*c) for c in pts)))
L += ['', 'Menor distância entre a rede e a baixa tensão: **%.0f mm**.' % (dmin * P)]
open(os.path.join(DOC, 'perfurada5v_ligacoes.md'), 'w').write('\n'.join(L) + '\n')
print('guia v3 ok')
