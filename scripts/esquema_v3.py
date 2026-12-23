"""Esquema elétrico da versão v3 (carregador 5 V + ESP32-C3 SuperMini + HC-SR04), desenhado em matplotlib.
Gera docs/esquema_eletrico_v3.pdf (A4 paisagem) e docs/esquema_eletrico_v3.png."""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle, FancyBboxPatch

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
DOC = os.path.join(ROOT, 'docs')
fig = plt.figure(figsize=(297 / 25.4, 210 / 25.4))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 297); ax.set_ylim(0, 210); ax.set_aspect('equal'); ax.axis('off')
LW = 1.1
RED, BLUE, ORANGE, GRAY = '#c0392b', '#1f4e9c', '#d35400', '#555555'


def L(*pts, c='black', lw=LW, ls='-'):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=c, lw=lw, ls=ls, solid_capstyle='round', zorder=2)


def dot(x, y, c='black'):
    ax.add_patch(Circle((x, y), 0.8, color=c, zorder=4))


def T(x, y, s, size=7, ha='left', va='center', c='black', bold=False, rot=0):
    ax.text(x, y, s, fontsize=size, ha=ha, va=va, color=c, fontweight='bold' if bold else 'normal', rotation=rot, zorder=5,
            family='DejaVu Sans')


def resistor(x0, y0, x1, y1, ref, val, side=1):
    """Resistor IEC (retângulo) entre dois pontos alinhados."""
    hor = y0 == y1
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = (8, 3) if hor else (3, 8)
    if hor:
        L((x0, y0), (cx - 4, cy)); L((cx + 4, cy), (x1, y1))
        T(cx, cy + 3.2 * side, '%s  %s' % (ref, val), 6.5, 'center')
    else:
        L((x0, y0), (cx, cy + 4 * (1 if y0 > y1 else -1))); L((cx, cy - 4 * (1 if y0 > y1 else -1)), (x1, y1))
        T(cx + 3 * side, cy, '%s\n%s' % (ref, val), 6.5, 'left' if side > 0 else 'right')
    ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, fill=False, lw=LW, zorder=3))


def fuse(x0, x1, y, ref, val):
    cx = (x0 + x1) / 2
    L((x0, y), (cx - 5, y)); L((cx + 5, y), (x1, y))
    ax.add_patch(Rectangle((cx - 5, y - 1.6), 10, 3.2, fill=False, lw=LW, zorder=3)); L((cx - 5, y), (cx + 5, y))
    T(cx, y + 3.5, ref, 7, 'center', bold=True); T(cx + 3, y - 3.6, val, 6.2, 'center')


def varistor(x, y_top, y_bot, ref, val):
    cy = (y_top + y_bot) / 2
    L((x, y_top), (x, cy + 4)); L((x, cy - 4), (x, y_bot))
    ax.add_patch(Rectangle((x - 1.5, cy - 4), 3, 8, fill=False, lw=LW, zorder=3))
    L((x - 3, cy - 5), (x + 2.2, cy + 3.5), (x + 3.4, cy + 3.5))
    T(x + 4, cy + 1.5, ref, 7, bold=True); T(x + 4, cy - 2.2, val, 6.2)


def cap_pol(x, y_top, y_bot, ref, val):
    cy = (y_top + y_bot) / 2
    L((x, y_top), (x, cy + 0.9)); L((x, cy - 0.9), (x, y_bot))
    L((x - 3, cy + 0.9), (x + 3, cy + 0.9), lw=1.6)
    ax.add_patch(Rectangle((x - 3, cy - 1.5), 6, 0.7, color='black', zorder=3))
    T(x - 4.5, cy + 2.5, '+', 7, 'center'); T(x + 4, cy + 1.5, ref, 7, bold=True); T(x + 4, cy - 2.2, val, 6.2)


