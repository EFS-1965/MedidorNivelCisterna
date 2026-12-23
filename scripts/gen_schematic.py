"""Gera a biblioteca de símbolos do projeto e o esquemático KiCad 6 (.kicad_sch)."""
import sys, os, copy, math
sys.path.insert(0, os.path.dirname(__file__))
from sexpr import parse, dump, find, find1, Sym, q
from design import *

HERE = os.path.dirname(os.path.abspath(__file__))
KDIR = os.path.join(HERE, '..', 'kicad')
STD = '/usr/share/kicad/symbols/'
SAP = '/home/Elias/Projetos/Patente/Esquema eletronico SapFlow/'
PERF = os.environ.get('VARIANT', 'pcb') == 'perf'
OUTDIR, OUTNAME = (os.path.join(HERE, '..', 'kicad_perfurada'), PROJ + '_perfurada') if PERF else (KDIR, PROJ)
if PERF:
    COMPONENTS = perf_components(); FLAGGED = PERF_FLAGGED; POWER_NETS = PERF_POWER_NETS

def rename(sym, old, new):
    sym[1] = new
    for sub in find(sym, 'symbol'):
        sub[1] = sub[1].replace(old, new, 1)
    return sym

def set_prop(sym, name, val):
    for p in find(sym, 'property'):
        if p[1] == name: p[2] = val

# ---------- biblioteca própria ----------
def build_lib():
    sm = [s for s in find(parse(open(SAP + 'ESP32-C3_SUPERMINI_TH/ESP32-C3_SUPERMINI_TH.kicad_sym').read()), 'symbol')][0]
    sm = rename(sm, 'ESP32-C3_SUPERMINI_TH', 'ESP32-C3_SuperMini')
    set_prop(sm, 'Footprint', 'MedidorNivel:ESP32-C3_SuperMini_TH')
    set_prop(sm, 'Value', 'ESP32-C3_SuperMini')
    m3 = [s for s in find(parse(open(SAP + 'Mini360.kicad_sym').read()), 'symbol')][0]
    m3 = rename(m3, 'Mini360_MP2307', 'Mini360')
    set_prop(m3, 'Footprint', 'MedidorNivel:Mini360_MP2307')
    set_prop(m3, 'Value', 'Mini360')
    set_prop(m3, 'Reference', 'U')
    for sub in find(m3, 'symbol'):
        for p in find(sub, 'pin'):
            if find1(p, 'name')[1] == 'OUT-':
                p[1] = Sym('passive')     # evita conflito power_out x power_out no GND (ERC)
    lib = [Sym('kicad_symbol_lib'), [Sym('version'), Sym('20211014')], [Sym('generator'), Sym('kicad_symbol_editor')], sm, m3]
    open(os.path.join(KDIR, 'lib', 'MedidorNivel.kicad_sym'), 'w').write(dump(lib) + '\n')
    return {'ESP32-C3_SuperMini': sm, 'Mini360': m3}

CUSTOM = build_lib()
_cache = {}
def libsym(lib_id):
    lib, name = lib_id.split(':')
    if lib == 'MedidorNivel':
        s = copy.deepcopy(CUSTOM[name])
    else:
        if lib not in _cache:
            _cache[lib] = parse(open(STD + lib + '.kicad_sym').read())
        s = copy.deepcopy([x for x in find(_cache[lib], 'symbol') if x[1] == name][0])
        assert not find1(s, 'extends'), lib_id
    s[1] = lib_id
    return s

def pins_of(sym):
    out = {}
    for sub in find(sym, 'symbol'):
        for p in find(sub, 'pin'):
            at = find1(p, 'at')
            out[find1(p, 'number')[1]] = (float(at[1]), float(at[2]), float(at[3]))
    return out

def F(v):
    return Sym(('%.4f' % v).rstrip('0').rstrip('.'))

items, lib_symbols, instances = [], {}, []
counter = {'#PWR': 0, '#FLG': 0}

def wire(a, b):
    items.append([Sym('wire'), [Sym('pts'), [Sym('xy'), F(a[0]), F(a[1])], [Sym('xy'), F(b[0]), F(b[1])]],
                  [Sym('stroke'), [Sym('width'), 0], [Sym('type'), Sym('default')], [Sym('color'), 0, 0, 0, 0]],
                  [Sym('uuid'), Sym(uid('w', a, b))]])

def label(net, p, ang):
    just = [Sym('justify'), Sym('left' if ang in (0, 90) else 'right'), Sym('bottom')]
    items.append([Sym('label'), net, [Sym('at'), F(p[0]), F(p[1]), ang], [Sym('fields_autoplaced')],
                  [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], just], [Sym('uuid'), Sym(uid('l', net, p))]])

