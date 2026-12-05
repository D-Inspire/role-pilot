#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

COMPOSE=(docker compose --env-file .env -f docker-compose.prod.yml)
"${COMPOSE[@]}" run --rm --no-deps certbot renew --webroot -w /var/www/certbot --quiet
"${COMPOSE[@]}" exec -T nginx nginx -s reload
