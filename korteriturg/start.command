#!/bin/bash
# Topeltklõpsa, et avada uusarenduste hinnajälgija. Sulge aken, et peatada.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Esmakordne seadistus…"
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt && .venv/bin/python -m playwright install chromium
fi
git pull -q 2>/dev/null   # too GitHubist värsked andmed
.venv/bin/streamlit run app.py --browser.gatherUsageStats false
