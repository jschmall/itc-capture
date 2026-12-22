#!/bin/sh
# Test an image without a radio: record the made-up capture and count its packets.
#   scripts/test-image.sh IMAGE FOLDER      # FOLDER has synth.cu8 (Dockerfile, target "synth")
set -eu
image=$1
folder=$(cd "$2" && pwd)
test -f "$folder/synth.cu8" || { echo "no synth.cu8 in $folder" >&2; exit 1; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
docker run --rm --network none -v "$folder/synth.cu8:/synth.cu8:ro" -v "$work:/captures" \
    -e INPUT=iqfile:/synth.cu8 -e HOURS=0.02 "$image" run | tee "$work/log"
grep -qx 'Packets: 18' "$work/log" || { echo "FAILED: not 18 packets" >&2; exit 1; }
tar tzf "$work"/itc-*.tar.gz | grep -q 'packets-001.jsonl.gz$' || { echo "FAILED: no packets in the file" >&2; exit 1; }
# iq mode needs rtl_sdr, and the licence texts must be there
docker run --rm --network none --entrypoint sh "$image" -c \
    'command -v rtl_sdr && test -s /usr/share/doc/fredd/rust-libraries.txt && test -s /usr/share/doc/librtlsdr0/copyright' \
    || { echo "FAILED: rtl_sdr or a licence text is missing" >&2; exit 1; }
echo "OK: $image"
