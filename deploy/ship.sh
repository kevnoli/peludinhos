#!/usr/bin/env bash
# Deploys a commit of main to a server too small to build the images: builds
# them here, loads them there over SSH, copies the files and runs
# `ops.sh deploy --prebuilt` (pending migrations get a dump first).
#
#   deploy/ship.sh [COMMIT]       a commit on origin/main (default: origin/main)
#   deploy/ship.sh rollback TAG   puts back the images under TAG on the server
#
# Settings, in deploy/ship.env (git-ignored) or the file in PELUDINHOS_SHIP_ENV:
#   PELUDINHOS_SHIP_SSH    SSH destination, e.g. root@IP_DO_SERVIDOR
#   PELUDINHOS_SHIP_EXEC   optional prefix for each command there, e.g.
#                          "pct exec ID_DO_CONTAINER --" when the app runs in a
#                          Proxmox container and SSH reaches its host
#   PELUDINHOS_SHIP_DIR    the checkout on the server (default /opt/peludinhos)
#   PELUDINHOS_SHIP_URL    optional public address, to check the new release
set -euo pipefail

cd "$(dirname "$0")/.."
die() {
  echo "$*" >&2
  exit 1
}

env_file=${PELUDINHOS_SHIP_ENV:-deploy/ship.env}
[[ -f "$env_file" ]] || die "Missing $env_file (see the top of $0)."
# shellcheck source=/dev/null
source "$env_file"
: "${PELUDINHOS_SHIP_SSH:?Set PELUDINHOS_SHIP_SSH in $env_file}"
exec_prefix=${PELUDINHOS_SHIP_EXEC:-}
dir=${PELUDINHOS_SHIP_DIR:-/opt/peludinhos}
url=${PELUDINHOS_SHIP_URL:-}
project=peludinhos

# Runs a shell command on the server. Stdin goes through (docker load, tar).
remote() {
  # Word splitting of the prefix is intended ("pct exec 130 --").
  # shellcheck disable=SC2086
  ssh -o BatchMode=yes "$PELUDINHOS_SHIP_SSH" $exec_prefix sh -c "$(printf %q "$1")"
}

# Identifies an image by its creation time and layers. Not by ID: with the
# containerd image store the ID is the manifest digest, and with the classic
# store it is the config digest, so the same image has two IDs.
fingerprint_format='{{.Created}}{{range .RootFS.Layers}} {{.}}{{end}}'
image_id() { docker image inspect -f "$fingerprint_format" "$1"; }
remote_image_id() {
  remote "docker image inspect -f '$fingerprint_format' $1 2>/dev/null || true" </dev/null
}

ship() {
  git fetch -q origin main
  # build stays global: the EXIT trap removes it after this function returns.
  local commit sha svc local_id running
  commit=$(git rev-parse --verify "${1:-origin/main}^{commit}")
  git merge-base --is-ancestor "$commit" origin/main \
    || die "$commit is not on origin/main: merge the PR first."
  sha=$(git rev-parse --short=7 "$commit")
  remote "test -f $dir/.env && docker info >/dev/null" </dev/null \
    || die "The server can't be reached, or $dir/.env or Docker is missing."

  # Build from the commit itself, not the working tree. One tag per build: the
  # legacy builder has tagged only the first of two -t.
  build=$(mktemp -d)
  trap 'rm -rf -- "$build"' EXIT
  git archive "$commit" | tar -x -C "$build"
  declare -A ids
  for svc in api web; do
    docker build --target "$svc" --build-arg PELUDINHOS_RELEASE="$sha" \
      -t "$project-$svc:$sha" "$build"
    docker tag "$project-$svc:$sha" "$project-$svc:latest"
    local_id=$(image_id "$project-$svc:$sha")
    [[ "$(image_id "$project-$svc:latest")" == "$local_id" ]] || die "latest isn't $sha for $svc."
    ids[$svc]=$local_id
  done

  # Keep the image each running container uses under rollback-<sha>, unless it
  # is this same build. Not `latest`: a deploy stopped after loading leaves a
  # `latest` that never ran.
  for svc in api web; do
    running=$(remote "docker ps -q --filter label=com.docker.compose.project=$project \
      --filter label=com.docker.compose.service=$svc | head -n 1 \
      | xargs -r docker inspect -f '{{.Image}}'" </dev/null)
    if [[ -n "$running" && "$(remote_image_id "$running")" != "${ids[$svc]}" ]]; then
      remote "docker tag $running $project-$svc:rollback-$sha" </dev/null
    fi
  done

  echo "Sending the images..."
  docker save "$project-api:$sha" "$project-api:latest" "$project-web:$sha" "$project-web:latest" \
    | gzip -1 | remote "gunzip | docker load >/dev/null"
  for svc in api web; do
    for tag in "$sha" latest; do
      [[ "$(remote_image_id "$project-$svc:$tag")" == "${ids[$svc]}" ]] \
        || die "On the server, $project-$svc:$tag isn't the image just built. Nothing was restarted."
    done
  done

  git archive "$commit" | remote "tar -x --no-same-owner -C $dir"
  remote "cd $dir && bash deploy/ops.sh deploy --prebuilt" </dev/null

  if [[ -n "$url" ]]; then
    local health
    health=$(curl -fsS -m 20 "$url/api/monitoring/health") || health=
    [[ "$health" == *"\"release\":\"$sha\""* ]] \
      || die "Deployed, but $url doesn't report release $sha (got: ${health:-no answer})."
  fi
  echo "Deployed $sha. To go back: deploy/ship.sh rollback rollback-$sha"
}

case "${1:-}" in
  rollback)
    [[ -n "${2:-}" ]] || die "Usage: $0 rollback TAG"
    remote "cd $dir && bash deploy/ops.sh rollback $(printf %q "$2")" </dev/null
    ;;
  -h | --help) sed -n '2,16p' "$0" ;;
  *) ship "${1:-}" ;;
esac
