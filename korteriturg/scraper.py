"""Uusarenduste korterihindade koguja (kv.ee, Tartumaa ja Pärnumaa).

Käivita kord päevas:  python scraper.py
Tulemus kirjutatakse kausta data/:
  kuulutused.csv      – iga korteri viimane teadaolev seis
  muutused.csv        – sündmused: uus, hind, eemaldatud, tagasi
  arendused.csv       – arenduste nimekiri (nimi, arendaja, asukoht)
  arendused_paev.csv  – arenduse päevakokkuvõte (vabu, min/max hind, €/m²)
"""
from __future__ import annotations

import csv
import datetime as dt
import os
import random
import re
import statistics
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = "https://www.kv.ee"
REGIONS = {"Tartumaa": 12, "Pärnumaa": 9}
PAGE_STEP = 21
DATA = Path(os.environ.get("KORTERITURG_DATA", Path(__file__).parent / "data"))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "et-EE,et;q=0.9,en;q=0.8",
}

LISTING_FIELDS = ["listing_id", "dev_id", "piirkond", "tube", "pind", "korrus", "hind",
                  "eur_m2", "url", "esmakordselt", "viimati", "aktiivne"]
EVENT_FIELDS = ["kuupaev", "tyyp", "listing_id", "dev_id", "piirkond", "tube", "pind",
                "korrus", "vana_hind", "uus_hind", "muutus", "muutus_pct", "url"]
DEV_FIELDS = ["dev_id", "nimi", "arendaja", "asukoht", "piirkond", "url", "koduleht", "viimati"]
DAY_FIELDS = ["kuupaev", "dev_id", "vabu", "min_hind", "max_hind", "kesk_eur_m2", "mediaan_eur_m2"]


# ---------- võrk ----------

_session = requests.Session()
_session.headers.update(HEADERS)


def fetch(url: str, tries: int = 3) -> str:
    for i in range(tries):
        try:
            r = _session.get(url, timeout=30)
            if r.status_code == 200:
                return r.text
            err = f"HTTP {r.status_code}"
        except requests.RequestException as e:  # noqa: PERF203
            err = str(e)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"{url}: {err}")


def pause():
    time.sleep(random.uniform(1.5, 3.0))


# ---------- parsimine ----------

def _num(s: str | None) -> float | None:
    if not s:
        return None
    s = s.replace("\xa0", "").replace(" ", "").replace("€", "").replace("m²", "").replace(",", ".")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else None


def parse_list(html: str) -> list[dict]:
    """Arenduste nimekirja leht → [{dev_id, nimi, arendaja, url}]"""
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for art in soup.select("article.gallery.development[data-object-id]"):
        a = art.select_one(".title a")
        if not a:
            continue
        detail = art.select_one(".detail-row")
        arendaja = ""
        if detail:
            # arendaja nimi on kaardi viimane otsene tekstisõlm (pärast <br> või märkust)
            texts = [t.strip() for t in detail.find_all(string=True, recursive=False) if t.strip()]
            arendaja = texts[-1] if texts and not re.match(r"(Tube|Kuulutusi|[\d.]+ m²)", texts[-1]) else ""
        out.append({
            "dev_id": art["data-object-id"],
            "nimi": a.get_text(strip=True),
            "arendaja": arendaja,
            "url": a["href"],
        })
    return out


def parse_homepage(html: str) -> str:
    """Arenduse kodulehe aadress kv.ee arenduse lehelt (ilma utm-parameetriteta)."""
    a = BeautifulSoup(html, "html.parser").select_one("a[data-dev-link]")
    return re.sub(r"[?&]utm_[^#]*$", "", a["href"]).rstrip("/") if a and a.get("href") else ""


