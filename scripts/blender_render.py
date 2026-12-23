"""Renderização (Blender 3.x, Cycles): blender -b -P blender_render.py -- <cena> <saida.png>"""
import bpy, sys, os, json, math
from mathutils import Matrix, Vector
args = sys.argv[sys.argv.index('--') + 1:]
SCENE, OUTPNG = args[0], args[1]
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
PERF = os.environ.get('VARIANT', 'pcb') == 'perf'; SUF = '_perfurada' if PERF else ''
RD = os.path.join(ROOT, 'docs', 'render'); M3D = os.path.join(ROOT, 'kicad', 'lib', '3d')

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 128
try: sc.cycles.use_denoising = False
except Exception: pass
sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
sc.render.film_transparent = False
sc.view_settings.view_transform = 'Filmic'; sc.view_settings.look = 'Medium High Contrast'
world = bpy.data.worlds.new('w'); sc.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.93, 0.94, 0.96, 1)
world.node_tree.nodes['Background'].inputs[1].default_value = 0.9

def mat(name, rgb, rough=0.5, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal; b.inputs['Alpha'].default_value = alpha
    if alpha < 1: m.blend_method = 'BLEND'
    return m

_matcache = {}
def import_wrl(path):
    """Leitor dos WRL gerados por fc_common.write_wrl (o importador X3D do Blender 3.4 falha no Python 3.11)."""
    import re
    txt = open(path).read()
    objs = []
    for i, blk in enumerate(txt.split('Shape {')[1:]):
        col = tuple(float(v) for v in re.search(r'diffuseColor ([\d.]+) ([\d.]+) ([\d.]+)', blk).groups())
        pts = re.search(r'point \[(.*?)\]', blk, re.S).group(1)
        idx = re.search(r'coordIndex \[(.*?)\]', blk, re.S).group(1)
        P = [tuple(map(float, q.split())) for q in pts.split(',') if q.strip()]
        I = [int(v) for v in idx.split(',') if v.strip()]
        F = [tuple(I[k:k + 3]) for k in range(0, len(I), 4)]
        me = bpy.data.meshes.new('m'); me.from_pydata(P, [], F); me.update()
        for poly in me.polygons: poly.use_smooth = False
        o = bpy.data.objects.new(os.path.basename(path), me); bpy.context.collection.objects.link(o)
        if col not in _matcache:
            metal = 0.8 if col[0] > 0.7 and col[2] > 0.2 and col[0] - col[2] < 0.65 and col != (0.92, 0.92, 0.92) else 0.0
            _matcache[col] = mat('c%d' % len(_matcache), col, 0.35 if metal else 0.5, metal)
        o.data.materials.append(_matcache[col])
        objs.append(o)
    return objs

def import_stl(path, material):
    before = set(bpy.data.objects)
    bpy.ops.import_mesh.stl(filepath=path)
    o = [x for x in bpy.data.objects if x not in before][0]
    o.data.materials.append(material)
    return o

def textured_plane(img, z, flip_u):
    me = bpy.data.meshes.new('tex')
    v = [(0, -90, z), (70, -90, z), (70, 0, z), (0, 0, z)]
    me.from_pydata(v, [], [(0, 1, 2, 3)] if not flip_u else [(3, 2, 1, 0)])
    uv = me.uv_layers.new()
    for li, loop in enumerate(me.loops):
        x, y, _ = v[loop.vertex_index]
        u = x / 70.0
        uv.data[li].uv = ((1 - u) if flip_u else u, (y + 90) / 90.0)
    o = bpy.data.objects.new('tex', me); bpy.context.collection.objects.link(o)
    m = bpy.data.materials.new('tex'); m.use_nodes = True; m.blend_method = 'CLIP'
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(img)
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); nt.links.new(t.outputs['Alpha'], b.inputs['Alpha'])
    b.inputs['Roughness'].default_value = 0.35
    o.data.materials.append(m)
    return o

def build_pcb():
    if PERF:
        objs = [import_stl(os.path.join(RD, 'board_perf.stl'), mat('fenolite', (0.62, 0.45, 0.25), 0.7))]
        objs.append(textured_plane(os.path.join(RD, 'tex_top_perf.png'), 1.612, False))
        objs.append(textured_plane(os.path.join(RD, 'tex_bottom_perf.png'), -0.012, True))
        pl = json.load(open(os.path.join(ROOT, 'kicad_perfurada', 'perf_layout.json')))['placement']
    else:
        objs = [import_stl(os.path.join(RD, 'board.stl'), mat('fr4', (0.15, 0.32, 0.12), 0.6))]
        objs.append(textured_plane(os.path.join(RD, 'tex_top.png'), 1.612, False))
        objs.append(textured_plane(os.path.join(RD, 'tex_bottom.png'), -0.012, True))
        pl = json.load(open(os.path.join(RD, 'placement.json')))
    for f in pl:
        for m in f['models']:
            for o in import_wrl(os.path.join(M3D, m + '.wrl')):
                o.matrix_world = Matrix.Translation((f['x'], -f['y'], 1.6)) @ Matrix.Rotation(math.radians(f['rot']), 4, 'Z') @ Matrix.Scale(2.54, 4) @ o.matrix_world
                objs.append(o)
    return objs

