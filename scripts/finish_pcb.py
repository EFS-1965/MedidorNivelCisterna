"""Classes de rede no .kicad_pro, preenchimento dos planos e DRC."""
import json, os, sys, copy
import pcbnew
PERF = os.environ.get('VARIANT', 'pcb') == 'perf'
K = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kicad_perfurada' if PERF else 'kicad'))
NAME = 'MedidorNivel_perfurada' if PERF else 'MedidorNivel'
pro = os.path.join(K, NAME + '.kicad_pro'); pcb = os.path.join(K, NAME + '.kicad_pcb')
d = json.load(open(pro))
base = [c for c in d['net_settings']['classes'] if c['name'] == 'Default'][0]
def nc(name, clr, w, nets):
    c = copy.deepcopy(base); c.update(name=name, clearance=clr, track_width=w, nets=nets); return c
d['net_settings']['classes'] = [base, nc('Rede_AC', 2.0, 1.0, ['AC_L', 'AC_L_F', 'AC_N']),
                                nc('Potencia', 0.25, 0.8, ['+5V', '+3V3', 'GND', '5V_USB'] if not PERF else ['+12V', '+5V', '+3V3', 'GND'])]
d['meta']['filename'] = NAME + '.kicad_pro'
json.dump(d, open(pro, 'w'), indent=2)
b = pcbnew.LoadBoard(pcb)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
rep = os.path.join(K, 'drc_report.txt')
pcbnew.WriteDRCReport(b, rep, pcbnew.EDA_UNITS_MILLIMETRES, True)
print(open(rep).read())
