#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#if defined(USE_HTTPS)
#include <WiFiClientSecure.h>
#include <HTTPUpdate.h>
#include <Preferences.h>
#include <esp_ota_ops.h>
#endif

// Versao do firmware: aumente a cada publicacao (firmware/publicar_ota.sh).
#define FIRMWARE_VERSION 5
#define TEXTO_(x) #x
#define TEXTO(x) TEXTO_(x)
// O servidor le a versao nesta marca, dentro do proprio binario.
static const char MARCA_VERSAO[] = "MEDIDOR_FW_VERSION=" TEXTO(FIRMWARE_VERSION) ";";

// ---------------------------------------------------------------------------
// Medidor de nivel de cisterna - ESP32-C3 SuperMini + HC-SR04
//
// Pinos (versoes perfurada e v3; a PCB fabrica usa GPIO3/GPIO4 - ver
// docs/perfurada_ligacoes.md e README.md):
//   TRIG  -> GPIO7  (D7)
//   ECHO  -> GPIO10 (D10), atras de divisor 1k/2k (o HC-SR04 sai com 5 V)
//
// O sensor fica na parte alta da cisterna apontando para baixo: mede-se a
// distancia ate a superficie da agua. O servidor converte para nivel usando
// a altura cadastrada para o sensor (ver server/backend/app/admin.py).
//
// O ESP32 apenas coleta e envia: mede a distancia a cada ~4 s (media dos
// 50% centrais de NUM_AMOSTRAS disparos) e faz POST /api/readings com o token do dispositivo
// a cada INTERVALO_ENVIO_MS, ou antes se o nivel mudar MUDANCA_CM. A exibicao fica no servidor (server/).
// ---------------------------------------------------------------------------

#include "secrets.h"  // WIFI_SSID, WIFI_PASSWORD, SERVER_URL, DEVICE_TOKEN

#define TRIG_PIN 7
#define ECHO_PIN 10

#define NUM_AMOSTRAS 35          // disparos por leitura
#define MIN_AMOSTRAS_VALIDAS 20  // menos ecos que isso: leitura descartada
#define INTERVALO_DISPARO_MS 60  // entre disparos (minimo recomendado: 60 ms)
#define TIMEOUT_US 30000UL      // ~5,15 m (faixa maxima do HC-SR04)
#define INTERVALO_ENVIO_MS 300000UL  // 5 min entre envios ao servidor
#define INTERVALO_MEDICAO_MS 2000UL  // pausa entre medicoes
#define MUDANCA_CM 5.0f          // mudanca que antecipa o envio
#define WIFI_TIMEOUT_MS 20000UL  // tempo maximo para conectar ao WiFi
#define HTTP_TIMEOUT_MS 10000UL
// Apos uma atualizacao, prazo para enviar uma leitura com sucesso. Sem isso,
// a placa volta sozinha a versao anterior.
#define PRAZO_CONFIRMACAO_MS 900000UL  // 15 min

// Define USE_HTTPS ao compilar se o servidor for HTTPS (padrao em producao).
// O certificado raiz da Let's Encrypt (ISRG Root X1) e embutido no firmware
// quando USE_HTTPS esta definido - ver server/docs e abaixo.
#if defined(USE_HTTPS)
#include "certificates.h"
#endif

static uint32_t pulseMicros()
{
    digitalWrite(TRIG_PIN, LOW);
    delayMicroseconds(2);
    digitalWrite(TRIG_PIN, HIGH);
    delayMicroseconds(10);
    digitalWrite(TRIG_PIN, LOW);
    return pulseIn(ECHO_PIN, HIGH, TIMEOUT_US);
}

