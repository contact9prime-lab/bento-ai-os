#!/bin/sh
# How long a fresh container of IMAGE takes to answer Railway's health check, in seconds.
#
#   sh packaging/dev/railway/time_start.sh IMAGE [NAME]
#
# Asked the way Railway asks: /login, under the name healthcheck.railway.app, with a Railway
# service variable set. One CPU and 1 GB, about what a small cloud machine gives. The clock
# starts at `docker run`, so the image must be pulled first; a container is a fresh copy of
# the image every time, which is what every Railway start is.
set -eu
img=$1
name=${2:-bento-time}
port=${PORT:-18080}
docker rm -f "$name" >/dev/null 2>&1 || true
start=$(date +%s.%N)
docker run -d --name "$name" --cpus 1 --memory 1g \
  -e PORT="$port" -e RAILWAY_SERVICE_ID=time -e AGENTOS_PASSPHRASE=time-the-start-of-bento \
  -p "127.0.0.1:$port:$port" "$img" >/dev/null
i=0
code=000
while [ "$i" -lt 900 ]; do
  code=$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: healthcheck.railway.app' \
         "http://127.0.0.1:$port/login" || true)
  [ "$code" = 200 ] && break
  sleep 0.2
  i=$((i + 1))
done
end=$(date +%s.%N)
if [ "$code" != 200 ]; then
  docker logs "$name" 2>&1 | tail -20 >&2
  docker rm -f "$name" >/dev/null
  echo "$img did not answer the health check (last answer: $code)" >&2
  exit 1
fi
docker rm -f "$name" >/dev/null
python3 -c "print(round($end - $start, 1))"
