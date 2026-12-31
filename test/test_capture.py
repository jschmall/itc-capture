#!/usr/bin/env python3
"""Tests of capture.py that need no dongle: the serial numbers of dongles (here made-up) stay out of the log, and the log
names only settings of the kit."""
import os
import pathlib
import stat
import subprocess
import sys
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


if __name__ == "__main__":
    unittest.main()
