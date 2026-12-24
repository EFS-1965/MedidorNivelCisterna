#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <DNSServer.h>
#include <Preferences.h>
#include <esp_sleep.h>
#include <sys/time.h>
#include <time.h>
#include <WiFiUdp.h>
#if defined(USE_HTTPS)
#include <WiFiClientSecure.h>
#include <HTTPUpdate.h>
#include <esp_ota_ops.h>
#endif

// Versao do firmware: aumente a cada publicacao (firmware/publicar_ota.sh).
#define FIRMWARE_VERSION 10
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
//   NTC   -> GPIO3  (D3): 3V3 -- 10k --+-- NTC 10k -- GND, GPIO no meio
//
// O sensor fica na parte alta da cisterna apontando para baixo: mede-se a
// distancia ate a superficie da agua. O servidor converte para nivel usando
// a altura cadastrada para o sensor (ver server/backend/app/admin.py).
//
// Ciclo: acorda do deep sleep a cada ACORDAR_S, le a temperatura do chip
// (ainda frio) e a do ar (termistor), mede a distancia (media dos 50% centrais de NUM_AMOSTRAS
// disparos) e so liga o WiFi para enviar se o nivel mudou MUDANCA_CM ou se ja
// chegou a hora do envio: minutos multiplos de 5 (:00, :05, :10...), pelo
// relogio interno, acertado por NTP a cada envio. Envia com POST /api/readings e o token do
// dispositivo. A exibicao fica no servidor (server/).
//
// Ao ligar na energia (ou reiniciar), fica acordado MANUTENCAO_MS, medindo sem
// parar: serve para instalar o sensor e gravar por USB. Se nenhuma rede salva
// conectar, abre a rede PORTAL_SSID, com uma pagina para cadastrar o WiFi.
// ---------------------------------------------------------------------------

#include "secrets.h"  // REDES_INICIAIS, PORTAL_SENHA, SERVER_URL, DEVICE_TOKEN

#define TRIG_PIN 7
#define ECHO_PIN 10
#define NTC_PIN 3

// Termistor do ar. O servidor corrige a velocidade do som com ele: a distancia
// enviada e sempre calculada a 20 C.
#define NTC_R25 10000.0f         // ohms a 25 C
#define NTC_B 3950.0f
#define NTC_R_SERIE 10000.0f     // resistor entre 3V3 e o GPIO
#define NTC_ALIMENTACAO_MV 3300.0f
#define NTC_AMOSTRAS 64
// Fora desta faixa (cerca de 3 a 100 C): termistor em curto ou aberto.
#define NTC_MIN_MV 200.0f
#define NTC_MAX_MV 2450.0f

#define NUM_AMOSTRAS 35          // disparos por leitura
#define MIN_AMOSTRAS_VALIDAS 20  // menos ecos que isso: leitura descartada
#define INTERVALO_DISPARO_MS 60  // entre disparos (minimo recomendado: 60 ms)
#define TIMEOUT_US 30000UL      // ~5,15 m (faixa maxima do HC-SR04)
#define ACORDAR_S 60             // mede no inicio de cada minuto; divide INTERVALO_ENVIO_S
#define INTERVALO_ENVIO_S 300    // envia em :00, :05, :10... (divide 1 hora)
#define FUSO_S (-3 * 3600)       // horario de Brasilia, so para as mensagens
#define NTP_ESPERA_MS 1000UL     // por servidor
#define MANUTENCAO_MS 120000UL   // acordado apos ligar na energia
#define INTERVALO_MEDICAO_MS 2000UL  // pausa entre medicoes quando acordado
#define MUDANCA_CM 5.0f          // mudanca que antecipa o envio
#define WIFI_TIMEOUT_MS 20000UL  // tempo maximo para conectar ao WiFi
#define WIFI_RAPIDO_MS 8000UL    // idem, no AP ja conhecido (sem varredura)
#define HTTP_TIMEOUT_MS 10000UL
#define MAX_REDES 8              // redes guardadas; a mais antiga da lugar
#define PORTAL_SSID "Cisterna-Config"
#define PORTAL_MS 300000UL       // fecha apos 5 min sem uso
// Apos uma atualizacao, prazo para enviar uma leitura com sucesso. Sem isso,
// a placa volta sozinha a versao anterior.
#define PRAZO_CONFIRMACAO_MS 900000UL  // 15 min

