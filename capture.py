#!/usr/bin/env python3
"""Record railroad ITC (220 MHz) packets with fredd and pack them into one file.

    capture.py check          listen for CHECK_MINUTES and say if ITC is heard; writes nothing
    capture.py run            record for HOURS, then write one .tar.gz to /captures
    capture.py iq             record IQ_MINUTES of raw radio samples (large)

Settings come from the environment (settings.env). Nothing is sent anywhere.
"""
import collections
import datetime as dt
import gzip
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time

KIT = "0.3.0"  # the version of the kit; it goes into the files. scripts/check-changelog.py reads this line
OUT = os.environ.get("CAPTURE_DIR", "/captures")
RATE = 2_400_000
CENTER = 221_050_000  # halfway between two channels
# Every 25 kHz channel from 220.0125 to 221.9875 MHz.
ALL_CHANNELS = ",".join(str(217_587_500 + 25_000 * n) for n in range(97, 177))
NAMES = {1: "QSTAT", 2: "tower beacon", 3: "ACK", 4: "ACQ", 5: "CNTL", 6: "time", 7: "base timing",
         0x33: "signal status", 0x34: "signal status", 0x70: "unicast"}
stop = threading.Event()


def env(name, default=""):
    return os.environ.get(name, "").strip() or default


def number(name, default, low, high):
    try:
        v = float(env(name, str(default)))
    except ValueError:
        sys.exit(f"{name} must be a number")
    if not low <= v <= high:
        sys.exit(f"{name} must be from {low} to {high}")
    return v


def gate():
    """on: fredd decodes a channel only while it carries a signal. off: all the time, also weak signals."""
    x = env("GATE", "on").lower()
    if x not in ("on", "off"):
        sys.exit("GATE must be on or off")
    return x


def say(text):
    print(text, flush=True)


def stamp():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def hide_serials(line):
    """People paste logs in public places. The index and the model stay: INPUT=rtlsdr:index=N selects a dongle."""
    chosen = re.fullmatch(r"rtlsdr:(?:serial=)?(?!index=)(.{4,})", env("INPUT"))
    if chosen:
        line = line.replace(chosen[1], "(hidden)")
    line = re.sub(r"\bSN: .*", "SN: (hidden)", line)  # the list of dongles that rtl_sdr prints
    line = re.sub(r"= serial \S+", "= serial (hidden)", line)
    line = re.sub(r"\(serial (?:\(hidden\)|[^)]*)\)", "(serial hidden)", line)
    return re.sub(r"serial number '[^']*'", "serial number (hidden)", line)


def nickname():
    return re.sub(r"[^A-Za-z0-9_-]+", "-", env("NICKNAME", "anonymous")).strip("-")[:40] or "anonymous"


def hand_over(path):
    """Give a file to the owner of the captures folder (the container runs as root)."""
    s = os.stat(OUT)
    try:
        os.chown(path, s.st_uid, s.st_gid)
    except OSError:
        pass


def free_gb():
    return shutil.disk_usage(OUT).free / 1e9


def v(x):
    """The value of a parsed field: fredd sends {"v": value, "c": confidence}."""
    return x.get("v") if isinstance(x, dict) else x


