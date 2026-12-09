#!/usr/bin/env bash
set -euo pipefail
umask 077

cd "$(dirname "$0")/.."
env_file=${PELUDINHOS_ENV_FILE:-.env}
if [[ -f "$env_file" ]]; then
  set -a
  # shellcheck source=/dev/null
  source "$env_file"
  set +a
fi

: "${PELUDINHOS_DATA_DIR:?Set PELUDINHOS_DATA_DIR}"
: "${PELUDINHOS_SECRET_DIR:?Set PELUDINHOS_SECRET_DIR}"
media="$PELUDINHOS_DATA_DIR/media"
previous="$PELUDINHOS_DATA_DIR/previous-assets"
project=${COMPOSE_PROJECT_NAME:-peludinhos}

compose() {
  local env_args=()
  if [[ -f "$env_file" ]]; then env_args=(--env-file "$env_file"); fi
  docker compose "${env_args[@]}" --project-name "$project" "$@"
}

die() {
  echo "$*" >&2
  exit 1
}

prepare() {
  install -d -m 0755 "$PELUDINHOS_DATA_DIR" "$previous"
  install -d -o 10001 -g 10001 -m 0755 "$media" "$media/public"
  install -d -o 10001 -g 10001 -m 0700 "$media/private"
  [[ -d "$PELUDINHOS_SECRET_DIR" ]] || die "Mount the separate secrets directory first."
  for lock in files maintenance; do
    touch "$media/.$lock.lock"
    chown 10001:10001 "$media/.$lock.lock"
  done
}

deploy() {
  # --prebuilt: the images were built elsewhere and loaded here (deploy/ship.sh).
  local prebuilt=${1:-}
  prepare
  if [[ "$prebuilt" != --prebuilt ]]; then
    compose build api web
  fi
  if [[ -n "$(compose ps -q web)" ]]; then
    assets=$(mktemp -d "$PELUDINHOS_DATA_DIR/.assets.XXXXXXXX")
    trap 'rm -rf -- "$assets"' EXIT
    mkdir "$assets/assets"
    compose cp web:/usr/share/nginx/html/assets/. "$assets/assets"
    chmod -R a+rX "$assets/assets"
    rsync -a --delete "$assets/" "$previous/"
    chmod 0755 "$previous"
  fi
  compose up -d --wait db
  compose run --rm --no-deps -T api test -s /secrets/master.key
  dump_before_migrations
  compose run --rm --no-deps -T api alembic upgrade head
  compose up -d --wait --no-build api web
}

# Migrations don't roll back, so a deploy that brings any takes a dump first.
dump_before_migrations() {
  local current dump
  current=$(compose run --rm --no-deps -T api alembic current 2>/dev/null)
  # Empty on a fresh database, which has nothing to keep.
  [[ -n "$current" && "$current" != *"(head)"* ]] || return 0
  dump="${PELUDINHOS_BACKUP_DIR:-$PELUDINHOS_DATA_DIR}/pre-deploy-$(date -u +%Y-%m-%dT%H%M%SZ).dump"
  compose exec -T db pg_dump -U peludinhos -d peludinhos --format=custom >"$dump"
  echo "Migrations pending: database dumped to $dump"
}

# Puts back the images under TAG (a commit, or rollback-<commit> for the ones
# that commit replaced). The database stays as it is.
rollback() {
  local tag=${1:-} svc
  [[ -n "$tag" ]] || die "Usage: $0 rollback TAG"
  for svc in api web; do
    docker image inspect "$project-$svc:$tag" >/dev/null || die "No image $project-$svc:$tag."
  done
  for svc in api web; do
    docker tag "$project-$svc:$tag" "$project-$svc:latest"
  done
  compose up -d --wait --no-build api web
}

load_restic() {
  : "${PELUDINHOS_RESTIC_ENV_FILE:?Set PELUDINHOS_RESTIC_ENV_FILE}"
  set -a
  # shellcheck source=/dev/null
  source "$PELUDINHOS_RESTIC_ENV_FILE"
  set +a
  : "${RESTIC_REPOSITORY:?Set RESTIC_REPOSITORY}"
}