// Define USE_HTTPS ao compilar se o servidor for HTTPS (padrao em producao).
// O certificado raiz da Let's Encrypt (ISRG Root X1) e embutido no firmware
// quando USE_HTTPS esta definido - ver server/docs e abaixo.
#if defined(USE_HTTPS)
#include "certificates.h"
#endif

// Memoria que sobrevive ao deep sleep (zerada ao ligar na energia).
RTC_DATA_ATTR static bool jaTentouEnviar = false;
RTC_DATA_ATTR static bool ultimoEnvioOk = false;
RTC_DATA_ATTR static int64_t ultimaTentativaS = 0;
RTC_DATA_ATTR static float ultimaEnviada = -1.0f;
RTC_DATA_ATTR static int64_t ultimoPeriodo = -1;  // periodo de 5 min ja enviado
RTC_DATA_ATTR static bool apConhecido = false;
RTC_DATA_ATTR static char apSsid[33] = "";
RTC_DATA_ATTR static int32_t apCanal = 0;
RTC_DATA_ATTR static uint8_t apBssid[6] = {0};

static bool acordouDoSono = false;
static float temperaturaChip = NAN;  // so valida ao acordar do deep sleep
static float temperaturaAr = NAN;    // NAN: termistor ausente ou com defeito

// Relogio que continua contando durante o deep sleep (sem data real).
static int64_t agoraS()
{
    struct timeval tv;
    gettimeofday(&tv, nullptr);
    return tv.tv_sec;
}

// Falso ate o primeiro acerto: ao ligar na energia, o relogio parte de 1970.
static bool relogioCerto()
{
    return agoraS() > 1767225600;  // 01/01/2026
}

// Milissegundos ate o proximo multiplo de periodoS do relogio.
static uint32_t msAteProximo(uint32_t periodoS)
{
    struct timeval tv;
    gettimeofday(&tv, nullptr);
    return (periodoS - (uint32_t)(tv.tv_sec % periodoS)) * 1000UL - tv.tv_usec / 1000;
}

static void imprimirHora(const char *origem)
{
    time_t local = agoraS() + FUSO_S;
    struct tm t;
    gmtime_r(&local, &t);
    char texto[24];
    strftime(texto, sizeof(texto), "%d/%m/%Y %H:%M:%S", &t);
    Serial.printf("[HORA] %s (%s)\n", texto, origem);
}

static float lerTemperaturaAr()
{
    uint32_t soma = 0;
    for (uint8_t i = 0; i < NTC_AMOSTRAS; i++) {
        soma += analogReadMilliVolts(NTC_PIN);
        delayMicroseconds(200);
    }
    float mv = (float)soma / NTC_AMOSTRAS;
    if (mv < NTC_MIN_MV || mv > NTC_MAX_MV) {
        Serial.printf("Termistor sem leitura valida (%.0f mV)\n", mv);
        return NAN;
    }
    float r = NTC_R_SERIE * mv / (NTC_ALIMENTACAO_MV - mv);
    float t = 1.0f / (1.0f / 298.15f + logf(r / NTC_R25) / NTC_B) - 273.15f;
    Serial.printf("Temperatura do ar: %.2f C (%.0f mV, %.0f ohms)\n", t, mv, r);
    return t;
}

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

// Redes WiFi na memoria interna (NVS): permanecem ao desligar e ao regravar.
struct Rede {
    String ssid;
    String senha;
};
static Rede redes[MAX_REDES];
static uint8_t numRedes = 0;

static void salvarRedes()
{
    Preferences memoria;
    memoria.begin("redes", false);
    for (uint8_t i = 0; i < numRedes; i++) {
        memoria.putString(("s" + String(i)).c_str(), redes[i].ssid);
        memoria.putString(("p" + String(i)).c_str(), redes[i].senha);
    }
    memoria.putUChar("n", numRedes);
    memoria.end();
}

static int procurarRede(const String &ssid)
{
    for (uint8_t i = 0; i < numRedes; i++) {
        if (redes[i].ssid == ssid) {
            return i;
        }
    }
    return -1;
}

static void guardarRede(const String &ssid, const String &senha)
{
    int i = procurarRede(ssid);
    if (i < 0) {
        if (numRedes == MAX_REDES) {
            for (uint8_t j = 1; j < MAX_REDES; j++) {
                redes[j - 1] = redes[j];
            }
            numRedes--;
        }
        i = numRedes++;
    }
    redes[i].ssid = ssid;
    redes[i].senha = senha;
}

