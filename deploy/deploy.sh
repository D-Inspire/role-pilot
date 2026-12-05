#!/usr/bin/env bash
# Runs ON THE VPS (copied there by .github/workflows/deploy-to-vps.yml). Never run with secrets on the command line.
# Required env (set by the workflow): IMAGE_OWNER, IMAGE_TAG. Requires ./.env next to this file.
set -Eeuo pipefail
trap 'status=$?; echo "!! deploy.sh failed at line ${LINENO} (exit ${status})" >&2' ERR
cd "$(dirname "$0")"
echo "==> Deployment script started in $(pwd)"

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
API_DOMAIN="$(envval API_DOMAIN)"
LETSENCRYPT_EMAIL="$(envval LETSENCRYPT_EMAIL)"
for v in DOMAIN API_DOMAIN LETSENCRYPT_EMAIL; do
  [ -n "${!v}" ] || { echo ".env is missing a value for ${v}"; exit 1; }
done
grep -Fq "server_name ${DOMAIN} ${API_DOMAIN};" nginx.conf || {
  echo "nginx.conf server names must match DOMAIN and API_DOMAIN in .env"; exit 1;
}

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

cert_exists() {
  $COMPOSE run --rm --no-deps --entrypoint /bin/sh certbot \
    -c "test -s '/etc/letsencrypt/live/$1/fullchain.pem'"
}

stop_acme() {
  $COMPOSE --profile acme stop nginx-acme >/dev/null 2>&1 || true
  $COMPOSE --profile acme rm -f nginx-acme >/dev/null 2>&1 || true
}

issue_certificate() {
  local cert_name="$1" domain="$2"
  echo "==> Requesting Let's Encrypt certificate for ${domain}"
  if ! $COMPOSE run --rm --no-deps certbot certonly --webroot -w /var/www/certbot \
    --cert-name "$cert_name" -d "$domain" --email "$LETSENCRYPT_EMAIL" --agree-tos --no-eff-email -n; then
    stop_acme
    return 1
  fi
}

apply_nginx() {
  if $COMPOSE exec -T nginx nginx -t >/dev/null 2>&1; then
    $COMPOSE exec -T nginx nginx -s reload
  else
    echo "!! nginx config test failed - refusing to reload"
    $COMPOSE exec -T nginx nginx -t || true
    return 1
  fi
}

echo "==> Pulling images (tag ${IMAGE_TAG})"
export IMAGE_TAG
$COMPOSE pull

NEED_CERTS=false
if ! cert_exists rolepilot || ! cert_exists rolepilot-api; then
  NEED_CERTS=true
fi
if [ "$NEED_CERTS" = true ]; then
  running_nginx="$($COMPOSE ps --status running -q nginx)"
  [ -z "$running_nginx" ] || $COMPOSE stop nginx
  $COMPOSE --profile acme up -d --no-deps nginx-acme
  if ! cert_exists rolepilot; then issue_certificate rolepilot "$DOMAIN"; fi
  if ! cert_exists rolepilot-api; then issue_certificate rolepilot-api "$API_DOMAIN"; fi
  stop_acme
fi

echo "==> Testing nginx configuration"
$COMPOSE run --rm --no-deps nginx nginx -t

echo "==> Starting services"
$COMPOSE up -d --remove-orphans

echo "==> Configuring nginx"
apply_nginx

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