nightly() {
  : "${PELUDINHOS_BACKUP_DIR:?Set PELUDINHOS_BACKUP_DIR}"
  [[ -d "$PELUDINHOS_BACKUP_DIR" ]] || die "Mount the local backup directory first."
  load_restic
  exec 9>"$PELUDINHOS_BACKUP_DIR/.nightly.lock"
  flock -n 9 || die "A nightly run is already in progress."
  stamp=$(date -u +%Y-%m-%dT%H%M%SZ)
  staging=$(mktemp -d "$PELUDINHOS_BACKUP_DIR/.staging.XXXXXXXX")
  trap 'rm -rf -- "$staging"' EXIT
  mkdir "$staging/media"
  (
    flock 8
    compose exec -T db pg_dump -U peludinhos -d peludinhos --format=custom >"$staging/database.dump"
    prior=()
    if [[ -d "$PELUDINHOS_BACKUP_DIR/latest/media" ]]; then
      prior=(--link-dest="$PELUDINHOS_BACKUP_DIR/latest/media")
    fi
    flock "$media/.files.lock" rsync -a "${prior[@]}" "$media/public" "$media/private" "$staging/media/"
  ) 8<>"$media/.maintenance.lock"
  snapshot="$PELUDINHOS_BACKUP_DIR/$stamp"
  mv -T "$staging" "$snapshot"
  ln -sfn "$stamp" "$PELUDINHOS_BACKUP_DIR/latest"
  restic backup --host peludinhos --tag nightly "$snapshot/database.dump" "$snapshot/media"
  maintenance_status=0
  compose exec -T api python -m app.cli maintenance || maintenance_status=$?
  restic forget --host peludinhos --tag nightly --group-by host,tags --keep-within 30d --prune
  restic --repo "${RESTIC_ERASURE_REPOSITORY:-$RESTIC_REPOSITORY}" forget \
    --host peludinhos --tag erasures --group-by host,tags --keep-within 30d --keep-last 1 --prune
  find "$PELUDINHOS_BACKUP_DIR" -maxdepth 1 -mindepth 1 -type d \
    -name '????-??-??T??????Z' -mtime +29 -exec rm -rf -- {} +
  return "$maintenance_status"
}

# Heartbeat monitor (GlitchTip caps the interval at about 9 hours, below the
# nightly's 24): a good nightly marks the time, and `ops.sh heartbeat`, run
# hourly from cron, checks in only while that mark is under 25 hours old. A
# failed or missing run stops the check-ins, and the monitor goes down.
nightly_monitored() {
  local status
  # Not `(nightly) || status=$?`: bash ignores set -e on the left of ||, and a
  # failed step would go unnoticed.
  set +e
  (set -e; nightly)
  status=$?
  set -e
  if [[ $status -eq 0 ]]; then
    touch "$PELUDINHOS_BACKUP_DIR/.nightly.ok"
  fi
  return "$status"
}

heartbeat() {
  : "${PELUDINHOS_HEARTBEAT_URL:?Set PELUDINHOS_HEARTBEAT_URL}"
  : "${PELUDINHOS_BACKUP_DIR:?Set PELUDINHOS_BACKUP_DIR}"
  local mark="$PELUDINHOS_BACKUP_DIR/.nightly.ok"
  [[ -n "$(find "$mark" -mmin -1500 2>/dev/null)" ]] || die "No successful nightly in the last 25 hours."
  curl -fsS -m 10 -o /dev/null -X POST "$PELUDINHOS_HEARTBEAT_URL"
}

