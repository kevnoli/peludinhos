#!/usr/bin/env bash
# Builds the app and publishes it to the Proxmox container that serves
# https://peludinhos-teste.example.com (nginx in servidor, proxied by openresty).
#
#   pnpm deploy:site            # build + upload
#   SKIP_BUILD=1 pnpm deploy:site
set -euo pipefail

PVE_HOST="${PVE_HOST:-root@IP_DO_PROXMOX}"
CT_ID="${CT_ID:-100}"
WEB_ROOT=/var/www/peludinhos

cd "$(dirname "$0")/.."
[ -n "${SKIP_BUILD:-}" ] || pnpm build

# Upload next to the live folder, then swap with two renames so visitors never
# see a half-copied site. The previous build is kept as .prev for a quick rollback.
tar -C dist -czf - . | ssh "$PVE_HOST" "pct exec $CT_ID -- sh -c '
  set -e
  rm -rf $WEB_ROOT.new && mkdir -p $WEB_ROOT.new
  tar -xzf - -C $WEB_ROOT.new
  chmod -R a+rX $WEB_ROOT.new
  rm -rf $WEB_ROOT.prev
  [ -d $WEB_ROOT ] && mv $WEB_ROOT $WEB_ROOT.prev
  mv $WEB_ROOT.new $WEB_ROOT
'"
echo "Deployed to CT $CT_ID: https://peludinhos-teste.example.com"
