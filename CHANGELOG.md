# Changelog

## Unreleased

- First version: check reception, record packets of the whole 220 MHz band to one file, record raw samples.
  Uses fredd 0.25.0. All three modes work on a real dongle (1 hour); not tested for 24 hours or on arm64 yet.
- Fixed: the check could say "this computer cannot keep up" when it could. It now also prints the processing speed.
- The log no longer shows the serial numbers of dongles.
- README: how to get and build the kit.
- The recording needs 1 GB of free space, not 2 GB.
