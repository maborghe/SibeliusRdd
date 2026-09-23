# Local minikube environment

Runs the application components locally in minikube:

- `life` — Flask microservice from `microservices/life`, serving `GET /life/events` on port 8080.
- `finland` — Flask microservice from `microservices/finland`, serving `POST /search` on port 8080, exposed under `/finland`.
- `web` — nginx static site from `web`, serving `index.html` on port 8080.

## Service-to-service security

`life` calls `finland` (to resolve place references) over mutual TLS, terminated by an
Envoy sidecar in each pod — the app containers themselves only ever speak plain HTTP on
localhost:

- `finland`'s pod runs an Envoy sidecar listening on `:8443` that terminates TLS,
  requires and verifies a client certificate signed by the cluster's throwaway CA, and
  forwards the plaintext request to the `finland` app container over loopback.
- `life`'s pod runs an Envoy sidecar listening on `127.0.0.1:9001` that accepts the
  `life` app's plaintext request and re-originates it as an mTLS connection to
  `finland.sibelius-rdd.svc.cluster.local:8443`, presenting its own client certificate
  and verifying finland's server certificate.
- `life`'s `FINLAND_SERVICE_URL` is set to `http://127.0.0.1:9001/search` so the app
  never needs to know about certificates.

Certificates are generated fresh on every `start.sh` run by
`minikube/certs/generate-certs.sh` (self-signed CA + short-lived leaf certs) and stored
only as Kubernetes secrets (`finland-envoy-certs`, `life-envoy-certs`) — nothing is
written to disk. The external ingress path (`/finland/...` from the browser) is
unaffected and still goes over plain HTTP to `finland`'s port 80.

## Prerequisites

- `minikube`, `kubectl`, and Docker (installed via Homebrew / OrbStack).

## Start

```
./minikube/start.sh
```

This starts a `sibelius-rdd` minikube profile (docker driver), enables the ingress addon,
builds all container images directly into minikube's Docker daemon, applies the
manifests in `minikube/k8s/`, and switches the ingress-nginx-controller service to
`LoadBalancer` (needed for `minikube tunnel` to work on macOS).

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
