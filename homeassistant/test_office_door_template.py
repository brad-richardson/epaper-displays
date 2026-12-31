"""Rough check of custom_templates/office_door.jinja outside Home Assistant.

HA's template helpers are mocked with plain functions, so this checks the
macro's logic, not HA itself.
Run: uv run --with jinja2 python homeassistant/test_office_door_template.py
"""
import json
import time
import unittest
from datetime import datetime
from pathlib import Path

import jinja2

HERE = Path(__file__).parent
NOON = datetime(2026, 12, 18, 12, 0).timestamp()


def render(entities, now_ts=NOON):
    def states(eid):
        return entities.get(eid, {}).get("state", "unknown")

    def state_attr(eid, attr):
        return entities.get(eid, {}).get(attr)

    def is_state(eid, value):
        return states(eid) == value

    def as_timestamp(value, default=None):
        try:
            return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S").timestamp()
        except ValueError:
            return default

    def timestamp_custom(ts, fmt, local=True):
        return time.strftime(fmt, time.localtime(ts))

    env = jinja2.Environment(loader=jinja2.FileSystemLoader(HERE / "custom_templates"),
                             extensions=["jinja2.ext.loopcontrols"])
    env.globals.update(states=states, state_attr=state_attr, is_state=is_state,
                       as_timestamp=as_timestamp)
    env.filters.update(timestamp_custom=timestamp_custom, to_json=json.dumps)
    tpl = env.from_string("{% from 'office_door.jinja' import office_door %}{{ office_door(now_ts) }}")
    return json.loads(tpl.render(now_ts=now_ts))


def at(day, hour, minute=0, second=0):
    return int(datetime(2026, 12, day, hour, minute, second).timestamp())


def ev(start, end, kind="busy"):
    return {"s": int(start), "e": int(end), "k": kind}


def ents(events=None, through=None, extra=None):
    out = {}
    if events is not None or through is not None:
        out["sensor.office_door_schedule"] = {
            "state": "2026-12-18 11:00:00",
            "events": events if events is not None else [],
            "through": through if through is not None else at(19, 0),
        }
    if extra:
        out.update(extra)
    return out


def override(state, until_state):
    return {"input_select.office_door_override": {"state": state},
            "input_datetime.office_door_override_until": {"state": until_state}}