def diode(x0, x1, y, ref, val):
    """Diodo horizontal, anodo em x0, catodo em x1."""
    cx = (x0 + x1) / 2
    L((x0, y), (cx - 2, y)); L((cx + 2, y), (x1, y))
    ax.add_patch(Polygon([(cx - 2, y + 2), (cx - 2, y - 2), (cx + 2, y)], closed=True, fill=False, lw=LW, zorder=3))
    L((cx + 2, y + 2), (cx + 2, y - 2), lw=1.4)
    T(cx, y + 4, ref, 7, 'center', bold=True); T(cx, y - 4, val, 6.2, 'center')


def gnd(x, y, lead=4):
    L((x, y), (x, y - lead))
    for i, w in enumerate((3.2, 2.0, 0.8)):
        L((x - w, y - lead - i * 1.1), (x + w, y - lead - i * 1.1))


def term(x, y):
    ax.add_patch(Circle((x, y), 1.1, fill=True, fc='white', ec='black', lw=LW, zorder=4))


def block(x, y, w, h, title, sub='', ec='black', fc='#f7f7f7'):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=1.2', fc=fc, ec=ec, lw=1.3, zorder=1))
    T(x + w / 2, y + h - 3.2, title, 7.5, 'center', bold=True)
    if sub:
        T(x + w / 2, y + h - 7.0, sub, 6, 'center', c=GRAY)


def zone(x, y, w, h, title, c):
    ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=c, lw=0.9, ls=(0, (4, 3)), zorder=0))
    T(x + 2, y + h - 3, title, 7, c=c, bold=True)


# ---------------- moldura e título ----------------
ax.add_patch(Rectangle((5, 5), 287, 200, fill=False, lw=1.0))
T(10, 199, 'Medidor de nível de cisterna - ESQUEMA ELÉTRICO (versão v3: carregador 5 V)', 11, bold=True)
T(10, 193, 'HC-SR04 + ESP32-C3 SuperMini, placa perfurada 54 x 100 mm, montagem vertical com o sonar voltado para baixo', 7.5, c=GRAY)

# ---------------- zona de rede ----------------
YL, YN = 160, 128
zone(10, 112, 118, 72, 'REDE 127/220 VAC - PERIGO', RED)
T(13, YL + 13, 'Cabo de rede', 6.5, c=GRAY); T(13, YL + 9.5, '(prensa-cabo PG7)', 6, c=GRAY)
term(16, YL); term(16, YN)
T(14, YL - 3.5, 'L (fase)', 6.5, 'left', c=RED); T(14, YN - 3.5, 'N (neutro)', 6.5, 'left', c=BLUE)
fuse(17.1, 47, YL, 'F1', 'T500mA 250V 5x20')
T(35, YL - 9.5, '(porta-fusível no case,\nem série com a fase)', 5.6, 'center', c=GRAY)
L((17.1, YN), (54.9, YN))
L((47, YL), (54.9, YL))
# borne J1
ax.add_patch(Rectangle((55, YN - 4), 7, YL - YN + 8, fill=False, lw=LW, zorder=3))
term(56.1, YL); term(56.1, YN)
T(58.5, YL + 7, 'J1', 7, 'center', bold=True); T(58.5, YN - 7.5, 'borne\n2 vias', 5.8, 'center', c=GRAY)
L((62, YL), (106, YL)); L((62, YN), (106, YN))
dot(74, YL); dot(74, YN)
varistor(74, YL, YN, 'RV1', '14D471K')
T(83.5, YN - 7.5, '(varistor apertado no\nborne junto com os fios)', 5.6, 'center', c=GRAY)

# ---------------- carregador (isolação) ----------------
block(106, 118, 46, 56, 'PS1  Carregador 5 V', 'Samsung adaptado (isolado)')
T(108, YL, 'L', 7, c=RED, bold=True); T(108, YN, 'N', 7, c=BLUE, bold=True)
L((129, 124), (129, 162), c=RED, ls=(0, (3, 2)), lw=1.0)
T(129, 121.5, 'isolação', 5.8, 'center', c=RED)
T(150, YL, '+5V', 7, 'right', bold=True); T(150, YN, 'GND', 7, 'right', bold=True)
T(140.5, 140, '~AC\n   \u2192 5 V', 6.4, 'center', c=GRAY)
T(129, 113.5, 'saída: fio + no furo M19, fio - no furo J19', 5.8, 'center', c=GRAY)

