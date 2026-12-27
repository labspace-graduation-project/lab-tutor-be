#!/bin/bash
# Private Judge0 CE 1.13.1 for a study on one computer. Runs inside a Linux system with Docker, for example WSL:
#   wsl -d judge0 -- bash -s < scripts/local_judge.sh
# Keep that window open: Windows turns an unused WSL system off. Ctrl+C or closing the window stops the judge.
# Only this computer can reach it, on 127.0.0.1:2358 with the key in /opt/lab-judge/judge0.conf.
# Stopping it removes the containers and with them all student code and tests. Logs are off, because Judge0 logs the code.
set -euo pipefail
dir=/opt/lab-judge
names="lab-judge-server lab-judge-workers lab-judge-redis lab-judge-db"
redis=redis@sha256:9341b6548cc35b64a6de0085555264336e2f570e17ecff20190bf62222f2bd64
postgres=postgres@sha256:07572430dbcd821f9f978899c3ab3a727f5029be9298a41662e1b5404d5b73e0
judge=judge0/judge0@sha256:6b5d6a66aa19a8e878a52ea3c6a560afc1086734d96e2885b561fd5c6018f082

stop() { for name in $names; do docker rm -fv "$name" >/dev/null 2>&1 || true; done; }

stop
trap stop EXIT
trap 'exit 1' HUP INT TERM

secret() { od -An -N24 -tx1 /dev/urandom | tr -d ' \n'; }
mkdir -p "$dir"
if [ ! -f "$dir/judge0.conf" ]; then
  # The two PER_PROCESS settings avoid isolate's cgroup v1 mode, which current Linux systems no longer offer.
  cat > "$dir/judge0.conf" <<CONF
REDIS_HOST=lab-judge-redis
REDIS_PASSWORD=$(secret)
POSTGRES_HOST=lab-judge-db
POSTGRES_DB=judge0
POSTGRES_USER=judge0
POSTGRES_PASSWORD=$(secret)
AUTHN_TOKEN=$(secret)
COUNT=2
ENABLE_PER_PROCESS_AND_THREAD_TIME_LIMIT=true
ENABLE_PER_PROCESS_AND_THREAD_MEMORY_LIMIT=true
ALLOW_ENABLE_NETWORK=false
ENABLE_NETWORK=false
ENABLE_CALLBACKS=false
ENABLE_ADDITIONAL_FILES=false
CONF
fi
# GCC 9 defaults to C++14, and the site promises C++17.
docker run --rm --entrypoint cat "$judge" /api/db/languages/active.rb |
  sed 's#gcc-9.2.0/bin/g++ %s#gcc-9.2.0/bin/g++ -std=gnu++17 %s#' > "$dir/active.rb"
grep -q 'g++ -std=gnu++17 %s' "$dir/active.rb"

docker network inspect lab-judge >/dev/null 2>&1 || docker network create --internal lab-judge >/dev/null
run() { docker run -d --rm --log-driver none --network lab-judge --env-file "$dir/judge0.conf" "$@" >/dev/null; }
run --name lab-judge-db --memory 256m --tmpfs /var/lib/postgresql/data "$postgres"
run --name lab-judge-redis --memory 128m --tmpfs /data "$redis" sh -c 'exec redis-server --save "" --appendonly no --requirepass "$REDIS_PASSWORD"'
files=(-v "$dir/judge0.conf:/judge0.conf:ro" -v "$dir/active.rb:/api/db/languages/active.rb:ro")
run --name lab-judge-workers --privileged --memory 1g --pids-limit 256 "${files[@]}" "$judge" ./scripts/workers
docker create --rm --log-driver none --name lab-judge-server --privileged --memory 1g --env-file "$dir/judge0.conf" "${files[@]}" \
  -p 127.0.0.1:2358:2358 "$judge" >/dev/null
docker network connect lab-judge lab-judge-server
docker start lab-judge-server >/dev/null

token=$(sed -n 's/^AUTHN_TOKEN=//p' "$dir/judge0.conf")
for _ in $(seq 60); do
  curl -fs -o /dev/null -H "X-Auth-Token: $token" http://127.0.0.1:2358/languages/54 && {
    echo "Ready on http://127.0.0.1:2358"
    for name in $names; do docker wait "$name" >/dev/null & done
    wait -n  # one stopped part means the judge is broken
    echo "A part of the judge stopped" >&2
    exit 1
  }
  sleep 1
done
echo "Judge0 did not start" >&2
exit 1
