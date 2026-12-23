"""Guias de montagem da versão em placa perfurada (escala 1:1 para impressão) + lista de ligações."""
import os, json, subprocess, glob, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pcbnew
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
K = os.path.join(ROOT, 'kicad_perfurada'); DOC = os.path.join(ROOT, 'docs'); RD = os.path.join(DOC, 'render')
L = json.load(open(os.path.join(K, 'perf_layout.json')))
G = L['grid']; W, H, PX, M = 70.0, 90.0, 14, 14.0       # mm, px/mm, margem (mm)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; FONTB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
f = lambda s, b=False: ImageFont.truetype(FONTB if b else FONT, int(s * PX))
hole = lambda c, r: (G['x0'] + c * G['pitch'], G['y0'] + r * G['pitch'])
lbl = lambda c, r: '%s%d' % (chr(65 + c), r + 1)
NETCOL = {'+12V': (225, 60, 150), 'AC_L': (200, 30, 30), 'AC_L_F': (200, 30, 30), 'AC_N': (30, 70, 200), '+5V': (230, 120, 0),
          '+3V3': (170, 40, 170), 'GND': (20, 20, 20), 'TRIG': (0, 140, 60), 'ECHO': (0, 150, 160), 'ECHO_5V': (120, 120, 0)}

# pads usados
used = {}
for p in L['placement']:
    for num, x, y, net in p['pads']:
        c = round((x - G['x0']) / G['pitch']); r = round((y - G['y0']) / G['pitch']); used[(c, r)] = (p['ref'], num, net)
