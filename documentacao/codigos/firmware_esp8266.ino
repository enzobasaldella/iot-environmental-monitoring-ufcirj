#include <ESP8266WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>

// NodeMCU 1.0 (ESP-12E Module), DHT11 no pino D4.
const char* ssid = "NOME_DO_SEU_WIFI";
const char* password = "SENHA_DO_SEU_WIFI";
const char* mqtt_server = "broker.hivemq.com";
const uint16_t mqtt_port = 1883;
const char* topic_sensores = "grupo_microcontroladores_2026.1/sensores";

#define DHTPIN D4
#define DHTTYPE DHT11

DHT dht(DHTPIN, DHTTYPE);
WiFiClient espClient;
PubSubClient client(espClient);

const unsigned long INTERVALO_LEITURA = 5000;
const unsigned long INTERVALO_WIFI = 15000;
const unsigned long INTERVALO_MQTT = 5000;
const unsigned long RENOVAR_WIFI_APOS_FALHA_MQTT = 120000;
const unsigned long INTERVALO_DIAGNOSTICO = 60000;
unsigned long ultimaLeitura = 0;
unsigned long ultimaTentativaWiFi = 0;
unsigned long ultimaTentativaMQTT = 0;
unsigned long ultimoDiagnostico = 0;
unsigned long inicioFalhaMQTT = 0;
bool tinhaWiFi = false;
bool emFalhaMQTT = false;
char clientId[32];

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\nFirmware: reconexao-20261127");
  Serial.print("Motivo da inicializacao: ");
  Serial.println(ESP.getResetReason());
  snprintf(clientId, sizeof(clientId), "ESP8266-DHT11-%06X", ESP.getChipId());
  Serial.print("sensor_id: ");
  Serial.println(clientId);
  dht.begin();
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(ssid, password);
  ultimaTentativaWiFi = millis();
  client.setServer(mqtt_server, mqtt_port);
  client.setKeepAlive(30);
  client.setSocketTimeout(3);
  Serial.println("Conectando ao Wi-Fi...");
}

void loop() {
  const unsigned long agora = millis();

  if (agora - ultimoDiagnostico >= INTERVALO_DIAGNOSTICO) {
    ultimoDiagnostico = agora;
    Serial.printf("Diagnostico: uptime=%lus wifi=%d mqtt=%d rssi=%d heap=%u\n",
                  agora / 1000, (int)WiFi.status(), client.connected(),
                  WiFi.RSSI(), ESP.getFreeHeap());
  }

  // A rede Wi-Fi e reavaliada em todas as passagens do laco.
  if (WiFi.status() != WL_CONNECTED) {
    if (tinhaWiFi) {
      Serial.println("Wi-Fi desconectou; aguardando reconexao.");
      client.disconnect();
      tinhaWiFi = false;
    }
    emFalhaMQTT = false;
    if (agora - ultimaTentativaWiFi >= INTERVALO_WIFI) {
      ultimaTentativaWiFi = agora;
      Serial.println("Nova tentativa de conexao Wi-Fi.");
      WiFi.reconnect();
    }
    delay(10);
    return;
  }

  if (!tinhaWiFi) {
    tinhaWiFi = true;
    ultimaTentativaMQTT = agora - INTERVALO_MQTT;
    Serial.print("Wi-Fi conectado. IP: ");
    Serial.println(WiFi.localIP());
  }

  // Uma tentativa MQTT por intervalo: nao bloqueia a verificacao do Wi-Fi.
  if (!client.connected()) {
    if (!emFalhaMQTT) {
      emFalhaMQTT = true;
      inicioFalhaMQTT = agora;
    }
    if (agora - inicioFalhaMQTT >= RENOVAR_WIFI_APOS_FALHA_MQTT) {
      Serial.println("MQTT indisponivel por 2min; renovando a conexao Wi-Fi.");
      client.disconnect();
      WiFi.reconnect();
      ultimaTentativaWiFi = agora;
      inicioFalhaMQTT = agora;
      delay(10);
      return;
    }
    if (agora - ultimaTentativaMQTT >= INTERVALO_MQTT) {
      ultimaTentativaMQTT = agora;
      Serial.print("Conectando ao MQTT... ");
      if (client.connect(clientId)) {
        emFalhaMQTT = false;
        Serial.println("conectado");
      } else {
        Serial.printf("falhou, codigo=%d wifi=%d\n", client.state(), (int)WiFi.status());
      }
    }
    delay(10);
    return;
  }

  emFalhaMQTT = false;
  if (!client.loop()) {
    delay(10);
    return;
  }
  if (agora - ultimaLeitura < INTERVALO_LEITURA) {
    delay(10);
    return;
  }
  ultimaLeitura = agora;

  const float temperatura = dht.readTemperature();
  const float umidade = dht.readHumidity();
  if (isnan(temperatura) || isnan(umidade)) {
    Serial.println("Erro ao ler o DHT11.");
    return;
  }
  char mensagem[128];
  snprintf(mensagem, sizeof(mensagem),
           "{\"sensor_id\":\"%s\",\"temperatura\":%.2f,\"umidade\":%.2f}",
           clientId, temperatura, umidade);
  if (client.publish(topic_sensores, mensagem)) {
    Serial.print("Publicado: ");
    Serial.println(mensagem);
  } else {
    Serial.println("Falha ao publicar no MQTT; refazendo a conexao.");
    client.disconnect();
  }
}
