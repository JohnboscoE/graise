#!/usr/bin/env bash
# Run a local HydraDB 0.5.0 node for Graise.
#   hydradb.sh install | start | stop | status
# Everything it owns lives under $GRAISE_HOME/hydradb (default ~/.graise/hydradb).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="${GRAISE_HOME:-$HOME/.graise}/hydradb"
BIN="$ROOT/bin/graph-node"
PIDFILE="$ROOT/node.pid"
BOLT=127.0.0.1:7687
HTTP=127.0.0.1:8443
ADMIN=127.0.0.1:9090

ready() { curl -fsS -m 2 "http://$ADMIN/readyz" >/dev/null 2>&1; }

# True only when the recorded pid is still our own binary, so stop() can never
# signal an unrelated process that reused the number.
ours() {
  [[ -f "$PIDFILE" ]] || return 1
  local pid; pid="$(cat "$PIDFILE")"
  [[ "$(readlink "/proc/$pid/exe" 2>/dev/null)" == "$(readlink -f "$BIN")" ]]
}

# A HydraDB of your own, named in the environment or in .env, is used as it is.
own_url() {
  local url="${HYDRADB_URL:-}"
  if [[ -z "$url" && -f "$HERE/../.env" ]]; then
    url="$(sed -n 's/^HYDRADB_URL=//p' "$HERE/../.env" | tail -1 | tr -d "\r\"' ")"
  fi
  echo "$url"
}

install() {
  if [[ ! -x "$BIN" ]]; then
    python3 -I "$HERE/fetch_hydradb.py" "$BIN"
  fi
  if ldd "$BIN" | grep -q 'not found'; then
    ldd "$BIN" | grep 'not found' >&2
    echo "Install the missing libraries: sudo apt-get install -y libgraphblas-dev libcypher-parser-dev" >&2
    exit 1
  fi
}

start() {
  local url; url="$(own_url)"
  if [[ -n "$url" ]]; then echo "Using the HydraDB at $url (HYDRADB_URL)"; return; fi
  if ours && ready; then echo "HydraDB already running (pid $(cat "$PIDFILE"))"; return; fi
  if ready; then 
    echo "Another HydraDB is already running here ($ADMIN). Stop it, or put its address and token in .env:" >&2
    echo "  HYDRADB_URL=bolt://$BOLT" >&2
    echo "  HYDRADB_TOKEN=<its token>" >&2
    exit 1
  fi
  install
  mkdir -p "$ROOT/store" "$ROOT/cache"
  if [[ ! -s "$ROOT/auth-token" ]]; then
    (umask 077; head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' >"$ROOT/auth-token")
  fi
  # RUST_MIN_STACK: without it the node aborts on its first query.
  env CLOUD_PROVIDER=local LOCAL_PATH="$ROOT/store" \
    GRAPH_NAMESPACE=default GRAPH_ID=default GRAPH_CELL_ID=cell-0 GRAPH_CELLS=cell-0 \
    GRAPH_NODE_ID=node-0 GRAPH_BOLT_NODE_ADDRESSES="node-0=$BOLT" \
    GRAPH_BOLT_ADDR="$BOLT" GRAPH_HTTP_ADDR="$HTTP" GRAPH_ADMIN_ADDR="$ADMIN" \
    GRAPH_ADVERTISED_BOLT_ADDR="$BOLT" \
    GRAPH_DATA_CACHE_DIR="$ROOT/cache" GRAPH_AUTH_TOKEN_FILE="$ROOT/auth-token" \
    GRAPH_ALLOW_PLAINTEXT=true GRAPH_USAGE_REPORT_ENABLED=false \
    GRAPH_WAL_FLUSH_INTERVAL_MS=1 RUST_MIN_STACK=33554432 RUST_LOG="${RUST_LOG:-warn}" \
    nohup setsid "$BIN" >"$ROOT/node.log" 2>&1 </dev/null &
  echo $! >"$PIDFILE"
  for _ in $(seq 1 120); do
    if ready; then echo "HydraDB ready on bolt://$BOLT (pid $(cat "$PIDFILE"))"; return; fi
    sleep 0.5
  done
  echo "HydraDB did not become ready; last log lines:" >&2
  tail -20 "$ROOT/node.log" >&2
  exit 1
}

stop() {
  if ! ours; then echo "No HydraDB node started by this script"; rm -f "$PIDFILE"; return; fi
  local pid; pid="$(cat "$PIDFILE")"
  kill -TERM "$pid"
  for _ in $(seq 1 60); do ours || break; sleep 0.5; done
  if ours; then echo "HydraDB (pid $pid) did not stop within 30s" >&2; exit 1; fi
  rm -f "$PIDFILE"
  echo "HydraDB stopped"
}

status() { if ready; then echo "ready"; else echo "not running"; exit 1; fi; }

case "${1:-}" in
  install|start|stop|status) "$1" ;;
  *) echo "usage: $0 install|start|stop|status" >&2; exit 2 ;;
esac
