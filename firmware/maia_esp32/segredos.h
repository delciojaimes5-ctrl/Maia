#pragma once

// ---- WiFi: a rede onde está o PC (o ESP32 liga-se a ela) ----
#define WIFI_SSID    "moto g05_7921"
#define WIFI_SENHA   "908377777"

// ---- API ----
#define API_BASE     "https://maia-yl2ska.fly.dev"

// Token do dispositivo (o do Fly NÃO serve aqui).
// É o segredo que o servidor espera em /api/dispositivo/*.
#define DEVICE_TOKEN "MTxmljW5sBuro6iXVno4IbZ2Z6umQOHYuGaxE09NFV0"

#define DISPOSITIVO  "esp32-1"
