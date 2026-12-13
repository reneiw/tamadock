# syntax=docker/dockerfile:1

# Build the upstream community release without relying on the retired image.
FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS builder
ARG TARGETOS
ARG TARGETARCH
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    set -eu; \
    commit=9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a; \
    module=github.com/minio/minio@v0.0.0-20251015172955-9e49d5e7a648; \
    go mod download "$module"; \
    cd "/go/pkg/mod/$module"; \
    CGO_ENABLED=0 GOOS="$TARGETOS" GOARCH="$TARGETARCH" go build -trimpath \
      -ldflags="-s -w -X github.com/minio/minio/cmd.Version=2025-10-15T17:29:55Z -X github.com/minio/minio/cmd.ReleaseTag=RELEASE.2025-10-15T17-29-55Z -X github.com/minio/minio/cmd.CommitID=$commit -X github.com/minio/minio/cmd.ShortCommitID=${module##*-} -X github.com/minio/minio/cmd.CopyrightYear=2025" \
      -o /out/minio .

FROM alpine:3
COPY --from=builder /out/minio /usr/local/bin/minio
EXPOSE 9000 9001
ENTRYPOINT ["minio", "server", "--console-address", ":9001", "/export"]