def noconn(p):
    items.append([Sym('no_connect'), [Sym('at'), F(p[0]), F(p[1])], [Sym('uuid'), Sym(uid('nc', p))]])

def text(s, p, size=1.778, bold=True):
    font = [Sym('font'), [Sym('size'), size, size]] + ([Sym('bold')] if bold else [])
    items.append([Sym('text'), s, [Sym('at'), F(p[0]), F(p[1]), 0],
                  [Sym('effects'), font, [Sym('justify'), Sym('left'), Sym('bottom')]], [Sym('uuid'), Sym(uid('t', s))]])

def box(x0, y0, x1, y1):
    items.append([Sym('polyline'), [Sym('pts')] + [[Sym('xy'), F(x), F(y)] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))],
                  [Sym('stroke'), [Sym('width'), 0], [Sym('type'), Sym('dash')], [Sym('color'), 0, 0, 0, 0]],
                  [Sym('uuid'), Sym(uid('b', x0, y0))]])

def place(lib_id, ref, value, fp, x, y, rot=0, hide_ref=False, value_at=None, value_just=None):
    sym = libsym(lib_id)
    lib_symbols[lib_id] = sym
    u = uid('sym', ref)
    props = []
    for p in find(sym, 'property'):
        name = p[1]
        if name not in ('Reference', 'Value', 'Footprint', 'Datasheet'):
            continue
        at = find1(p, 'at'); eff = copy.deepcopy(find1(p, 'effects'))
        px, py = float(at[1]), float(at[2])
        r = math.radians(rot)
        sx, sy = px * math.cos(r) - py * math.sin(r), px * math.sin(r) + py * math.cos(r)
        val = {'Reference': ref, 'Value': value, 'Footprint': fp, 'Datasheet': '~'}[name]
        pos = [x + sx, y - sy]
        if name == 'Value' and value_at is not None:
            pos = [x + value_at[0], y + value_at[1]]
            eff = [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]] + ([[Sym('justify'), Sym(value_just)]] if value_just else [])
        if name == 'Reference' and hide_ref and Sym('hide') not in eff:
            eff.append(Sym('hide'))
        idn = {'Reference': 0, 'Value': 1, 'Footprint': 2, 'Datasheet': 3}[name]
        props.append([Sym('property'), name, val, [Sym('id'), idn], [Sym('at'), F(pos[0]), F(pos[1]), 0], eff])
    pins = pins_of(sym)
    node = [Sym('symbol'), [Sym('lib_id'), lib_id], [Sym('at'), F(x), F(y), rot], [Sym('unit'), 1],
            [Sym('in_bom'), Sym('yes')], [Sym('on_board'), Sym('yes')], [Sym('uuid'), Sym(u)]] + props + \
           [[Sym('pin'), n, [Sym('uuid'), Sym(uid('pin', ref, n))]] for n in pins]
    items.append(node)
    instances.append((u, ref, value, fp))
    return pins

def power(net, p, direction):
    lib_id = {'+5V': 'power:+5V', '+3V3': 'power:+3V3', 'GND': 'power:GND', '+12V': 'power:+12V'}[net]
    if net == 'GND':
        rot = {'down': 0, 'right': 90, 'up': 180, 'left': 270}[direction]
    else:
        rot = {'up': 0, 'left': 90, 'down': 180, 'right': 270}[direction]
    counter['#PWR'] += 1
    ref = '#PWR%02d' % counter['#PWR']
    d = {'up': (0, -1), 'down': (0, 1), 'left': (-1, 0), 'right': (1, 0)}[direction]
    va = (d[0] * 5.2, d[1] * 5.2 + (0.6 if direction in ('left', 'right') else 0))
    vj = {'left': 'right', 'right': 'left'}.get(direction)
    place(lib_id, ref, net, '', p[0], p[1], rot, hide_ref=True, value_at=va, value_just=vj)

def flag(net, p):
    counter['#FLG'] += 1
    place('power:PWR_FLAG', '#FLG%02d' % counter['#FLG'], 'PWR_FLAG', '', p[0], p[1], 0, hide_ref=True)
    q2 = (p[0], p[1] + 5.08)
    wire(p, q2); label(net, q2, 270)