def parse_development(html: str) -> tuple[str, list[dict]]:
    """Arenduse leht → (asukoht, [korterid])"""
    soup = BeautifulSoup(html, "html.parser")
    asukoht = ""
    h1 = soup.find("h1")
    if h1:
        sib = h1.find_next_sibling("div")
        if sib:
            asukoht = sib.get_text(" ", strip=True)
    table = soup.select_one("table#development-objects-sortable") or soup.select_one("table.table-dev-objects")
    units = []
    if table is None:
        return asukoht, units
    for tr in table.select("tbody tr"):
        tds = tr.find_all("td")
        if len(tds) < 4:
            continue
        link = tr.find("a", href=re.compile(r"-\d+$"))
        if not link:
            continue
        lid = re.search(r"-(\d+)$", link["href"]).group(1)
        tube = _num(tds[0].get("data-order") or tds[0].get_text())
        pind = _num(tds[1].get("data-order") or tds[1].get_text())
        korrus = tds[2].get_text(strip=True)
        hind = _num(tds[3].get("data-order")) or _num(tds[3].get_text())
        if hind is not None and hind <= 0:
            hind = None
        units.append({
            "listing_id": lid,
            "tube": int(tube) if tube else "",
            "pind": pind or "",
            "korrus": korrus,
            "hind": int(hind) if hind else "",
            "eur_m2": round(hind / pind) if hind and pind else "",
            "url": link["href"],
        })
    return asukoht, units


# ---------- CSV ----------

