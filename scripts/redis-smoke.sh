#!/bin/sh
set -eu
# Run only a disposable loopback instance. Refuse to reuse an existing listener.
dir=$(mktemp -d)
export RI_REDIS=1
export RI_REDIS_PORT=16385
redis-server --bind 127.0.0.1 --port "$RI_REDIS_PORT" --dir "$dir" --save "" --appendonly no > "$dir/redis.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
sleep 1
kill -0 "$pid"
.venv/bin/python - <<'PY'
import os
from redis import Redis
from worker import wakeup
client=Redis(host="127.0.0.1",port=int(os.environ["RI_REDIS_PORT"]))
assert client.ping()
key="release-intelligence:jobs"
assert client.llen(key)==0
wakeup()
assert client.llen(key)==1
wakeup(True)
assert client.llen(key)==0
print("Wake-up delivered and consumed.")
PY
