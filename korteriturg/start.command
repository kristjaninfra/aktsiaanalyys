#!/bin/bash
# Topeltklõpsa, et avada uusarenduste hinnajälgija. Sulge aken, et peatada.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Esmakordne seadistus…"
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt && .venv/bin/python -m playwright install chromium
fi
git pull -q 2>/dev/null   # too GitHubist värsked andmed (arendajate kodulehed)
# kv.ee kogutakse siit arvutist (GitHubi serverid on kv.ee poolt blokeeritud) – kord päevas
if ! grep -q "^$(date +%F)," data/arendused_paev.csv 2>/dev/null; then
  echo "Kogun tänased kv.ee hinnad (1–2 min)…"
  .venv/bin/python scraper.py || echo "kv.ee kogumine ebaõnnestus – töölaud avaneb olemasolevate andmetega."
fi
.venv/bin/streamlit run app.py --browser.gatherUsageStats false
