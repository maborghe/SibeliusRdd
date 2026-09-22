# Local minikube environment

Runs the application components locally in minikube:

- `life` — Flask microservice from `microservices/life`, serving `GET /life/events` on port 8080.
- `finland` — Flask microservice from `microservices/finland`, serving `POST /search` on port 8080, exposed under `/finland`.
- `web` — nginx static site from `web`, serving `index.html` on port 8080.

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