class Summary:
    """What was heard. Uses no known radio ID prefixes: finding new ones is the point."""

    def __init__(self):
        self.packets = 0
        self.types = collections.Counter()
        self.channels = collections.Counter()
        self.bases = collections.Counter()
        self.signals = collections.defaultdict(set)
        self.locos = collections.defaultdict(set)
        self.ends = collections.Counter()

    def add(self, m):
        self.packets += 1
        self.types[m.get("link_type")] += 1
        self.channels[m.get("channel_hz")] += 1
        f = m.get("fields") or {}
        kind = f.get("kind")
        if kind == "beacon":
            self.bases[v(f.get("base_id"))] += 1
        elif kind == "wayside":
            self.signals[v(f.get("railroad"))].add(v(f.get("address")))
        elif kind == "unicast":
            for a in v(f.get("addresses")) or []:
                t = re.match(r"l\.([a-z0-9_-]+)\.\1\+(\d+)", a.get("text", ""))
                if t and not a.get("truncated"):
                    self.locos[t[1]].add(t[2])
                    self.ends[(t[1], v(f.get("src")), v(f.get("dst")))] += 1

    def short(self):
        rr = ", ".join(sorted(x.upper() for x in self.locos)) or "none yet"
        return (f"{self.packets:,} packets, {len(self.bases)} towers, "
                f"{sum(map(len, self.signals.values()))} signal sites, locomotives of: {rr}")

    def text(self):
        pre = collections.Counter(b[:2] for b in self.bases if b)
        loco = collections.defaultdict(collections.Counter)
        for (rr, a, b), n in self.ends.items():
            for x in (a, b):
                if x and x not in self.bases:
                    loco[rr][x[:2]] += n
        lines = [f"Packets: {self.packets:,}", "", "Message types:"]
        lines += [f"  0x{t:02x} {NAMES.get(t, 'other')}: {n:,}" for t, n in self.types.most_common() if t is not None]
        lines += ["", "Channels (MHz):"]
        lines += [f"  {c / 1e6:.4f}: {n:,}" for c, n in self.channels.most_common() if c]
        lines += ["", f"Radio towers: {len(self.bases)}"]
        lines += [f"  IDs that start with {p}: {n}" for p, n in pre.most_common()]
        lines += ["", "Signal sites, by railroad number:"]
        lines += [f"  {r}: {len(s)}" for r, s in sorted(self.signals.items(), key=lambda x: -len(x[1]))]
        lines += ["", "Locomotives, by railroad (radio ID prefixes; a tower whose beacon was not heard can be among them):"]
        lines += [f"  {r.upper()}: {len(s)} ({', '.join(f'{p} x{n}' for p, n in loco[r].most_common(6))})"
                  for r, s in sorted(self.locos.items(), key=lambda x: -len(x[1]))]
        return "\n".join(lines) + "\n"


class Packets:
    """Hourly gzip files, so that a power cut costs at most the open one."""

    def __init__(self, folder):
        self.folder, self.n, self.f, self.t = folder, 0, None, 0.0

    def write(self, line):
        if self.f is None or time.monotonic() - self.t > 3600:
            self.close()
            self.n += 1
            self.f = gzip.open(f"{self.folder}/packets-{self.n:03d}.jsonl.gz", "wt")
            self.t = time.monotonic()
        self.f.write(line + "\n")

    def close(self):
        if self.f:
            self.f.close()
            self.f = None


def start_fredd():
    e = {k: x for k, x in os.environ.items() if not k.startswith("FREDD_")}
    ch = env("CHANNELS", "all")
    e.update(FREDD_INPUT=env("INPUT", "rtlsdr:index=0"), FREDD_OUTPUT="json:stdout", FREDD_PROTOCOLS="itc",
             FREDD_SAMPLE_RATE=str(RATE), FREDD_GAIN=env("GAIN", "auto"), FREDD_PPM=env("PPM", "0"),
             FREDD_CENTER=str(CENTER), FREDD_ITC_GATE="true" if gate() == "on" else "false",
             FREDD_STATS_INTERVAL="30", FREDD_STATION="capture")
    if ch == "all":
        e["FREDD_ITC_CHANNELS"] = ALL_CHANNELS
    elif ch != "usual":
        e["FREDD_ITC_CHANNELS"] = ch
    return subprocess.Popen(["fredd"], env=e, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, errors="replace")


def listen(seconds, packets=None, stats_file=None):
    """Run fredd for `seconds`, restarting it when it stops. Returns (summary, stats, restarts)."""
    s, stats, restarts, quick = Summary(), [], 0, 0
    lock = threading.Lock()
    recorded = env("INPUT").startswith("iqfile:")  # a file ends by itself (tests)
    # a channel below 220 MHz is not in "all": there is no advice for it
    advice = "" if env("CHANNELS", "all") == "all" else ": set CHANNELS=all in settings.env to record it too"
    begin = time.monotonic()
    end = begin + seconds
    heard_at = [begin]
    while not stop.is_set() and time.monotonic() < end:
        p, began = start_fredd(), time.monotonic()

        def out():
            for line in p.stdout:
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                if m.get("type") != "itc_packet":
                    continue  # beacons also come as "itc": the packet has the same data
                with lock:
                    s.add(m)
                    if packets:
                        # the payload stays; the parsed fields can be made again from it
                        for k in ("fields", "station", "name", "schema", "type"):
                            m.pop(k, None)
                        packets.write(json.dumps(m, separators=(",", ":")))

        def err():
            for line in p.stderr:
                line = line.rstrip()
                if line.startswith("fredd stats: "):
                    try:
                        m = json.loads(line[13:])
                    except ValueError:
                        continue
                    for k in ("input", "station", "name"):  # the input holds the dongle's serial
                        m.pop(k, None)
                    stats.append(m)
                    if stats_file:
                        stats_file.write(json.dumps(m, separators=(",", ":")) + "\n")
                        stats_file.flush()
                else:
                    # fredd names its own settings here, and the kit does not pass those on
                    line = line.replace(": set FREDD_ITC_ADD_CHANNELS to true, or add it to FREDD_ITC_CHANNELS", advice)
                    say("  " + hide_serials(line))

        threads = [threading.Thread(target=f, daemon=True) for f in (out, err)]
        for t in threads:
            t.start()
        while p.poll() is None and not stop.is_set() and time.monotonic() < end:
            stop.wait(0.5)
            if time.monotonic() - heard_at[0] >= 60:
                heard_at[0] = time.monotonic()
                m = int(time.monotonic() - begin) // 60
                with lock:
                    say(f"{m // 60}h{m % 60:02d}m of {seconds / 3600:.3g}h: {s.short()}")
        ended = p.poll() is not None
        if not ended:
            p.terminate()
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                p.kill()
        for t in threads:
            t.join(10)
        if not ended or (recorded and p.returncode == 0):
            break
        restarts += 1
        quick = quick + 1 if time.monotonic() - began < 30 else 0
        if quick >= 5:
            say("\nThe receiver does not start. Usual reasons: no dongle is plugged in, another program uses it, or"
                "\nINPUT in settings.env has the wrong index (the first dongle is rtlsdr:index=0). The lines above give the reason.")
            break
        stop.wait(5)
    return s, stats, restarts