def read_csv(name: str) -> list[dict]:
    p = DATA / name
    if not p.exists():
        return []
    with p.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(name: str, rows: list[dict], fields: list[str]):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = DATA / (name + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(DATA / name)


def append_csv(name: str, rows: list[dict], fields: list[str]):
    DATA.mkdir(parents=True, exist_ok=True)
    p = DATA / name
    new = not p.exists()
    with p.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


# ---------- põhiloogika ----------

def collect(fetch_fn=fetch, pause_fn=pause, log=print):
    """Kogub kõik arendused ja korterid. Tagastab (devs, units_by_dev, ok_devs, list_ok)."""
    devs: dict[str, dict] = {}
    list_ok = True
    for region, cid in REGIONS.items():
        start = 0
        while True:
            url = f"{BASE}/uusarendused?county_id={cid}" + (f"&start={start}" if start else "")
            try:
                items = parse_list(fetch_fn(url))
            except Exception as e:  # noqa: BLE001
                log(f"VIGA nimekiri {region} start={start}: {e}")
                list_ok = False
                break
            new = [i for i in items if i["dev_id"] not in devs]
            for i in new:
                devs[i["dev_id"]] = {**i, "piirkond": region}
            pause_fn()
            if not new or start > 1000:
                break
            start += PAGE_STEP
        log(f"{region}: {sum(1 for d in devs.values() if d['piirkond'] == region)} arendust")

    units_by_dev: dict[str, list[dict]] = {}
    ok_devs: set[str] = set()
    for d in devs.values():
        try:
            html = fetch_fn(d["url"])
            asukoht, units = parse_development(html)
            d["asukoht"] = asukoht
            d["koduleht"] = parse_homepage(html)
            units_by_dev[d["dev_id"]] = units
            ok_devs.add(d["dev_id"])
        except Exception as e:  # noqa: BLE001
            log(f"VIGA arendus {d['nimi']}: {e}")
        pause_fn()
    return devs, units_by_dev, ok_devs, list_ok


def update(devs, units_by_dev, ok_devs, list_ok, today: str | None = None, log=print):
    today = today or dt.date.today().isoformat()

    # arendused
    dev_rows = {r["dev_id"]: r for r in read_csv("arendused.csv")}
    for d in devs.values():
        prev = dev_rows.get(d["dev_id"], {})
        dev_rows[d["dev_id"]] = {**prev, **{k: d.get(k, prev.get(k, "")) for k in DEV_FIELDS}, "viimati": today}
    write_csv("arendused.csv", sorted(dev_rows.values(), key=lambda r: (r["piirkond"], r["nimi"])), DEV_FIELDS)

    # kuulutused + sündmused
    state = {r["listing_id"]: r for r in read_csv("kuulutused.csv")}
    events = []

    def ev(tyyp, u, vana="", uus=""):
        muutus = pct = ""
        if vana and uus:
            muutus = int(float(uus)) - int(float(vana))
            pct = round(muutus / float(vana) * 100, 2)
        events.append({"kuupaev": today, "tyyp": tyyp, "listing_id": u["listing_id"], "dev_id": u["dev_id"],
                       "piirkond": u["piirkond"], "tube": u["tube"], "pind": u["pind"], "korrus": u["korrus"],
                       "vana_hind": vana, "uus_hind": uus, "muutus": muutus, "muutus_pct": pct, "url": u["url"]})

    seen = set()
    for dev_id, units in units_by_dev.items():
        region = devs[dev_id]["piirkond"]
        for u in units:
            u = {**u, "dev_id": dev_id, "piirkond": region}
            lid = u["listing_id"]
            if lid in seen:
                continue
            seen.add(lid)
            old = state.get(lid)
            if old is None:
                ev("uus", u, uus=u["hind"])
                state[lid] = {**u, "esmakordselt": today}
            else:
                if old.get("aktiivne") == "0":
                    ev("tagasi", u, vana=old.get("hind", ""), uus=u["hind"])
                elif str(old.get("hind", "")) != str(u["hind"]) and old.get("hind") and u["hind"]:
                    ev("hind", u, vana=old["hind"], uus=u["hind"])
                state[lid] = {**old, **u}
            state[lid]["viimati"] = today
            state[lid]["aktiivne"] = "1"

    # eemaldatud: ainult arendustest, mille leht õnnestus laadida
    # (või arendus kadus nimekirjast ja nimekiri laaditi edukalt)
    for lid, r in state.items():
        if r.get("aktiivne") != "1" or lid in seen:
            continue
        dev_gone = r["dev_id"] not in devs and list_ok
        if r["dev_id"] in ok_devs or dev_gone:
            ev("eemaldatud", r, vana=r.get("hind", ""))
            r["aktiivne"] = "0"

    write_csv("kuulutused.csv", sorted(state.values(), key=lambda r: (r["dev_id"], r["listing_id"])), LISTING_FIELDS)
    append_csv("muutused.csv", events, EVENT_FIELDS)

    # päevakokkuvõte (asendab sama päeva varasema)
    day_rows = [r for r in read_csv("arendused_paev.csv") if r["kuupaev"] != today]
    for dev_id in ok_devs:
        units = units_by_dev[dev_id]
        prices = [u["hind"] for u in units if u["hind"]]
        m2 = [u["eur_m2"] for u in units if u["eur_m2"]]
        day_rows.append({
            "kuupaev": today, "dev_id": dev_id, "vabu": len(units),
            "min_hind": min(prices) if prices else "", "max_hind": max(prices) if prices else "",
            "kesk_eur_m2": round(statistics.mean(m2)) if m2 else "",
            "mediaan_eur_m2": round(statistics.median(m2)) if m2 else "",
        })
    day_rows.sort(key=lambda r: (r["kuupaev"], r["dev_id"]))
    write_csv("arendused_paev.csv", day_rows, DAY_FIELDS)

    counts = {t: sum(1 for e in events if e["tyyp"] == t) for t in ("uus", "hind", "eemaldatud", "tagasi")}
    log(f"{today}: {len(seen)} aktiivset korterit {len(ok_devs)} arenduses | " +
        ", ".join(f"{k}: {v}" for k, v in counts.items()))
    return events


def main():
    devs, units, ok, list_ok = collect()
    if not ok:
        print("Ühtegi arendust ei õnnestunud laadida – andmeid ei muudeta.", file=sys.stderr)
        sys.exit(1)
    update(devs, units, ok, list_ok)


if __name__ == "__main__":
    main()
