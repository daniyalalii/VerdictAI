FROM alpine:3.22.2
WORKDIR /artifact
COPY --chown=10001:10001 scorer.gguf scorer.gguf.sha256 /artifact/
USER 10001:10001