def look(cam_loc, target, lens=50):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.collection.objects.link(cam)
    cam.location = cam_loc; cam.data.lens = lens; cam.data.clip_end = 5000
    d = Vector(target) - Vector(cam_loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam

def lights(center, size):
    for loc, e in (((center[0] + size, center[1] + size * 1.5, center[2] + size * 2), 3.0),
                   ((center[0] - size * 1.5, center[1] + size, center[2] + size), 1.2)):
        l = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); bpy.context.collection.objects.link(l)
        l.data.energy = e; l.data.angle = 0.15
        d = Vector(center) - Vector(loc); l.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

PETG = mat('petg', (0.80, 0.84, 0.88), 0.45)
PETG2 = mat('petg2', (0.25, 0.45, 0.70), 0.45)
V3 = os.environ.get('VARIANT', '') == 'v3'
if V3:
    # versão v3 (carregador 5 V): peças já no referencial do case, geradas por fc_case5v.py
    cols = {'placa': ((0.62, 0.45, 0.25), 0.7, 0), 'carregador': ((0.05, 0.05, 0.06), 0.5, 0), 'borne': ((0.10, 0.30, 0.75), 0.5, 0),
            'c1': ((0.12, 0.18, 0.42), 0.4, 0), 'd1': ((0.08, 0.08, 0.08), 0.5, 0), 'resistores': ((0.85, 0.75, 0.55), 0.5, 0), 'j2': ((0.08, 0.08, 0.08), 0.5, 0),
            'fusivel': ((0.95, 0.42, 0.10), 0.5, 0), 'prensa_cabo': ((0.15, 0.15, 0.16), 0.6, 0), 'hcsr04': ((0.05, 0.20, 0.55), 0.5, 0),
            'esp32_preto': ((0.08, 0.08, 0.08), 0.5, 0), 'esp32_metal': ((0.78, 0.78, 0.80), 0.3, 0.8),
            'esp32_dourado': ((0.85, 0.68, 0.25), 0.3, 0.8), 'esp32_cinza': ((0.25, 0.25, 0.27), 0.5, 0)}
    sc_json = json.load(open(os.path.join(RD, 'v3_scene.json')))
    for k in sc_json['parts']:
        if not os.path.exists(os.path.join(RD, 'v3_' + k + '.stl')): continue
        c, r, m = cols.get(k, ((0.5, 0.5, 0.5), 0.5, 0))
        import_stl(os.path.join(RD, 'v3_' + k + '.stl'), mat(k, c, r, m))
    base = import_stl(os.path.join(RD, 'base_v3.stl'), PETG)
    plug = import_stl(os.path.join(RD, 'tampao_v3.stl'), PETG2)
    lid = import_stl(os.path.join(RD, 'tampa_v3.stl'), PETG)
    if SCENE == 'case_aberto':
        lid.location = (0, 80, 0); lights((0, 15, 45), 140)
        look((-170, 270, 160), (0, 35, 38), 50)
    elif SCENE == 'case_fechado':
        lights((0, 15, 45), 140)
        look((190, 230, -90), (0, 15, 38), 50)
    elif SCENE == 'case_frente':
        lid.hide_render = True; lights((0, 15, 45), 140)
        look((0, 300, 42), (0, 0, 40), 50)
    sc.render.filepath = OUTPNG
    bpy.ops.render.render(write_still=True)
    sys.exit(0)
if SCENE == 'pcb':
    build_pcb(); lights((35, -45, 0), 80)
    look((35 + 70, -45 - 110, 150), (35, -47, 2), 50)
else:
    pcb = build_pcb()
    par = bpy.data.objects.new('pcb', None); bpy.context.collection.objects.link(par)
    T = Matrix(((-1, 0, 0, 35), (0, 0, 1, 4.5), (0, 1, 0, 108), (0, 0, 0, 1)))
    for o in pcb: o.matrix_world = T @ o.matrix_world
    for o in import_wrl(os.path.join(ROOT, 'case', 'HC-SR04.wrl')):
        o.matrix_world = Matrix.Translation((0, 11.5, 9.5)) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Scale(2.54, 4) @ o.matrix_world
    base = import_stl(os.path.join(RD, 'base' + SUF + '.stl'), PETG)
    plug = import_stl(os.path.join(RD, 'tampao' + SUF + '.stl'), PETG2)
    lid = import_stl(os.path.join(RD, 'tampa' + SUF + '.stl'), PETG)
    if SCENE == 'case_aberto':
        lid.location = (0, 75, 0)
        lights((0, 15, 60), 120)
        look((-150, 260, 190), (0, 30, 55), 50)
    elif SCENE == 'case_fechado':
        lights((0, 15, 60), 120)
        look((170 if PERF else -170, 220, -70), (0, 15, 55), 50)
    elif SCENE == 'case_frente':
        lid.hide_render = True
        lights((0, 15, 60), 120)
        look((0, 300, 60), (0, 0, 58), 50)
sc.render.filepath = OUTPNG
bpy.ops.render.render(write_still=True)
