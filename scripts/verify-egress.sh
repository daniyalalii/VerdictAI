#!/usr/bin/env sh
set -eu

target="https://hacker-news.firebaseio.com/robots.txt"
probe='
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

expected, target = sys.argv[1:]
try:
    with urlopen(target, timeout=5) as response:
        status = response.status
except HTTPError as response:
    status = response.code
except (URLError, OSError) as error:
    if expected == "blocked":
        print(f"BLOCKED {target} ({type(error).__name__})")
        sys.exit(0)
    raise
if expected == "blocked":
    raise RuntimeError(f"Egress unexpectedly reached {target} with HTTP {status}")
print(f"REACHED {target} with HTTP {status}")
'

kubectl -n idea-validator exec deployment/tools -- python -c "$probe" allowed "$target"
kubectl -n idea-validator exec deployment/gateway -- python -c "$probe" blocked "$target"
