#!/usr/bin/env bash
# Keeps a myaddr.io name pointing at the site, and reports to a heartbeat
# monitor while it does. myaddr drops an IP after 90 days without an update and
# frees the name after 120, so a silent failure would take the site down months
# later. Runs on whichever host holds the myaddr key (it needn't be the server).
#
#   myaddr.sh update      sends the IP; schedule every few hours
#   myaddr.sh heartbeat   checks in while the last good update is under 25 hours
#                         old; schedule hourly, with a heartbeat monitor of 2 h
#
# Settings, in /etc/default/peludinhos-myaddr or the file in MYADDR_ENV_FILE:
#   MYADDR_KEY_FILE        the file holding the name's key
#   MYADDR_IP              the public IP (default "self": the IP this host
#                          leaves from, wrong if visitors come in elsewhere)
#   MYADDR_STATE_DIR       where the mark of the last good update goes
#                          (default /var/lib/peludinhos-myaddr)
#   MYADDR_HEARTBEAT_URL   the heartbeat monitor's check-in URL
set -euo pipefail
umask 077

die() {
  echo "$*" >&2
  exit 1
}

env_file=${MYADDR_ENV_FILE:-/etc/default/peludinhos-myaddr}
if [[ -f "$env_file" ]]; then
  set -a
  # shellcheck source=/dev/null
  source "$env_file"
  set +a
fi
state=${MYADDR_STATE_DIR:-/var/lib/peludinhos-myaddr}
mark="$state/.update.ok"

case "${1:-}" in
  update)
    : "${MYADDR_KEY_FILE:?Set MYADDR_KEY_FILE}"
    install -d -m 0700 "$state"
    curl -fsS -m 30 --retry 3 -o /dev/null https://ipv4.myaddr.tools/update \
      --data-urlencode "key@$MYADDR_KEY_FILE" --data-urlencode "ip=${MYADDR_IP:-self}"
    touch "$mark"
    ;;
  heartbeat)
    : "${MYADDR_HEARTBEAT_URL:?Set MYADDR_HEARTBEAT_URL}"
    [[ -n "$(find "$mark" -mmin -1500 2>/dev/null)" ]] || die "No successful myaddr update in the last 25 hours."
    curl -fsS -m 10 -o /dev/null -X POST "$MYADDR_HEARTBEAT_URL"
    ;;
  *) die "Usage: $0 update | heartbeat" ;;
esac
