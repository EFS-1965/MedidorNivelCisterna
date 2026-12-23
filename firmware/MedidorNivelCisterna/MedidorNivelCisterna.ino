#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#if defined(USE_HTTPS)
#include <WiFiClientSecure.h>
#endif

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
// O ESP32 apenas coleta e envia: a cada INTERVALO_ENVIO_MS ele mede a
// distancia (mediana de NUM_AMOSTRAS disparos) e faz POST /api/readings
// com o token do dispositivo. A exibicao fica no servidor (server/).
// ---------------------------------------------------------------------------

#include "secrets.h"  // WIFI_SSID, WIFI_PASSWORD, SERVER_URL, DEVICE_TOKEN

#define TRIG_PIN 7
#define ECHO_PIN 10

#define NUM_AMOSTRAS 7           // disparos por leitura; usa-se a mediana
#define TIMEOUT_US 30000UL      // ~5,15 m (faixa maxima do HC-SR04)
#define INTERVALO_ENVIO_MS 300000UL  // 5 min entre envios ao servidor
#define WIFI_TIMEOUT_MS 20000UL  // tempo maximo para conectar ao WiFi
#define HTTP_TIMEOUT_MS 10000UL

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

static float distanciaMedianaCm()
{
    uint32_t amostras[NUM_AMOSTRAS];
    uint8_t validas = 0;
    for (uint8_t i = 0; i < NUM_AMOSTRAS; i++) {
        uint32_t t = pulseMicros();
        if (t > 0) {
            amostras[validas++] = t;
        }
        delay(50);
    }
    if (validas == 0) {
        return -1.0f;
    }
    // Mediana: descarta ecos espurios de paredes/canos, sem usar a media.
    for (uint8_t i = 1; i < validas; i++) {
        uint32_t v = amostras[i];
        uint8_t j = i;
        while (j > 0 && amostras[j - 1] > v) {
            amostras[j] = amostras[j - 1];
            j--;
        }
        amostras[j] = v;
    }
    return (amostras[validas / 2] / 2.0f) * 0.0343f;
}

static bool conectarWifi()
{
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    uint32_t inicio = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - inicio < WIFI_TIMEOUT_MS) {
        delay(500);
        Serial.print('.');
    }
    Serial.println();
    return WiFi.status() == WL_CONNECTED;
}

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
    int codigo = http.POST(body);
    if (codigo == 201) {
        Serial.printf("Leitura enviada ao servidor (HTTP %d): %.1f cm\n", codigo, distanciaCm);
    } else {
        Serial.printf("Falha ao enviar (HTTP %d): %s\n", codigo, http.errorToString(codigo).c_str());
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
    if (!conectarWifi()) {
        Serial.println("WiFi nao conectado; tentando de novo no proximo ciclo.");
    }
}

void loop()
{
    if (WiFi.status() != WL_CONNECTED) {
        conectarWifi();
    }
    float distanciaCm = distanciaMedianaCm();
    if (distanciaCm < 0.0f) {
        Serial.println("Leitura invalida: sem eco (timeout)");
    } else if (WiFi.status() == WL_CONNECTED) {
        enviarLeitura(distanciaCm);
    } else {
        Serial.printf("WiFi offline; leitura de %.1f cm nao enviada\n", distanciaCm);
    }
    delay(INTERVALO_ENVIO_MS);
}
