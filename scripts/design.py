"""Definição única do projeto (componentes, footprints, redes) usada pelos geradores."""
import uuid
NS = uuid.UUID('6f1c2a3e-8a7b-4c1d-9e2f-0a1b2c3d4e5f')
def uid(*k):
    return str(uuid.uuid5(NS, '/'.join(map(str, k))))

ROOT_UUID = uid('root')
PROJ = 'MedidorNivel'

# ref, lib_id, value, footprint, (x,y) no esquemático, {pino: rede}
COMPONENTS = [
 ('J1', 'Connector:Screw_Terminal_01x02', 'Rede 127/220 VAC',
  'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal', (33.02, 63.5),
  {'1': 'AC_L', '2': 'AC_N'}),
 ('F1', 'Device:Fuse', 'T500mA 250V (TR5)',
  'Fuse:Fuseholder_TR5_Littelfuse_No560_No460', (55.88, 63.5), {'1': 'AC_L', '2': 'AC_L_F'}),
 ('RV1', 'Device:Varistor', '10D471K',
  'Varistor:RV_Disc_D12mm_W4.2mm_P7.5mm', (73.66, 63.5), {'1': 'AC_L_F', '2': 'AC_N'}),
 ('PS1', 'Converter_ACDC:HLK-PM01', 'HLK-PM01 (5V 3W)',
  'Converter_ACDC:Converter_ACDC_HiLink_HLK-PMxx', (104.14, 63.5),
  {'1': 'AC_L_F', '2': 'AC_N', '3': 'GND', '4': '+5V'}),
 ('C1', 'Device:C_Polarized', '100uF 16V',
  'Capacitor_THT:CP_Radial_D6.3mm_P2.50mm', (134.62, 63.5), {'1': '+5V', '2': 'GND'}),
 ('U2', 'MedidorNivel:Mini360', 'Mini360 (MP2307) -> 3,3V',
  'MedidorNivel:Mini360_MP2307', (162.56, 63.5), {'1': '+5V', '2': 'GND', '3': '+3V3', '4': 'GND'}),
 ('C2', 'Device:C_Polarized', '100uF 10V',
  'Capacitor_THT:CP_Radial_D6.3mm_P2.50mm', (189.23, 63.5), {'1': '+3V3', '2': 'GND'}),
 ('C3', 'Device:C', '100nF',
  'Capacitor_SMD:C_0805_2012Metric', (201.93, 63.5), {'1': '+3V3', '2': 'GND'}),
 ('JP1', 'Jumper:SolderJumper_2_Open', 'USB->5V (aberto)',
  'Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm', (231.14, 63.5), {'1': '+5V', '2': '5V_USB'}),
 ('U1', 'MedidorNivel:ESP32-C3_SuperMini', 'ESP32-C3 SuperMini',
  'MedidorNivel:ESP32-C3_SuperMini_TH', (99.06, 134.62),
  {'5V': '5V_USB', 'G': 'GND', '3.3': '+3V3', '3': 'TRIG', '4': 'ECHO'}),
 ('R1', 'Device:R', '1k', 'Resistor_SMD:R_0805_2012Metric', (172.72, 129.54), {'1': 'ECHO_5V', '2': 'ECHO'}),
 ('R2', 'Device:R', '2k', 'Resistor_SMD:R_0805_2012Metric', (185.42, 137.16), {'1': 'ECHO', '2': 'GND'}),
 ('J2', 'Connector_Generic:Conn_01x04', 'HC-SR04',
  'Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical', (226.06, 134.62),
  {'1': '+5V', '2': 'TRIG', '3': 'ECHO_5V', '4': 'GND'}),
 ('H1', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', (40.64, 175.26), {}),
 ('H2', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', (50.8, 175.26), {}),
 ('H3', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', (60.96, 175.26), {}),
 ('H4', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', (71.12, 175.26), {}),
]
POWER_NETS = {'+5V', '+3V3', 'GND'}
# redes que precisam de PWR_FLAG (alimentadas por fonte externa)
FLAGGED = {'AC_L_F': (73.66, 50.8), 'AC_N': (83.82, 50.8), '5V_USB': (246.38, 50.8)}

# ---------------- Variante PLACA PERFURADA 7 x 9 cm (24 x 30 furos, cobre em uma face) ----------------
# v2: fonte WX-DC12003 (12 V, montada em pé) + dois Mini360 (12->5 V para o HC-SR04, 12->3,3 V para o ESP32).
# SMD -> PTH, sem JP1, ESP32 girado (USB para a esquerda), TRIG = GPIO7 e ECHO = GPIO10.
PERF_GRID = dict(cols=24, rows=30, pitch=2.54, x0=5.79, y0=8.17)   # furo A1 em (x0, y0) a partir do canto
def perf_components():
    out = []
    for ref, lib_id, value, fp, pos, nets in COMPONENTS:
        nets = dict(nets)
        if ref == 'JP1':
            continue
        if ref == 'PS1':
            value, fp = 'WX-DC12003 (12V)', 'MedidorNivel:WX-DC12003_Vertical'
            # entrada AC sem polaridade: na perfurada o fusível entra pelo pino marcado N (roteamento numa face só)
            nets = {'1': 'AC_N', '2': 'AC_L_F', '3': 'GND', '4': '+12V'}
        if ref == 'J1':
            nets = {'1': 'AC_N', '2': 'AC_L'}
        if ref == 'F1':
            value, fp = 'T500mA 250V (5x20 vidro)', 'MedidorNivel:Fuseholder_5x20_Painel_P33.02_Pernas'
        if ref == 'RV1':
            value, fp = '14D471K', 'MedidorNivel:RV_Disc_D15.5mm_W6mm_P7.62mm_Inline'
        if ref == 'C1':
            value, nets = '100uF 25V', {'1': '+12V', '2': 'GND'}
        if ref == 'U2':
            nets = {'1': '+12V', '2': 'GND', '3': '+3V3', '4': 'GND'}
        if ref == 'U1':
            nets = {'G': 'GND', '3.3': '+3V3', '7': 'TRIG', '10': 'ECHO'}
        if ref in ('R1', 'R2'):
            fp = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical'
            value = value + ' 1/4W'
        if ref == 'C3':
            fp = 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm'
        if ref.startswith('H'):
            value, fp = 'M2', 'MountingHole:MountingHole_2.2mm_M2'
        out.append((ref, lib_id, value, fp, pos, nets))
        if ref == 'U2':
            out.append(('U3', 'MedidorNivel:Mini360', 'Mini360 (MP2307) -> 5V', 'MedidorNivel:Mini360_MP2307',
                        (231.14, 63.5), {'1': '+12V', '2': 'GND', '3': '+5V', '4': 'GND'}))
    return out
PERF_POWER_NETS = POWER_NETS | {'+12V'}
PERF_FLAGGED = {'AC_L_F': (73.66, 50.8), 'AC_N': (83.82, 50.8)}
