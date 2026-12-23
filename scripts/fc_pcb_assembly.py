"""Monta a PCB 3D (placa + modelos) no FreeCAD a partir de docs/render/placement.json.
Referencial da placa: X = x, Y = -y (KiCad), Z = 0 na face inferior."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fc_common import *
import Part
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
M3D = os.path.join(ROOT, 'kicad', 'lib', '3d')
PERF = os.environ.get('VARIANT', 'pcb') == 'perf'
W, H, T, R = 70.0, 90.0, 1.6, (0.5 if PERF else 3.0)

def board():
    b = box(0, W, -H, 0, 0, T)
    vedges = [e for e in b.Edges if abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) > 1]
    b = b.makeFillet(R, vedges)
    holes = [(2.5, 2.5, 1.1), (67.5, 2.5, 1.1), (2.5, 87.5, 1.1), (67.5, 87.5, 1.1)] if PERF else \
            [(x, y, 1.6) for x, y in ((4.5, 4.5), (65.5, 4.5), (4.5, 85.5), (65.5, 85.5))]
    for x, y, r in holes:
        b = b.cut(cyl(r, -1, T + 1, x, -y))
    return b

def build():
    parts = [(board(), (0.05, 0.35, 0.12))]
    pl = json.load(open(os.path.join(ROOT, 'kicad_perfurada', 'perf_layout.json')))['placement'] if PERF else \
         json.load(open(os.path.join(ROOT, 'docs', 'render', 'placement.json')))
    for f in pl:
        for m in f['models']:
            s = Part.read(os.path.join(M3D, m + '.step'))
            for so in s.Solids:
                so = so.copy()
                so.rotate(V(0, 0, 0), V(0, 0, 1), f['rot'])
                so.translate(V(f['x'], -f['y'], T))
                parts.append((so, None))
    return parts

parts = build()
if True:
    Part.makeCompound([p for p, c in parts]).exportStep(os.path.join(ROOT, 'docs', 'MedidorNivel_perfurada_PCB.step' if PERF else 'MedidorNivel_PCB.step'))
    print('pcb step ok', len(parts))
board().exportStl(os.path.join(ROOT, 'docs', 'render', 'board_perf.stl' if PERF else 'board.stl'))
