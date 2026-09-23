#!/usr/bin/env bash
# Generates a throwaway CA plus mTLS leaf certificates for the life <-> finland
# Envoy sidecars, and stores them directly as Kubernetes secrets. Nothing is
# written to disk outside of a temp dir that is removed on exit.
set -euo pipefail

NAMESPACE="sibelius-rdd"
OUT_DIR="$(mktemp -d)"
trap 'rm -rf "${OUT_DIR}"' EXIT

echo "==> Generating CA"
openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
  -keyout "${OUT_DIR}/ca.key" -out "${OUT_DIR}/ca.crt" \
  -subj "/CN=sibelius-rdd-envoy-ca" >/dev/null 2>&1

echo "==> Generating finland server certificate"
openssl req -newkey rsa:2048 -nodes \
  -keyout "${OUT_DIR}/finland.key" -out "${OUT_DIR}/finland.csr" \
  -subj "/CN=finland" >/dev/null 2>&1
openssl x509 -req -in "${OUT_DIR}/finland.csr" \
  -CA "${OUT_DIR}/ca.crt" -CAkey "${OUT_DIR}/ca.key" -CAcreateserial \
  -out "${OUT_DIR}/finland.crt" -days 365 \
  -extfile <(printf "subjectAltName=DNS:finland,DNS:finland.%s.svc.cluster.local" "${NAMESPACE}") >/dev/null 2>&1

echo "==> Generating life client certificate"
openssl req -newkey rsa:2048 -nodes \
  -keyout "${OUT_DIR}/life.key" -out "${OUT_DIR}/life.csr" \
  -subj "/CN=life" >/dev/null 2>&1
openssl x509 -req -in "${OUT_DIR}/life.csr" \
  -CA "${OUT_DIR}/ca.crt" -CAkey "${OUT_DIR}/ca.key" -CAcreateserial \
  -out "${OUT_DIR}/life.crt" -days 365 \
  -extfile <(printf "subjectAltName=DNS:life") >/dev/null 2>&1

echo "==> Storing certificates as Kubernetes secrets"
kubectl -n "${NAMESPACE}" create secret generic finland-envoy-certs \
  --from-file=tls.crt="${OUT_DIR}/finland.crt" \
  --from-file=tls.key="${OUT_DIR}/finland.key" \
  --from-file=ca.crt="${OUT_DIR}/ca.crt" \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl -n "${NAMESPACE}" create secret generic life-envoy-certs \
  --from-file=tls.crt="${OUT_DIR}/life.crt" \
  --from-file=tls.key="${OUT_DIR}/life.key" \
  --from-file=ca.crt="${OUT_DIR}/ca.crt" \
  --dry-run=client -o yaml | kubectl apply -f -
