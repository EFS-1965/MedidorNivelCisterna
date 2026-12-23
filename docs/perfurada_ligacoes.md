# Placa perfurada 7 x 9 cm - roteiro de montagem

Coordenadas: coluna A-X (da esquerda para a direita, vista pelo lado dos componentes) e linha 1-30 (de cima para baixo).
No lado do cobre a ordem das colunas fica invertida (X ... A). Imprima `guia_montagem_perfurada.pdf` em 100 % (escala 1:1).

## 1. Componentes (furos de cada pino)

| Ref | Valor | Pinos (pino: furo) |
|---|---|---|
| C1 | 100uF 25V | 1: W20 (+12V), 2: V20 (GND) |
| C2 | 100uF 10V | 1: C20 (+3V3), 2: B20 (GND) |
| C3 | 100nF | 1: C22 (+3V3), 2: B22 (GND) |
| F1 | T500mA 250V (5x20 vidro) | 1: C7 (AC_L), 2: P7 (AC_L_F) |
| J1 | Rede 127/220 VAC | 1: E2 (AC_N), 2: C2 (AC_L) |
| J2 | HC-SR04 | 1: P27 (+5V), 2: P28 (TRIG), 3: P29 (ECHO_5V), 4: P30 (GND) |
| PS1 | WX-DC12003 (12V) | 1: V2 (AC_N), 2: V4 (AC_L_F), 4: V9 (+12V), 3: V10 (GND) |
| R1 | 1k 1/4W | 1: N29 (ECHO_5V), 2: M29 (ECHO) |
| R2 | 2k 1/4W | 1: K29 (ECHO), 2: K30 (GND) |
| RV1 | 14D471K | 1: M3 (AC_L_F), 2: J3 (AC_N) |
| U1 | ESP32-C3 SuperMini | 0: H24, 1: G24, 2: F24, 3: E24, 3.3: C24 (+3V3), 4: D24, 5: A30, 5V: A24, 6: B30, 7: C30 (TRIG), 8: D30, 9: E30, 10: F30 (ECHO), 20: G30, 21: H30, G: B24 (GND) |
| U2 | Mini360 (MP2307) -> 3,3V | 1: W18 (+12V), 2: W15 (GND), 3: P18 (+3V3), 4: P15 (GND) |
| U3 | Mini360 (MP2307) -> 5V | 1: W25 (+12V), 2: W22 (GND), 3: P25 (+5V), 4: P22 (GND) |

## 2. Pinos fora do passo de 2,54 mm (dobrar levemente)

- U2 pino 3 -> furo P18 (desvio de 0.78 mm)
- U2 pino 4 -> furo P15 (desvio de 0.78 mm)
- U3 pino 3 -> furo P25 (desvio de 0.78 mm)
- U3 pino 4 -> furo P22 (desvio de 0.78 mm)

**Fonte WX-DC12003 (PS1) em pé:** as linguetas da fonte não entram nos furos de 1 mm. Solde em cada lingueta uma perna de fio rígido (0,6-0,8 mm, p. ex. sobra de terminal de resistor) e encaixe as 4 pernas nos furos V2 e V4 (entrada AC, sem polaridade: o neutro vai no pino marcado L e a fase com fusível no marcado N), V9 (+12V) e V10 (GND), com a face dos componentes virada para o centro da placa (coluna U e menores) e a borda da fonte a ~2,5 mm acima da perfurada. Prenda com cola quente. O espaçamento real das linguetas (~5,1 / 13,3 / 3 mm) não é exatamente o da grade: as pernas absorvem a diferença.

**Porta-fusível 5x20 (F1):** a base de painel fica deitada sobre a placa, entre os furos C7 e P7, com o fusível na horizontal. As linguetas de solda saem pelas pontas a ~6 mm de altura e são curtas demais para dobrar até a placa. Solde em cada uma uma perna de fio rígido descendo até o furo **C7** (entrada, do borne) e **P7** (saída) e corte o excesso da lingueta (a da direita não pode passar de ~2 mm, senão encosta na fonte). Cole a base com cola quente ou epóxi. Fusível de vidro **T500mA 250 V** (5x20 mm).

**Varistor (RV1):** disco de 14 mm em pé, pernas abertas de 7,5 para 7,62 mm nos furos **J3** (N) e **M3** (L depois do fusível), com o disco ~3 mm acima da placa.

**Antes de ligar o ESP32 e o sensor:** com a placa energizada e U1/J2 desconectados, ajuste o trimpot de U3 para **5,00 V** (pino OUT+ em P25) e o de U2 para **3,30 V** (OUT+ em P18). Confira 12 V em X9.

## 3. Ligações no lado do cobre (seguir a grade, soldando cada ilha do caminho)

- **AC_L**: C2 -> C7
- **AC_L_F**: P7 -> P4 -> V4
- **AC_L_F**: M3 -> M4 -> P4
- **AC_N**: E2 -> E1 -> V1 -> V2
- **AC_N**: J3 -> J1
- **+12V**: V9 -> X9 -> X25 -> W25
- **+12V**: W18 -> X18
- **+12V**: W20 -> X20
- **GND**: V10 -> V15
- **GND**: P15 -> W15
- **GND**: S15 -> S22
- **GND**: V20 -> V22
- **GND**: W22 -> I22 -> I25
- **GND**: B20 -> B25 -> I25
- **GND**: R22 -> R30 -> K30
- **+3V3**: P18 -> C18 -> C24
- **+5V**: P25 -> P27
- **TRIG**: C30 -> C28 -> P28
- **ECHO**: F30 -> F29 -> M29
- **ECHO_5V**: N29 -> P29

## 4. Isolação da rede

Remover (raspar com estilete ou furar com broca de 3 mm) TODAS as ilhas não usadas das linhas 1 a 10 nas colunas A-P e das linhas 1 a 8 nas colunas Q-X:

A1, B1, C1, D1, W1, X1, A2, B2, D2, F2, G2, H2, I2, K2, L2, M2, N2, O2, P2, Q2, R2, S2, T2, U2, W2, X2, A3, B3, D3, E3, F3, G3, H3, I3, K3, L3, N3, O3, P3, Q3, R3, S3, T3, U3, V3, W3, X3, A4, B4, D4, E4, F4, G4, H4, I4, J4, K4, L4, W4, X4, A5, B5, D5, E5, F5, G5, H5, I5, J5, K5, L5, M5, N5, O5, Q5, R5, S5, T5, U5, V5, W5, X5, A6, B6, D6, E6, F6, G6, H6, I6, J6, K6, L6, M6, N6, O6, Q6, R6, S6, T6, U6, V6, W6, X6, A7, B7, D7, E7, F7, G7, H7, I7, J7, K7, L7, M7, N7, O7, Q7, R7, S7, T7, U7, V7, W7, X7, A8, B8, C8, D8, E8, F8, G8, H8, I8, J8, K8, L8, M8, N8, O8, P8, Q8, R8, S8, T8, U8, V8, W8, X8, A9, B9, C9, D9, E9, F9, G9, H9, I9, J9, K9, L9, M9, N9, O9, P9, A10, B10, C10, D10, E10, F10, G10, H10, I10, J10, K10, L10, M10, N10, O10, P10

Usar fio de pelo menos 0,5 mm² (ou fio nu 0,8 mm bem estanhado) nas ligações AC_L, AC_L_F e AC_N.
