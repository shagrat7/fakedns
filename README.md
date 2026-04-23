# FakeDNS

A minimal UDP DNS resolver that answers queries from a static in-memory configuration. Intended for use in OpenShift/Kubernetes environments where you need a controllable DNS endpoint without forwarding to the internet.

## Project structure

```
fakedns/
├── server.py          # DNS server implementation (Python + dnslib)
├── requirements.txt   # Python dependencies
├── Dockerfile         # OpenShift-safe image (non-root, port 8053)
└── k8s/
    ├── deployment.yaml
    └── service.yaml
```

## Static records

Records are defined in the `RECORDS` dict at the top of `server.py`:

```python
RECORDS: dict[str, str] = {
    "example.com.": "1.2.3.4",
}
```

Add or remove entries there and rebuild the image. Trailing dots on domain names are required (standard DNS wire-format).

Unknown domains return `NXDOMAIN`. Only `A` record queries are answered; all other query types also return `NXDOMAIN`.

## Build the image

```bash
docker build -t fakedns:latest .
```

Tag and push to your registry before deploying:

```bash
docker tag fakedns:latest <registry>/fakedns:latest
docker push <registry>/fakedns:latest
```

Update the `image:` field in `k8s/deployment.yaml` accordingly.

## Test locally

Run the container:

```bash
docker run --rm -p 8053:8053/udp fakedns:latest
```

Query it with `dig`:

```bash
# should return 1.2.3.4
dig @127.0.0.1 -p 8053 example.com A

# should return NXDOMAIN
dig @127.0.0.1 -p 8053 notfound.example A
```

Expected log output:

```
2026-04-23T10:00:00Z INFO FakeDNS listening on udp 0.0.0.0:8053
2026-04-23T10:00:05Z INFO query from=127.0.0.1 type=A name=example.com.
```

## Deploy on OpenShift / Kubernetes

```bash
# apply both manifests
kubectl apply -f k8s/

# verify the pod is running
kubectl get pods -l app=fakedns

# check logs
kubectl logs -l app=fakedns
```

The `Service` exposes standard DNS port **53** (UDP) cluster-wide and forwards traffic to the container's unprivileged port **8053**. Pods in the same namespace can resolve names via:

```
nslookup example.com fakedns.default.svc.cluster.local
```

(replace `default` with your actual namespace)

## OpenShift security notes

- The container runs as UID **1001** (`USER 1001` in the Dockerfile).
- The pod `securityContext` sets `runAsNonRoot: true` and drops all Linux capabilities.
- `readOnlyRootFilesystem: true` is enabled; `dnslib` requires no writable paths at runtime.
- Binding to port 8053 requires no special privileges — the `NET_BIND_SERVICE` capability (needed for ports < 1024) is not requested.

## Environment variables

| Variable        | Default   | Description                  |
|-----------------|-----------|------------------------------|
| `FAKEDNS_HOST`  | `0.0.0.0` | Interface to listen on       |
| `FAKEDNS_PORT`  | `8053`    | UDP port to bind             |
