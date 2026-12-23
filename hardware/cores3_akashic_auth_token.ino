/*
 * cores3_akashic_auth_token.ino
 * M5Stack CoreS3 (ESP32-S3) Non-Blocking Hardware MFA Challenge-Response Token
 * Invariants:
 *   - External I2C strictly on Port A (PORT_A_SDA = 2, PORT_A_SCL = 1, 3.3V logic)
 *   - Internal I2C (AXP2101 / BMI270 on GPIO 12 / 11) untouched
 *   - Zero blocking wait calls in loop(); 921600 baud JSONL challenge-response using esp_random()
 */
#include <Arduino.h>
#include <Wire.h>
#include <esp_system.h>
#include "mbedtls/md.h"

static constexpr int PORT_A_SDA = 2;
static constexpr int PORT_A_SCL = 1;
static constexpr uint32_t BAUD_RATE = 921600;
static constexpr uint32_t HEARTBEAT_MS = 1000;

static const char* DEVICE_KEY = "CORES3_LOCAL_PROVISIONED_KEY_REPLACE_BEFORE_FLASH";
static uint32_t last_hb = 0;
static String rx_line;

static void respond_challenge(const String& challenge) {
  uint8_t out[32];
  uint32_t nonce = esp_random();
  String msg = challenge + ":" + String(nonce, HEX);
  mbedtls_md_context_t ctx;
  mbedtls_md_init(&ctx);
  mbedtls_md_setup(&ctx, mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), 1);
  mbedtls_md_hmac_starts(&ctx, (const unsigned char*)DEVICE_KEY, strlen(DEVICE_KEY));
  mbedtls_md_hmac_update(&ctx, (const unsigned char*)msg.c_str(), msg.length());
  mbedtls_md_hmac_finish(&ctx, out);
  mbedtls_md_free(&ctx);

  Serial.print("{\"type\":\"mfa_response\",\"port_a_locked\":true,\"nonce\":\"");
  Serial.print(nonce, HEX);
  Serial.print("\",\"hmac\":\"");
  for (int i = 0; i < 32; ++i) {
    if (out[i] < 16) Serial.print('0');
    Serial.print(out[i], HEX);
  }
  Serial.println("\"}");
}

void setup() {
  Serial.begin(BAUD_RATE);
  Wire1.begin(PORT_A_SDA, PORT_A_SCL, 400000);
  rx_line.reserve(256);
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      rx_line.trim();
      if (rx_line.startsWith("CHALLENGE:")) {
        respond_challenge(rx_line.substring(10));
      }
      rx_line = "";
    } else if (rx_line.length() < 240) {
      rx_line += c;
    }
  }
  uint32_t now = millis();
  if (now - last_hb >= HEARTBEAT_MS) {
    last_hb = now;
    Serial.println("{\"type\":\"heartbeat\",\"device\":\"cores3_akashic_mfa\",\"sda\":2,\"scl\":1}");
  }
}
