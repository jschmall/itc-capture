# Licences of what is in the image

The kit (`capture.py`) and the decoder (fredd, from [fredhub](https://github.com/jschmall/fredhub)) have the MIT licence.
The image also has software of other people, with their own licences:

| Part | Licence | Text in the image |
|---|---|---|
| Rust libraries in fredd | MIT, Apache-2.0, ISC and similar | `/usr/share/doc/fredd/rust-libraries.txt` |
| rtl-sdr | GPL-2.0-or-later | `/usr/share/doc/librtlsdr0/copyright` |
| Python | PSF licence and others | `/usr/share/doc/python3*/copyright` |
| Debian system packages | many, also GPL and LGPL | `/usr/share/doc/*/copyright`, `/usr/share/common-licenses/` |

## Source

The source of all Debian packages in the image, in the same versions, is in a second image with `-source` after the version:

```sh
docker create --name itc-source ghcr.io/jschmall/itc-capture:VERSION-source none
docker cp itc-source:/source .
docker rm itc-source
```
