# Local minikube environment

Runs the application components locally in minikube:

- `life` — Flask microservice from `microservices/life`, serving `GET /life/events` on port 8080.
- `finland` — Flask microservice from `microservices/finland`, serving `POST /search` on port 8080, exposed under `/finland`.
- `web` — nginx static site from `web`, serving `index.html` on port 8080.

## Service-to-service security

`life` calls `finland` (to resolve place references) over mutual TLS, handled entirely by
the Istio service mesh — neither app container knows about certificates, and there's no
per-service Envoy config to hand-write:

- The `sibelius-rdd` namespace is labeled `istio-injection: enabled`
  (`minikube/k8s/namespace.yaml`), so every pod in it (`life`, `finland`, `web`) gets an
  Istio-managed Envoy sidecar injected automatically at deploy time.
- Istio's control plane (`istiod`) issues and rotates short-lived workload certificates
  for every sidecar automatically — there's no cert-generation script and nothing is
  stored as a Kubernetes secret by this repo.
- A `PeerAuthentication` (`minikube/k8s/istio-mtls.yaml`) sets `PERMISSIVE` mTLS on
  `finland`. In practice this means: when `life`'s sidecar calls `finland`, both sidecars
  automatically upgrade the connection to mTLS (each verifying the other's
  Istio-issued workload identity) — the apps themselves just speak plain HTTP on
  `localhost`, exactly as before. `PERMISSIVE` is actually the mesh-wide default, so this
  resource is here mainly for documentation.
- `life` no longer needs a `FINLAND_SERVICE_URL` override — it calls `finland` at its
  normal in-cluster address (`http://finland/search`) and the sidecar transparently
  intercepts and secures the connection.

The external ingress path (`/finland/...` from the browser) is unaffected and still goes
over plain HTTP to `finland`'s port 80 — nginx-ingress isn't part of the mesh, and
`PERMISSIVE` mode lets that plaintext traffic through on the same port. Note this is a
looser guarantee than the original Envoy setup: that config also verified the caller's
certificate SAN was exactly `life`, whereas here any mesh sidecar could call `finland`
over mTLS (nothing currently restricts it to `life` specifically). Tightening that would
mean adding an `AuthorizationPolicy` scoped to `life`'s ServiceAccount identity — ask if
you want that added.

## Prerequisites

- `minikube`, `kubectl`, `istioctl`, and Docker (installed via Homebrew / OrbStack).

## Start

```
./minikube/start.sh
```

This starts a `sibelius-rdd` minikube profile (docker driver), enables the ingress addon,
installs the Istio control plane (`istioctl install --set profile=minimal`), builds all
container images directly into minikube's Docker daemon, applies the manifests in
`minikube/k8s/`, and switches the ingress-nginx-controller service to `LoadBalancer`
(needed for `minikube tunnel` to work on macOS).

## Access

With the docker driver on macOS, the minikube node IP is not reachable from the host
directly, so ingress access needs a tunnel:

1. In a separate terminal, run and leave running:
   ```
   sudo minikube tunnel -p sibelius-rdd
   ```
   This assigns the ingress controller's `LoadBalancer` service an external IP of
   `127.0.0.1`.
2. Add to `/etc/hosts`:
   ```
   127.0.0.1 sibelius.local
   ```
3. Browse to `http://sibelius.local/` and `http://sibelius.local/life/events`, or call
   `POST http://sibelius.local/finland/search?query=Helsinki`.

Alternatively, skip ingress and the tunnel entirely by running:

```
minikube service -p sibelius-rdd -n sibelius-rdd web --url
```

## Stop

```
./minikube/stop.sh
```

## Tear down completely

```
minikube delete -p sibelius-rdd
```