// Media dos 50% centrais: descarta o quarto mais baixo e o mais alto (ecos
// espurios) e tira a media do resto. O HC-SR04 varia em degraus de ~0,43 cm
// (um ciclo de 40 kHz); a media resolve valores entre eles, a mediana nao.
static float distanciaMediaCentralCm()
{
    uint32_t amostras[NUM_AMOSTRAS];
    uint8_t validas = 0;
    for (uint8_t i = 0; i < NUM_AMOSTRAS; i++) {
        uint32_t inicio = millis();
        uint32_t t = pulseMicros();
        if (t > 0) {
            amostras[validas++] = t;
        }
        uint32_t decorrido = millis() - inicio;
        if (decorrido < INTERVALO_DISPARO_MS) {
            delay(INTERVALO_DISPARO_MS - decorrido);
        }
    }
    if (validas < MIN_AMOSTRAS_VALIDAS) {
        return -1.0f;
    }
    for (uint8_t i = 1; i < validas; i++) {
        uint32_t v = amostras[i];
        uint8_t j = i;
        while (j > 0 && amostras[j - 1] > v) {
            amostras[j] = amostras[j - 1];
            j--;
        }
        amostras[j] = v;
    }
    uint8_t corte = validas / 4;
    uint32_t soma = 0;
    for (uint8_t i = corte; i < validas - corte; i++) {
        soma += amostras[i];
    }
    float mediaUs = (float)soma / (validas - 2 * corte);
    float distanciaCm = (mediaUs / 2.0f) * 0.0343f;
    Serial.printf("Medida: %.2f cm (%u ecos em %u)\n", distanciaCm,
                  (unsigned)validas, (unsigned)NUM_AMOSTRAS);
    return distanciaCm;
}

// Configuracao do radio STA — padrao do gateway PhytoFlow (WiFiBestAPGateway.h):
//  - modem sleep desligado (com ele a placa associava e caia em sinal fraco);
//  - sem reconexao automatica do core: quem decide quando/onde conectar e
//    o firmware. Com ela ligada, desconexoes disparavam um connect() do core
//    e o scan seguinte era recusado;
//  - driver varre todos os canais e escolhe o AP de melhor sinal do SSID
//    (so 2,4 GHz: o ESP32-C3 nao opera em 5 GHz).
static void configurarSta()
{
    WiFi.persistent(false);  // antes de mode(): so vale na inicializacao do radio
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false);
    // Na SuperMini, a antena distorce o sinal em potencia maxima: a placa ve o
    // roteador, mas a autenticacao expira (AUTH_EXPIRE).
    WiFi.setTxPower(WIFI_POWER_8_5dBm);
    WiFi.setAutoReconnect(false);
    WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);
    WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);

    static bool eventoRegistrado = false;
    if (!eventoRegistrado) {
        eventoRegistrado = true;
        WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t info) {
            const uint8_t r = info.wifi_sta_disconnected.reason;
            Serial.printf("[WIFI] motivo da desconexao: %u (%s) RSSI=%d\n",
                          (unsigned)r,
                          WiFi.STA.disconnectReasonName((wifi_err_reason_t)r),
                          (int)info.wifi_sta_disconnected.rssi);
        }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
    }
}

static void desligarWifi()
{
    WiFi.disconnect(false);  // desconecta sem apagar a config salva
    delay(300);
}