def speed(stats):
    """(processing speed, part of the time with lost samples), or None when there is too little to judge.

    Leaves out the first line (start-up) and short ones: fredd's last line at shutdown covers only a moment.
    """
    full = [(x["interval_s"], x["realtime"], x.get("overflows", 0)) for x in stats
            if isinstance(x.get("realtime"), (int, float)) and x.get("interval_s", 0) >= 15]
    if len(full) < 2:
        return None
    use = full[1:]
    rate = sum(i * r for i, r, _ in use) / sum(i for i, _, _ in use)
    lossy = sum(b[2] > a[2] for a, b in zip(full, use))
    return rate, lossy / len(use)


def slow(stats):
    """True when the computer did not keep up with the dongle. One short USB loss in a long run is not that."""
    x = speed(stats)
    return x is not None and (x[0] < 0.97 or x[1] > 0.1)


def faster():
    """The setting to change when the computer is too slow. An open gate is the first thing to give up."""
    return "GATE=on" if gate() == "off" else "CHANNELS=usual"


def check():
    minutes = number("CHECK_MINUTES", 5, 0.1, 120)
    gate()  # a wrong value ends the program here
    say(f"Listening for {minutes:g} minutes. Nothing is saved.")
    s, stats, _ = listen(minutes * 60)
    say("\n" + s.text())
    if not stats and not s.packets:
        say("RESULT: the receiver did not run. See the lines above.")
        return 1
    x = speed(stats)
    if x:
        say(f"Processing speed: {x[0]:.2f} (1.00 is good). Samples lost in {x[1]:.0%} of the time.")
    if slow(stats):  # first: a computer that loses samples can miss the towers, or everything
        say(f"RESULT: {'ITC heard, but ' if s.packets else ''}this computer cannot keep up, so packets are lost."
            f"\nSet {faster()} in settings.env and run the check again.")
        return 0 if s.packets else 1
    if s.packets == 0:
        say("RESULT: no ITC heard. Try again for longer (CHECK_MINUTES=30), move the antenna up or outside, or try"
            "\nGAIN=20, 30 and 40. There may also be no ITC near you: tell us, that is useful too.")
        return 1
    if not s.bases:
        say("RESULT: packets heard, but no radio tower yet. You can start the recording; a better antenna would help.")
    else:
        say("RESULT: good. Start the recording:  docker compose up -d")
    return 0