static void carregarRedes()
{
    Preferences memoria;
    memoria.begin("redes", false);
    numRedes = min((int)memoria.getUChar("n", 0), MAX_REDES);
    for (uint8_t i = 0; i < numRedes; i++) {
        redes[i].ssid = memoria.getString(("s" + String(i)).c_str(), "");
        redes[i].senha = memoria.getString(("p" + String(i)).c_str(), "");
    }
    // Uma vez por versao, acrescenta as redes do secrets.h que faltam. As que
    // ja existem ficam como estao: a senha pode ter sido trocada pela pagina.
    bool semear = memoria.getUInt("versao", 0) != FIRMWARE_VERSION;
    memoria.end();
    if (semear) {
        for (const auto &rede : REDES_INICIAIS) {
            if (procurarRede(rede.ssid) < 0) {
                guardarRede(rede.ssid, rede.senha);
            }
        }
        salvarRedes();
        memoria.begin("redes", false);
        memoria.putUInt("versao", FIRMWARE_VERSION);
        memoria.end();
    }
    Serial.printf("[WIFI] %u rede(s) na memoria:", (unsigned)numRedes);
    for (uint8_t i = 0; i < numRedes; i++) {
        Serial.printf(" '%s'", redes[i].ssid.c_str());
    }
    Serial.println();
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

static bool aguardarConexao(uint32_t limiteMs)
{
    uint32_t inicio = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - inicio < limiteMs) {
        delay(100);
    }
    if (WiFi.status() != WL_CONNECTED) {
        return false;
    }
    strlcpy(apSsid, WiFi.SSID().c_str(), sizeof(apSsid));
    apCanal = WiFi.channel();
    memcpy(apBssid, WiFi.BSSID(), sizeof(apBssid));
    apConhecido = true;
    Serial.printf("WiFi conectado a '%s' em %lu ms: %s\n", apSsid,
                  (unsigned long)(millis() - inicio), WiFi.localIP().toString().c_str());
    return true;
}

static bool conectarWifi()
{
    // Atalho: direto no ultimo AP, sem varredura. Se ele mudou de canal ou
    // sumiu, segue para a conexao completa abaixo.
    int conhecida = apConhecido ? procurarRede(apSsid) : -1;
    apConhecido = false;
    if (conhecida >= 0) {
        configurarSta();
        WiFi.setScanMethod(WIFI_FAST_SCAN);
        WiFi.begin(redes[conhecida].ssid.c_str(), redes[conhecida].senha.c_str(),
                   apCanal, apBssid);
        if (aguardarConexao(WIFI_RAPIDO_MS)) {
            return true;
        }
        Serial.println("[WIFI] AP conhecido nao respondeu; varrendo.");
    }

    // Scan previo: so tenta as redes salvas que estiverem visiveis (padrao do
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
    int sinal[MAX_REDES];
    for (uint8_t r = 0; r < numRedes; r++) {
        sinal[r] = INT_MIN;  // nao visivel
        for (int i = 0; i < total; i++) {
            if (WiFi.SSID(i) == redes[r].ssid) {
                sinal[r] = max(sinal[r], (int)WiFi.RSSI(i));
            }
        }
    }
    WiFi.scanDelete();

    // Da mais forte para a mais fraca, uma tentativa por rede em cada ciclo:
    // tentativas repetidas seguidas geram AUTH_EXPIRE em cascata no roteador
    // (visto no SapFlow).
    while (true) {
        int melhor = -1;
        for (uint8_t r = 0; r < numRedes; r++) {
            if (sinal[r] != INT_MIN && (melhor < 0 || sinal[r] > sinal[melhor])) {
                melhor = r;
            }
        }
        if (melhor < 0) {
            Serial.printf("[WIFI] nenhuma rede salva conectou (%d vista(s) no scan)\n", total);
            return false;
        }
        Serial.printf("[WIFI] tentando '%s' (%d dBm)\n", redes[melhor].ssid.c_str(), sinal[melhor]);
        sinal[melhor] = INT_MIN;
        configurarSta();
        desligarWifi();
        WiFi.begin(redes[melhor].ssid.c_str(), redes[melhor].senha.c_str());
        if (aguardarConexao(WIFI_TIMEOUT_MS)) {
            return true;
        }
        Serial.printf("WiFi nao conectou (status %d)\n", (int)WiFi.status());
    }
}

