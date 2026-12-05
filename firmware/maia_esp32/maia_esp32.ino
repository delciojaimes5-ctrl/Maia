 /*
  Maia — ESP32 a controlar as 3 lâmpadas sozinho (sem Arduino Uno).

  Fluxo:
    1. Pergunta ao servidor (Fly) se há comando:  GET  /api/dispositivo/pendente
    2. Se houver, liga/desliga o relé correspondente.
    3. Diz ao servidor como correu:              POST /api/dispositivo/confirmar

  Bibliotecas (Gestor de Bibliotecas do Arduino IDE):
    - ArduinoJson  (v7, de Benoit Blanchon)
  O resto (WiFi, HTTPClient) já vem com o pacote "esp32" da Espressif.

  Antes de compilar: copia segredos.h.example para segredos.h e preenche.
*/

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

#include "segredos.h"   // WIFI_SSID, WIFI_SENHA, API_BASE, DEVICE_TOKEN, DISPOSITIVO

// ---------------------------------------------------------
// Configuração do hardware
// ---------------------------------------------------------

// GPIOs ligados aos pinos IN1, IN2, IN3 do módulo de relés.
// 25/26/27 funcionam em ESP32 WROOM e WROVER.
const uint8_t PINOS[3] = {25, 26, 27};

// A maioria dos módulos de relé de 3 canais liga com o pino em LOW.
// Se o teu ligar com HIGH, muda para false.
const bool RELE_ACTIVO_BAIXO = true;

// ---------------------------------------------------------
// Configuração da comunicação
// ---------------------------------------------------------

const unsigned long INTERVALO_MS = 2000;      // tempo entre consultas quando a fila está vazia
const unsigned long TIMEOUT_HTTP_MS = 20000;  // o Fly pode demorar a acordar

bool estado[3] = {false, false, false};
unsigned long ultimaConsulta = 0;

// ---------------------------------------------------------
// Relés
// ---------------------------------------------------------

void aplicar(int i, bool ligada) {
  estado[i] = ligada;
  bool nivelAlto = RELE_ACTIVO_BAIXO ? !ligada : ligada;
  digitalWrite(PINOS[i], nivelAlto ? HIGH : LOW);
}

// Executa um comando do tipo LAMP1_ON, LAMP3_OFF, ALL_ON, ALL_OFF.
// Devolve false se o comando não for reconhecido.
bool executar(const String& cmd) {
  if (cmd == "ALL_ON" || cmd == "ALL_OFF") {
    bool ligar = (cmd == "ALL_ON");
    for (int i = 0; i < 3; i++) aplicar(i, ligar);
    return true;
  }

  // LAMPn_ON / LAMPn_OFF
  if (cmd.length() >= 8 && cmd.startsWith("LAMP") && cmd.charAt(5) == '_') {
    int n = cmd.charAt(4) - '1';   // '1'->0, '2'->1, '3'->2
    String acao = cmd.substring(6);

    if (n < 0 || n > 2) return false;

    if (acao == "ON")  { aplicar(n, true);  return true; }
    if (acao == "OFF") { aplicar(n, false); return true; }
  }

  return false;
}

// ---------------------------------------------------------
// WiFi
// ---------------------------------------------------------

void ligarWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;

  Serial.printf("[wifi] a ligar a %s ", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_SENHA);

  unsigned long inicio = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - inicio < 15000) {
    delay(500);
    Serial.print(".");
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("\n[wifi] ligado, IP %s\n", WiFi.localIP().toString().c_str());
  } else {
    Serial.println("\n[wifi] sem ligação, vou tentar de novo.");
  }
}

// ---------------------------------------------------------
// Servidor
// ---------------------------------------------------------

// Pede o próximo comando. Devolve true se recebeu um (preenche id e cmd).
bool pedirComando(long& id, String& cmd) {
  WiFiClientSecure cliente;
  cliente.setInsecure();   // ver nota no fim do ficheiro

  HTTPClient http;
  http.setTimeout(TIMEOUT_HTTP_MS);

  String url = String(API_BASE) + "/api/dispositivo/pendente?dispositivo=" + DISPOSITIVO;

  if (!http.begin(cliente, url)) {
    Serial.println("[http] não consegui abrir a ligação.");
    return false;
  }

  http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);

  int codigo = http.GET();
  bool recebeu = false;

  if (codigo == 200) {
    JsonDocument doc;
    DeserializationError erro = deserializeJson(doc, http.getString());

    if (!erro && doc["id"].is<long>() && doc["comando"].is<const char*>()) {
      id = doc["id"].as<long>();
      cmd = doc["comando"].as<String>();
      recebeu = true;
    } else {
      Serial.println("[http] resposta com formato inesperado.");
    }
  } else if (codigo == 204) {
    // fila vazia, normal
  } else if (codigo == 401) {
    Serial.println("[http] 401: DEVICE_TOKEN diferente do que está no Fly.");
  } else if (codigo == 503) {
    Serial.println("[http] 503: o Fly não tem DEVICE_TOKEN configurado.");
  } else {
    Serial.printf("[http] erro %d\n", codigo);
  }

  http.end();
  return recebeu;
}

// Diz ao servidor se o comando foi executado. Tenta até 3 vezes.
void confirmar(long id, bool ok) {
  for (int tentativa = 1; tentativa <= 3; tentativa++) {
    WiFiClientSecure cliente;
    cliente.setInsecure();

    HTTPClient http;
    http.setTimeout(TIMEOUT_HTTP_MS);

    if (!http.begin(cliente, String(API_BASE) + "/api/dispositivo/confirmar")) {
      delay(500);
      continue;
    }

    http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);
    http.addHeader("Content-Type", "application/json");

    String corpo = String("{\"id\":") + id + ",\"ok\":" + (ok ? "true" : "false") + "}";
    int codigo = http.POST(corpo);
    http.end();

    if (codigo == 200) {
      Serial.printf("[http] comando #%ld confirmado (%s)\n", id, ok ? "executado" : "falhou");
      return;
    }

    Serial.printf("[http] confirmação falhou (%d), tentativa %d/3\n", codigo, tentativa);
    delay(500);
  }
}

// ---------------------------------------------------------
// Arranque e ciclo principal
// ---------------------------------------------------------

void setup() {
  Serial.begin(115200);
  delay(300);

  // Tudo desligado logo no arranque
  for (int i = 0; i < 3; i++) {
    pinMode(PINOS[i], OUTPUT);
    aplicar(i, false);
  }

  Serial.println("\n[maia] ESP32 a arrancar, lâmpadas desligadas.");
  ligarWiFi();
}

void loop() {
  ligarWiFi();

  if (WiFi.status() != WL_CONNECTED) {
    delay(2000);
    return;
  }

  if (millis() - ultimaConsulta < INTERVALO_MS) {
    delay(50);
    return;
  }

  long id = 0;
  String cmd;

  if (pedirComando(id, cmd)) {
    bool ok = executar(cmd);
    Serial.printf("[maia] #%ld %s -> %s\n", id, cmd.c_str(), ok ? "ok" : "comando desconhecido");
    confirmar(id, ok);

    // Pode haver mais comandos na fila: volta a perguntar logo.
    ultimaConsulta = 0;
    return;
  }

  ultimaConsulta = millis();
}

/*
  Nota de segurança: cliente.setInsecure() liga por HTTPS mas não verifica o
  certificado do servidor. Serve para testar. Depois, troca por
  cliente.setCACert(<certificado raiz>) para o DEVICE_TOKEN não poder ser
  apanhado por alguém que se faça passar pelo servidor.
*/
