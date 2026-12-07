#!/usr/bin/env bash
set -euo pipefail

PROFILE="sibelius-rdd"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> Starting minikube profile '${PROFILE}'"
minikube start -p "${PROFILE}" --driver=docker

echo "==> Enabling ingress addon"
minikube addons enable ingress -p "${PROFILE}"

echo "==> Installing Istio control plane"
command -v istioctl >/dev/null || { echo "istioctl not found; install it: https://istio.io/latest/docs/setup/getting-started/#download"; exit 1; }
istioctl install --set profile=minimal -y

echo "==> Building images directly into the minikube cluster"
minikube image build -p "${PROFILE}" -t sibelius-life:local "${REPO_ROOT}/microservices/life"
minikube image build -p "${PROFILE}" -t sibelius-finland:local "${REPO_ROOT}/microservices/finland"
minikube image build -p "${PROFILE}" -t sibelius-forum:local "${REPO_ROOT}/microservices/forum"
minikube image build -p "${PROFILE}" -t sibelius-debezium-cassandra:local "${REPO_ROOT}/microservices/forum/debezium"
minikube image build -p "${PROFILE}" -t sibelius-forum-cdc-sync:local "${REPO_ROOT}/microservices/forum/cdc-sync"
minikube image build -p "${PROFILE}" -t sibelius-web:local "${REPO_ROOT}/web"

echo "==> Applying namespace (Istio sidecar injection enabled)"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/namespace.yaml"

echo "==> Applying Istio mTLS policy"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/istio-mtls.yaml"

echo "==> Applying Kubernetes manifests"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/life.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/finland.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/kafka.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/mbui.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/elasticsearch.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/cassandra.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/forum-cdc-sync.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/forum.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/web.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/ingress.yaml"
kubectl apply -f "${REPO_ROOT}/minikube/k8s/admin-rbac.yaml"

echo "==> Waiting for deployments to become ready"
kubectl -n sibelius-rdd rollout status deployment/life --timeout=120s
kubectl -n sibelius-rdd rollout status deployment/finland --timeout=120s
kubectl -n sibelius-rdd rollout status deployment/kafka --timeout=120s
kubectl -n sibelius-rdd rollout status deployment/mbui --timeout=180s
kubectl -n sibelius-rdd rollout status deployment/elasticsearch --timeout=120s
kubectl -n sibelius-rdd rollout status statefulset/cassandra --timeout=300s
kubectl -n sibelius-rdd rollout status deployment/forum-cdc-sync --timeout=120s
kubectl -n sibelius-rdd rollout status deployment/forum --timeout=120s
kubectl -n sibelius-rdd rollout status deployment/web --timeout=120s

echo "==> Switching ingress-nginx-controller to LoadBalancer (required for 'minikube tunnel' on macOS)"
kubectl patch svc ingress-nginx-controller -n ingress-nginx -p '{"spec": {"type": "LoadBalancer"}}'
kubectl config set-context --current --namespace=sibelius-rdd

echo ""
echo "Cluster is ready."
echo "The docker driver's node IP isn't reachable from the Mac host directly, so run a tunnel"
echo "in a separate terminal (leave it running):"
echo "  sudo minikube tunnel -p ${PROFILE}"
echo ""
echo "Once the tunnel is up, add this to /etc/hosts:"
echo "  127.0.0.1 sibelius.local"
echo ""
echo "Then browse to:"
echo "  http://sibelius.local/                        (web)"
echo "  http://sibelius.local/life/events              (life API)"
echo "  http://sibelius.local/forum/chats              (forum API: chats and their messages)"
echo "  http://sibelius.local/forum/messages/search?q=foo (forum search API)"
echo ""
echo "Alternatively, without the tunnel or /etc/hosts:"
echo "  minikube service -p ${PROFILE} -n sibelius-rdd web --url"
