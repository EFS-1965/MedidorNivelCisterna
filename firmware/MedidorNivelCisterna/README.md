# Firmware — Medidor de nível de cisterna

ESP32-C3 SuperMini + HC-SR04. O ESP32 **apenas coleta e envia**; a exibição
(nível em cm/% e gráfico das últimas 24 h) fica no servidor (ver `server/`).

Para economizar energia, a placa dorme (deep sleep) e, no início de
cada **minuto**:

1. acorda e lê a temperatura do chip e a do ar (termistor);
2. mede a distância ao espelho da água (35 disparos), com o WiFi desligado;
3. só liga o WiFi e envia se a distância mudou 5 cm ou mais, ou nos
   minutos múltiplos de **5** (:00, :05, :10…);
4. ao enviar, acerta o relógio interno por NTP;
5. verifica se há firmware novo e volta a dormir.

Nos **2 minutos** após ligar na energia ou reiniciar, a placa fica acordada
e mede sem parar: é a hora de instalar o sensor ou usar a porta USB, que
some enquanto ela dorme. Se a porta não aparecer, desligue e ligue a placa.

A temperatura do chip é só para observação. A do **ar** corrige a velocidade do
som: a placa envia a distância calculada a 20 °C e a temperatura, e o servidor
faz a correção. Com o termistor em curto ou aberto, a placa envia só a
distância, que fica sem correção.

O relógio continua contando durante o sono. Se a rede bloquear o NTP, a placa usa
a hora informada pelo servidor. Logo após ligar, ela envia uma vez fora do
horário para se acertar.

## Pinos

| Sinal | GPIO | Pino no SuperMini |
|---|---|---|
| TRIG | 7 | D7 |
| ECHO | 10 | D10 |
| Termistor (NTC) | 3 | D3 |

Termistor NTC de 10k (B = 3950) em série com um resistor de 10k:

```
3V3 ── 10k ──┬── NTC 10k ── GND
             └── GPIO3 (capacitor de 100 nF ao GND, opcional)
```

Use 3,3 V, nunca 5 V: os pinos do ESP32-C3 não toleram 5 V. Para calibrar,
compare com um termômetro e preencha **Ajuste do termistor** nos parâmetros
do painel.

Vale para as versões **perfurada** e **v3**. A PCB fabricada usa
TRIG = GPIO3 e ECHO = GPIO4 (divisor R1 = 1k / R2 = 2k no ECHO): para
gravar a PCB, altere `TRIG_PIN`/`ECHO_PIN` no `.ino` e mude o termistor
para outro pino analógico (`NTC_PIN`; GPIO0 ou GPIO1).

## Configuração

1. Cadastre o sensor no servidor (gera o token do dispositivo):

   ```bash
   python3 -m backend.app.admin sensor-add cisterna-1 150.0
   ```

   O `150.0` é a altura do sensor acima do fundo da cisterna, em cm.

2. Copie `secrets.h.example` para `secrets.h` e preencha as redes WiFi, a
   senha da página de configuração, a URL do servidor e o token. O `secrets.h` está no `.gitignore` — nunca
   compartilhe nem faça commit dele.

3. Compile e grave:

   ```bash
   arduino-cli compile --fqbn esp32:esp32:nologo_esp32c3_super_mini firmware/MedidorNivelCisterna
   arduino-cli upload --fqbn esp32:esp32:nologo_esp32c3_super_mini -p /dev/ttyACM0 firmware/MedidorNivelCisterna
   ```

   Para HTTPS (produção), compile com
   `--build-property "compiler.cpp.extra_flags=-DUSE_HTTPS"`: o
   certificado raiz ISRG Root X1 vem embutido em `certificates.h` e o
   cliente valida a cadeia do servidor.

## Redes WiFi

A placa guarda até **8 redes na memória interna** e usa a de melhor sinal. Elas
permanecem ao desligar e ao regravar. As de `secrets.h` são copiadas na primeira
partida de cada versão; as já guardadas não são alteradas.

Para cadastrar outra rede sem reprogramar:

1. No local novo, desligue e ligue a placa. Sem rede conhecida, ela cria a rede
   **Cisterna-Config** (senha: `PORTAL_SENHA`, em `secrets.h`).
2. Conecte o celular a ela. Se a página não abrir sozinha, acesse
   `http://192.168.4.1`.
3. Escolha a rede (só 2,4 GHz), digite a senha e salve.

A página fecha após 5 minutos sem uso, e a placa volta ao ciclo normal. Se o
roteador estiver fora do ar quando ela ligar, isso também acontece: ela tenta as
redes salvas de novo nos envios seguintes.

## Atualização pelo WiFi (OTA)

A primeira gravação é por USB, com `-DUSE_HTTPS`. Depois:

1. Altere o código e aumente `FIRMWARE_VERSION` no `.ino`.
2. Execute `firmware/publicar_ota.sh`, que compila e publica no servidor.

A placa descobre a versão nova no envio seguinte (até 5 minutos), baixa por
HTTPS, confere e reinicia. O painel mostra a versão instalada.

- **Reversão automática:** a versão nova só é confirmada depois de enviar uma
  leitura. Se não conseguir em 15 minutos, ou se reiniciar antes disso, a
  placa volta à versão anterior e não tenta aquele número de novo: corrija e
  publique com um número maior.
- **Falta de internet:** se a rede cair logo após a atualização, a versão
  também é revertida. Basta publicá-la com outro número.
- **Troca de WiFi:** não exige atualização; veja "Redes WiFi".
- O `.bin` contém as senhas do WiFi e o token: não o compartilhe.

## Comportamento

- 35 disparos por leitura, a cada 60 ms; usa-se a **média dos 50%
  centrais**, descartando ecos espúrios de paredes, canos ou boia.
- `pulseIn` com timeout de 30 ms (~5,15 m): com menos de 20 ecos válidos
  em 35, não envia nada (e não inventa nível).
- Se o WiFi cair, reconecta no próximo ciclo; leitura sem WiFi é
  descartada (sem fila local nesta versão).
- O ECHO passa pelo divisor 1k/2k (perfurada/v3), então o ESP32 nunca
  vê os 5 V do sensor. Confirme que o divisor está montado antes de ligar.