route_cells = {}
for net, w, pts in L['routes']:
    for (c0, r0), (c1, r1) in zip(pts, pts[1:]):
        n = max(abs(c1 - c0), abs(r1 - r0))
        for k in range(n + 1):
            route_cells[(c0 + (c1 - c0) * k // n, r0 + (r1 - r0) * k // n)] = net
# zona de rede + isolação (em "L"): remover toda ilha não usada até a última linha da isolação
I = L['isol']
isol_last = lambda c: (I['left'] if c <= I['split'] else I['right'])[1]
remove = [(c, r) for r in range(G['rows']) for c in range(G['cols'])
          if r <= isol_last(c) and (c, r) not in used and (c, r) not in route_cells]

# contornos dos componentes (F.Fab + F.SilkS do KiCad)
b = pcbnew.LoadBoard(os.path.join(K, 'MedidorNivel_perfurada.kicad_pcb'))
tmp = tempfile.mkdtemp(); pc = pcbnew.PLOT_CONTROLLER(b); po = pc.GetPlotOptions()
po.SetOutputDirectory(tmp); po.SetPlotFrameRef(False); po.SetAutoScale(False); po.SetScale(1); po.SetMirror(False)
po.SetPlotValue(False); po.SetPlotReference(True)
def layer(lid, name):
    pc.SetLayer(lid); pc.OpenPlotfile(name, pcbnew.PLOT_FORMAT_PDF, name); pc.PlotLayer(); pc.ClosePlot()
    pdf = glob.glob(os.path.join(tmp, '*' + name + '.pdf'))[0]
    subprocess.run(['pdftoppm', '-r', str(int(PX * 25.4)), '-gray', '-png', '-singlefile', pdf, pdf[:-4]], check=True)
    im = np.array(Image.open(pdf[:-4] + '.png').convert('L')).astype(float) / 255
    return 1 - im[100 * PX:100 * PX + int(H * PX), 100 * PX:100 * PX + int(W * PX)]
outline = np.clip(layer(pcbnew.F_SilkS, 'silk'), 0, 1)

def canvas(title, mirror):
    im = Image.new('RGB', (int((W + 2 * M) * PX), int((H + 2 * M + 16) * PX)), 'white')
    d = ImageDraw.Draw(im)
    X = lambda x: (M + ((W - x) if mirror else x)) * PX
    Y = lambda y: (M + 10 + y) * PX
    t1, t2 = title.split(' - ', 1)
    d.text((M * PX, 1.5 * PX), t1, fill='black', font=f(3.4, True)); d.text((M * PX, 6 * PX), t2, fill='black', font=f(2.8))
    d.rectangle([X(0) if not mirror else X(W), Y(0), X(W) if not mirror else X(0), Y(H)],
                fill=(222, 190, 140) if not mirror else (205, 170, 120), outline='black', width=3)
    for c in range(G['cols']):
        x, _ = hole(c, 0)
        for yy in (Y(-4.5), Y(H + 1.2)):
            d.text((X(x), yy), chr(65 + c), fill='black', font=f(2.6, True), anchor='mt')
    for r in range(G['rows']):
        _, y = hole(0, r)
        d.text((X(-1.5) if not mirror else X(W + 1.5), Y(y)), str(r + 1), fill='black', font=f(2.4), anchor='rm')
        d.text((X(W + 1.5) if not mirror else X(-1.5), Y(y)), str(r + 1), fill='black', font=f(2.4), anchor='lm')
    return im, d, X, Y

# ---------- lado dos componentes ----------
im, d, X, Y = canvas('Placa perfurada 7x9 cm - LADO DOS COMPONENTES (escala 1:1)', False)
xs = hole(I['split'], 0)[0] + 1.27
for xa, xb_, (ra, rb) in ((0.5, xs, I['left']), (xs, W - 0.5, I['right'])):
    d.rectangle([X(xa), Y(hole(0, ra)[1] - 1.27), X(xb_), Y(hole(0, rb)[1] + 1.27)], fill=(240, 160, 150))
for c in range(G['cols']):
    for r in range(G['rows']):
        x, y = hole(c, r); rr = 0.5 * PX
        d.ellipse([X(x) - rr, Y(y) - rr, X(x) + rr, Y(y) + rr], fill=(90, 70, 50) if (c, r) not in used else (20, 20, 20))
for name, (x, y) in L['holes'].items():
    rr = 1.1 * PX; d.ellipse([X(x) - rr, Y(y) - rr, X(x) + rr, Y(y) + rr], fill='white', outline='black', width=2)
arr = np.array(im).astype(float)
ox, oy = int(M * PX), int((M + 10) * PX)
sub = arr[oy:oy + outline.shape[0], ox:ox + outline.shape[1]]
sub[:] = sub * (1 - outline[..., None]) + np.array([0, 0, 0]) * outline[..., None]
im = Image.fromarray(arr.astype(np.uint8)); d = ImageDraw.Draw(im)
for p in L['placement']:
    for num, x, y, net in p['pads']:
        if net:
            rr = 0.85 * PX; d.ellipse([X(x) - rr, Y(y) - rr, X(x) + rr, Y(y) + rr], outline=NETCOL.get(net, 'black'), width=3)
d.text((X(0), Y(H + 6)), 'Faixa vermelha = isolacao sem cobre: linhas 8-10 em A-P e 6-8 em Q-X.', fill='black', font=f(2.0))
d.text((X(0), Y(H + 9)), 'Furo preto = usado; circulo colorido = rede do pino.', fill='black', font=f(2.0))
im.save(os.path.join(DOC, 'perfurada_lado_componentes.png'), dpi=(PX * 25.4, PX * 25.4))
comp = im

# ---------- lado do cobre (espelhado) ----------
im, d, X, Y = canvas('Placa perfurada 7x9 cm - LADO DO COBRE (espelhado, escala 1:1)', True)
ghost = np.fliplr(outline)
arr = np.array(im).astype(float); sub = arr[oy:oy + ghost.shape[0], ox:ox + ghost.shape[1]]
sub[:] = sub * (1 - 0.25 * ghost[..., None]) + 255 * 0.0 * ghost[..., None]
im = Image.fromarray(arr.astype(np.uint8)); d = ImageDraw.Draw(im)
for c in range(G['cols']):
    for r in range(G['rows']):
        x, y = hole(c, r); rr = 1.0 * PX
        d.ellipse([X(x) - rr, Y(y) - rr, X(x) + rr, Y(y) + rr], fill=(200, 120, 60))
        d.ellipse([X(x) - 0.45 * PX, Y(y) - 0.45 * PX, X(x) + 0.45 * PX, Y(y) + 0.45 * PX], fill=(60, 40, 30))
for net, w, pts in L['routes']:
    col = NETCOL[net]
    xy = [(X(hole(c, r)[0]), Y(hole(c, r)[1])) for c, r in pts]
    d.line(xy, fill=col, width=int(1.1 * PX), joint='curve')
    for x, y in xy:
        rr = 0.55 * PX; d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
for (c, r) in remove:
    x, y = hole(c, r); s = 0.9 * PX
    d.line([X(x) - s, Y(y) - s, X(x) + s, Y(y) + s], fill=(230, 0, 0), width=4)
    d.line([X(x) - s, Y(y) + s, X(x) + s, Y(y) - s], fill=(230, 0, 0), width=4)
for (c, r), (ref, num, net) in used.items():
    if not net: continue
    x, y = hole(c, r)
    d.text((X(x) + 0.0, Y(y) - 1.15 * PX), ref, fill=(255, 255, 255), font=f(1.4, True), anchor='mb', stroke_width=2, stroke_fill=(0, 0, 0))
legend = [('Rede L', 'AC_L'), ('Rede N', 'AC_N'), ('+12V', '+12V'), ('+5V', '+5V'), ('+3V3', '+3V3'), ('GND', 'GND'),
          ('TRIG', 'TRIG'), ('ECHO', 'ECHO'), ('ECHO 5V', 'ECHO_5V')]
for i, (t, n) in enumerate(legend):
    xx = (M + (i % 5) * 15) * PX; yy = (M + 10 + H + 4.5 + (i // 5) * 3.5) * PX
    d.rectangle([xx, yy, xx + 3 * PX, yy + 2 * PX], fill=NETCOL[n]); d.text((xx + 4 * PX, yy + PX), t, fill='black', font=f(2.1), anchor='lm')
d.text((M * PX, (M + 10 + H + 12) * PX), 'X vermelho = remover a ilha (raspar ou furar).', fill='black', font=f(2.0))
d.text((M * PX, (M + 10 + H + 15) * PX), 'Ligacoes = ponte de solda ou fio nu estanhado sobre as ilhas.', fill='black', font=f(2.0))
im.save(os.path.join(DOC, 'perfurada_lado_cobre.png'), dpi=(PX * 25.4, PX * 25.4))
comp.save(os.path.join(DOC, 'guia_montagem_perfurada.pdf'), save_all=True, append_images=[im], resolution=PX * 25.4)

# ---------- lista de ligações ----------
lines = ['# Placa perfurada 7 x 9 cm - roteiro de montagem', '',
         'Coordenadas: coluna A-X (da esquerda para a direita, vista pelo lado dos componentes) e linha 1-30 (de cima para baixo).',
         'No lado do cobre a ordem das colunas fica invertida (X ... A). Imprima `guia_montagem_perfurada.pdf` em 100 % (escala 1:1).', '',
         '## 1. Componentes (furos de cada pino)', '', '| Ref | Valor | Pinos (pino: furo) |', '|---|---|---|']
names = {}
for p in sorted(L['placement'], key=lambda p: p['ref']):
    pins = []
    for num, x, y, net in p['pads']:
        c = round((x - G['x0']) / G['pitch']); r = round((y - G['y0']) / G['pitch'])
        pins.append('%s: %s%s' % (num, lbl(c, r), (' (%s)' % net) if net else ''))
    lines.append('| %s | %s | %s |' % (p['ref'], p['value'], ', '.join(pins)))
lines += ['', '## 2. Pinos fora do passo de 2,54 mm (dobrar levemente)', '']
for ref, num, h, dmm in L['bends']:
    if dmm >= 0.3:
        lines.append('- %s pino %s -> furo %s (desvio de %.2f mm)' % (ref, num, h, dmm))
lines += ['', '**Fonte WX-DC12003 (PS1) em pé:** as linguetas da fonte não entram nos furos de 1 mm. Solde em cada lingueta '
          'uma perna de fio rígido (0,6-0,8 mm, p. ex. sobra de terminal de resistor) e encaixe as 4 pernas nos furos V2 e V4 (entrada AC, '
          'sem polaridade: o neutro vai no pino marcado L e a fase com fusível no marcado N), V9 (+12V) e V10 (GND), com a face dos componentes virada para o centro da placa (coluna U e menores) e a borda da '
          'fonte a ~2,5 mm acima da perfurada. Prenda com cola quente. O espaçamento real das linguetas (~5,1 / 13,3 / 3 mm) não é '
          'exatamente o da grade: as pernas absorvem a diferença.',
          '', '**Porta-fusível 5x20 (F1):** a base de painel fica deitada sobre a placa, entre os furos C7 e P7, com o fusível na horizontal. '
          'As linguetas de solda saem pelas pontas a ~6 mm de altura e são curtas demais para dobrar até a placa. Solde em cada uma '
          'uma perna de fio rígido descendo até o furo **C7** (entrada, do borne) e **P7** (saída) e corte o excesso da lingueta '
          '(a da direita não pode passar de ~2 mm, senão encosta na fonte). Cole a base com cola quente ou epóxi. '
          'Fusível de vidro **T500mA 250 V** (5x20 mm).',
          '', '**Varistor (RV1):** disco de 14 mm em pé, pernas abertas de 7,5 para 7,62 mm nos furos **J3** (N) e **M3** (L depois do fusível), '
          'com o disco ~3 mm acima da placa.',
          '', '**Antes de ligar o ESP32 e o sensor:** com a placa energizada e U1/J2 desconectados, ajuste o trimpot de U3 para '
          '**5,00 V** (pino OUT+ em P25) e o de U2 para **3,30 V** (OUT+ em P18). Confira 12 V em X9.']
lines += ['', '## 3. Ligações no lado do cobre (seguir a grade, soldando cada ilha do caminho)', '']
for net, w, pts in L['routes']:
    lines.append('- **%s**: %s' % (net, ' -> '.join(lbl(c, r) for c, r in pts)))
lines += ['', '## 4. Isolação da rede', '',
          'Remover (raspar com estilete ou furar com broca de 3 mm) TODAS as ilhas não usadas das linhas 1 a 10 nas colunas A-P '
          'e das linhas 1 a 8 nas colunas Q-X:',
          '', ', '.join(lbl(c, r) for c, r in remove), '',
          'Usar fio de pelo menos 0,5 mm² (ou fio nu 0,8 mm bem estanhado) nas ligações AC_L, AC_L_F e AC_N.']
open(os.path.join(DOC, 'perfurada_ligacoes.md'), 'w').write('\n'.join(lines) + '\n')
print('guias ok; ilhas a remover:', len(remove))