# ---------------- barramentos de 5 V ----------------
YB = YL
L((152, YB), (262, YB), c=ORANGE, lw=1.5)
T(262, YB + 2.5, '+5V', 7, 'right', c=ORANGE, bold=True)
L((152, YN), (172, YN)); gnd(172, YN, 0.01)
# C1
dot(166, YB); dot(166, YN); cap_pol(166, YB, YN, 'C1', '100uF 25V')
# D1 -> 5V do ESP32
dot(188, YB); L((188, YB), (188, 120))
diode(188, 200, 120, 'D1', '1N4007')
T(194, 113.5, '5V_ESP (~4,3 V)', 5.8, 'center', c=GRAY)

# ---------------- ESP32-C3 SuperMini ----------------
EX, EY, EW, EH = 205, 72, 34, 56
block(EX, EY, EW, EH, 'U1  ESP32-C3', 'SuperMini')
pins_l = [('5V', 120), ('G', 110), ('3V3', 100)]
pins_r = [('GPIO7', 115), ('GPIO10', 100)]
for n, y in pins_l:
    L((EX - 5, y), (EX, y)); T(EX + 1.5, y, n, 6.5)
for n, y in pins_r:
    L((EX + EW, y), (EX + EW + 5, y)); T(EX + EW - 1.5, y, n, 6.5, 'right')
L((200, 120), (EX - 5, 120))
L((EX - 5, 110), (EX - 9, 110)); gnd(EX - 9, 110, 4)
ax.text(EX - 8, 100, 'x', fontsize=8, ha='center', va='center'); L((EX - 5, 100), (EX - 7.5, 100))
T(EX - 10, 96, '(regulador interno\n3,3 V; pino livre)', 5.4, 'right', c=GRAY)
ax.add_patch(Rectangle((EX + 11, EY - 1.5), 12, 4, fc='#bbbbbb', ec='black', lw=0.8, zorder=3))
T(EX + 17, EY - 4.5, 'USB-C (gravação)', 5.8, 'center', c=GRAY)
T(EX + EW / 2, EY + 22, 'demais GPIO\nsem ligação', 5.6, 'center', c=GRAY)

# ---------------- divisor do ECHO e J2 ----------------
JX = 266                         # pinos do J2
jy = {1: 124, 2: 117, 3: 110, 4: 103}
# +5V -> J2.1
dot(258, YB); L((258, YB), (258, jy[1]), (JX, jy[1]))
# TRIG
L((EX + EW + 5, 115), (250, 115), (250, jy[2]), (JX, jy[2]))
T(246, 117.5, 'TRIG', 6, 'center', c='#0a7d3a')
# ECHO 5 V -> R1 -> nó ECHO -> GPIO10 ; R2 do nó ao GND
resistor(JX, jy[3], 250, jy[3], 'R1', '1k', side=1)
L((250, jy[3]), (246, jy[3])); dot(246, jy[3])
L((246, jy[3]), (246, 100), (EX + EW + 5, 100))
T(247.5, 103, 'ECHO\n3,3 V', 5.6, 'left', c='#0a8a9a')
dot(246, 100)
resistor(246, 100, 246, 80, 'R2', '2,2k', side=-1)
gnd(246, 80, 3)
# GND -> J2.4
L((JX, jy[4]), (260, jy[4]), (260, 90)); gnd(260, 90, 3)
# conector J2
ax.add_patch(Rectangle((JX, 99), 6, 29, fill=False, lw=LW, zorder=3))
for k, y in jy.items():
    term(JX + 3, y); T(JX + 1, y + 2.4, str(k), 5, 'left', c=GRAY)
