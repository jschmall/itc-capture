# Changelog

All notable changes to the ITC capture kit are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/) (0.x: minor versions may change behaviour).

Each version starts with one sentence that says what it brings, and names the version of the decoder (fredd) that it uses.
These marks show what to look at before an update: **Breaking** (something that worked can stop working), **Setting** (a new or
changed setting) and **Update** (something to do).

## [Unreleased]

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

[Unreleased]: https://github.com/jschmall/itc-capture/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/jschmall/itc-capture/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/jschmall/itc-capture/releases/tag/v0.1.0