static bool conectarWifi()
{
    // Scan previo: so tenta conectar se o SSID estiver visivel (padrao do
    // gateway PhytoFlow). A varredura exige o radio livre.
    configurarSta();
    desligarWifi();
    int total = WiFi.scanNetworks(false, false);
    if (total < 0) {
        WiFi.disconnect(false, false, 1000);
        WiFi.scanDelete();
        delay(200);
        total = WiFi.scanNetworks(false, false);
    }
    bool visivel = false;
    for (int i = 0; i < total; i++) {
        if (WiFi.SSID(i) == WIFI_SSID) {
            Serial.printf("[WIFI] '%s' visivel (canal %d, %d dBm)\n",
                          WIFI_SSID, (int)WiFi.channel(i), (int)WiFi.RSSI(i));
            visivel = true;
            break;
        }
    }
    WiFi.scanDelete();
    if (!visivel) {
        Serial.printf("[WIFI] '%s' nao visivel no scan (%d rede(s) vista(s))\n",
                      WIFI_SSID, total);
        return false;
    }

    // Uma tentativa por ciclo: tentativas repetidas seguidas geram
    // AUTH_EXPIRE em cascata no roteador (visto no SapFlow).
    configurarSta();
    desligarWifi();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    uint32_t inicio = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - inicio < WIFI_TIMEOUT_MS) {
        delay(500);
        Serial.print('.');
    }
    Serial.println();
    if (WiFi.status() == WL_CONNECTED) {
        Serial.printf("WiFi conectado: %s\n", WiFi.localIP().toString().c_str());
        return true;
    }
    Serial.printf("WiFi nao conectou (status %d)\n", (int)WiFi.status());
    return false;
}

#if defined(USE_HTTPS)
static bool aguardandoConfirmacao = false;
static uint32_t versaoOferecida = 0;

// Substitui a funcao do core, que aprovaria a versao nova logo ao ligar. Ate
// confirmarFirmware(), qualquer reinicio faz o bootloader voltar a anterior.
extern "C" bool verifyRollbackLater()
{
    return true;
}

static void verificarEstadoOta()
{
    esp_ota_img_states_t estado;
    aguardandoConfirmacao =
        esp_ota_get_state_partition(esp_ota_get_running_partition(), &estado) == ESP_OK
        && estado == ESP_OTA_IMG_PENDING_VERIFY;
    if (aguardandoConfirmacao) {
        Serial.println("[OTA] versao nova em teste; sera confirmada no primeiro envio.");
    }
}

static void confirmarFirmware()
{
    if (aguardandoConfirmacao && esp_ota_mark_app_valid_cancel_rollback() == ESP_OK) {
        aguardandoConfirmacao = false;
        Serial.println("[OTA] versao confirmada.");
    }
}

static void reverterSePrazoVencido()
{
    if (aguardandoConfirmacao && millis() > PRAZO_CONFIRMACAO_MS) {
        Serial.println("[OTA] sem envio no prazo; voltando a versao anterior.");
        Serial.flush();
        esp_ota_mark_app_invalid_rollback_and_reboot();
    }
}

static void atualizarFirmware(uint32_t versao)
{
    if (versao <= FIRMWARE_VERSION) {
        return;
    }
    // Versao ja instalada antes e revertida: nao insiste (evita ciclo sem fim).
    Preferences memoria;
    memoria.begin("ota", false);
    if (memoria.getUInt("tentada", 0) == versao) {
        Serial.printf("[OTA] versao %u ja falhou nesta placa; ignorada.\n", (unsigned)versao);
        memoria.end();
        return;
    }
    Serial.printf("[OTA] baixando a versao %u...\n", (unsigned)versao);
    WiFiClientSecure cliente;
    cliente.setCACert(ISRG_ROOT_X1_PEM);
    HTTPUpdate atualizador(HTTP_TIMEOUT_MS);
    atualizador.rebootOnUpdate(false);
    String url = String(SERVER_URL) + "/api/firmware/" + String(versao);
    t_httpUpdate_return resultado = atualizador.update(
        cliente, url, String(FIRMWARE_VERSION), [](HTTPClient *http) {
            http->addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);
        });
    if (resultado == HTTP_UPDATE_OK) {
        memoria.putUInt("tentada", versao);
        memoria.end();
        Serial.println("[OTA] gravada; reiniciando.");
        Serial.flush();
        ESP.restart();
    }
    memoria.end();
    Serial.printf("[OTA] falhou (%d): %s\n", atualizador.getLastError(),
                  atualizador.getLastErrorString().c_str());
}
#endif

