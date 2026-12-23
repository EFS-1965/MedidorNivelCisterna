# Medidor de nível de cisterna (HC-SR04 + ESP32-C3 SuperMini)

Placa alimentada direto pela rede (127/220 VAC), montada na vertical com o sonar voltado para baixo.

![PCB 3D](docs/pcb_3d.png)

## Arquivos

| Pasta / arquivo | Conteúdo |
|---|---|
| `kicad/MedidorNivel.kicad_pro` | Projeto KiCad 6 (abrir este) |
| `kicad/MedidorNivel.kicad_sch` | Esquemático |
| `kicad/MedidorNivel.kicad_pcb` | Placa de 70 × 90 mm, 2 camadas, DRC sem erros (`kicad/drc_report.txt`) |
| `kicad/MedidorNivel_gerbers.zip` | Gerbers + furação para enviar à fábrica (JLCPCB/PCBWay etc.) |
| `kicad/lib/` | Símbolos, footprints e modelos 3D próprios (SuperMini e Mini360 vindos do projeto SapFlow) |
| `case/case_base.stl` | Caixa (imprimir com as costas na mesa) |
| `case/case_tampa.stl` | Tampa (face externa na mesa) |
| `case/case_tampao_usb.stl` | Tampão da janela do USB-C |
| `case/*.step`, `case/montagem.step` | CAD editável e montagem completa |
| `docs/` | Renderizações, PCB 2D, BOM (`BOM.csv`) e STEP da placa montada |
| `scripts/` | Geradores (reproduzem tudo a partir de `design.py`) |
| `firmware/MedidorNivelCisterna/` | Sketch Arduino (ESP32-C3 + HC-SR04): TRIG = GPIO7 (D7), ECHO = GPIO10 (D10) nas versões perfurada/v3; coleta a cada 5 min e envia a distância ao servidor; ver `firmware/MedidorNivelCisterna/README.md` |
| `server/` | Servidor próprio (FastAPI + React + Docker), arquitetura de referência do BombaWeb: recebe as leituras, calcula o nível e exibe nível + gráfico das últimas 24 h. **Não** é parte do BombaWeb; ver `server/README.md` |

## Circuito

- **Rede → J1 (borne N/L) → F1 (fusível TR5 T500mA) → RV1 (varistor 10D471K) → PS1 HLK-PM01** (saída de 5 V, 3 W).
- **5 V** alimenta o **HC-SR04**, que precisa de 5 V (a versão comum não funciona bem com 3,3 V), e a entrada do **Mini360**.
- **Mini360 → 3,3 V** no pino 3V3 do ESP32-C3. **Ajuste o trimpot para 3,30 V antes de colocar o ESP32.**
- **TRIG = GPIO3** (sinal de 3,3 V direto). **ECHO = GPIO4**, passando por um divisor R1 = 1k / R2 = 2k, que leva os 5 V a cerca de 3,3 V. Os pinos de strapping 2/8/9 foram evitados.
- **JP1** (jumper de solda, **aberto**) liga o 5 V da USB ao trilho de 5 V. Feche só para testes de bancada sem rede, com tudo alimentado pela USB.
- Isolamento: todo o cobre de rede fica acima da linha "PERIGO". O plano de GND começa a mais de 8 mm dele. A área sob a antena do ESP32-C3 não tem cobre.

## Montagem

1. Solde os componentes. O ESP32-C3 e o Mini360 vão sobre **barra de pinos macho**, com o plástico espaçador de 2,5 mm. O case foi dimensionado para essa altura, e a janela do USB também aceita o módulo sobre soquete fêmea.
2. Ligue o HC-SR04 ao J2 (5V, TRIG, ECHO, GND) com um cabo curto de 4 vias. Dentro da cisterna, prefira **soldar os fios direto nos pinos do HC-SR04**, porque contatos Dupont oxidam com a umidade. Do lado da placa (J2) pode usar Dupont.
3. Encaixe o HC-SR04 por dentro do case, com os transdutores nos dois furos do fundo. As travas laterais prendem as pontas da placa do sensor. Passe um filete de silicone neutro em volta dos transdutores para vedar.
4. A PCB é presa com 4 parafusos **M3×6 autoatarraxantes**. Nos dois furos de cima (zona de rede), prefira parafusos de nylon.
5. A tampa usa 4 parafusos **M3×12 de cabeça chata**. O cabo de rede entra por um **prensa-cabo PG7 (furo de 12,5 mm)** no topo, logo acima do borne. Deixe uma "barriga" no cabo para a água pingar antes de chegar ao case.
6. Para fixar na parede, use as 4 orelhas, com parafusos de até 4 mm de cabeça chata.

