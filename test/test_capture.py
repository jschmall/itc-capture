#!/usr/bin/env python3
"""Tests of capture.py that need no dongle: the serial numbers of dongles (here made-up) stay out of the log, the log
names only settings of the kit, and the setting GATE."""
import json
import os
import pathlib
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest

CAPTURE = pathlib.Path(__file__).resolve().parent.parent / "capture.py"
SERIALS = ("MADEUP01", "MADEUP02")
LIST = """Found 2 device(s):
  0:  Example, Dongle v5, SN: MADEUP01
  1:  Example, Dongle v5, SN: MADEUP02

Using device 1: Generic RTL2832U OEM
[R82XX] PLL not locked!"""
FREDD = """fredd: 0 = serial MADEUP01, 1 = serial MADEUP02
fredd: rtl_sdr index 1 (serial MADEUP02)
Error: no dongle has the serial number 'MADEUP02'
fredd: ITC: base stations name channel 221.3375 MHz, not decoded: set FREDD_ITC_ADD_CHANNELS to true, or add it to \
FREDD_ITC_CHANNELS (3.8 s)
Error: cannot open MADEUP02"""


class Serials(unittest.TestCase):
    def capture(self, mode, setting):
        """Run capture.py with stand-ins for fredd and rtl_sdr that print what the real ones print."""
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            for name, text, more in (("fredd", LIST + "\n" + FREDD, "exec sleep 30"),
                                     ("rtl_sdr", LIST, 'for path; do :; done\nhead -c 6000000 /dev/zero > "$path"')):
                (d / name).write_text(f"#!/bin/sh\n[ \"$1\" = --version ] && exit\ncat >&2 <<'END'\n{text}\nEND\n{more}\n")
                (d / name).chmod(stat.S_IRWXU)
            env = dict(os.environ, PATH=f"{d}:{os.environ['PATH']}", CAPTURE_DIR=str(d), INPUT=setting,
                       CHECK_MINUTES="0.1", IQ_MINUTES="0.02", HOURS="0.001",
                       CHANNELS="usual" if mode == "check" else "all")
            p = subprocess.run([sys.executable, str(CAPTURE), mode], env=env, capture_output=True, text=True, timeout=60)
        return p.stdout + p.stderr

    def test_hidden(self):
        for mode in ("check", "run", "iq"):
            for setting in ("rtlsdr:index=1", "rtlsdr:MADEUP02", "rtlsdr:serial=MADEUP02"):
                with self.subTest(mode=mode, setting=setting):
                    log = self.capture(mode, setting)
                    # index=1 cannot hide a serial in a sentence with no known form
                    log = log.replace("Error: cannot open MADEUP02", "") if setting.endswith("index=1") else log
                    self.assertIn("1:  Example, Dongle v5, SN: (hidden)", log)
                    self.assertIn("PLL not locked", log)
                    for s in SERIALS:
                        self.assertNotIn(s, log)
                    if mode != "iq":  # iq does not run fredd
                        self.assertIn("rtl_sdr index 1 (serial hidden)\n", log)
                        advice = ": set CHANNELS=all in settings.env to record it too" if mode == "check" else ""
                        self.assertIn(f"221.3375 MHz, not decoded{advice} (3.8 s)\n", log)
                        self.assertNotIn("FREDD_", log)


class Gate(unittest.TestCase):
    TOWER = '{"type":"itc_packet","link_type":2,"channel_hz":220387500,"fields":{"kind":"beacon","base_id":"ab12"}}'

    def capture(self, mode, realtime=1.0, packets=TOWER, **settings):
        """Run capture.py with a stand-in for fredd that keeps its settings. Returns (exit code, log, FREDD_ITC_GATE, info.json)."""
        stats = f'fredd stats: {{"interval_s":30,"realtime":{realtime},"overflows":0}}\n' * 3
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "fredd").write_text(f"#!/bin/sh\n[ \"$1\" = --version ] && exit\necho \"$FREDD_ITC_GATE\" > '{d}/gate'\n"
                                     f"cat <<'END'\n{packets}\nEND\ncat >&2 <<'END'\n{stats}END\n")
            (d / "fredd").chmod(stat.S_IRWXU)
            env = {k: x for k, x in os.environ.items() if k not in ("GATE", "CHANNELS")}
            env.update(PATH=f"{d}:{env['PATH']}", CAPTURE_DIR=str(d), INPUT="iqfile:made-up", HOURS="0.01", CHECK_MINUTES="1",
                       **settings)
            p = subprocess.run([sys.executable, str(CAPTURE), mode], env=env, capture_output=True, text=True, timeout=60)
            gate = (d / "gate").read_text().strip() if (d / "gate").exists() else None
            info = None
            for path in d.glob("itc-*.tar.gz"):
                with tarfile.open(path) as t:
                    info = json.load(t.extractfile(next(n for n in t.getnames() if n.endswith("/info.json"))))
            left = [x.name for x in d.iterdir() if x.name.startswith("itc-") and not x.name.endswith(".tar.gz")]
        self.assertEqual(left, [])
        return p.returncode, p.stdout + p.stderr, gate, info

    def test_values(self):
        # FREDD_ITC_GATE of the user must not count
        for settings, passed, saved in (({}, "true", "on"), ({"GATE": ""}, "true", "on"), ({"GATE": "ON"}, "true", "on"),
                                        ({"GATE": "off"}, "false", "off"), ({"GATE": " Off "}, "false", "off"),
                                        ({"FREDD_ITC_GATE": "false"}, "true", "on")):
            with self.subTest(settings=settings):
                code, log, gate, info = self.capture("run", **settings)
                self.assertEqual((code, gate, info["gate"]), (0, passed, saved), log)
                self.assertNotIn("NOTE", log)
                self.assertEqual(self.capture("check", **settings)[2], passed)

    def test_wrong_value(self):
        for mode in ("check", "run"):
            for value in ("false", "0", "of"):
                with self.subTest(mode=mode, value=value):
                    code, log, gate, _ = self.capture(mode, GATE=value)
                    self.assertEqual((code, log, gate), (1, "GATE must be on or off\n", None))

    def test_slow(self):
        no_tower = self.TOWER.replace("beacon", "other")
        for settings, right, wrong in (({}, "CHANNELS=usual", "GATE=on"), ({"GATE": "on"}, "CHANNELS=usual", "GATE=on"),
                                       ({"GATE": "off"}, "GATE=on", "CHANNELS=usual")):
            with self.subTest(settings=settings):
                for packets, start, result in ((self.TOWER, "ITC heard, but this", 0), (no_tower, "ITC heard, but this", 0),
                                               ("", "this", 1)):
                    code, log, _, _ = self.capture("check", 0.5, packets, **settings)
                    self.assertIn(f"RESULT: {start} computer cannot keep up, so packets are lost.\n"
                                  f"Set {right} in settings.env and run the check again.\n", log)
                    self.assertEqual(code, result)
                    self.assertNotIn(wrong, log)
                code, log, _, info = self.capture("run", 0.5, **settings)
                self.assertIn("NOTE: this computer did not keep up all the time. The file is still useful.\n"
                              f"For the next recording, set {right} in settings.env.\n", log)
                self.assertNotIn(wrong, log)
                self.assertTrue(info["too_slow"])


if __name__ == "__main__":
    unittest.main()
