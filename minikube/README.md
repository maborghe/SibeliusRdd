# Local minikube environment

Runs the application components locally in minikube:

- `life` — Flask microservice from `microservices/life`, serving `GET /life/events` on port 8080.
- `finland` — Flask microservice from `microservices/finland`, serving `POST /search` on port 8080. Not exposed externally — see below.
- `forum` — Flask microservice from `microservices/forum`, port 8080. A forum has many chats, each with many messages:
  - `POST /forum/chats` `{"name": "..."}` → `201` with the new chat; `GET /forum/chats` lists chats.
  - `POST /forum/chats/<chat_id>/messages` `{"author": "...", "message": "..."}` → `201` with the stored message (`404` if the chat doesn't exist).
  - `GET /forum/chats/<chat_id>/messages?limit=50` → messages, newest first (`limit` 1–200).

  Stored in Cassandra (keyspace `forum`, created on first use). Table `messages` has primary key `((chat_id), created_at, message_id)`: each chat is one partition, and its messages are clustered by creation date (descending), so reading a chat is a single-partition, already-sorted read. `message_id` only breaks ties between messages created in the same millisecond. Table `chats` (`chat_id` primary key) holds the chat names.
- `cassandra` — single-node Cassandra StatefulSet (`minikube/k8s/cassandra.yaml`), opted out of Istio sidecar injection. First startup takes a minute or two.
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
- A `PeerAuthentication` (`minikube/k8s/istio-mtls.yaml`) sets `STRICT` mTLS on
  `finland`: its sidecar rejects any connection that isn't mTLS, so only other
  mesh workloads (with an Istio-issued identity) can reach it. `life`'s sidecar
  transparently upgrades its plain-HTTP calls to `finland` into mTLS — the apps
  themselves still just speak plain HTTP on `localhost`, they just can't be reached
  any other way anymore.
- `life` no longer needs a `FINLAND_SERVICE_URL` override — it calls `finland` at its
  normal in-cluster address (`http://finland/search`) and the sidecar transparently
  intercepts and secures the connection.

Because `finland` now rejects non-mTLS traffic, the external `/finland/...` ingress
route was removed — nginx-ingress isn't part of the mesh and has no Istio identity, so
it could never satisfy `STRICT` mode. `finland` is only reachable from other mesh
workloads now. For debugging, use `kubectl exec` into the `finland` pod and talk to it
over `localhost` (that stays inside the pod's network namespace, so it isn't subject to
the `PeerAuthentication` policy at all):

```
kubectl exec -n sibelius-rdd deploy/finland -c finland -- \
  curl -s -X POST 'http://localhost:8080/search?query=Helsinki'
```

Note this is also a looser guarantee than the original Envoy setup: that config also
verified the caller's certificate SAN was exactly `life`, whereas here any mesh sidecar
could call `finland` over mTLS (nothing currently restricts it to `life` specifically).
Tightening that would mean adding an `AuthorizationPolicy` scoped to `life`'s
ServiceAccount identity — ask if you want that added.

## Access model (public vs admin)

**Public surface.** The only way in from outside the cluster is the nginx Ingress
(`minikube/k8s/ingress.yaml`), which is an allow-list: `/life/events`, `/forum` and `/`.
Everything else (`finland`, Elasticsearch, Cassandra, Kafka) is a ClusterIP service with
no Ingress route, so it is not reachable from outside.

**Admin surface.** Troubleshooting endpoints such as Elasticsearch are never exposed.
Admins reach them from the host through the Kubernetes API with `kubectl port-forward`,
then use plain curl on localhost:

```
kubectl port-forward -n sibelius-rdd svc/elasticsearch 9200:9200
curl 'localhost:9200/_cat/indices?v'
curl 'localhost:9200/forum_messages/_search?pretty&size=20&sort=created_at:desc'
```

`mbui` (Kafbat UI) is a web UI for inspecting Kafka topics, messages and consumer groups.
It is likewise ClusterIP-only; open it through a port-forward and browse http://localhost:8080:

```
kubectl port-forward -n sibelius-rdd svc/mbui 8080:80
```

**Who may do it.** Port-forwarding is authorized by Kubernetes RBAC. The `es-admin` Role
in `minikube/k8s/admin-rbac.yaml` allows `create` on `pods/portforward` (plus read access
to pods and services) and is bound to the `admins` group. Anyone without that permission
cannot open the tunnel. On local minikube your own kubeconfig is cluster-admin, so the
policy only becomes visible when you check it with another identity:

```
kubectl auth can-i create pods/portforward -n sibelius-rdd --as=x --as-group=admins   # yes
kubectl auth can-i create pods/portforward -n sibelius-rdd --as=nobody                # no
```

**Known limits and next steps.**
- Elasticsearch itself has no authentication (`xpack.security.enabled=false`), and any pod
  inside the cluster can still call it. Next: a default-deny `NetworkPolicy` (needs a CNI
  that enforces it, e.g. `minikube start --cni=calico`) and an Istio `AuthorizationPolicy`
  that only admits the `forum` and `forum-cdc-sync` identities.
- `/forum` is a Prefix route, so every forum route is public, including
  `/forum/messages/search`. Narrow it if search should not be public.
- For a URL-based admin entry point, add a second Ingress on its own host and
  `ingressClassName` with authentication, then enable Elasticsearch security.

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
3. Browse to `http://sibelius.local/` and `http://sibelius.local/life/events`. `finland`
   is no longer reachable through the ingress — see "Service-to-service security" above
   for debugging it via `kubectl exec`.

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
