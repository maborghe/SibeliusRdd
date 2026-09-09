#!/usr/bin/env bash
set -euo pipefail

PROFILE="sibelius-rdd"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> Starting minikube profile '${PROFILE}'"
minikube start -p "${PROFILE}" --driver=docker

echo "==> Enabling ingress addon"
minikube addons enable ingress -p "${PROFILE}"

echo "==> Building images directly into the minikube cluster"
minikube image build -p "${PROFILE}" -t sibelius-life:local "${REPO_ROOT}/microservices/life"
minikube image build -p "${PROFILE}" -t sibelius-web:local "${REPO_ROOT}/web"

echo "==> Applying Kubernetes manifests"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/namespace.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/life.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/web.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/ingress.yaml"

echo "==> Waiting for deployments to become ready"
kubectl -n sibelius-rdd rollout status deployment/life --timeout=120s
kubectl -n sibelius-rdd rollout status deployment/web --timeout=120s

MINIKUBE_IP="$(minikube ip -p "${PROFILE}")"
echo ""
echo "Cluster is ready."
echo "Add this to /etc/hosts to use the ingress:"
echo "  ${MINIKUBE_IP} sibelius.local"
echo ""
echo "Then browse to:"
echo "  http://sibelius.local/          (web)"
echo "  http://sibelius.local/life/events (life API)"
echo ""
echo "Alternatively, without editing /etc/hosts:"
echo "  minikube service -p ${PROFILE} -n sibelius-rdd web --url"
