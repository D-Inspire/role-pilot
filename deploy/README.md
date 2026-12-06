# VPS setup (one time) - dedicated nginx + DuckDNS

The production Compose stack runs its own nginx on host ports 80 and 443 and manages its own
Let's Encrypt certificate. Stop and remove any existing reverse proxy that owns those ports before
starting this stack.

1. **DuckDNS:** create `rolepilot.duckdns.org` and `api-rolepilot.duckdns.org` pointing at the VPS
   public IP (`dig +short` for each hostname must return it).
2. **Create the deploy directory:** copy the contents of `deploy/` and the repository-root
   `nginx.conf` to `/opt/role-pilot`. Compose mounts that real nginx config directly at
   `/etc/nginx/conf.d/default.conf`.
3. **Configure `.env`:** on a fresh install, copy `env.production.example` to `.env` in
   `/opt/role-pilot`. For an existing install, keep its secrets and set `API_DOMAIN` to
   `api-rolepilot.duckdns.org` and `API_BASE_URL` to `https://api-rolepilot.duckdns.org`. Ensure
   both domain names, `LETSENCRYPT_EMAIL`, and the GHCR `IMAGE_OWNER` are set. Update OAuth
   providers' registered callback URLs to use the new API base URL. Never commit the filled-in file.
4. **Deploy:** run the deploy workflow. If certificates are missing, it starts a temporary
   HTTP-only nginx responder for ACME challenges, requests separate certificates, then starts the
   main nginx with `nginx.conf`. The web domain routes `/api/v1/` directly to FastAPI and other
   requests to Next.js; the API domain proxies directly to FastAPI.
5. **Renewal:** add a daily cron job on the VPS to run
   `/opt/role-pilot/renew-certificate.sh`. The script renews certificates when due and reloads
   nginx.
6. **Firewall:** allow 22, 80, and 443. The API is reachable publicly only through nginx; other
   application services are not published to the host.
