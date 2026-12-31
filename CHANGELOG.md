# Changelog

All notable changes to the ITC capture kit are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/) (0.x: minor versions may change behaviour).

Each version starts with one sentence that says what it brings, and names the version of the decoder (fredd) that it uses.
These marks show what to look at before an update: **Breaking** (something that worked can stop working), **Setting** (a new or
changed setting) and **Update** (something to do).

## [Unreleased]

### Changed
- **Update:** you now send a recording with a link from your own Dropbox. Step 4 of the README shows how. Send the link in private, and
  never post it in public: the recording shows roughly where you are. The kit itself did not change.

## [0.3.0] - 2026-12-31

The new decoder records the long radio messages that the kit missed before, and a new setting helps with weak signals; it uses
fredd 0.42.0.

### Added
- **Setting:** `GATE` (default `on`, the same as before). With `GATE=off`, the kit decodes the channels all the time, not only while
  a channel has a clear signal. It can find more weak packets, but it is much more work for the computer. A desktop-class processor
  from 2013 was too slow for it with `CHANNELS=all`, and fast enough with `CHANNELS=usual`. Run `check` first. The file says which
  setting you used (`gate` in `info.json`). Thanks to @ryanwoolley for the idea and the test
  (https://github.com/jschmall/fredhub/issues/9).

### Changed
- **Update:** the decoder is fredd 0.42.0. It decodes messages longer than 71 bytes, and messages with a length that is a multiple
  of 12 bytes. Before, all of them were lost. To update, run `git pull`, then `docker compose pull`. Files that you made with an
  older version are still useful.
- **Setting:** `GAIN=0` now means the lowest gain for `check` and `run`. Before, it was the same as `auto`. For `iq` it is still the
  same as `auto`. The default is still `auto`.
- When you do not record all channels (`CHANNELS=usual` or your own list), the log names the channels that the radio towers use
  and that you do not record.
- When the computer is too slow, `check` says so also if it heard no radio tower or no packets. `check` and the note at the end of
  `run` name the setting to change: `GATE=on`, or `CHANNELS=usual` if the gate is on already.
- `stats.jsonl` in the file also has the seconds of lost samples (`lost_s`) and the channels that the radio towers name but the
  kit does not record (`itc_missing_channels`).
- Tested on a desktop computer (amd64) with real recordings from two places: the new decoder found every message that the old one
  found, and also the long ones. The messages with a multiple of 12 bytes were tested only with a made-up recording. Not tested: a
  real dongle, a Raspberry Pi, and a recording of 24 hours.

### Fixed
- With the serial number of a dongle in `INPUT`, one line of the log had a bracket too many: "(serial hidden))".

## [0.2.0] - 2026-12-22

There is a ready image to download, so you do not need to build it, and the log hides the serial numbers of your dongles; it uses
fredd 0.26.0.

### Added
- **Update:** a ready image for amd64 and arm64: `docker compose pull` downloads it, and you do not need to build it. To keep
  using your own build, set `CAPTURE_IMAGE=itc-capture:latest`.
- `LICENSES.md`: the licences of the software in the image.

### Changed
- The decoder is fredd 0.26.0. It decodes more weak packets, and it finds the radio towers of other railroads better.
- The image is built on a plain Debian system and with one command. It no longer has programs that the kit does not use.
- Tested with a real dongle for one hour on a desktop computer (amd64). On arm64 only a made-up recording was tested. Not tested
  on a real Raspberry Pi or for 24 hours yet: if a Raspberry Pi cannot keep up, set `CHANNELS=usual`.

### Fixed
- The log of `check`, `run` and `iq` showed the serial numbers of the dongles, in the list that starts with "Found". They are
  hidden now. **Update:** remove them from logs that you posted. The files that you sent do not have them.

## [0.1.0] - 2026-12-21

The first version records the 220 MHz train radio (ITC) near you for one day and makes one file to send; it uses fredd 0.25.0.

### Added
- `check`: listens for 5 minutes, saves nothing, and says if ITC is heard. It also shows if your computer is fast enough.
- `run`: records the radio packets of the whole band (220.0125 to 221.9875 MHz) for 24 hours and makes one `.tar.gz` file with a
  summary. It needs 1 GB of free disk space. If you stop it early, you still get the file.
- `iq`: records 5 minutes of raw radio samples, about 1.4 GB. It needs about 2.5 GB of free disk space. The raw samples can
  include transmissions of other people, voice too.
- `settings.env`: the dongle, the gain, the frequency correction, the recording times, and what you tell about yourself.
  `CHANNELS=usual` listens to nine channels only, for a slow computer.
- The container has no network access, so it cannot send anything.
- The files do not have the serial number of your dongle, and `check` and `run` hide it in the log. `iq` still shows it on the
  screen: remove it before you post that text.
- Each recording says which version of the kit made it. A packet recording also has the version of fredd.
- README: how to build the kit, what is in the file, and help with common problems.
- Tested with a real dongle for one hour. Not tested for 24 hours or on arm64 (Raspberry Pi) yet.

[Unreleased]: https://github.com/jschmall/itc-capture/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/jschmall/itc-capture/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/jschmall/itc-capture/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/jschmall/itc-capture/releases/tag/v0.1.0
