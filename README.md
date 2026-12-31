# epaper-displays

Things to show on a [Seeed reTerminal E1002](https://wiki.seeedstudio.com/getting_started_with_reterminal_e1002/),
a battery-powered 7.3" six-colour e-paper display (800x480, ESP32-S3).

## Office door sign

Shows whether I'm free, busy, focusing or away, and a timeline of the day. A
computer sends its calendar times to Home Assistant, which works out the status
for a dashboard and for the sign.

- [Sync a calendar with Claude](homeassistant/calendar-sync.md)
- [Home Assistant dashboard and webhook](homeassistant/README.md)
- [ESPHome firmware for the sign](esphome/README.md)

To put something else on a display like this, see
[Making another display](esphome/README.md#making-another-display).

## PlatformIO projects

Standalone firmwares in `src/`, built with [PlatformIO](https://platformio.org).

| Build | What it shows |
|---|---|
| `pio run -e dashboard` | Weather dashboard. Copy `src/config.example.h` to `src/config.h` first. [Design](docs/superpowers/specs/2026-06-14-epaper-weather-dashboard-design.md) |
| `pio run -e sandpile` | Animated sandpile fractals. [How it works](docs/sandpile.md) |
| `pio run -e gol` | Conway's Game of Life |

Add `--target upload` to flash over USB. `pio test -e native` runs the weather
dashboard's logic tests on your computer.

The older PlatformIO version of the door sign is at the tag
`archive/platformio-door`.

## License

MIT — see [LICENSE](LICENSE).
