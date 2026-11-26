#!/bin/bash
# usage: run_sweep.sh <config list> [jobs, default 4]
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export ROOT
cd "$ROOT/linkguardian/simulator" || exit 1
xargs -P "${2:-4}" -n 1 bash -c '
  cfg="$1"
  out="$("$ROOT/.venv-lg/bin/python" -c "import json,sys;print(json.load(open(sys.argv[1]))[\"output_dir\"])" "$cfg")"
  start=$(date +%s)
  "$ROOT/.venv-lg/bin/python" main.py "$cfg" > "$out/stdout.txt" 2>&1
  status=$?
  echo "$(basename "$cfg") exit=$status secs=$(( $(date +%s) - start ))"
' _ < "$1"