static void enviarLeitura(float distanciaCm)
{
    String url = String(SERVER_URL) + "/api/readings";
    String body = "{\"distance_cm\":" + String(distanciaCm, 1) + "}";
#if defined(USE_HTTPS)
    WiFiClientSecure cliente;
    cliente.setCACert(ISRG_ROOT_X1_PEM);
    HTTPClient http;
    http.begin(cliente, url);
#else
    WiFiClient cliente;
    HTTPClient http;
    http.begin(cliente, url);
#endif
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);
#if defined(USE_HTTPS)
    http.addHeader("X-Firmware-Version", String(FIRMWARE_VERSION));
    const char *cabecalhos[] = {"X-Firmware-Available"};
    http.collectHeaders(cabecalhos, 1);
#endif
    int codigo = http.POST(body);
    if (codigo == 201) {
#if defined(USE_HTTPS)
        confirmarFirmware();
        versaoOferecida = (uint32_t)http.header("X-Firmware-Available").toInt();
#endif
        Serial.printf("Leitura enviada ao servidor (HTTP %d): %.1f cm\n", codigo, distanciaCm);
    } else {
        // Codigo negativo: erro do cliente HTTP; positivo: resposta do servidor.
        String detalhe = codigo < 0 ? http.errorToString(codigo) : http.getString();
        Serial.printf("Falha ao enviar (HTTP %d): %s\n", codigo, detalhe.c_str());
    }
    http.end();
}

void setup()
{
    Serial.begin(115200);
    delay(200);
    pinMode(TRIG_PIN, OUTPUT);
    pinMode(ECHO_PIN, INPUT);
    digitalWrite(TRIG_PIN, LOW);
    Serial.println();
    Serial.println("Medidor de nivel de cisterna (HC-SR04, TRIG=D7, ECHO=D10)");
    Serial.println(MARCA_VERSAO);
#if defined(USE_HTTPS)
    verificarEstadoOta();
#endif
    // A conexao WiFi fica no loop(): uma tentativa por ciclo.
}

void loop()
{
    static bool primeiroCiclo = true;
    static uint32_t ultimoCiclo = 0;
    static float anterior = -1.0f;       // medicao anterior (-1 = invalida)
    static float ultimaEnviada = -1.0f;

    float distanciaCm = distanciaMediaCentralCm();
    bool valida = distanciaCm >= 0.0f;
    bool cicloVencido = primeiroCiclo || millis() - ultimoCiclo >= INTERVALO_ENVIO_MS;
    // Envio antecipado: o nivel mudou e a medicao seguinte confirmou.
    bool mudou = valida && anterior >= 0.0f && ultimaEnviada >= 0.0f
                 && fabsf(distanciaCm - ultimaEnviada) >= MUDANCA_CM
                 && fabsf(distanciaCm - anterior) < MUDANCA_CM;

    if (!valida && (cicloVencido || anterior >= 0.0f)) {
        Serial.println("Leitura invalida: ecos insuficientes (timeout)");
    }
    anterior = distanciaCm;

    if (cicloVencido) {
        primeiroCiclo = false;
        ultimoCiclo = millis();
        if (WiFi.status() != WL_CONNECTED) {
            conectarWifi();  // uma tentativa por ciclo
        }
    }
    if (valida && (cicloVencido || mudou)) {
        if (WiFi.status() == WL_CONNECTED) {
            enviarLeitura(distanciaCm);
            ultimaEnviada = distanciaCm;
        } else if (cicloVencido) {
            Serial.printf("WiFi offline; leitura de %.1f cm nao enviada\n", distanciaCm);
        }
    }
#if defined(USE_HTTPS)
    reverterSePrazoVencido();
    // So nos envios de ciclo, para uma falha nao repetir a cada mudanca.
    if (cicloVencido && versaoOferecida > 0) {
        uint32_t versao = versaoOferecida;
        versaoOferecida = 0;
        atualizarFirmware(versao);
    }
#endif
    delay(INTERVALO_MEDICAO_MS);
}