## Impressão (PETG)

- Camada de 0,2 mm, 4 perímetros, 25–30 % de preenchimento, sem suporte.
- Base: costas na mesa (125 × 103 × 32,5 mm). Tampa e tampão: face externa na mesa.
- Os furos dos transdutores têm Ø 16,8 mm (folga para latas de 16 mm). Se o seu HC-SR04 for diferente, ajuste `CAN_DX`, `HOLE_R`, `SR_L` etc. no início de `scripts/fc_case.py` e rode de novo.

## O que conferir antes de fabricar

- **Pinagem do SuperMini.** O footprint é o mesmo do SapFlow: pino 5V no canto do USB e GPIO0 do lado oposto, com o componente virado para cima. Confira com o seu módulo.
- **Medidas do HC-SR04.** O case foi feito para placa de 45 × 20 mm, transdutores de Ø 16 mm e 12 mm de altura, a 26 mm entre centros.
- **ERC.** O KiCad 6 não tem linha de comando para ERC. Abra o esquemático e rode *Inspecionar → ERC* (as redes de alimentação já têm PWR_FLAG).
- **Instalação.** Monte o sensor afastado pelo menos 10–15 cm da parede da cisterna, ou no meio da tampa. O cone do HC-SR04 tem cerca de 15° e pode pegar ecos da parede, de canos ou da boia. A distância mínima de leitura é de cerca de 2–3 cm.

## Versão em placa perfurada (7 × 9 cm, cobre em uma face)

Alternativa para montar à mão, sem mandar fabricar: placa perfurada de fenolite/FR4 com ilhas de cobre individuais, passo 2,54 mm, **24 × 30 furos**.

![Lado do cobre](docs/perfurada_lado_cobre.png)

| Arquivo | Conteúdo |
|---|---|
| `docs/guia_montagem_perfurada.pdf` | **Imprimir em 100 % (tamanho real)**: pág. 1 lado dos componentes, pág. 2 lado do cobre (espelhado) |
| `docs/perfurada_ligacoes.md` | Roteiro: furo de cada pino, pinos a dobrar, ligações por coordenada e ilhas a remover |
| `kicad_perfurada/` | Projeto KiCad (esquemático + "placa" com as ligações em B.Cu sobre a grade, DRC sem erros) |
| `case/*_perfurada.*` | Case ajustado à perfurada |
| `docs/*_perfurada.png`, `docs/MedidorNivel_perfurada_PCB.step` | Renderizações e STEP da placa montada |

**Coordenadas:** coluna A–X (esquerda → direita vista pelo lado dos componentes) + linha 1–30 (de cima para baixo). Ex.: `B10–X10` é uma ligação na linha 10, da coluna B até a X. Toda ligação é uma linha reta ou em L sobre a grade: faça-a com fio nu estanhado (ou fio de resistor cortado) deitado sobre as ilhas, soldando em todas elas. Nenhum jumper é necessário.

**Alimentação da perfurada (v2, 21/12/2026):** fonte isolada **WX-DC12003** (entrada 50–270 VAC, saída **12 V**) no lugar do HLK-PM01, seguida de **dois Mini360** em paralelo na linha de 12 V: **U3 → 5 V** (HC-SR04) e **U2 → 3,3 V** (pino 3V3 do ESP32-C3). C1 = 100 µF **25 V** na linha de 12 V.

- **Confira a tensão da fonte** antes de tudo: meça a saída da WX-DC12003 sem carga (esperado ≈ 12 V; o Mini360 aceita até ~23 V na entrada).
- **Ajuste os trimpots antes de ligar as cargas:** com a placa na rede, **sem** o ESP32 e o sensor, gire o trimpot de U3 até **5,00 V** e o de U2 até **3,30 V**. Os Mini360 costumam vir de fábrica com saída alta, e 12 V no pino 3V3 destrói o ESP32.
- **WX-DC12003 em pé** na borda direita (coluna V, linhas 2–10), com a face dos componentes virada para o centro da placa. As linguetas da fonte não entram nos furos: solde em cada uma uma perna de fio rígido de 0,6–0,8 mm (sobra de terminal de resistor) e encaixe em V2 e V4 (entrada AC, sem polaridade: o neutro vai no pino marcado L e a fase com fusível no marcado N — é o que permite rotear tudo numa face), V9 (+12 V) e V10 (GND), deixando a borda da fonte ~2,5 mm acima da perfurada. Fixe com cola quente. As medidas da fonte foram estimadas pelas fotos (L–N ≈ 5,1 mm, N–VCC ≈ 13,3 mm, VCC–GND ≈ 3 mm, placa ≈ 25 × 19 mm); as pernas absorvem a diferença para a grade. Os pads `+ −` "DC310V" da fonte ficam sem ligação.