T(JX + 3, 131, 'J2', 7, 'center', bold=True)
# cabo até o sensor
for k, y in jy.items():
    L((JX + 6, y), (276, y), ls=(0, (2, 1.5)), c=GRAY)
T(273, 94.5, 'cabo\n4 vias', 5.6, 'center', c=GRAY)
block(276, 98, 14, 30, '', '', fc='#e8f0fb')
T(283, 131, 'HC-SR04', 7.5, 'center', bold=True)
for k, (n, y) in enumerate(zip(('VCC', 'Trig', 'Echo', 'Gnd'), jy.values())):
    T(277.5, y, n, 5.6)
T(283, 92, 'sonar para\nbaixo (5 V)', 5.6, 'center', c=GRAY)

zone(153, 66, 138, 118, 'BAIXA TENSÃO 5 V (isolada da rede)', BLUE)

# ---------------- lista de componentes ----------------
bom = [('Ref', 'Componente', 'Observação'),
       ('PS1', 'Carregador de celular 5 V (Samsung adaptado)', 'isola a rede; saída +5V em M19, GND em J19'),
       ('F1', 'Fusível de vidro 5x20 T500mA 250 V + porta-fusível', 'no case, em série com a fase (L)'),
       ('RV1', 'Varistor 14D471K', 'entre L e N, no borne J1'),
       ('J1', 'Borne 2 vias', 'entrada de rede, entradas de fio para cima'),
       ('C1', 'Capacitor eletrolítico 100 uF 16-25 V', 'reserva para os picos de Wi-Fi'),
       ('D1', 'Diodo 1N4007', 'impede retorno do USB para o carregador'),
       ('U1', 'ESP32-C3 SuperMini', 'TRIG = GPIO7, ECHO = GPIO10'),
       ('R1, R2', 'Resistores 1 k e 2,2 k (1/4 W)', 'divisor do ECHO: 5 V -> ~3,4 V'),
       ('J2', 'Barra de 4 pinos + cabo de 4 vias', 'VCC, TRIG, ECHO, GND do HC-SR04'),
       ('-', 'Sensor ultrassônico HC-SR04', 'alimentado em 5 V')]
x0, y0 = 10, 60
T(x0, y0 + 2, 'LISTA DE COMPONENTES', 7.5, bold=True)
for i, (a, b, c) in enumerate(bom):
    y = y0 - 4.6 - i * 4.0
    w = i == 0
    T(x0, y, a, 6.3, bold=w); T(x0 + 14, y, b, 6.3, bold=w); T(x0 + 92, y, c, 6.3, bold=w, c='black' if w else GRAY)
notes = ['NOTAS',
         '1) Rede: nunca abrir o case com a rede ligada. F1 sempre na fase (L).',
         '2) D1 (queda ~0,8 V): o ESP32 recebe ~4,3 V no pino 5V; o regulador',
         '    interno dele gera os 3,3 V. O HC-SR04 recebe os 5 V direto.',
         '3) Para gravar o firmware pelo USB-C, a rede pode ficar desligada',
         '    (o D1 bloqueia o retorno). Com a rede ligada, o case fica fechado.',
         '4) ECHO do sensor (5 V) passa pelo divisor R1/R2 antes do GPIO10:',
         '    5,0 V x 2,2 / 3,2 = 3,44 V (limite do ESP32-C3: 3,6 V).',
         '5) GPIO2, 8 e 9 (strapping) e 20/21 (UART) ficam livres.']
for i, s in enumerate(notes):
    T(200, 60 - i * 4.4, s, 6.3, bold=(i == 0))
T(287, 9, 'v3 - 22/12/2026', 6, 'right', c=GRAY)

fig.savefig(os.path.join(DOC, 'esquema_eletrico_v3.pdf'))
fig.savefig(os.path.join(DOC, 'esquema_eletrico_v3.png'), dpi=220)
print('esquema v3 ok')
