"""Exporta Gerbers + furação (zip para fabricação), SVGs de documentação e BOM."""
import os, csv, zipfile, sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import COMPONENTS
K = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kicad'))
OUT = os.path.join(K, 'fabricacao'); DOC = os.path.abspath(os.path.join(K, '..', 'docs'))
os.makedirs(OUT, exist_ok=True)
b = pcbnew.LoadBoard(os.path.join(K, 'MedidorNivel.kicad_pcb'))
pc = pcbnew.PLOT_CONTROLLER(b); po = pc.GetPlotOptions()
po.SetOutputDirectory(OUT); po.SetPlotFrameRef(False); po.SetUseGerberProtelExtensions(False)
po.SetCreateGerberJobFile(False); po.SetSubtractMaskFromSilk(True); po.SetUseAuxOrigin(False)
po.SetExcludeEdgeLayer(True); po.SetDrillMarksType(pcbnew.PCB_PLOT_PARAMS.NO_DRILL_SHAPE)
layers = [('F.Cu', pcbnew.F_Cu), ('B.Cu', pcbnew.B_Cu), ('F.Mask', pcbnew.F_Mask), ('B.Mask', pcbnew.B_Mask),
          ('F.Silkscreen', pcbnew.F_SilkS), ('B.Silkscreen', pcbnew.B_SilkS), ('F.Paste', pcbnew.F_Paste),
          ('Edge.Cuts', pcbnew.Edge_Cuts)]
files = []
for name, lid in layers:
    pc.SetLayer(lid); pc.OpenPlotfile(name, pcbnew.PLOT_FORMAT_GERBER, name); pc.PlotLayer()
    files.append(pc.GetPlotFileName())
pc.ClosePlot()
dw = pcbnew.EXCELLON_WRITER(b); dw.SetMapFileFormat(pcbnew.PLOT_FORMAT_PDF)
dw.SetOptions(False, False, b.GetDesignSettings().GetAuxOrigin(), False)
dw.SetFormat(True); dw.CreateDrillandMapFilesSet(OUT, True, False)
files += [os.path.join(OUT, f) for f in os.listdir(OUT) if f.endswith('.drl')]
with zipfile.ZipFile(os.path.join(K, 'MedidorNivel_gerbers.zip'), 'w') as z:
    for f in files: z.write(f, os.path.basename(f))
# SVG para documentação
po.SetOutputDirectory(DOC); po.SetExcludeEdgeLayer(False); po.SetMirror(False)
for name, lset in (('pcb_frente', [pcbnew.F_Cu, pcbnew.F_SilkS, pcbnew.Edge_Cuts]),
                   ('pcb_verso', [pcbnew.B_Cu, pcbnew.B_SilkS, pcbnew.Edge_Cuts])):
    for lid in lset:
        pc.SetLayer(lid); pc.OpenPlotfile(name + '_' + b.GetLayerName(lid).replace('.', '_'), pcbnew.PLOT_FORMAT_SVG, name); pc.PlotLayer()
pc.ClosePlot()
# BOM
DESC = {'J1': 'Borne KF301/MKDS 2 vias passo 5,08 mm', 'F1': 'Porta-fusivel TR5 + fusivel TR5 T500mA 250V',
        'RV1': 'Varistor 10D471K (disco 10 mm)', 'PS1': 'Fonte AC/DC Hi-Link HLK-PM01 5V 600mA',
        'C1': 'Capacitor eletrolitico 100uF 16V 6,3x11 mm', 'C2': 'Capacitor eletrolitico 100uF 10V+ 6,3x11 mm',
        'C3': 'Capacitor ceramico 100nF 0805', 'U2': 'Modulo buck Mini360 (MP2307) ajustado para 3,30 V',
        'JP1': 'Jumper de solda (aberto)', 'U1': 'ESP32-C3 SuperMini + 2 barras de pinos 1x8',
        'R1': 'Resistor 1k 0805', 'R2': 'Resistor 2k 0805 (2k0 E24)', 'J2': 'Barra de pinos macho 1x4 2,54 mm',
        'H1': 'Furo M3 (parafuso M3x6 autoatarraxante/plastico)'}
rows = {}
for ref, lib_id, value, fp, _, _ in COMPONENTS:
    key = (DESC.get(ref, DESC['H1'] if ref.startswith('H') else value), fp)
    rows.setdefault(key, []).append(ref)
with open(os.path.join(DOC, 'BOM.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Qtd', 'Referencias', 'Descricao', 'Footprint'])
    for (d, fp), refs in rows.items():
        w.writerow([len(refs), ' '.join(refs), d, fp])
print('ok', len(files), 'arquivos de fabricacao')
