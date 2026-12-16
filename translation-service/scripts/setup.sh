#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
VENV_DIR="${SKILL_ROOT}/.venv"

python3 -m venv "${VENV_DIR}"
source "${VENV_DIR}/bin/activate"
python -m pip install --upgrade pip
python -m pip install \
  requests \
  googletrans==4.0.0rc1 \
  pyyaml \
  beautifulsoup4 \
  python-docx \
  pdfplumber

echo "Environment ready: ${VENV_DIR}"
echo "Required env vars: DEEPLX_URL or DEEPLX_API_KEY, and SILICONFLOW_API_KEY"