// Nomes de redes vizinhas vao para a pagina: sem escapar, seriam HTML alheio.
static String escaparHtml(const String &texto)
{
    String saida;
    for (size_t i = 0; i < texto.length(); i++) {
        char c = texto[i];
        if (c == '&') saida += "&amp;";
        else if (c == '<') saida += "&lt;";
        else if (c == '>') saida += "&gt;";
        else if (c == '"') saida += "&quot;";
        else saida += c;
    }
    return saida;
}

// Cria a rede PORTAL_SSID com uma pagina para cadastrar o WiFi pelo celular.
// Devolve true se uma rede foi salva.
static bool abrirPortal()
{
    WiFi.mode(WIFI_STA);
    int total = WiFi.scanNetworks(false, false);
    String opcoes;
    for (int i = 0; i < total; i++) {
        if (WiFi.SSID(i).length() > 0) {
            opcoes += "<option value=\"" + escaparHtml(WiFi.SSID(i)) + "\">";
        }
    }
    WiFi.scanDelete();
    String salvas;
    for (uint8_t i = 0; i < numRedes; i++) {
        salvas += "<li>" + escaparHtml(redes[i].ssid) + "</li>";
    }

    WiFi.mode(WIFI_AP);
    if (!WiFi.softAP(PORTAL_SSID, PORTAL_SENHA)) {
        Serial.println("[PORTAL] nao foi possivel criar a rede.");
        WiFi.mode(WIFI_STA);
        return false;
    }
    WiFi.setTxPower(WIFI_POWER_8_5dBm);
    IPAddress ip = WiFi.softAPIP();
    Serial.printf("[PORTAL] rede '%s' aberta: http://%s\n", PORTAL_SSID, ip.toString().c_str());

    DNSServer dns;
    dns.start(53, "*", ip);  // faz o celular abrir a pagina sozinho
    WebServer servidor(80);
    uint32_t ultimoUso = millis();
    bool salvou = false;
    auto pagina = [&](const String &aviso) {
        ultimoUso = millis();
        servidor.send(200, "text/html; charset=utf-8",
            "<!DOCTYPE html><html lang=pt-BR><meta name=viewport content='width=device-width'>"
            "<title>Cisterna</title><style>body{font:18px sans-serif;max-width:26em;margin:1em auto;"
            "padding:0 1em}input,button{font:inherit;width:100%;padding:.6em;margin:.3em 0 1em;"
            "box-sizing:border-box}</style><h1>WiFi da cisterna</h1><p><b>" + aviso + "</b></p>"
            "<form method=post action=/salvar><label>Rede (2,4 GHz)<input name=ssid list=redes "
            "maxlength=32 required autocapitalize=none></label><datalist id=redes>" + opcoes
            + "</datalist><label>Senha<input name=senha type=password maxlength=63></label>"
            "<button>Salvar</button></form><p>Redes salvas:</p><ul>" + salvas + "</ul></html>");
    };
    servidor.on("/", HTTP_GET, [&]() { pagina(""); });
    servidor.on("/salvar", HTTP_POST, [&]() {
        String ssid = servidor.arg("ssid");
        String senha = servidor.arg("senha");
        if (ssid.length() == 0 || ssid.length() > 32) {
            pagina("Informe o nome da rede.");
        } else if (senha.length() != 0 && (senha.length() < 8 || senha.length() > 63)) {
            pagina("A senha deve ter de 8 a 63 caracteres.");
        } else {
            guardarRede(ssid, senha);
            salvarRedes();
            salvou = true;
            pagina("Rede salva. A placa vai se conectar; se falhar, esta pagina volta.");
        }
    });
    servidor.onNotFound([&]() {
        servidor.sendHeader("Location", "http://" + WiFi.softAPIP().toString() + "/");
        servidor.send(302, "text/plain", "");
    });
    servidor.begin();
    while (!salvou && millis() - ultimoUso < PORTAL_MS) {
        dns.processNextRequest();
        servidor.handleClient();
        delay(5);
    }
    delay(1000);  // termina de entregar a resposta
    servidor.stop();
    dns.stop();
    WiFi.softAPdisconnect(true);
    WiFi.mode(WIFI_STA);
    Serial.println(salvou ? "[PORTAL] rede salva." : "[PORTAL] fechado sem uso.");
    return salvou;
}

