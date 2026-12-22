# The fredd decoder plus the capture script. Build fredd first (README, "For maintainers").
ARG FREDD_IMAGE=fredd:0.25.0
FROM ${FREDD_IMAGE}
LABEL org.opencontainers.image.title="itc-capture" \
      org.opencontainers.image.description="Records railroad ITC (220 MHz) packets to a file" \
      org.opencontainers.image.licenses="MIT"
COPY capture.py /usr/local/bin/capture.py
HEALTHCHECK NONE
ENTRYPOINT ["python3", "/usr/local/bin/capture.py"]
CMD ["run"]