# The certificates a visitor gets, through the reverse proxy. Run hourly with a
# heartbeat monitor like the one above: it checks in only while every name's
# certificate verifies and is good for 14 more days, so a failed renewal alerts
# two weeks before the site breaks.
tls_heartbeat() {
  : "${PELUDINHOS_TLS_HEARTBEAT_URL:?Set PELUDINHOS_TLS_HEARTBEAT_URL}"
  local hosts=${PELUDINHOS_TLS_HOSTS:-} host
  if [[ -z "$hosts" ]]; then
    hosts=${PELUDINHOS_PUBLIC_BASE_URL:?Set PELUDINHOS_PUBLIC_BASE_URL or PELUDINHOS_TLS_HOSTS}
    hosts=${hosts#*://}
    hosts=${hosts%%[/:]*}
  fi
  for host in $hosts; do
    timeout 20 openssl s_client -connect "$host:443" -servername "$host" \
      -verify_hostname "$host" -verify_return_error </dev/null 2>/dev/null \
      | openssl x509 -noout -checkend $((14 * 86400)) >/dev/null 2>&1 \
      || die "The certificate of $host fails to verify or expires within 14 days."
  done
  curl -fsS -m 10 -o /dev/null -X POST "$PELUDINHOS_TLS_HEARTBEAT_URL"
}

restore_backup() {
  prepare
  load_restic
  [[ -z "$(compose ps -q api web)" ]] || die "Restore requires a fresh stack with API and web stopped."
  [[ -z "$(find "$media/public" "$media/private" -type f -print -quit)" ]] \
    || die "Restore requires empty media folders."
  [[ -s "$PELUDINHOS_SECRET_DIR/master.key" ]] || die "Restore the separately stored master key first."
  compose up -d --wait db
  [[ "$(compose exec -T db psql -XAt -v ON_ERROR_STOP=1 -U peludinhos -d peludinhos \
    -c "SELECT EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public')")" == f ]] \
    || die "Restore requires a fresh database."

  staging=$(mktemp -d)
  trap 'rm -rf -- "$staging"' EXIT
  restic restore "${1:-latest}" --tag nightly --host peludinhos --target "$staging/nightly"
  restic --repo "${RESTIC_ERASURE_REPOSITORY:-$RESTIC_REPOSITORY}" restore latest \
    --tag erasures --host peludinhos --target "$staging/erasures"
  mapfile -t dumps < <(find "$staging/nightly" -type f -name database.dump)
  mapfile -t erasures < <(find "$staging/erasures" -type f -name erasures.txt)
  [[ ${#dumps[@]} -eq 1 && ${#erasures[@]} -eq 1 ]] || die "Backup contents are incomplete."
  snapshot=$(dirname "${dumps[0]}")
  [[ -d "$snapshot/media/public" && -d "$snapshot/media/private" ]] || die "Backup media is missing."
  compose run --rm --no-deps -T api test -r /secrets/master.key
  compose exec -T db pg_restore -U peludinhos -d peludinhos --no-owner --single-transaction <"${dumps[0]}"
  rsync -a --chown=10001:10001 "$snapshot/media/" "$media/"
  install -o 10001 -g 10001 -m 0600 "${erasures[0]}" "$PELUDINHOS_SECRET_DIR/erasures.txt"
  compose run --rm --no-deps -T api alembic upgrade head
  compose run --rm --no-deps -T api python -m app.cli replay-erasures
  compose exec -T db psql -X -v ON_ERROR_STOP=1 -U peludinhos -d peludinhos -c 'TRUNCATE sessions'
  compose run --rm --no-deps -T api python -m app.cli reconcile-files
  echo "Restored and reconciled. Check visibility changes since the nightly snapshot before bringing up the web service."
}

case "${1:-}" in
  deploy) deploy "${2:-}" ;;
  rollback) rollback "${2:-}" ;;
  nightly) nightly_monitored ;;
  heartbeat) heartbeat ;;
  tls-heartbeat) tls_heartbeat ;;
  restore) restore_backup "${2:-latest}" ;;
  *) die "Usage: $0 deploy [--prebuilt] | rollback TAG | nightly | heartbeat | tls-heartbeat | restore [snapshot]" ;;
esac