// Consulta NTP propria: a do core pode atrasar ate 5 s o primeiro pedido, com
// o WiFi ligado a toa.
static bool acertarRelogioNtp()
{
    static const char *const SERVIDORES[] = {"a.st1.ntp.br", "pool.ntp.org", "time.google.com"};
    for (const char *nome : SERVIDORES) {
        IPAddress ip;
        WiFiUDP udp;
        if (!WiFi.hostByName(nome, ip) || !udp.begin(10000 + esp_random() % 50000)) {
            continue;
        }
        uint8_t pacote[48] = {0x23};  // NTP versao 4, cliente
        uint8_t marca[8];             // o servidor devolve: descarta resposta alheia
        esp_fill_random(marca, sizeof(marca));
        memcpy(pacote + 40, marca, sizeof(marca));
        udp.beginPacket(ip, 123);
        udp.write(pacote, sizeof(pacote));
        uint32_t inicio = millis();
        bool enviado = udp.endPacket();
        while (enviado && millis() - inicio < NTP_ESPERA_MS) {
            if (udp.parsePacket() < 48) {
                delay(2);
                continue;
            }
            uint32_t idaVolta = millis() - inicio;
            udp.read(pacote, sizeof(pacote));
            if ((pacote[0] & 7) != 4 || pacote[1] == 0 || pacote[1] > 15
                || memcmp(pacote + 24, marca, sizeof(marca)) != 0) {
                continue;
            }
            uint32_t seg = (uint32_t)pacote[40] << 24 | (uint32_t)pacote[41] << 16
                | (uint32_t)pacote[42] << 8 | pacote[43];
            uint32_t frac = (uint32_t)pacote[44] << 24 | (uint32_t)pacote[45] << 16
                | (uint32_t)pacote[46] << 8 | pacote[47];
            int64_t us = (int64_t)(uint32_t)(seg - 2208988800UL) * 1000000LL
                + (((uint64_t)frac * 1000000ULL) >> 32) + idaVolta * 500LL;
            struct timeval antes;
            gettimeofday(&antes, nullptr);
            if (relogioCerto()) {
                int64_t desvio = us - (antes.tv_sec * 1000000LL + antes.tv_usec);
                Serial.printf("[HORA] desvio do relogio interno: %ld ms\n", (long)(desvio / 1000));
            }
            struct timeval novo = {(time_t)(us / 1000000), (suseconds_t)(us % 1000000)};
            settimeofday(&novo, nullptr);
            imprimirHora(nome);
            return true;
        }
        Serial.printf("[HORA] sem resposta de %s\n", nome);
    }
    return false;
}

