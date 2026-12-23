# Placa perfurada v3 - carregador Samsung 5 V

Coordenadas pelo **lado dos componentes**: colunas **A-R** (A = nova borda cortada, R = lado do borne) e linhas **1-34** (1 = linha da trilha de rede de cima). No lado do cobre a ordem das colunas fica invertida. Imprima `guia_montagem_perfurada_5v.pdf` em 100 %.

## 0. Corte da placa

Pelo lado do cobre, conte as colunas a partir da borda onde estão as trilhas de rede (borda do borne). Mantenha **18 colunas** e corte pelo centro da **19ª coluna** de furos (riscar com estilete dos dois lados e quebrar). A placa fica com ~53 x 100 mm. A saída **+** do carregador fica na 6ª coluna e a **-** na 9ª, contando a partir da borda do borne, na linha 19: são os furos **M19 (+)** e **J19 (-)** deste guia.

## 1. Componentes

| Ref | Valor | Pinos (pino: furo) |
|---|---|---|
| U1 | ESP32-C3 SuperMini (USB para a esquerda) | 5V: B23 (5V_ESP), G: C23 (GND), 3.3: D23, 4: E23, 3: F23, 2: G23, 1: H23, 0: I23, 5: B29, 6: C29, 7: D29 (TRIG), 8: E29, 9: F29, 10: G29 (ECHO), 20: H29, 21: I29 |
| D1 | 1N4007 deitado na coluna B - faixa (catodo) do lado de B22 | A: B17 (+5V), K: B22 (5V_ESP) |
| C1 | 100uF 16-25V eletrolitico | +: E18 (+5V), -: F18 (GND) |
| R1 | 1k 1/4W em pe | 1: E31 (ECHO_5V), 2: E30 (ECHO) |
| R2 | 2,2k 1/4W em pe | 1: G30 (ECHO), 2: G31 (GND) |
| J2 | Barra 4 pinos -> cabo do HC-SR04 | 1 VCC: C32 (+5V), 2 TRIG: D32 (TRIG), 3 ECHO: E32 (ECHO_5V), 4 GND: F32 (GND) |

## 2. Ligações no lado do cobre

- **+5V**: M19 -> M17 -> A17 -> A31 -> C31 -> C32
- **+5V**: E17 -> E18
- **5V_ESP**: B22 -> B23
- **GND**: J19 -> J21 -> C21 -> C23
- **GND**: F21 -> F18
- **GND**: J21 -> K21 -> K32 -> F32
- **GND**: G32 -> G31
- **TRIG**: D29 -> D32
- **ECHO**: G29 -> G30 -> E30
- **ECHO_5V**: E31 -> E32

Menor distância entre a rede e a baixa tensão: **15 mm**.