def run():
    hours = number("HOURS", 24, 0.001, 24 * 14)
    gate()  # a wrong value ends the program before it makes a folder
    if free_gb() < 1:
        sys.exit(f"Only {free_gb():.1f} GB free. At least 1 GB is needed.")
    name = f"itc-{nickname()}-{stamp()}"
    work = f"{OUT}/{name}.part"
    os.makedirs(work)
    hand_over(work)
    info = {"kit": KIT, "decoder": subprocess.run(["fredd", "--version"], capture_output=True, text=True).stdout.strip(),
            "start_utc": stamp(), "hours_planned": hours, "channels": env("CHANNELS", "all"), "gain": env("GAIN", "auto"),
            "gate": gate(), "ppm": env("PPM", "0"),
            **{k.lower(): env(k) for k in ("NICKNAME", "CITY", "RAILROADS", "ANTENNA", "DONGLE", "NOTES")}}
    with open(f"{work}/info.json", "w") as f:  # written again at the end; this one survives a power cut
        json.dump(info, f, indent=2)
    say(f"Recording for {hours:g} hours. To stop early and keep the data: docker compose stop")
    packets = Packets(work)
    with open(f"{work}/stats.jsonl", "w") as f:
        s, stats, restarts = listen(hours * 3600, packets, f)
    packets.close()
    info.update(end_utc=stamp(), packets=s.packets, restarts=restarts, too_slow=slow(stats))
    with open(f"{work}/info.json", "w") as f:
        json.dump(info, f, indent=2)
    with open(f"{work}/summary.txt", "w") as f:
        f.write(s.text())
    if not s.packets:
        shutil.rmtree(work)
        say("\nRESULT: no packets heard, so there is no file. Run the check:  docker compose run --rm capture check")
        return 1
    tmp = f"{OUT}/{name}.tar.gz.tmp"
    with tarfile.open(tmp, "w:gz", compresslevel=1) as t:  # the packets are compressed already
        t.add(work, arcname=name, filter=lambda i: (setattr(i, "uname", ""), setattr(i, "gname", ""), i)[2])
    os.replace(tmp, f"{OUT}/{name}.tar.gz")
    hand_over(f"{OUT}/{name}.tar.gz")
    shutil.rmtree(work)
    size = os.path.getsize(f"{OUT}/{name}.tar.gz") / 1e6
    say("\n" + s.text())
    if info["too_slow"]:
        say("NOTE: this computer did not keep up all the time. The file is still useful."
            f"\nFor the next recording, set {faster()} in settings.env.")
    say(f"DONE. Send this file: captures/{name}.tar.gz ({size:.1f} MB)")
    return 0


def iq():
    minutes = number("IQ_MINUTES", 5, 0.01, 30)
    src = env("INPUT", "rtlsdr:index=0")
    if not src.startswith("rtlsdr"):
        sys.exit("The raw recording needs an RTL-SDR on this computer (INPUT=rtlsdr:...)")
    dev = re.sub(r"^rtlsdr:?(index=|serial=)?", "", src) or "0"
    samples = int(minutes * 60 * RATE)
    need = samples * 2 / 1e9
    if free_gb() < need + 1:
        sys.exit(f"{need + 1:.1f} GB of free space is needed, {free_gb():.1f} GB is free")
    name = f"itc-iq-{nickname()}-{stamp()}"
    path = f"{OUT}/{name}.cu8"
    gain = env("GAIN", "auto")
    say(f"Recording {minutes:g} minutes of raw samples ({need:.1f} GB).")
    p = subprocess.Popen(["rtl_sdr", "-d", dev, "-f", str(CENTER), "-s", str(RATE), "-p", env("PPM", "0"),
                          "-g", "0" if gain == "auto" else gain, "-n", str(samples), path],
                         stderr=subprocess.PIPE, text=True, errors="replace")

    def err():
        for line in p.stderr:
            say("  " + hide_serials(line.rstrip()))

    reader = threading.Thread(target=err, daemon=True)
    reader.start()
    while p.poll() is None:
        if stop.wait(0.5):
            p.terminate()
            p.wait()
    reader.join(5)
    got = os.path.getsize(path) if os.path.exists(path) else 0
    if got < RATE * 2:  # less than a second
        if os.path.exists(path):
            os.remove(path)
        say("RESULT: nothing recorded. Is the dongle plugged in, and is the packet recording stopped?")
        return 1
    with open(f"{OUT}/{name}.json", "w") as f:
        json.dump({"kit": KIT, "format": "cu8", "sample_rate": RATE, "center_hz": CENTER, "end_utc": stamp(),
                   "seconds": got / 2 / RATE, "gain": gain, "nickname": env("NICKNAME"), "city": env("CITY")}, f, indent=2)
    hand_over(path)
    hand_over(f"{OUT}/{name}.json")
    say("(\"User cancel\" above is normal: the recording is complete.)" if got >= samples * 2 else
        f"The recording is shorter than planned: {got / 2 / RATE:.0f} seconds.")
    say(f"DONE. Send both files: captures/{name}.cu8 and .json")
    return 0


if __name__ == "__main__":
    modes = {"check": check, "run": run, "iq": iq}
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    if mode not in modes:
        sys.exit(__doc__)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    if mode != "check" and not os.path.isdir(OUT):
        sys.exit(f"{OUT} does not exist")
    sys.exit(modes[mode]())
