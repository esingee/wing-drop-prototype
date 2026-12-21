#!/usr/bin/env bash
# Start, stop and check the Wing Drop prototype: wingdrop.sh up|down|status|logs
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
LOG="$ROOT/.run/dev.log"
PORTS=(8000 5173) # backend, frontend

listeners() { lsof -nP -t -iTCP:"$1" -sTCP:LISTEN 2>/dev/null; }

# True only for a process running from inside this project, so nothing else is ever stopped.
ours() {
  local cwd
  cwd="$(lsof -a -p "$1" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p')"
  [[ "$cwd" == "$ROOT" || "$cwd" == "$ROOT"/* ]]
}

our_pids() {
  local port pid
  for port in "${PORTS[@]}"; do
    for pid in $(listeners "$port"); do ours "$pid" && echo "$pid"; done
  done
}

healthy() {
  curl -fsS -m 2 http://127.0.0.1:8000/api/health >/dev/null 2>&1 &&
    curl -fsS -m 2 http://localhost:5173/api/health >/dev/null 2>&1
}

links() {
  echo "  Guide       : http://localhost:5173"
  echo "  Student app : http://localhost:5173/app"
  echo "  Demo panel  : http://localhost:5173/demo"
  echo "  Ops view    : http://localhost:5173/ops"
}

status() {
  if healthy && [[ -n "$(our_pids)" ]]; then
    echo "Wing Drop is UP"; links
  elif [[ -n "$(our_pids)" ]]; then
    echo "Wing Drop is PARTLY up (run 'up' to restart it)"; return 1
  else
    echo "Wing Drop is DOWN"; return 1
  fi
}

down() {
  local pids
  pids="$(our_pids)"
  if [[ -z "$pids" ]]; then echo "Wing Drop is already down"; return 0; fi
  echo "Stopping Wing Drop..."
  kill -TERM $pids 2>/dev/null # lets the backend save its state and close connections
  for _ in {1..40}; do
    [[ -z "$(our_pids)" ]] && { echo "Wing Drop is DOWN"; return 0; }
    sleep 0.25
  done
  echo "Did not stop within 10s, forcing it"
  kill -KILL $(our_pids) 2>/dev/null
  sleep 0.5
  [[ -z "$(our_pids)" ]] && echo "Wing Drop is DOWN"
}

up() {
  if healthy && [[ -n "$(our_pids)" ]]; then echo "Wing Drop is already up"; links; return 0; fi
  [[ -n "$(our_pids)" ]] && down
  local port pid
  for port in "${PORTS[@]}"; do
    for pid in $(listeners "$port"); do
      echo "Port $port is used by another program (process $pid). Close it and try again."
      return 1
    done
  done
  cd "$ROOT" || return 1
  if [[ ! -d backend/.venv || ! -d frontend/node_modules ]]; then
    echo "First run: installing dependencies..."
    make setup || return 1
  fi
  mkdir -p .run
  echo "Starting Wing Drop..."
  set -m # own process group, so it survives this shell and Ctrl+C
  nohup make dev >"$LOG" 2>&1 </dev/null &
  set +m
  for _ in {1..60}; do
    healthy && { echo "Wing Drop is UP"; links; return 0; }
    sleep 0.5
  done
  echo "It did not come up within 30s. Last log lines:"
  tail -20 "$LOG"
  down
  return 1
}

case "${1:-}" in
  up) up ;;
  down) down ;;
  status) status ;;
  logs) tail -n 50 -f "$LOG" ;;
  *) echo "Usage: wingdrop.sh up|down|status|logs"; exit 2 ;;
esac
