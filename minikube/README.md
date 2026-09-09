# Local minikube environment

Runs the two application components locally in minikube:

- `life` — Flask microservice from `microservices/life`, serving `GET /life/events` on port 8080.
- `web` — nginx static site from `web`, serving `index.html` on port 8080.

## Prerequisites

- `minikube`, `kubectl`, and Docker (installed via Homebrew / OrbStack).

## Start

```
./minikube/start.sh
```

This starts a `sibelius-rdd` minikube profile (docker driver), enables the ingress addon,
builds both container images directly into minikube's Docker daemon, and applies the
manifests in `minikube/k8s/`.

## Access

Either add the printed minikube IP to `/etc/hosts` as `sibelius.local` and browse to
`http://sibelius.local/` and `http://sibelius.local/life/events`, or skip ingress and run:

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
