#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p local
url=http://127.0.0.1:8000
ready(){ curl --max-time 2 -fsS "$url/health" 2>/dev/null | grep -q '"1":'; }
if ! ready;then
 launchctl remove local.jiangan.workbench 2>/dev/null || true
 launchctl submit -l local.jiangan.workbench -o "$PWD/local/desk.log" -e "$PWD/local/errors.log" -- "$PWD/start.sh"
 for i in {1..25};do if ready; then break;fi; sleep 1; done
fi
if ready; then open "$url/";else echo "请检查 8000 端口和 workbench/local/errors.log";exit 1;fi
