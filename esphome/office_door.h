#pragma once
// Parse the `sign` string and draw one 800x480 frame.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "epaper_base.h"
#include "esphome/core/color.h"
#include "esphome/components/display/display.h"
#include "esphome/components/font/font.h"
#include "esphome/components/image/image.h"

namespace content {

struct Event {
  int start_min;
  int end_min;
  char kind;  // 'b' busy, 'f' focus, 'a' away
};

struct Sign {
  std::string state;
  std::string label;
  int now_minutes = 0;
  int next_check = 1200;
  bool manual = false;
  std::vector<Event> timeline;
  bool valid = false;
};

// "state|label|now|next_check|manual|570-630b,660-750f"
inline bool parse_sign(const std::string &s, Sign &out) {
  out = Sign{};
  std::vector<std::string> f;
  size_t pos = 0;
  while (true) {
    size_t bar = s.find('|', pos);
    if (bar == std::string::npos) {
      f.push_back(s.substr(pos));
      break;
    }
    f.push_back(s.substr(pos, bar - pos));
    pos = bar + 1;
  }
  if (f.size() != 6 || f[0].empty())
    return false;
  out.state = f[0];
  out.label = f[1];
  out.now_minutes = std::atoi(f[2].c_str());
  out.next_check = std::atoi(f[3].c_str());
  if (out.next_check <= 0)
    out.next_check = 1200;
  out.manual = (f[4] == "1");
  if (!f[5].empty()) {
    size_t p = 0;
    while (p <= f[5].size()) {
      size_t comma = f[5].find(',', p);
      std::string tok = f[5].substr(p, comma == std::string::npos ? std::string::npos : comma - p);
      size_t dash = tok.find('-');
      if (dash != std::string::npos && dash + 1 < tok.size()) {
        Event e;
        e.start_min = std::atoi(tok.substr(0, dash).c_str());
        std::string rest = tok.substr(dash + 1);
        e.kind = rest.back();
        e.end_min = std::atoi(rest.c_str());
        out.timeline.push_back(e);
      }
      if (comma == std::string::npos)
        break;
      p = comma + 1;
    }
  }
  out.valid = true;
  return true;
}

static Sign current_sign;
static bool have_sign_flag = false;

inline Sign &current() { return current_sign; }

inline bool parse(const std::string &data) {
  Sign s;
  if (!parse_sign(data, s))
    return false;
  current_sign = s;
  have_sign_flag = true;
  return true;
}

inline bool ready() { return have_sign_flag; }

inline uint32_t hash(bool charge) {
  epaper_base::Hash h;
  h.mix_str(current_sign.state);
  h.mix_str(current_sign.label);
  for (const auto &e : current_sign.timeline) {
    h.mix_int(e.start_min);
    h.mix_int(e.end_min);
    h.mix(static_cast<uint8_t>(e.kind));
  }
  h.mix_int(current_sign.now_minutes >= 480 && current_sign.now_minutes < 1080
                ? current_sign.now_minutes / 60
                : -1);
  h.mix(charge ? 1 : 0);
  return h.value();
}

inline uint32_t sleep_seconds() { return static_cast<uint32_t>(current_sign.next_check); }

inline const char *headline_for(const std::string &state) {
  if (state == "free")
    return "FREE";
  if (state == "focus")
    return "FOCUSING";
  if (state == "busy")
    return "BUSY";
  if (state == "away")
    return "AWAY";
  return "NOT SURE";
}

inline void panel_colors(const std::string &state, esphome::Color &bg, esphome::Color &fg) {
  if (state == "free") {
    bg = esphome::Color(0, 255, 0);
    fg = esphome::Color(255, 255, 255);
  } else if (state == "focus") {
    bg = esphome::Color(255, 255, 0);
    fg = esphome::Color(0, 0, 0);
  } else if (state == "busy") {
    bg = esphome::Color(255, 0, 0);
    fg = esphome::Color(255, 255, 255);
  } else if (state == "away") {
    bg = esphome::Color(0, 0, 255);
    fg = esphome::Color(255, 255, 255);
  } else {
    bg = esphome::Color(255, 255, 255);
    fg = esphome::Color(0, 0, 0);
  }
}

inline esphome::Color segment_color(char kind) {
  if (kind == 'b')
    return esphome::Color(255, 0, 0);
  if (kind == 'f')
    return esphome::Color(255, 255, 0);
  if (kind == 'a')
    return esphome::Color(0, 0, 255);
  return esphome::Color(0, 0, 0);
}

inline void draw_frame(esphome::display::Display &it, const Sign &sign, bool charge,
                       esphome::font::Font *headline, esphome::font::Font *headline_small,
                       esphome::font::Font *label_font, esphome::font::Font *small_font,
                       esphome::image::Image *img_free, esphome::image::Image *img_focus,
                       esphome::image::Image *img_busy, esphome::image::Image *img_away,
                       esphome::image::Image *img_unknown) {
  esphome::Color bg, fg;
  panel_colors(sign.state, bg, fg);
  it.fill(bg);

  esphome::image::Image *img = img_unknown;
  if (sign.state == "free")
    img = img_free;
  else if (sign.state == "focus")
    img = img_focus;
  else if (sign.state == "busy")
    img = img_busy;
  else if (sign.state == "away")
    img = img_away;
  if (img != nullptr)
    it.image(0, 0, img);
  it.filled_rectangle(400, 0, 12, 480, esphome::Color(0, 0, 0));

  const esphome::Color black(0, 0, 0), white(255, 255, 255);
  const int panel_cx = 606;
  const char *head = headline_for(sign.state);
  int x1, y1, w, h;
  it.get_text_bounds(0, 0, head, headline, esphome::display::TextAlign::TOP_LEFT, &x1, &y1, &w, &h);
  it.print(panel_cx, 120, w <= 360 ? headline : headline_small, fg, esphome::display::TextAlign::CENTER, head);

  // Label, with a clock showing the time when it has one ("Free at 2:30").
  const int label_y = 236;
  if (!sign.label.empty()) {
    int lw, lh;
    it.get_text_bounds(0, 0, sign.label.c_str(), label_font, esphome::display::TextAlign::TOP_LEFT, &x1, &y1, &lw, &lh);
    int hour, minute;
    size_t colon = sign.label.find(':');
    bool timed = colon != std::string::npos &&
                 std::sscanf(sign.label.c_str() + sign.label.rfind(' ', colon), "%d:%d", &hour, &minute) == 2;
    const int r = 22, gap = 12;
    int left = panel_cx - (lw + (timed ? 2 * r + gap : 0)) / 2;
    if (timed) {
      int cx = left + r;
      it.filled_circle(cx, label_y, r, fg);
      it.filled_circle(cx, label_y, r - 4, bg);
      auto hand = [&](float turns, float len) {
        float a = turns * 2 * float(M_PI);
        for (float t = 0; t <= len; t += 0.5f)
          it.filled_rectangle(cx + lroundf(t * sinf(a)) - 1, label_y - lroundf(t * cosf(a)) - 1, 4, 4, fg);
      };
      hand((hour % 12 + minute / 60.0f) / 12, 9);
      hand(minute / 60.0f, 14);
      left += 2 * r + gap;
    }
    it.print(left, label_y, label_font, fg, esphome::display::TextAlign::CENTER_LEFT, sign.label.c_str());
  }

  // Today, 8:00 to 18:00.
  const int strip_x = 434, strip_w = 344, strip_y = 340, strip_h = 44;
  auto at = [&](int minute) { return strip_x + (std::clamp(minute, 480, 1080) - 480) * strip_w / 600; };
  it.filled_rectangle(strip_x, strip_y, strip_w, strip_h, white);
  for (char kind : {'f', 'b', 'a'}) {  // busiest last, on top where events overlap
    for (const auto &e : sign.timeline) {
      int x = at(e.start_min), ew = at(e.end_min) - x;
      if (e.kind != kind || ew <= 0)
        continue;
      it.filled_rectangle(x, strip_y, ew, strip_h, segment_color(kind));
      it.filled_rectangle(x - 1, strip_y, 3, strip_h, black);
      it.filled_rectangle(x + ew - 1, strip_y, 3, strip_h, black);
    }
  }
  for (int i = 0; i < 4; i++)
    it.rectangle(strip_x - i, strip_y - i, strip_w + 2 * i, strip_h + 2 * i, black);
  const int hours_y = strip_y + strip_h + 18;
  it.print(strip_x, hours_y, small_font, fg, esphome::display::TextAlign::CENTER_LEFT, "8a");
  it.print(at(600), hours_y, small_font, fg, esphome::display::TextAlign::CENTER, "10a");
  it.print(at(720), hours_y, small_font, fg, esphome::display::TextAlign::CENTER, "12p");
  it.print(at(840), hours_y, small_font, fg, esphome::display::TextAlign::CENTER, "2p");
  it.print(at(960), hours_y, small_font, fg, esphome::display::TextAlign::CENTER, "4p");
  it.print(strip_x + strip_w, hours_y, small_font, fg, esphome::display::TextAlign::CENTER_RIGHT, "6p");
  if (sign.now_minutes >= 480 && sign.now_minutes < 1080) {
    int x = at(sign.now_minutes);
    it.filled_rectangle(x - 2, strip_y, 4, strip_h, black);
    it.filled_triangle(x - 11, strip_y - 20, x + 11, strip_y - 20, x, strip_y - 5, fg);
  }

  char buf[24];
  int h24 = sign.now_minutes / 60;
  int mins = sign.now_minutes % 60;
  int h12 = h24 % 12;
  if (h12 == 0)
    h12 = 12;
  std::snprintf(buf, sizeof(buf), "updated %d:%02d %s", h12, mins, h24 >= 12 ? "pm" : "am");
  it.print(790, 470, small_font, fg, esphome::display::TextAlign::BOTTOM_RIGHT, buf);
  if (charge)
    it.print(422, 470, small_font, fg, esphome::display::TextAlign::BOTTOM_LEFT, "Charge me");
}

}  // namespace content