class OfficeDoorTemplateTest(unittest.TestCase):
    # -- each state -------------------------------------------------------
    def test_free(self):
        doc = render(ents([]))
        self.assertEqual(doc["state"], "free")
        self.assertEqual(doc["until"], "")
        self.assertEqual(doc["label"], "Come on in!")
        self.assertEqual(doc["now"], 720)
        self.assertFalse(doc["manual"])

    def test_busy_event(self):
        doc = render(ents([ev(at(18, 11, 30), at(18, 12, 30))]))
        self.assertEqual((doc["state"], doc["until"], doc["label"]),
                         ("busy", "12:30", "Free at 12:30"))

    def test_focus_event(self):
        doc = render(ents([ev(at(18, 11), at(18, 13), "focus")]))
        self.assertEqual((doc["state"], doc["until"], doc["label"]),
                         ("focus", "1:00", "Free at 1:00"))

    def test_away_event(self):
        doc = render(ents([ev(at(18, 11), at(18, 13), "away")]))
        self.assertEqual((doc["state"], doc["until"], doc["label"]),
                         ("away", "1:00", "Back at 1:00"))

    def test_unknown_no_schedule(self):
        doc = render({})
        self.assertEqual((doc["state"], doc["until"], doc["label"]),
                         ("unknown", "", "No calendar yet"))

    def test_unknown_missing_attributes(self):
        # Attributes can be missing (None): treat as no schedule.
        doc = render({"sensor.office_door_schedule": {"state": "unknown"}})
        self.assertEqual(doc["state"], "unknown")

    def test_unknown_past_through(self):
        doc = render(ents([ev(at(18, 9), at(18, 10))], through=at(18, 11)))
        self.assertEqual(doc["state"], "unknown")

    def test_free_before_through_then_unknown_at_through(self):
        self.assertEqual(render(ents([]), now_ts=at(18, 11, 59))["state"], "free")
        self.assertEqual(render(ents([], through=at(19, 0)), now_ts=at(19, 0))["state"],
                         "unknown")

    # -- priority ---------------------------------------------------------
    def test_priority_on_overlap(self):
        events = [ev(at(18, 11), at(18, 13), "focus"),
                  ev(at(18, 11, 45), at(18, 12, 45), "busy"),
                  ev(at(18, 11, 50), at(18, 12, 10), "away")]
        doc = render(ents(events))
        self.assertEqual(doc["state"], "away")
        # Free only after the last active event ends.
        self.assertEqual(doc["until"], "1:00")
        doc = render(ents(events[:2]))
        self.assertEqual((doc["state"], doc["until"]), ("busy", "1:00"))

    def test_override_beats_event_and_unknown(self):
        extra = override("busy", "2026-12-18 12:20:00")
        doc = render(ents([ev(at(18, 11), at(18, 13), "away")], extra=extra))
        self.assertEqual((doc["state"], doc["manual"]), ("busy", True))
        doc = render(extra)
        self.assertEqual(doc["state"], "busy")

    # -- until chaining ---------------------------------------------------
    def test_back_to_back_merge(self):
        events = [ev(at(18, 11, 30), at(18, 12, 30)),
                  ev(at(18, 12, 30), at(18, 13), "focus"),
                  ev(at(18, 13), at(18, 13, 30), "away")]
        doc = render(ents(events))
        self.assertEqual((doc["state"], doc["until"]), ("busy", "1:30"))

    def test_gap_does_not_merge(self):
        events = [ev(at(18, 11, 30), at(18, 12, 30)),
                  ev(at(18, 12, 31), at(18, 13))]
        self.assertEqual(render(ents(events))["until"], "12:30")

    def test_override_chaining_into_meeting(self):
        # Override ends inside a meeting: free at the meeting end.
        extra = override("busy", "2026-12-18 12:20:00")
        doc = render(ents([ev(at(18, 12), at(18, 13))], extra=extra))
        self.assertEqual((doc["state"], doc["until"]), ("busy", "1:00"))
        # Meeting starts exactly when the override ends.
        doc = render(ents([ev(at(18, 12, 20), at(18, 13))], extra=extra))
        self.assertEqual(doc["until"], "1:00")

    def test_override_forever_timed_expired(self):
        forever = override("away", "1970-01-01 00:00:00")
        doc = render(ents([], extra=forever))
        self.assertEqual((doc["state"], doc["until"], doc["label"], doc["manual"]),
                         ("away", "", "Back later", True))
        timed = override("busy", "2026-12-18 12:20:00")
        doc = render(ents([], extra=timed))
        self.assertEqual((doc["state"], doc["until"], doc["label"]),
                         ("busy", "12:20", "Free at 12:20"))
        expired = override("busy", "2026-12-18 11:00:00")
        doc = render(ents([], extra=expired))
        self.assertEqual((doc["state"], doc["manual"]), ("free", False))

    def test_until_on_another_day(self):
        doc = render(ents([ev(at(18, 11), at(19, 9), "away")]))
        self.assertEqual((doc["state"], doc["until"], doc["label"]),
                         ("away", "Sat 9:00", "Back at Sat 9:00"))

    # -- focus toggle -----------------------------------------------------
    def test_focus_toggle(self):
        toggle = {"input_boolean.office_door_focus": {"state": "on"}}
        doc = render(ents([], extra=toggle))
        self.assertEqual((doc["state"], doc["until"], doc["label"], doc["manual"]),
                         ("focus", "", "", False))
        # The toggle still wins over unknown.
        self.assertEqual(render(toggle)["state"], "focus")

    def test_free_override_has_no_until(self):
        doc = render(ents([], extra=override("free", "2026-12-18 12:20:00")))
        self.assertEqual((doc["state"], doc["until"], doc["manual"]), ("free", "", True))

    # -- label ------------------------------------------------------------
    def test_busy_at_label(self):
        doc = render(ents([ev(at(18, 12, 40), at(18, 13))]))
        self.assertEqual((doc["state"], doc["label"]), ("free", "Busy at 12:40"))
        doc = render(ents([ev(at(18, 13), at(18, 14))]))
        self.assertEqual(doc["label"], "Come on in!")

    # -- timeline ---------------------------------------------------------
    def test_timeline_clipping_and_sorting(self):
        events = [ev(at(18, 23), at(19, 1)),                    # ends tomorrow
                  ev(at(17, 23), at(18, 1), "focus"),           # started yesterday
                  ev(at(19, 9), at(19, 10)),                    # tomorrow only
                  ev(at(17, 9), at(17, 10)),                    # yesterday only
                  ev(at(18, 9, 30), at(18, 10, 30), "away")]
        doc = render(ents(events))
        self.assertEqual(doc["timeline"],
                         [[0, 60, "f"], [570, 630, "a"], [1380, 1440, "b"]])

    def test_timeline_empty(self):
        self.assertEqual(render(ents([]))["timeline"], [])

    # -- next_check -------------------------------------------------------
    def test_next_check_soon_and_day_cap(self):
        doc = render(ents([ev(at(18, 12, 10), at(18, 13))]))
        self.assertEqual(doc["next_check"], 10 * 60 + 20)
        doc = render(ents([ev(at(18, 17), at(18, 18))]))
        self.assertEqual(doc["next_check"], 900)  # daytime cap
        doc = render(ents([]))
        self.assertEqual(doc["next_check"], 900)  # through is far: capped

    def test_next_check_clamps_to_60(self):
        doc = render(ents([ev(at(18, 12, 0, 10), at(18, 13))]))
        self.assertEqual(doc["next_check"], 60)

    def test_next_check_by_time_of_day(self):
        for (hour, minute), want in {(3, 0): 3600, (7, 30): 1800, (7, 59): 60, (8, 0): 900,
                                     (17, 59): 900, (18, 0): 3600, (23, 0): 3600}.items():
            with self.subTest(hour=hour, minute=minute):
                self.assertEqual(render(ents([], through=at(25, 0)), now_ts=at(18, hour, minute))["next_check"], want)
        self.assertEqual(render({}, now_ts=at(18, 22))["next_check"], 3600)  # no schedule yet

    def test_next_check_evening_meeting(self):
        doc = render(ents([ev(at(18, 20, 30), at(18, 21))], through=at(25, 0)), now_ts=at(18, 20))
        self.assertEqual(doc["next_check"], 30 * 60 + 20)

    # -- sign -------------------------------------------------------------
    def test_sign_string(self):
        events = [ev(at(18, 11, 30), at(18, 12, 30)),
                  ev(at(18, 13), at(18, 14), "focus")]
        doc = render(ents(events))
        self.assertIsInstance(doc["sign"], str)
        self.assertEqual(doc["sign"], "busy|Free at 12:30|720|900|0|690-750b,780-840f")

    def test_sign_empty_timeline_and_manual(self):
        doc = render(ents([]))
        self.assertEqual(doc["sign"], "free|Come on in!|720|900|0|")
        doc = render(ents([], extra=override("away", "1970-01-01 00:00:00")))
        self.assertEqual(doc["sign"], "away|Back later|720|900|1|")


if __name__ == "__main__":
    unittest.main()