DIRV = {'up': (0, -1), 'down': (0, 1), 'left': (-1, 0), 'right': (1, 0)}
for ref, lib_id, value, fp, (x, y), nets in COMPONENTS:
    pins = place(lib_id, ref, value, fp, x, y)
    for num, (px, py, ang) in pins.items():
        P = (x + px, y - py)
        ox, oy = -math.cos(math.radians(ang)), math.sin(math.radians(ang))
        direction = {(0, -1): 'up', (0, 1): 'down', (-1, 0): 'left', (1, 0): 'right'}[(round(ox), round(oy))]
        net = nets.get(num)
        if net is None:
            noconn(P); continue
        L = 2.54 if net in POWER_NETS else 5.08
        Q = (P[0] + ox * L, P[1] + oy * L)
        wire(P, Q)
        if net in POWER_NETS:
            power(net, Q, direction)
        else:
            label(net, Q, {'right': 0, 'up': 90, 'left': 180, 'down': 270}[direction])

for net, p in FLAGGED.items():
    flag(net, p)

# ---------- anotações ----------
box(15.24, 40.64, 120.65, 86.36); text('ENTRADA DE REDE 127/220 VAC  -  PERIGO: ALTA TENSAO', (17.78, 45.72))
box(124.46, 40.64, 255.27, 86.36); text('FONTE 12 V  ->  5 V e 3,3 V (2x Mini360)' if PERF else 'FONTE 5 V  ->  3,3 V (Mini360)', (127.0, 45.72))
box(15.24, 101.6, 151.13, 162.56); text('MICROCONTROLADOR ESP32-C3 SuperMini', (17.78, 106.68))
box(154.94, 101.6, 255.27, 162.56); text('SENSOR ULTRASSONICO HC-SR04 (5 V)', (157.48, 106.68))
text('Furos de fixacao M2' if PERF else 'Furos de fixacao M3', (38.1, 168.91), 1.27)
notes = ['NOTAS:',
 '1) Ajustar o trimpot do Mini360 para 3,30 V ANTES de soldar/encaixar o ESP32-C3.',
 '2) HC-SR04 alimentado em 5 V; ECHO (5 V) reduzido para 3,3 V pelo divisor R1/R2 (1k/2k).',
 '3) JP1 (aberto): fechar somente para testes de bancada alimentando tudo pela USB, SEM rede AC.',
 '4) Nunca conectar a USB com a placa ligada na rede e o case aberto.',
 '5) TRIG = GPIO3, ECHO = GPIO4 (evitados os pinos de strapping GPIO2/8/9).']
if PERF:
    notes = ['NOTAS (VERSAO PLACA PERFURADA 7x9 cm, face simples):',
     '1) Ajustar os trimpots ANTES de ligar cargas: U3 = 5,00 V e U2 = 3,30 V (entrada 12 V).',
     '2) HC-SR04 alimentado em 5 V; ECHO (5 V) reduzido para 3,3 V pelo divisor R1/R2 (1k/2k).',
     '3) Sem JP1: o pino 5V do ESP32-C3 fica livre. Nunca ligar a USB com a placa na rede.',
     '4) TRIG = GPIO7, ECHO = GPIO10 (diferente da versao PCB: GPIO3/GPIO4).',
     '5) Remover as ilhas nao usadas: linhas 1-10 (colunas A-P) e 1-8 (Q-X) - isolacao rede / baixa tensao.']
for i, s in enumerate(notes):
    text(s, (152.4, 172.72 + i * 3.81), 1.27, bold=(i == 0))

sch = [Sym('kicad_sch'), [Sym('version'), Sym('20211123')], [Sym('generator'), Sym('eeschema')],
       [Sym('uuid'), Sym(ROOT_UUID)], [Sym('paper'), 'A4'],
       [Sym('title_block'), [Sym('title'), 'Medidor de nivel de cisterna - HC-SR04 + ESP32-C3' + (' (placa perfurada)' if PERF else '')],
        [Sym('date'), '2026-12-21' if PERF else '2026-12-16'], [Sym('rev'), '2.0' if PERF else '1.0'],
        [Sym('comment'), 1, 'Alimentacao: WX-DC12003 (12 V) + 2x Mini360 (5 V e 3,3 V)' if PERF else 'Alimentacao: HLK-PM01 (5 V) + Mini360 (3,3 V)'],
        [Sym('comment'), 2, 'Montagem vertical, sonar voltado para baixo']],
       [Sym('lib_symbols')] + list(lib_symbols.values())] + items + \
      [[Sym('sheet_instances'), [Sym('path'), '/', [Sym('page'), '1']]],
       [Sym('symbol_instances')] + [[Sym('path'), '/' + u, [Sym('reference'), r], [Sym('unit'), 1], [Sym('value'), v], [Sym('footprint'), f]]
                                    for u, r, v, f in sorted(instances, key=lambda t: t[1])]]
os.makedirs(OUTDIR, exist_ok=True)
open(os.path.join(OUTDIR, OUTNAME + '.kicad_sch'), 'w').write(dump(sch) + '\n')
print('esquematico ok:', len(instances), 'simbolos,', len(items), 'itens')
