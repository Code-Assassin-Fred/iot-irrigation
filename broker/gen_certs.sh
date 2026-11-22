#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${BASE_DIR}/certs"
mkdir -p "$OUT"
cd "$OUT"

SAN="${BROKER_SAN:-DNS:localhost,IP:127.0.0.1}"

# Mode 2: add a client certificate
if [ "${1:-}" = "add" ]; then
    NAME="${2:-}"
    if [ -z "$NAME" ]; then
        echo "Usage: $0 add <client-name>"
        exit 1
    fi
    echo "Creating client certificate for ${NAME}..."
    openssl genrsa -out "${NAME}.key" 2048
    openssl req -new -key "${NAME}.key" -subj "/CN=${NAME}" -out "${NAME}.csr"
    printf "extendedKeyUsage=clientAuth\n" > "${NAME}.ext"
    openssl x509 -req -in "${NAME}.csr" -CA ca.crt -CAkey ca.key -CAcreateserial \
        -out "${NAME}.crt" -days 365 -sha256 -extfile "${NAME}.ext"
    rm -f "${NAME}.csr" "${NAME}.ext"
    echo "Client certificate created: ${OUT}/${NAME}.crt"
    exit 0
fi

# Mode 1: Generate CA and broker server certificate
echo "Generating Certificate Authority..."
if [ ! -f ca.key ]; then
    openssl genrsa -out ca.key 2048
fi
if [ ! -f ca.crt ]; then
    openssl req -x509 -new -key ca.key -sha256 -days 365 \
        -subj "/CN=Irrigation-CA" -out ca.crt
fi

echo "Generating Broker Server Certificate..."
openssl genrsa -out server.key 2048
openssl req -new -key server.key -subj "/CN=broker" -out server.csr
printf "subjectAltName=%s\nextendedKeyUsage=serverAuth\n" "$SAN" > server.ext
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
    -out server.crt -days 365 -sha256 -extfile server.ext
rm -f server.csr server.ext

# Generate initial clients
for client in central dev-001 dev-002 rogue; do
    echo "Generating client certificate for ${client}..."
    openssl genrsa -out "${client}.key" 2048
    openssl req -new -key "${client}.key" -subj "/CN=${client}" -out "${client}.csr"
    printf "extendedKeyUsage=clientAuth\n" > "${client}.ext"
    openssl x509 -req -in "${client}.csr" -CA ca.crt -CAkey ca.key -CAcreateserial \
        -out "${client}.crt" -days 365 -sha256 -extfile "${client}.ext"
    rm -f "${client}.csr" "${client}.ext"
done

echo "Certificates successfully generated in ${OUT}"
