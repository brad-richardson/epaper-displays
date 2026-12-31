# Office door sign

ESPHome sign for the Seeed reTerminal E1002. It shows the office door state from Home Assistant on the 800x480 colour e-paper display, then sleeps to save battery.

It reads `sensor.office_door_status` (attribute `sign`) and `input_boolean.office_door_keep_awake` from Home Assistant. The left half shows the scene picture for the state, the right half shows the headline, label and 8:00-18:00 day strip. It only redraws when the picture would change, because a refresh takes about 20 seconds and flashes. It publishes battery voltage, battery percent, temperature, humidity and Wi-Fi signal, and has a restart button.

## Setup

Copy the secrets file and fill it in:

```
cp secrets.example.yaml secrets.yaml
```

`secrets.yaml` needs `wifi_ssid`, `wifi_password`, `fallback_password` (for the hotspot the display opens when it cannot join Wi-Fi), `office_door_api_key` (a base64 32-byte key) and `office_door_ota_password`. It is git-ignored; keep it private.

## First flash

Flash over USB the first time:

```
~/.local/bin/esphome run office-door.yaml
```

The USB port is the CH340 on UART0, which is also the logger port. Later updates can go over the air once the sign is awake (see keep-awake below).

## Adopting in Home Assistant

After the first boot the sign appears as a discovered ESPHome device. In Home Assistant go to Settings > Devices & services, find Office Door, and add it. When asked for the encryption key, paste the `office_door_api_key` value from `secrets.yaml`.

If the sign has never received a sign value it stays awake so it can be adopted. Once it has received one, it sleeps between checks and only wakes on its timer or a button press.

Install the Home Assistant package (`../homeassistant/README.md`) first, and turn on "Keep door sign awake" while you set things up.

## Managing it from the ESPHome dashboard

The dashboard only needs a small file that points here, plus the secrets above in its own `secrets.yaml`:

```yaml
esphome:
  name: office-door
  friendly_name: Office Door

packages:
  office_door:
    url: https://github.com/brad-richardson/epaper-displays
    ref: main
    files: [esphome/office-door.yaml]
    refresh: 0s
```

Install then always builds the latest commit on `ref`. Use a tag or commit there to hold a version.

## Keep-awake for OTA updates

Turn on `input_boolean.office_door_keep_awake` in Home Assistant to keep the sign awake. While it is on, updates from Home Assistant arrive at once and you can push an OTA update. Turn it off again afterwards so the sign goes back to sleeping.

## Buttons

The three buttons (green on GPIO3, plus GPIO4 and GPIO5) wake the sign from sleep. A press while awake blinks the LED and forces a redraw.

## Battery

Battery voltage is read through GPIO1 with the enable pin on GPIO21, which is turned off before sleeping. Below about 3.45 V the panel shows "Charge me" at the bottom left. Charge over USB.

## Making another display

The hardware lives in `reterminal-e1002.yaml` (the base package) and `epaper_base.h`, so a second display only needs its own pair of files beside them:

1. Copy `office-door.yaml` to `<name>.yaml` and `office_door.h` to `<name>.h`.
2. In `<name>.yaml`, change `esphome.name`/`friendly_name`, point `includes` at `<name>.h` (keep `epaper_base.h` first), and set the `api` encryption key and `ota` password secrets for the new display.
3. Point the substitutions at another entity: `data_entity`, `data_attribute` and `keep_awake_entity`.
4. Adjust the fonts and images in `<name>.yaml` as needed, and keep the draw lambda as `- id: !extend eink_display`.
5. In `<name>.h`, define the four functions in namespace `content`: `parse()` stores the string from Home Assistant (`false` ignores it), `ready()` says a good string has arrived this boot, `hash(charge)` changes when the picture should change, and `sleep_seconds()` says how long to sleep now. Put the parsing, hash and drawing there; everything else is in the base.

## Changing the art

The scenes come from `tools/door_art.py`, which writes both `art/` and the Home Assistant card's pictures:

```
uv run --with pillow python tools/door_art.py
```
