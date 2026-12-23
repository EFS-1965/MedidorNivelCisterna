"""Utilitários FreeCAD: exportar STEP e VRML (cores) para o KiCad."""
import FreeCAD as App, Part
V = App.Vector
BLACK = (0.08, 0.08, 0.08); GOLD = (0.85, 0.68, 0.25); SILVER = (0.78, 0.78, 0.80)
GREEN = (0.10, 0.55, 0.25); BLUE = (0.10, 0.30, 0.75); DBLUE = (0.12, 0.18, 0.42)
TAN = (0.75, 0.60, 0.40); PCBG = (0.05, 0.40, 0.15); PCBB = (0.05, 0.20, 0.55); GRAY = (0.25, 0.25, 0.27)
WHITE = (0.92, 0.92, 0.92)

def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))

def cyl(r, z0, z1, x=0, y=0, axis=(0, 0, 1)):
    if axis == (0, 0, 1):
        return Part.makeCylinder(r, z1 - z0, V(x, y, z0))
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0), V(*axis))

def write_wrl(parts, path, unit=2.54):
    """parts: lista (shape, cor). KiCad: 1 unidade VRML = 2,54 mm."""
    out = ['#VRML V2.0 utf8', '']
    for shp, col in parts:
        pts, tris = shp.tessellate(0.03)
        if not tris:
            continue
        out.append('Shape { appearance Appearance { material Material { diffuseColor %.3f %.3f %.3f specularColor 0.2 0.2 0.2 shininess 0.3 } }' % col)
        out.append(' geometry IndexedFaceSet { creaseAngle 0.5 coord Coordinate { point [')
        out.append(','.join('%.4f %.4f %.4f' % (p.x / unit, p.y / unit, p.z / unit) for p in pts))
        out.append('] } coordIndex [')
        out.append(','.join('%d,%d,%d,-1' % t for t in tris))
        out.append('] } }')
    open(path, 'w').write('\n'.join(out) + '\n')

def export(parts, base):
    comp = Part.makeCompound([s for s, c in parts])
    comp.exportStep(base + '.step')
    write_wrl(parts, base + '.wrl')
    return comp
