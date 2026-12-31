# Help map railroad radio: ITC capture kit

fredhub is an open-source project that decodes the radio signals of trains, in the spirit of acarsdec and
acarshub. It works well where it was made, on one Union Pacific line. Other railroads use other radio IDs and signal codes,
and only recordings from other places can show them.

You can help with **one RTL-SDR for one day**. The kit records the 220 MHz radio that trains, signals and radio towers use
for train control (ITC), and makes one file that you send.

Places near BNSF, CSX, Norfolk Southern, CN or CPKC lines help most. If you hear nothing, tell us that too.

## What you need

- A computer with Linux and Docker (amd64, or arm64 such as a Raspberry Pi with a 64-bit system)
- One RTL-SDR that no other program uses during the recording
- An antenna that works near 220 MHz: a discone or wideband scanner antenna is good. ADS-B and 700/800 MHz antennas are poor
- 1 GB of free disk space for the recording. It will probably use much less: a test made about 1 MB per hour.
  The image is a download of about 45 MB and uses about 200 MB

## Record

If `docker` says "permission denied", put `sudo` in front of each `docker` command.

1. Get the kit and make your settings file:

   ```sh
   git clone https://github.com/jschmall/itc-capture.git && cd itc-capture
   cp settings.env.example settings.env
   mkdir -p captures
   nano settings.env
   docker compose pull
   ```

2. Check that you hear something (5 minutes, saves nothing):

   ```sh
   docker compose run --rm capture check
   ```

3. Start the recording. It stops by itself after 24 hours:

   ```sh
   docker compose up -d
   docker compose logs -f     # progress; Ctrl+C closes the log, not the recording
   ```

4. Send the recording with a Dropbox link:

   1. Put the file `captures/itc-....tar.gz` in your own Dropbox.
   2. Make a share link for it. Dropbox shows how: [make a link](https://help.dropbox.com/share/create-and-share-link).
      Use a link that is only for viewing.
   3. Open an [issue](https://github.com/jschmall/itc-capture/issues) that says only that a recording is ready. Do not write the
      link or your location in it. The maintainer answers with a private way to send the link, such as Discord or email.
   4. Send the link there, and nowhere else.
   5. Keep the file and the link until the maintainer tells you that the download is complete. Then
      [delete the link](https://help.dropbox.com/share/remove-link). You can then delete the file from Dropbox too.

   **Never post the link or the file in a public issue or chat.** The recording shows roughly where you are, and anyone who has
   the link can open the file.

To stop early and keep the data: `docker compose stop`. If the computer restarts, the recording does not continue: the
hourly files stay in `captures/itc-....part`. Put that folder in your Dropbox as it is, and share a link to the folder.

### Optional: weak signals

The kit skips signals that are only a little stronger than the noise. If your signals are weak and your computer is fast,
set `GATE=off` in `settings.env`. The kit then decodes the channels all the time and can find more weak packets.

This is much more work for the computer. Our test computer, with a desktop-class processor from 2013, was too slow for it with
`CHANNELS=all`, and fast enough with `CHANNELS=usual`. Do the check (step 2) before you record. If it says that the computer
cannot keep up, set `GATE=on` again.

### Optional: raw radio samples

Five minutes of raw samples (about 1.4 GB) let us test the decoder itself. The packet recording must be stopped.

```sh
docker compose run --rm capture iq
```

The recording is two files with the same name: `captures/itc-iq-....cu8` (about 1.4 GB) and a small `.json`. Put both in one
Dropbox folder, and send a link to the folder as in step 4. A free Dropbox account has
[2 GB of space](https://help.dropbox.com/plans/dropbox-basic-faq) for all your files, so the recording may not fit.

**This file is different:** it has every radio signal within about 1.2 MHz of 221.05 MHz, not only train radio. If other people
use that band near you, their transmissions, voice too, can be in it. Skip this step if you do not want that.

## What is in the packet file, and what is not

| In the file | Not in the file |
|---|---|
| Radio packets with their time, channel and signal level | Your address, IP address or position |
| Positions of the radio towers you heard | Your dongle's serial number |
| Locomotive numbers and signal states | Voice or any other radio traffic |
| Your nickname, city and notes from `settings.env` | |

**The towers show roughly where you live**, usually to within some tens of miles. That is why you send the link in
private, and why the files are not published. Anyone who has the link can open the file, so delete the link after the maintainer
has the file. Results that are published are about the railroads: ID ranges, channels and signal codes.

The kit only receives. Its container has no network access (`network_mode: none`), so it cannot send anything:
you put the file in Dropbox yourself. Only Docker uses the internet, to download the image.
To look inside a file: `tar xzf FILE.tar.gz`, then `zcat packets-001.jsonl.gz | head`, and read `summary.txt`.

## Problems

| Problem | Try |
|---|---|
| "The receiver does not start" | Stop other programs that use the dongle. With more than one dongle, the log lists them: set `INPUT=rtlsdr:index=N` |
| The dongle is busy, but no program uses it | The TV driver has it: `sudo modprobe -r dvb_usb_rtl28xxu` |
| "No ITC heard" | Move the antenna up or outside, try `GAIN=20`, `30` and `40` (with an amplifier, start low), and set `CHECK_MINUTES=30` in `settings.env` |
| Few packets, and you use an amplifier or live near a strong transmitter | The dongle can be overloaded: try a lower gain, for example `GAIN=20`, and compare two checks |
| The image does not download | Build it yourself: see "For maintainers" |
| "PLL not locked!" at the start, or "User cancel" after a raw recording | Normal. Ignore it |
| "This computer cannot keep up" | If you set `GATE=off`, set it back to `GATE=on`. If it is on already, set `CHANNELS=usual` |

## For maintainers

The image is the fredd decoder of fredhub (0.42.0) plus `capture.py`, on Debian. Docker reads the fredhub source from its Git URL.

Build it yourself (some minutes on a desktop computer, much longer on a Raspberry Pi, and some GB of disk space):

```sh
docker build -t itc-capture:latest .
export CAPTURE_IMAGE=itc-capture:latest     # docker compose then uses your image, in this terminal
```

Test without a radio, with a made-up capture (24 packets):

```sh
docker build --target synth --output captures .
scripts/test-image.sh itc-capture:latest captures
```

License: MIT. The image also has software with other licences: see [LICENSES.md](LICENSES.md).
