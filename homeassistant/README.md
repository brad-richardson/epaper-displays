# Home Assistant setup for the door sign

A computer on the LAN pushes the calendar to HA. HA stores it in
`sensor.office_door_schedule`. `sensor.office_door_status` turns it into
`free`, `focus`, `busy`, `away` or `unknown`, with `until`, `label`,
`next_check`, `timeline`, `now`, `manual` and `sign` attributes. The
dashboard card and the sign read that sensor.

## Install

1. Copy `custom_templates/` to `<config>/custom_templates/`. Copy
   `packages/` to `<config>/packages/`. Copy `dashboards/` to
   `<config>/dashboards/`. Copy `www/office-door/` to
   `<config>/www/office-door/`. Files under `www/` need an HA restart the
   first time, so HA serves them.
2. Make sure `configuration.yaml` loads packages:

   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```

3. Change the three webhook ids in `packages/office_door.yaml`. They are
   `office-door-schedule-CHANGE-ME`, `office-door-set-CHANGE-ME` and
   `office-door-button-CHANGE-ME`. Use something long and random.
4. Restart HA.

Only the old PlatformIO `door` firmware needs a long-lived access token.

## Pushing the calendar

To have Claude do this, use the prompt in [calendar-sync.md](calendar-sync.md).

POST JSON to the schedule webhook, from the LAN only:

```bash
curl -X POST http://HA:8123/api/webhook/office-door-schedule-CHANGE-ME \
     -H 'Content-Type: application/json' \
     -d '{"through":"2027-01-07T00:00:00-05:00","events":[{"start":"2026-12-31T13:30:00-05:00","end":"2026-12-31T14:30:00-05:00","kind":"busy"}]}'
```

Each push replaces the whole schedule. `events: []` is valid and means
free. `kind` is `busy`, `focus` or `away`. A missing or unknown `kind`
means `busy`. Titles are never sent. Extra keys are dropped.

`through` is optional. It says how far ahead the push covers. Without it,
HA uses the end of the day it received the push.

If the body has no `events` list, HA ignores the whole push. HA also
ignores the whole push if any event has an unparseable `start` or `end`,
if any `end` is not after its `start`, or if `through` is unparseable.
The previous schedule stays.

HA answers 200 even for an ignored push. Check the card's "synced" time
to confirm a push landed.

## Override and buttons

Set an override from the LAN:

```bash
curl -X POST http://HA:8123/api/webhook/office-door-set-CHANGE-ME \
     -H 'Content-Type: application/json' -d '{"state":"busy","minutes":30}'
curl -X POST http://HA:8123/api/webhook/office-door-set-CHANGE-ME \
     -H 'Content-Type: application/json' -d '{"state":"auto"}'
```

`state` is `auto`, `free`, `focus`, `busy` or `away`. `minutes` is
optional. Without it, the override holds until you send `auto`. In HA,
the same thing is `script.office_door_set`, with `state` and optional
`minutes`.

The focus toggle sets `focus` when no event or override is active. The
"Keep door sign awake" switch keeps the sign from sleeping.

Any button on the ESPHome sign (`../esphome`) wakes it and checks right
away. Otherwise it sleeps and checks every 15 minutes from 8:00 to 18:00,
hourly outside that, and whenever a meeting starts or ends. Change those
numbers near the end of `custom_templates/office_door.jinja`.

The button webhook is for the old PlatformIO `door` firmware: middle
toggles focus, left clears the override and the focus toggle.

## Tests

`uv run --with jinja2 python homeassistant/test_office_door_template.py`
runs the macro under plain Jinja with HA's helpers mocked. It checks the
logic, not HA itself.
