# VPS setup (one time) - dedicated nginx + DuckDNS

The production Compose stack runs its own nginx on host ports 80 and 443 and manages its own
Let's Encrypt certificate. Stop and remove any existing reverse proxy that owns those ports before
starting this stack.

1. **DuckDNS:** create e.g. `rolepilot.duckdns.org` at duckdns.org pointing at the VPS public IP
   (`dig +short rolepilot.duckdns.org` must return it).
2. **Create the deploy directory:** copy the contents of `deploy/` to `/opt/role-pilot`. The
   deployment script creates `nginx-rolepilot.conf` before starting the stack.
3. **Configure `.env`:** copy `env.production.example` to `.env` in `/opt/role-pilot`, then fill in
   secrets, `DOMAIN`, `LETSENCRYPT_EMAIL`, and the GHCR `IMAGE_OWNER`. Never commit the filled-in
   file.
4. **Deploy:** run the deploy workflow. It starts nginx with HTTP-only config, requests the
   certificate, then enables HTTPS and reloads nginx. It also checks nginx's configuration before
   reloading.
5. **Renewal:** add a daily cron job on the VPS to run
   `/opt/role-pilot/renew-certificate.sh`. The script renews certificates when due and reloads
   nginx.
6. **Firewall:** allow 22, 80, and 443. The API is bound to localhost; application services are
   not otherwise published to the host.
