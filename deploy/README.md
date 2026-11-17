# VPS setup (one time) - DuckDNS + the existing nginx container

The existing nginx container owns ports 80/443. role-pilot adds ONE mounted config file to it; after
that, deploys manage the nginx config and the TLS certificate automatically. No image rebuilds.

1. **DuckDNS:** create e.g. `rolepilot.duckdns.org` at duckdns.org pointing at the VPS public IP
   (`dig +short rolepilot.duckdns.org` must return it).
2. **Create the deploy directory and an empty conf file** (so Docker doesn't create a directory):
   ```bash
   sudo mkdir -p /opt/role-pilot && sudo chown $USER /opt/role-pilot
   touch /opt/role-pilot/nginx-rolepilot.conf
   ```
3. **Mount it in the other stack's nginx service** (its docker-compose.yml), then recreate that
   one service once (`docker compose up -d nginx`):
   ```yaml
   volumes:
     - /opt/role-pilot/nginx-rolepilot.conf:/etc/nginx/conf.d/rolepilot.conf:ro
   ```
   Its existing certbot volume and webroot are reused for the certificate; its renew loop
   renews this cert too. (Mounting `:ro` is fine - deploys edit the file on the host.)
4. **`.env`:** `cp env.production.example .env` in `/opt/role-pilot`, fill in secrets, `DOMAIN`,
   and `LETSENCRYPT_EMAIL`. `NGINX_CONTAINER` and `PROXY_NETWORK` are auto-detected; set them only if detection fails.
5. **Run the deploy workflow.** It will: start the stack, write the nginx config (HTTP only),
   request the certificate for `DOMAIN`, then enable HTTPS and reload nginx. If nginx's config test
   fails it restores the previous file and does not reload, so the other sites stay up.
6. **Firewall:** only 22/80/443. role-pilot publishes no host ports.
