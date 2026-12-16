#!/usr/bin/env bash
# Unix wrapper. The Python installer is the portable implementation.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$ROOT/install.py" "$@"
