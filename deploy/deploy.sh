#!/usr/bin/env bash
# Runs ON THE VPS (copied there by .github/workflows/cd.yml). Never run with secrets on the command line.
# Required env (set by the workflow): IMAGE_OWNER, IMAGE_TAG. Requires ./.env next to this file.
set -euo pipefail
cd "$(dirname "$0")"

: "${IMAGE_OWNER:?IMAGE_OWNER not set}" "${IMAGE_TAG:?IMAGE_TAG not set}"
export IMAGE_OWNER="${IMAGE_OWNER,,}"

command -v docker >/dev/null || { echo "docker is not installed"; exit 1; }
docker compose version >/dev/null || { echo "docker compose plugin is missing"; exit 1; }
docker info >/dev/null 2>&1 || {
  echo "Cannot talk to the Docker daemon as user '$(id -un)'."
  echo "Fix: sudo usermod -aG docker $(id -un)   (then log in again), or check that Docker is running."
  exit 1
}

if [ ! -f .env ]; then
  echo "Missing $(pwd)/.env - copy deploy/env.production.example to .env and fill it in"; exit 1
fi
for v in POSTGRES_PASSWORD SECRET_KEY TOKEN_ENCRYPTION_KEY STORAGE_ENCRYPTION_KEY; do
  grep -Eq "^${v}=.+" .env || { echo ".env is missing a value for ${v}"; exit 1; }
done
grep -Eq '^ENVIRONMENT=production' .env || { echo ".env must set ENVIRONMENT=production"; exit 1; }
chmod 600 .env

# ---- nginx settings (from .env) ----
envval() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '"' | tr -d "'" ; }
DOMAIN="$(envval DOMAIN)"
LETSENCRYPT_EMAIL="$(envval LETSENCRYPT_EMAIL)"
for v in DOMAIN LETSENCRYPT_EMAIL; do
  [ -n "${!v}" ] || { echo ".env is missing a value for ${v}"; exit 1; }
done

# One deploy at a time
exec 9>.deploy.lock
flock -n 9 || { echo "Another deploy is running"; exit 1; }

COMPOSE="docker compose -f docker-compose.prod.yml"
PREV_TAG="$(cat .last_good_tag 2>/dev/null || true)"

wait_healthy() {
  for _ in $(seq 1 30); do
    if $COMPOSE exec -T api python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health/ready',timeout=4)" >/dev/null 2>&1; then
      return 0
    fi
    sleep 5
  done
  return 1
}

CONF=nginx-rolepilot.conf
cert_exists() { $COMPOSE exec -T nginx test -f /etc/letsencrypt/live/rolepilot/fullchain.pem; }

# Render the nginx conf (HTTP-only until a certificate exists), test it, and reload only on success.
render_nginx() {
  local tmp; tmp="$(mktemp)"
  sed "s/__DOMAIN__/${DOMAIN}/g" nginx.conf.template > "$tmp"
  cert_exists || sed -i '/#__TLS_BEGIN__/,/#__TLS_END__/d' "$tmp"
  [ -f "$CONF" ] && cp "$CONF" "$CONF.bak"
  cat "$tmp" > "$CONF"; rm -f "$tmp"
}

apply_nginx() {
  render_nginx
  if $COMPOSE exec -T nginx nginx -t >/dev/null 2>&1; then
    $COMPOSE exec -T nginx nginx -s reload
  else
    echo "!! nginx config test failed - restoring previous config"
    $COMPOSE exec -T nginx nginx -t || true
    if [ -f "$CONF.bak" ]; then cat "$CONF.bak" > "$CONF"; else : > "$CONF"; fi
    return 1
  fi
}

# Nginx needs a valid config file before its first start.
render_nginx

echo "==> Pulling images (tag ${IMAGE_TAG})"
export IMAGE_TAG
$COMPOSE pull

echo "==> Starting services"
$COMPOSE up -d --remove-orphans

echo "==> Configuring nginx"
apply_nginx
if ! cert_exists; then
  echo "==> Requesting Let's Encrypt certificate for ${DOMAIN}"
  $COMPOSE run --rm --no-deps certbot certonly --webroot -w /var/www/certbot --cert-name rolepilot -d "$DOMAIN" \
    --email "$LETSENCRYPT_EMAIL" --agree-tos --no-eff-email -n
  apply_nginx
fi

echo "==> Waiting for /health/ready"
if wait_healthy; then
  echo "$IMAGE_TAG" > .last_good_tag
  docker image prune -f >/dev/null
  $COMPOSE ps
  echo "==> Deploy of ${IMAGE_TAG} succeeded"
  exit 0
fi

echo "!! API did not become healthy"; $COMPOSE logs --tail=80 api || true
if [ -n "$PREV_TAG" ] && [ "$PREV_TAG" != "$IMAGE_TAG" ]; then
  echo "==> Rolling back to ${PREV_TAG}"
  export IMAGE_TAG="$PREV_TAG"
  $COMPOSE up -d --remove-orphans || true
  wait_healthy && echo "Rollback healthy" || echo "Rollback also unhealthy - investigate manually"
fi
exit 1
