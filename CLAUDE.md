# itc-capture

A kit for volunteers: one container that records ITC (220 MHz railroad radio) packets to a file. `capture.py` runs the
fredd decoder from the fredhub repository; the decoder itself is changed there, not here.

- Readers are radio hobbyists, not developers: keep the README short, in plain words, with commands that work as written.
- The container has no network (`network_mode: none`). Keep it so: the README promises it.
- Do not use known radio ID prefixes or railroad names in `capture.py`: finding unknown ones is the purpose.
- Never commit a capture. Captures are private: they show roughly where a person lives.
- Nothing identifying in tracked files or commit metadata (host names, IPs, dongle serials, locations).
- Python standard library only. Test with the made-up capture (README, "For maintainers") before each release.
