# syntax=docker/dockerfile:1
# The fredd decoder of fredhub plus the capture script, on a small Debian.
#   docker build -t itc-capture:latest .                     the kit
#   docker build --target synth --output captures .          a made-up capture for tests (captures/synth.cu8)
#   docker build --target source -t itc-capture:source .     the source of the Debian packages in the kit
# For a newer Debian, change DEBIAN and SNAPSHOT together: the packages and their source come from that day.
ARG DEBIAN=debian:trixie-20261218-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979

FROM rust:1-trixie AS build
ARG FREDD_VERSION=0.26.0
ADD https://github.com/jschmall/fredhub.git#v${FREDD_VERSION} /src
WORKDIR /src
RUN cargo build --release --locked -p fredd
COPY scripts/rust-notices.py /rust-notices.py
RUN mkdir /out && cp target/release/fredd LICENSE NOTICE.md /out/ && cargo fetch --locked && python3 /rust-notices.py fredd > /out/rust-libraries.txt

FROM build AS make-synth
COPY test/itc_synth.rs crates/core/examples/itc_synth.rs
RUN cargo run --release --locked -p fredhub-core --example itc_synth /synth.cu8

FROM scratch AS synth
COPY --from=make-synth /synth.cu8 /

FROM ${DEBIAN} AS debian
ARG SNAPSHOT=20261218T000000Z
# The last line checks that the library is there under the name that fredd loads.
RUN set -eu; \
    sed -i -e 's|^Types: deb$|Types: deb deb-src|' \
        -e "s|http://deb.debian.org/debian-security|http://snapshot.debian.org/archive/debian-security/${SNAPSHOT}|" \
        -e "s|http://deb.debian.org/debian\$|http://snapshot.debian.org/archive/debian/${SNAPSHOT}|" \
        /etc/apt/sources.list.d/debian.sources; \
    test "$(grep -c "snapshot.debian.org.*${SNAPSHOT}" /etc/apt/sources.list.d/debian.sources)" -ge 2; \
    printf 'Acquire::Check-Valid-Until "false";\nAcquire::Retries "5";\n' > /etc/apt/apt.conf.d/80-snapshot; \
    apt-get update; \
    apt-get install -y --no-install-recommends python3 rtl-sdr; \
    rm -rf /var/lib/apt/lists/*; \
    python3 -c 'import ctypes; ctypes.CDLL("librtlsdr.so.0").rtlsdr_get_device_count'

FROM debian AS fetch-source
WORKDIR /source
RUN set -eu; \
    dpkg-query -W -f '${source:Package}=${source:Version}\n' | sort -u > PACKAGES; \
    apt-get update; \
    xargs apt-get source --download-only < PACKAGES; \
    test "$(ls ./*.dsc | wc -l)" -eq "$(wc -l < PACKAGES)"

FROM scratch AS source
LABEL org.opencontainers.image.title="itc-capture source" \
      org.opencontainers.image.description="Source of the Debian packages in the itc-capture image of the same version" \
      org.opencontainers.image.source="https://github.com/jschmall/itc-capture"
COPY --from=fetch-source /source /source
COPY LICENSES.md /source/

FROM debian AS kit
LABEL org.opencontainers.image.title="itc-capture" \
      org.opencontainers.image.description="Records railroad ITC (220 MHz) packets to a file" \
      org.opencontainers.image.source="https://github.com/jschmall/itc-capture"
COPY --from=build /out/fredd /usr/local/bin/fredd
COPY --from=build /out/LICENSE /out/NOTICE.md /out/rust-libraries.txt /usr/share/doc/fredd/
COPY LICENSE LICENSES.md /usr/share/doc/itc-capture/
COPY capture.py /usr/local/bin/capture.py
ENTRYPOINT ["python3", "/usr/local/bin/capture.py"]
CMD ["run"]
