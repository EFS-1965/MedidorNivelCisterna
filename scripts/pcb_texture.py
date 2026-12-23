"""Rasteriza as camadas da placa (PDF -> PNG) e compõe imagens realistas de frente e verso."""
import os, subprocess, glob, tempfile
import numpy as np
from PIL import Image, ImageDraw
import pcbnew
import json
PERF = os.environ.get('VARIANT', 'pcb') == 'perf'
K = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kicad'))
DOC = os.path.abspath(os.path.join(K, '..', 'docs')); RD = os.path.join(DOC, 'render')
os.makedirs(RD, exist_ok=True)
PX = 20                       # px/mm
OX, OY, W, H = 100.0, 100.0, 70.0, 90.0
if PERF:
    # placa perfurada fenolite: frente bege com furos; verso com ilhas de cobre e pontes de solda
    L = json.load(open(os.path.join(K + '_perfurada', 'perf_layout.json'))); G = L['grid']
    hp = lambda c, r: ((G['x0'] + c * G['pitch']) * PX, (G['y0'] + r * G['pitch']) * PX)
    used, cells = set(), set()
    for f in L['placement']:
        for _, x, y, _n in f['pads']:
            used.add((round((x - G['x0']) / G['pitch']), round((y - G['y0']) / G['pitch'])))
    for net, w, pts in L['routes']:
        for (c0, r0), (c1, r1) in zip(pts, pts[1:]):
            n = max(abs(c1 - c0), abs(r1 - r0))
            for k in range(n + 1): cells.add((c0 + (c1 - c0) * k // n, r0 + (r1 - r0) * k // n))
    top = Image.new('RGBA', (int(W * PX), int(H * PX)), (214, 178, 120, 255)); dt = ImageDraw.Draw(top)
    bot = Image.new('RGBA', top.size, (200, 160, 100, 255)); db = ImageDraw.Draw(bot)
    for c in range(G['cols']):
        for r in range(G['rows']):
            x, y = hp(c, r)
            keep = (c, r) in used or (c, r) in cells or r not in range(0, 8)
            if keep:
                db.ellipse([x - 0.9 * PX, y - 0.9 * PX, x + 0.9 * PX, y + 0.9 * PX], fill=(205, 125, 70, 255))
            else:   # ilha removida (raspada)
                db.ellipse([x - 0.9 * PX, y - 0.9 * PX, x + 0.9 * PX, y + 0.9 * PX], fill=(170, 135, 85, 255))
    for net, w, pts in L['routes']:
        db.line([hp(c, r) for c, r in pts], fill=(200, 200, 205, 255), width=int(1.1 * PX), joint='curve')
        for c, r in pts:
            x, y = hp(c, r); db.ellipse([x - 0.6 * PX, y - 0.6 * PX, x + 0.6 * PX, y + 0.6 * PX], fill=(200, 200, 205, 255))
    for c, r in used:
        x, y = hp(c, r); db.ellipse([x - 1.0 * PX, y - 1.0 * PX, x + 1.0 * PX, y + 1.0 * PX], fill=(205, 205, 210, 255))
    for c in range(G['cols']):
        for r in range(G['rows']):
            x, y = hp(c, r)
            for d in (dt, db): d.ellipse([x - 0.5 * PX, y - 0.5 * PX, x + 0.5 * PX, y + 0.5 * PX], fill=(0, 0, 0, 0))
    for hx, hy in L['holes'].values():
        for d in (dt, db): d.ellipse([(hx - 1.1) * PX, (hy - 1.1) * PX, (hx + 1.1) * PX, (hy + 1.1) * PX], fill=(0, 0, 0, 0))
    top.save(os.path.join(RD, 'tex_top_perf.png')); bot.transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(RD, 'tex_bottom_perf.png'))
    print('texturas perfurada ok'); raise SystemExit
b = pcbnew.LoadBoard(os.path.join(K, 'MedidorNivel.kicad_pcb'))
tmp = tempfile.mkdtemp()
pc = pcbnew.PLOT_CONTROLLER(b); po = pc.GetPlotOptions()
po.SetOutputDirectory(tmp); po.SetPlotFrameRef(False); po.SetAutoScale(False); po.SetScale(1)
po.SetMirror(False); po.SetPlotValue(False); po.SetPlotReference(True)
po.SetDrillMarksType(pcbnew.PCB_PLOT_PARAMS.NO_DRILL_SHAPE)
def layer(lid, name):
    pc.SetLayer(lid); pc.OpenPlotfile(name, pcbnew.PLOT_FORMAT_PDF, name); pc.PlotLayer(); pc.ClosePlot()
    pdf = glob.glob(os.path.join(tmp, '*' + name + '.pdf'))[0]
    subprocess.run(['pdftoppm', '-r', str(int(PX * 25.4)), '-gray', '-png', '-singlefile', pdf, pdf[:-4]], check=True)
    im = np.array(Image.open(pdf[:-4] + '.png').convert('L')).astype(float) / 255.0
    x0, y0 = int(OX * PX), int(OY * PX)
    return 1.0 - im[y0:y0 + int(H * PX), x0:x0 + int(W * PX)]    # 1 = desenhado
L = {n: layer(l, n) for n, l in (('fcu', pcbnew.F_Cu), ('fmask', pcbnew.F_Mask), ('fsilk', pcbnew.F_SilkS),
                                  ('bcu', pcbnew.B_Cu), ('bmask', pcbnew.B_Mask), ('bsilk', pcbnew.B_SilkS))}
# contorno da placa e furos
shape = Image.new('L', (int(W * PX), int(H * PX)), 0)
d = ImageDraw.Draw(shape); d.rounded_rectangle([0, 0, W * PX - 1, H * PX - 1], radius=3 * PX, fill=255)
holes = Image.new('L', shape.size, 0); dh = ImageDraw.Draw(holes)
for fp in b.GetFootprints():
    for p in fp.Pads():
        ds = p.GetDrillSize()
        if ds.x > 0:
            c = p.GetPosition(); r = pcbnew.ToMM(ds.x) / 2 * PX
            cx, cy = (pcbnew.ToMM(c.x) - OX) * PX, (pcbnew.ToMM(c.y) - OY) * PX
            dh.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
for v in b.GetTracks():
    if v.GetClass() == 'PCB_VIA':
        c = v.GetPosition(); r = pcbnew.ToMM(v.GetDrillValue()) / 2 * PX
        cx, cy = (pcbnew.ToMM(c.x) - OX) * PX, (pcbnew.ToMM(c.y) - OY) * PX
        dh.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
inside = np.array(shape) / 255.0; hole = np.array(holes) / 255.0
def compose(cu, mask, silk, mirror):
    img = np.zeros(cu.shape + (4,))
    base = np.array([0.20, 0.42, 0.16])                       # máscara verde sobre FR4
    img[..., :3] = base * (1 - cu[..., None]) + np.array([0.30, 0.58, 0.22]) * cu[..., None]
    pad = np.clip(mask, 0, 1)[..., None]
    img[..., :3] = img[..., :3] * (1 - pad) + np.array([0.86, 0.72, 0.42]) * pad * np.maximum(cu, 0.35)[..., None] + \
                   np.array([0.55, 0.48, 0.30]) * pad * (1 - np.maximum(cu, 0.35))[..., None]
    s = np.clip(silk, 0, 1)[..., None] * (1 - pad)
    img[..., :3] = img[..., :3] * (1 - s) + 0.95 * s
    img[..., :3] *= (1 - hole[..., None] * 0.9)
    img[..., 3] = inside * (1 - hole)
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), 'RGBA')
    return im.transpose(Image.FLIP_LEFT_RIGHT) if mirror else im
top = compose(L['fcu'], L['fmask'], L['fsilk'], False); top.save(os.path.join(RD, 'tex_top.png'))
bot = compose(L['bcu'], L['bmask'], L['bsilk'], True); bot.save(os.path.join(RD, 'tex_bottom.png'))
# imagem 2D lado a lado para documentação
canvas = Image.new('RGB', (top.width * 2 + 3 * 40, top.height + 80), (245, 245, 245))
canvas.paste(top, (40, 40), top); canvas.paste(bot, (top.width + 80, 40), bot)
canvas.save(os.path.join(DOC, 'pcb_2d_frente_verso.png'))
print('texturas ok', top.size)
