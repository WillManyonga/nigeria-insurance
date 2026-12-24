#!/usr/bin/env bash
# Rebuild every output from reference/figures.csv.  To re-read the PDFs first: python tools/build_figures.py
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=src
for m in extract panel views validate dashboard explorer; do python -m lifedata.$m; done
python tools/country_profile.py
python tools/register.py