**Proteção da rede na perfurada (v2.1, 21/12/2026):** porta-fusível **5×20 de painel** (base laranja ≈ 30 × 9 × 20 mm) com fusível de vidro **T500mA 250 V**, e varistor **14D471K** (disco de 14 mm, pernas de 7,5 mm).

- **Porta-fusível F1:** deitado entre os furos C7 e P7, logo abaixo do borne. As linguetas de solda saem pelas pontas, a ≈ 6 mm de altura, e são curtas demais para dobrar até a placa. Solde uma perna de fio rígido em cada uma até C7 (vem do borne) e P7 (vai para a fonte) e corte o resto da lingueta; a da direita não pode passar de ≈ 2 mm, senão encosta na fonte. Cole a base com cola quente ou epóxi.
- **Varistor RV1:** em pé em J3 (N) e M3 (fase depois do fusível), com as pernas abertas de 7,5 para 7,62 mm e o disco ≈ 3 mm acima da placa. Confira a marcação: **471** serve para 127 e 220 V.
- As medidas das duas peças foram tiradas da foto com a régua; confira antes de soldar.

**Diferenças em relação à PCB:**

- **GPIOs:** TRIG = **GPIO7** (C30) e ECHO = **GPIO10** (F30) (na PCB são GPIO3/GPIO4). Ajuste o firmware.
- O SuperMini fica com o USB-C virado para a **borda esquerda** da placa (colunas A–H, linhas 24–30); no case a janela do USB fica na parede **+X** (à esquerda de quem olha pela tampa). O conector fica ≈ 4 mm para dentro da parede: use cabo com plugue fino (moldura de até ~12 × 7 mm).
- Sem o jumper JP1: o pino 5V do SuperMini (A24) fica livre. Para gravar, desligue a rede e use só a USB.
- R1 (1 k) e R2 (2 k) em pé, 1/4 W; C3 cerâmico disco 100 nF.
- **Pinos a dobrar levemente** (não caem exatamente no passo de 2,54 mm): fileira OUT dos dois Mini360 (≈ 0,8 mm).

**Isolação da rede (obrigatório):** a zona de rede tem forma de "L". Nas colunas A–P ela vai até a linha 7 (porta-fusível), com isolação nas linhas 8–10. Nas colunas Q–X vai até a linha 5, com isolação nas linhas 6–8, e a baixa tensão começa na linha 9 (12 V da fonte isolada). Remova (raspando com estilete ou furando com broca de 3 mm) **todas as ilhas não usadas das linhas 1–10 (colunas A–P) e 1–8 (colunas Q–X)**, marcadas com X vermelho no guia. A menor distância entre furos de rede e de baixa tensão é de 12,7 mm (entre o pino N e o +12 V da fonte). Na rede use ponte de fio de 0,8 mm bem estanhado (ou fio de 0,5 mm²). Depois de soldar, limpe o fluxo e passe verniz isolante (ou cola quente) sobre o lado da rede.

**Furos de fixação:** o case supõe furos Ø 2 mm a 2,5 mm das bordas nos 4 cantos (parafusos M2 × 6 autoatarraxantes). **Meça a sua placa** — há modelos com furo Ø 3 mm ou a 2 mm da borda — e, se for diferente, ajuste `PERF_HOLE_IN` e `PILOT` em `scripts/fc_case.py` e gere de novo. Se a placa não tiver furos, fure-a nos cantos (as ilhas da borda não são usadas).

## Versão v3: perfurada com carregador de celular 5 V (22/12/2026)

A fonte passa a ser um **carregador Samsung adaptado (5 V)**, já montado numa perfurada de 10 × 10 cm com o borne e as trilhas de rede. Os dois Mini360 saem do circuito. Os 5 V vão direto ao HC-SR04 e, passando pelo diodo **D1 (1N4007)**, ao pino 5V do ESP32-C3 SuperMini. O diodo impede que o USB do computador e o carregador alimentem um ao outro. Com a queda de ~0,8 V do D1, o ESP32 recebe ~4,3 V, e o regulador de 3,3 V do próprio SuperMini funciona normalmente.

![Lado dos componentes v3](docs/perfurada5v_lado_componentes.png)

