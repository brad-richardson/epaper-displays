# Syncing a work calendar with Claude

Claude reads the calendar through its calendar MCP, then sends the times to
Home Assistant with a normal HTTP request. Home Assistant stores the schedule,
so the laptop can sleep between syncs.

## Setup

The laptop must be on the home network. The webhook refuses anything else, so a
cloud-hosted Claude cannot use it.

1. Get the webhook URL: `http://<HA address>:8123/api/webhook/<schedule webhook id>`.
   The id is in `packages/office_door.yaml` on the Home Assistant server. Anyone
   on the network who has it can change the sign, so keep it out of git.
2. Give Claude the prompt below with the URL filled in.
3. Check that the Office door page says "synced just now". Home Assistant
   answers 200 even when it ignores a bad request.

To repeat it in Claude Code, put `/loop 30m` in front of the prompt. It runs
while that session is open.

## Prompt

```text
Sync my work calendar to my office door sign. Read my calendar from now through
7 days from now, then send ONE request:

curl -X POST "WEBHOOK_URL" -H 'Content-Type: application/json' -d '{
  "through": "<end of the range you read>",
  "events": [{"start": "...", "end": "...", "kind": "busy"}]
}'

- Always send the full 7 days; each request replaces the last one.
- Include meetings happening right now, with their real start time.
- Times are ISO 8601 with UTC offset, e.g. 2027-01-04T13:30:00-05:00.
- kind: "focus" for focus time, "away" for out of office, otherwise "busy".
- Skip declined, cancelled, all-day and "show as free" events.
- Send only start, end and kind. Never titles, people, links or notes.
- If you can't read the calendar, send nothing.
```

## What the door does with it

- New or moved meetings show up at the next sync.
- If syncing stops, the door follows the stored days until `through`, then says
  "Not sure" instead of "Free".

The full request format is in [README.md](README.md#pushing-the-calendar).
