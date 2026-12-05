# Staging domain, TLS, and Caddy

This guide prepares staging; it does not deploy it. Replace all example values and inject secrets outside source control.

## DNS and firewall

1. Allocate a staging hostname such as `hireflow-staging.example.com`.
2. Create an `A` record pointing to the staging server's public IPv4 address and an `AAAA` record only when IPv6 routing is configured.
3. Permit inbound TCP 80 and TCP/UDP 443. Do not expose PostgreSQL, Redis, API port 8000, or web port 5173.
4. Wait for public DNS resolution before starting Caddy. Automatic certificate issuance requires the hostname to reach the server.

## Configuration

Copy `.env.staging.example` to a secret-managed deployment environment and replace every placeholder. Set `HIREFLOW_DOMAIN` to the hostname only, without a scheme or path. Ensure `FRONTEND_BASE_URL`, `CORS_ORIGINS`, and `TRUSTED_HOSTS` describe the same HTTPS origin.

Validate without starting services:

```powershell
$env:HIREFLOW_DOMAIN = "hireflow-staging.example.com"
docker compose -f compose.yaml -f compose.production.yaml config --quiet
docker run --rm -e HIREFLOW_DOMAIN=$env:HIREFLOW_DOMAIN -v "${PWD}/Caddyfile.example:/etc/caddy/Caddyfile:ro" caddy:2.10-alpine caddy validate --config /etc/caddy/Caddyfile
```

When separately approved, start the production composition with both files. Caddy publishes only 80/443; API, web, PostgreSQL, Redis, and Celery stay on the private Compose network.

## Verification checklist

- HTTP redirects to HTTPS.
- `/api/v1/...` and `/health` reach the API; all other paths reach the frontend.
- HSTS appears only on the HTTPS response.
- Candidate cookies are `HttpOnly`, `Secure`, `SameSite=Strict`, and restricted to `/api/v1/candidate-access` in staging/production.
- Requests with an untrusted `Host` are rejected.
- Uploads above 30 MB are rejected at the proxy; application-specific limits remain stricter.
- PostgreSQL 5432, Redis 6379, API 8000, and web 5173 are not publicly reachable.

## Troubleshooting

- Certificate failure: verify DNS, public ports, clock, and ACME rate limits.
- `502`: inspect API/web health and Docker network membership.
- Upload timeout: inspect Caddy and API request logs using the request ID; do not increase limits beyond product validation constraints.
- Browser CORS or cookie errors: compare the exact HTTPS origin across the three production settings above.
