#pragma once
// Shared helpers for reTerminal E1002 e-paper displays.
#include <cstdint>
#include <string>

#include <esp_attr.h>

#include "esphome/core/hal.h"

namespace epaper_base {

// Last drawn hash in RTC no-init memory: survives deep sleep, not power loss.
static RTC_NOINIT_ATTR uint32_t rtc_hash;
static RTC_NOINIT_ATTR uint32_t rtc_magic;
static const uint32_t RTC_MAGIC = 0x4F444F52;

inline uint32_t last_hash() { return rtc_magic == RTC_MAGIC ? rtc_hash : 0; }
inline void set_last_hash(uint32_t h) {
  rtc_hash = h;
  rtc_magic = RTC_MAGIC;
}
inline void clear_last_hash() {
  rtc_hash = 0;
  rtc_magic = RTC_MAGIC;
}

// Low battery, with a gap between on and off so the flag cannot flicker and
// cause a refresh each time.
inline bool charge_flag(float volts) {
  static RTC_DATA_ATTR bool low = false;
  if (volts > 2.5f && volts < 3.45f)
    low = true;
  else if (volts > 3.6f)
    low = false;
  return low;
}

// Give the climate sensor a chance to report, but never stay awake for it.
inline bool sensors_done(bool have_climate) { return have_climate || esphome::millis() > 30000; }

// FNV-1a hash that already mixes in the build stamp, so a new firmware
// redraws once.
struct Hash {
  uint32_t h = 2166136261u;
  Hash() {
    static const char build[] = __DATE__ __TIME__;
    for (size_t i = 0; build[i] != '\0'; i++)
      mix(static_cast<uint8_t>(build[i]));
    mix(0);
  }
  void mix(uint8_t b) {
    h ^= b;
    h *= 16777619u;
  }
  void mix_str(const std::string &v) {
    for (char c : v)
      mix(static_cast<uint8_t>(c));
    mix(0);
  }
  void mix_int(int v) {
    for (int i = 0; i < 4; i++)
      mix(static_cast<uint8_t>((v >> (i * 8)) & 0xFF));
  }
  uint32_t value() const { return h == 0 ? 1 : h; }
};

}  // namespace epaper_base

// Interface each display's header must define.
namespace content {
bool parse(const std::string &data);  // store the string from Home Assistant; false = ignore it
bool ready();                         // a good string has arrived this boot
uint32_t hash(bool charge);           // changes when the picture should change
uint32_t sleep_seconds();             // how long to sleep now
}  // namespace content