| Arquivo | Conteúdo |
|---|---|
| `docs/guia_montagem_perfurada_5v.pdf` | Imprimir em 100 %: lado dos componentes e lado do cobre |
| `docs/perfurada5v_ligacoes.md` | Furo de cada pino e ligações por coordenada |
| `case/case_base_v3.stl`, `case_tampa_v3.stl`, `case_tampao_usb_v3.stl` | Case v3 (base com as costas na mesa, tampa com a face externa na mesa) |
| `case/montagem_v3.step`, `docs/case_*_v3.png` | Montagem completa e renderizações |

- **Corte da placa:** mantenha as 18 colunas do lado do carregador (corte pelo centro da 19ª coluna). A placa fica com ~54 × 100 mm.
- **Posições do carregador e do borne:** foram medidas pelas fotos (±1 furo). A referência são os fios de saída do carregador, em **M19 (+)** e **J19 (−)**.
- **D1 (1N4007):** vai deitado na coluna B, com o anodo em B17 e a faixa (catodo) em B22. Um 1N5406 também funciona, mas os terminais dele (~1,3 mm) exigem abrir os furos para 1,5 mm.
- **Fusível e varistor:** ficam fora da placa. O porta-fusível 5×20 vai colado nos trilhos do fundo do case, acima da placa, em série com o fio da fase. O varistor vai apertado no borne, junto com os fios da rede.
- **Placa deitada no case:** a placa vai girada 90°. A borda do borne (coluna R do guia) fica para cima, com as entradas de fio do borne viradas para o prensa-cabo do teto. A borda cortada (lado do USB do ESP32) fica para baixo, apoiada no piso.
- **Case v3:** mede 106 × 43 × 82 mm por fora (108 mm de altura com as orelhas).
  - A placa não leva parafusos: ela fica presa entre 5 espaçadores do fundo e 3 pinos da tampa. Um bloco da tampa apoia sobre o carregador, com 1 mm de folga para uma espuma EVA de 2–3 mm colada no topo do carregador.
  - A tampa usa 4 parafusos M3 nas torres externas.
  - O prensa-cabo PG7 fica no teto, logo acima do borne, com ~16 mm livres até o borne para encaixar os fios.
  - O porta-fusível fica colado nos trilhos do fundo, no alto, à direita do prensa-cabo.
  - O USB-C fica virado para baixo, com janela e tampão no piso, a ~2,6 mm da face interna.
  - O HC-SR04 fica no piso, à esquerda (olhando pela tampa), na frente da parte livre da placa.
  - As orelhas de fixação ficam em cima e embaixo (parafuso Ø 4 mm de cabeça chata).
  - Medidas assumidas pelo case: altura do carregador **27 mm** e do borne ~10,5 mm (`CHG_H` e `TERM_H` em `scripts/fc_case5v.py`).
- **Esquema elétrico:** `docs/esquema_eletrico_v3.pdf` (A4 paisagem) e `docs/esquema_eletrico_v3.png`, gerados por `python3 scripts/esquema_v3.py`.
- **Gerar de novo:** `python3 scripts/perf5v_guide.py`, `freecadcmd scripts/fc_case5v.py` e `VARIANT=v3 blender -b -P scripts/blender_render.py -- case_aberto docs/case_aberto_v3.png` (também `case_fechado` e `case_frente`).

## Segurança

Circuito ligado à rede elétrica. Nunca mexa com o case aberto e a rede ligada. Não conecte a USB com a placa energizada pela rede. Use fusível. O conversor AC/DC (HLK-PM01 na PCB, WX-DC12003 na perfurada v2, carregador 5 V na v3) faz o isolamento entre rede e baixa tensão; não encurte as distâncias da placa.

## Regenerar

```bash
python3 scripts/gen_schematic.py && python3 scripts/gen_pcb.py && python3 scripts/finish_pcb.py && python3 scripts/export_pcb.py
```

Os modelos 3D e o case são gerados no FreeCAD (`freecadcmd scripts/fc_models.py`, `fc_pcb_assembly.py`, `fc_case.py`) e as imagens no Blender (`blender -b -P scripts/blender_render.py -- pcb docs/pcb_3d.png`).
Versão perfurada:

```bash
VARIANT=perf python3 scripts/gen_schematic.py && python3 scripts/gen_perf.py && VARIANT=perf python3 scripts/finish_pcb.py && python3 scripts/perf_guide.py && VARIANT=perf python3 scripts/pcb_texture.py
```

e, no FreeCAD/Blender, os mesmos scripts com `VARIANT=perf` (`fc_pcb_assembly.py`, `fc_case.py`, `blender_render.py`).
Atenção: `gen_pcb.py` (e `gen_perf.py`) recria a placa do zero. Se você editar a placa à mão no KiCad, não rode de novo.