// Reserva, se a rede bloquear NTP: cabecalho Date da resposta do servidor
// (precisao de 1 s), sempre em GMT: "Thu, 24 Dec 2026 14:11:42 GMT".
static void acertarRelogioHttp(const String &data)
{
    struct tm t = {};
    if (strptime(data.c_str(), "%a, %d %b %Y %H:%M:%S", &t) == nullptr) {
        return;
    }
    struct timeval novo = {mktime(&t), 0};  // sem TZ definido, mktime usa UTC
    settimeofday(&novo, nullptr);
    imprimirHora("servidor HTTP");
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

static bool enviarLeitura(float distanciaCm, bool acertarHora)
{
    String url = String(SERVER_URL) + "/api/readings";
    String body = "{\"distance_cm\":" + String(distanciaCm, 1);
    if (!isnan(temperaturaChip)) {
        body += ",\"chip_temp_c\":" + String(temperaturaChip, 1);
    }
    if (!isnan(temperaturaAr)) {
        body += ",\"air_temp_c\":" + String(temperaturaAr, 2);
    }
    body += "}";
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
#endif
    const char *cabecalhos[] = {"X-Firmware-Available", "Date"};
    http.collectHeaders(cabecalhos, 2);
    int codigo = http.POST(body);
    if (codigo > 0 && acertarHora) {
        acertarRelogioHttp(http.header("Date"));
    }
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
    return codigo == 201;
}

static void dormir()
{
    if (WiFi.getMode() != WIFI_OFF) {
        WiFi.disconnect(true);
    }
    // Ate o inicio do proximo minuto (sem hora certa, do relogio provisorio).
    uint32_t dormirMs = msAteProximo(ACORDAR_S);
    Serial.printf("Dormindo %lu ms\n", (unsigned long)dormirMs);
    Serial.flush();
    esp_sleep_enable_timer_wakeup((uint64_t)dormirMs * 1000ULL);
    esp_deep_sleep_start();
}

void setup()
{
    acordouDoSono = esp_reset_reason() == ESP_RST_DEEPSLEEP;
    if (acordouDoSono) {
        // Antes de tudo: o chip ainda esta perto da temperatura ambiente.
        temperaturaChip = temperatureRead();
    }
    Serial.begin(115200);
    delay(200);
    pinMode(TRIG_PIN, OUTPUT);
    pinMode(ECHO_PIN, INPUT);
    digitalWrite(TRIG_PIN, LOW);
    Serial.println();
    Serial.println("Medidor de nivel de cisterna (HC-SR04, TRIG=D7, ECHO=D10)");
    Serial.println(MARCA_VERSAO);
    if (acordouDoSono) {
        Serial.printf("Temperatura do chip ao acordar: %.1f C\n", temperaturaChip);
    }
#if defined(USE_HTTPS)
    verificarEstadoOta();
#endif
    carregarRedes();
    if (!acordouDoSono) {
        while (!conectarWifi() && abrirPortal()) {
        }
    }
}

void loop()
{
    // Acordou um pouco antes do minuto: espera, para nao medir duas vezes.
    uint32_t faltaMinutoMs = msAteProximo(ACORDAR_S);
    if (acordouDoSono && faltaMinutoMs < 3000UL) {
        delay(faltaMinutoMs);
    }
    int64_t periodo = agoraS() / INTERVALO_ENVIO_S;
    bool horaCerta = relogioCerto();

    temperaturaAr = lerTemperaturaAr();
    float distanciaCm = distanciaMediaCentralCm();
    bool valida = distanciaCm >= 0.0f;
    if (!valida) {
        Serial.println("Leitura invalida: ecos insuficientes (timeout)");
    }

    // Sem hora certa, conta o intervalo desde a ultima tentativa.
    bool envioVencido = !jaTentouEnviar
        || (horaCerta ? periodo != ultimoPeriodo
                      : agoraS() - ultimaTentativaS >= INTERVALO_ENVIO_S - ACORDAR_S / 2);
    // Envio antecipado: o nivel mudou e uma segunda medicao confirma. Se o
    // ultimo envio falhou, espera o prazo normal, para poupar energia.
    bool mudou = false;
    if (valida && !envioVencido && ultimoEnvioOk
        && fabsf(distanciaCm - ultimaEnviada) >= MUDANCA_CM) {
        float confirmacao = distanciaMediaCentralCm();
        mudou = confirmacao >= 0.0f && fabsf(confirmacao - distanciaCm) < MUDANCA_CM;
    }

    if (valida && (envioVencido || mudou)) {
        jaTentouEnviar = true;
        bool conectado = WiFi.status() == WL_CONNECTED || conectarWifi();
        bool ntpOk = conectado && acertarRelogioNtp();
        // Relogio interno adiantado: espera a hora certa para enviar.
        if (ntpOk && horaCerta && !mudou && agoraS() / INTERVALO_ENVIO_S < periodo) {
            uint32_t faltamMs = msAteProximo(INTERVALO_ENVIO_S);
            if (faltamMs < 30000UL) {
                delay(faltamMs);
            }
        }
        ultimoEnvioOk = conectado && enviarLeitura(distanciaCm, !ntpOk);
        ultimaTentativaS = agoraS();
        // Nunca antes do periodo atendido: sem NTP, o relogio pode ter voltado.
        ultimoPeriodo = max(agoraS() / INTERVALO_ENVIO_S, horaCerta ? periodo : (int64_t)-1);
        if (ultimoEnvioOk) {
            ultimaEnviada = distanciaCm;
        }
#if defined(USE_HTTPS)
        if (ultimoEnvioOk && versaoOferecida > 0) {
            atualizarFirmware(versaoOferecida);  // reinicia se instalar
        }
        versaoOferecida = 0;
#endif
    }

    bool podeDormir = acordouDoSono || millis() >= MANUTENCAO_MS;
#if defined(USE_HTTPS)
    reverterSePrazoVencido();
    // Acordar e um reinicio: dormir antes de confirmar desfaria a atualizacao.
    podeDormir = podeDormir && !aguardandoConfirmacao;
#endif
    if (podeDormir) {
        dormir();
    }
    delay(INTERVALO_MEDICAO_MS);
}
