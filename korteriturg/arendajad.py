"""Arendajate kodulehtede jälgija (Tartu ja Pärnu uusarendused).

Avab iga arenduse hinnalehe päris brauseris (Playwright), leiab lehelt korterite tabeli(d)
ja salvestab iga korteri hinna ning staatuse (vaba / broneeritud / müüdud).

Käivita:  python arendajad.py            # kõik saidid
          python arendajad.py kaldatorn  # üks sait (test)

Tulemus kaustas data/:
  saidid_korterid.csv  – iga korteri viimane seis
  saidid_muutused.csv  – sündmused: uus, hind, staatus, eemaldatud
  saidid_paev.csv      – saidi päevaseis (kokku/vaba/broneeritud/müüdud, hinnad, €/m²)
  saidid_olek.csv      – viimase käivituse tulemus saidi kaupa (kas leht õnnestus lugeda)
"""
from __future__ import annotations

import datetime as dt
import os
import re
import statistics
import sys
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from scraper import HEADERS, append_csv, read_csv, write_csv

# ---------------------------------------------------------------------------
# SAIDID
# url  = hinnaleht (kui teada); kui seal tabelit pole, otsitakse lehe linkidest
#        („hinnad“, „korterid“, „plaanid“, „müügiinfo“ …) kuni 6 alamlehte.
# alt  = varuaadressid, kui url ei avane või sealt korterite tabelit ei leita
# kv   = kv.ee arenduse ID (seob kv.ee andmetega)
# Uue arenduse lisamiseks lisa siia üks rida.
# ---------------------------------------------------------------------------
SITES = [
    # --- Tartumaa ---
    dict(id="allika", nimi="Allika arendus", arendaja="UUS MAA", piirkond="Tartumaa", kv="8458",
         url="https://allikaarendus.ee/hinnad-ja-plaanid/"),
    dict(id="grandkvissental", nimi="Grand Kvissental", arendaja="Domus Kinnisvara", piirkond="Tartumaa", kv="8179",
         url="https://grandkvissental.domus.ee/hinnadplaanid/"),
    dict(id="kaldatorn", nimi="Kalda Torn", arendaja="Dorpat Kinnisvara", piirkond="Tartumaa", kv="8020",
         url="https://kaldatorn.ee/hinnad-ja-plaanid/"),
    dict(id="kaldapesa", nimi="Kaldapesa kodud", arendaja="UUS MAA", piirkond="Tartumaa", kv="8649",
         url="https://www.kaldapesa.ee/hinnad-plaanid"),
    dict(id="kukerpuu", nimi="Kukerpuu 6", arendaja="Lunaras Kinnisvara OÜ", piirkond="Tartumaa", kv="8703",
         url="https://kukerpuu.ee/plaanid-ja-hinnad"),
    dict(id="lai36c", nimi="Lai 36C Collection", arendaja="UUS MAA", piirkond="Tartumaa", kv="8564",
         url="https://lai36c.ee/korterid/"),
    dict(id="linnupargi", nimi="Linnupargi parklinnak", arendaja="Domus Kinnisvara", piirkond="Tartumaa", kv="6142",
         url="https://linnupargi.ee/hinnad-ja-plaanid/"),
    dict(id="leedri", nimi="Leedri", arendaja="Merko Kodud", piirkond="Tartumaa", kv="8494",
         url="https://merko.ee/leedri/koik-kodud-tabelina"),
    dict(id="erminurme", nimi="Erminurme", arendaja="Merko Kodud", piirkond="Tartumaa", kv="7090",
         url="https://merko.ee/kodud/erminurme/hinnad-ja-plaanid"),
    dict(id="kalevipoja", nimi="Kalevipoja kvartal", arendaja="Domus Kinnisvara", piirkond="Tartumaa", kv="8592",
         url="https://kalevipoja.ee/majad"),
    dict(id="raadiraja", nimi="Raadiraja kodud", arendaja="Domus Kinnisvara", piirkond="Tartumaa", kv="7704",
         url="https://www.raadiraja.ee/hinnad-ja-kodud/"),
    dict(id="roomukodud", nimi="Rõõmu Kodud", arendaja="Domus Kinnisvara", piirkond="Tartumaa", kv="8483",
         url="https://roomukodud.ee/hinnad-plaanid"),
    dict(id="tahelennu", nimi="Tähelennu", arendaja="Dorpat Kinnisvara", piirkond="Tartumaa", kv="8606",
         url="https://tahelennu.ee/hinnad-ja-plaanid/"),
    dict(id="kvindi", nimi="Kvindi Kodud", arendaja="Dorpat Kinnisvara", piirkond="Tartumaa", kv="8265",
         url="https://kvindikodud.ee/hinnad-ja-plaanid/"),
    dict(id="roosipark", nimi="Raadi Roosipark", arendaja="Pindi Kinnisvara", piirkond="Tartumaa", kv="8156",
         url="https://roosipark.ee"),
    dict(id="aedlinna", nimi="Aedlinna Kodud", arendaja="Domus Kinnisvara", piirkond="Tartumaa", kv="8697",
         url="https://aedlinna-kodud.bigshh.ee"),
    dict(id="kiviresidentsid", nimi="Kivi Residentsid", arendaja="Domus Kinnisvara", piirkond="Tartumaa", kv="8696",
         url="https://kiviresidentsid.bigs.ee/hinnad-plaanid/"),
    dict(id="aviaatori", nimi="AVIAATORI kodud", arendaja="Reterra Estate OÜ", piirkond="Tartumaa", kv="7909",
         url="https://aviaatori.ee"),
    dict(id="kalevi", nimi="Kalevi", arendaja="Livida", piirkond="Tartumaa", kv="8597",
         url="https://kalevi.livida.ee"),
    dict(id="natuur", nimi="Natuur", arendaja="Livida", piirkond="Tartumaa", kv="8310",
         url="https://natuur.livida.ee"),
    dict(id="radhaus", nimi="Radhaus", arendaja="Livida", piirkond="Tartumaa", kv="7897",
         url="https://radhaus.livida.ee"),
    dict(id="resident", nimi="Resident", arendaja="Livida", piirkond="Tartumaa", kv="8165",
         url="https://resident.livida.ee"),
    dict(id="korveringi", nimi="Kõrveringi Kodud", arendaja="UUS MAA", piirkond="Tartumaa", kv="8596",
         url="https://korveringikodud.everaus.ee"),
    dict(id="kroonlehe", nimi="Kroonlehe", arendaja="Dorpat Kinnisvara", piirkond="Tartumaa", kv="8576",
         url="https://www.kroonlehe.ee"),
    dict(id="lounapargi", nimi="Lõunapargi kvartal", arendaja="UUS MAA", piirkond="Tartumaa", kv="8588",
         url="https://lounapargi.ee"),
    dict(id="n124", nimi="N124", arendaja="UUS MAA", piirkond="Tartumaa", kv="8700",
         url="https://www.n124.ee"),
    dict(id="portathena", nimi="Port Athena", arendaja="Kaarsilla Kinnisvara OÜ", piirkond="Tartumaa", kv="6614",
         url="https://portathena.ee"),
    dict(id="raatuse", nimi="Raatuse Residentsid", arendaja="Vallikraavi Kinnisvara AS", piirkond="Tartumaa", kv="8166",
         url="https://www.vallikraavi.ee/raatuse"),
    dict(id="riiakvartal", nimi="Riia kvartal", arendaja="AS Colordia", piirkond="Tartumaa", kv="8653",
         url="https://riiakvartal.ee"),
    dict(id="ujula51", nimi="Ujula 51 Pargimajad", arendaja="Eco Advice OÜ", piirkond="Tartumaa", kv="8583",
         url="https://ujula51.ee"),
    dict(id="linakvartal", nimi="Lina Kvartal", arendaja="teadmata", piirkond="Tartumaa", kv="",
         url="https://linakvartal.ee/"),
    dict(id="uuskarlowa", nimi="Uus-Karlowa", arendaja="Merko Kodud", piirkond="Tartumaa", kv="",
         url="https://merko.ee/uus-karlowa/koik-kodud-tabelina", alt=["https://merko.ee/uus-karlowa/"]),
    dict(id="vonwahli", nimi="Von Wahli Residents", arendaja="UUS MAA", piirkond="Tartumaa", kv="8236",
         url="https://vonwahliresidents.ee/muugiinfo"),
    # --- Pärnumaa ---
    dict(id="riia60", nimi="Riia mnt 60", arendaja="Creativestate OÜ", piirkond="Pärnumaa", kv="8535",
         url="https://riia60.creativestate.ee"),
    dict(id="fooniks", nimi="Fööniks No6", arendaja="BIGS H&H OÜ", piirkond="Pärnumaa", kv="8598",
         url="https://bigs.ee/fooniksNO6"),
    dict(id="papiniidu", nimi="Papiniidu 50", arendaja="Uus Maa Capital OÜ", piirkond="Pärnumaa", kv="8460",
         url="https://avalon.ee/papiniidu-50"),
    dict(id="promenaadi", nimi="Promenaadi kvartal", arendaja="Heinzbau", piirkond="Pärnumaa", kv="",
         url="https://parnupromenaadi.ee/pakkumised/", alt=["https://parnupromenaadi.ee/"]),
    dict(id="bellevue", nimi="Pärnu Bellevue", arendaja="Scandium Kinnisvara AS", piirkond="Pärnumaa", kv="7771",
         url="https://www.parnubellevue.ee"),
]

UNIT_FIELDS = ["key", "sait", "piirkond", "maja", "korter", "tyyp", "korrus", "tube", "pind", "hind", "eur_m2",
               "staatus", "esmakordselt", "viimati", "aktiivne"]
EVENT_FIELDS = ["kuupaev", "tyyp", "key", "sait", "piirkond", "maja", "korter", "tube", "pind",
                "vana_hind", "uus_hind", "muutus", "muutus_pct", "vana_staatus", "uus_staatus"]
DAY_FIELDS = ["kuupaev", "sait", "kokku", "vaba", "broneeritud", "myydud", "min_hind", "max_hind",
              "mediaan_eur_m2"]
STATUS_FIELDS = ["sait", "nimi", "arendaja", "piirkond", "url", "leht", "korteried", "viimane_edu", "viimane_katse",
                 "viga", "parser", "baas"]
# Tõsta, kui parseri muudatus muudab korterite võtmeid: siis loetakse saidi järgmine edukas
# lugemine uueks algseisuks ja võtmete vahetusest ei teki valesid hinna-/eemaldamiskirjeid.
PARSER_VERSION = "2"

LINK_WORDS = re.compile(r"hind|korter|plaan|m[üu][üu]gi|kodud|vabad|apartment|price", re.I)


# ---------- lehe laadimine ----------

class Browser:
    """Playwright brauser; kui Playwright puudub, kasutatakse lihtsat HTTP päringut."""

    def __init__(self):
        self.pw = self.browser = None
        try:
            from playwright.sync_api import sync_playwright
            self.pw = sync_playwright().start()
            exe = os.environ.get("CHROMIUM_PATH")  # valikuline: oma Chromiumi asukoht
            self.browser = self.pw.chromium.launch(executable_path=exe) if exe else self.pw.chromium.launch()
            self.ctx = self.browser.new_context(user_agent=HEADERS["User-Agent"], locale="et-EE")
        except Exception as e:  # noqa: BLE001
            print(f"Playwright pole saadaval ({e}); kasutan HTTP päringuid – JS-lehed jäävad lugemata.")

    def get(self, url: str) -> str:
        if self.browser:
            page = self.ctx.new_page()
            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                if resp is not None and resp.status >= 400:
                    raise RuntimeError(f"HTTP {resp.status}")
                try:
                    page.wait_for_load_state("networkidle", timeout=8000)
                except Exception:  # noqa: BLE001
                    pass
                # oota kuni 5 s, kas tabel ilmub (JS-iga laetavad nimekirjad)
                for _ in range(5):
                    if page.locator("table tr").count() > 2:
                        break
                    page.wait_for_timeout(1000)
                return page.content()
            finally:
                page.close()
        import requests
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        return r.text

    def close(self):
        if self.browser:
            self.browser.close()
            self.pw.stop()


# ---------- tabelite parsimine ----------

def _txt(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()


def _num(s: str) -> float | None:
    s = s.replace("\xa0", " ")
    m = re.search(r"\d[\d ]*(?:[.,]\d+)?", s)
    if not m:
        return None
    v = m.group().replace(" ", "").replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def _price(cell) -> float | None:
    """Hind lahtrist; läbikriipsutatud (vana) hind jäetakse välja."""
    cell = BeautifulSoup(str(cell), "html.parser")
    for old in cell.select("del, s, strike, .old-price, .price-old, [style*='line-through']"):
        old.decompose()
    t = _txt(cell).replace("\xa0", " ")
    vals = []
    for m in re.finditer(r"(\d{1,3}(?:[ .]\d{3})+|\d{4,7})(?:[.,]\d{1,2})?\s*(?:€|eur)", t, re.I):
        vals.append(float(re.sub(r"[ .]", "", m.group(1))))
    if not vals:  # number ilma € märgita (päises on „Hind €“)
        m = re.search(r"\d{1,3}(?:[ .]\d{3})+|\d{5,7}", t)
        if m:
            vals.append(float(re.sub(r"[ .]", "", m.group())))
    vals = [v for v in vals if 10000 <= v <= 5_000_000]
    return min(vals) if vals else None  # kaks hinda = soodushind + tavahind → väiksem


def _status(text: str) -> str:
    t = text.lower()
    if "müüdud" in t or "muudud" in t or "sold" in t:
        return "müüdud"
    if "bron" in t or "reserv" in t:
        return "broneeritud"
    return ""


def _classify(headers: list[str]) -> dict[str, int]:
    cols: dict[str, int] = {}
    pind_rank = 99
    for i, h in enumerate(h.lower() for h in headers):
        if re.search(r"^äri(pind|ruum)", h):
            cols.setdefault("korter", i)
        elif "aadress" in h or h in ("maja", "hoone"):
            cols.setdefault("maja", i)
        elif "korrus" in h:
            cols.setdefault("korrus", i)
        elif "tub" in h:
            cols.setdefault("tube", i)
        elif ("hind" in h and not re.search(r"m²|m2|ruut", h)) or h.strip() in ("€", "hind €"):
            if "hind" not in cols or "müügi" in h:
                cols["hind"] = i
        elif "staatus" in h or h in ("seis", "olek"):
            cols.setdefault("staatus", i)
        elif re.search(r"rõdu|terrass|lodž|panipaik|saun|hoov|aed", h):
            continue
        elif "üldpind" in h:
            if pind_rank > 0:
                cols["pind"], pind_rank = i, 0
        elif re.search(r"pind|suurus|m²|m2", h):
            if pind_rank > 1:
                cols["pind"], pind_rank = i, 1
        elif re.search(r"korter|krt|^nr|^number|tähis|boks", h):
            cols.setdefault("korter", i)
    return cols


def _infer_cols(rows: list[list]) -> dict[str, int]:
    """Kui päis puudub, tuvasta veerud sisu järgi (m² ja €)."""
    cols: dict[str, int] = {}
    n = max(len(r) for r in rows)
    for i in range(n):
        vals = [_txt(r[i]) for r in rows if i < len(r)]
        joined = " ".join(vals)
        if "pind" not in cols and sum("m²" in v or "m2" in v for v in vals) > len(vals) / 2:
            cols["pind"] = i
        elif "hind" not in cols and sum(bool("€" in v or _status(v)) for v in vals) > len(vals) / 2:
            cols["hind"] = i
        elif "korter" not in cols and i == 0 and joined:
            cols["korter"] = i
    return cols


def _pind_is_number_col(body, cols) -> bool:
    """Kas „pinna“ veerg on tegelikult järjekorra-/korterinumber (1, 2, 3 …)?"""
    i = cols.get("pind")
    if i is None:
        return False
    vals = [_num(_txt(r[i])) for r in body if i < len(r)]
    vals = [v for v in vals if v is not None]
    if len(vals) < 3:
        return False
    k = cols.get("korter", 0)
    same = sum(1 for r in body if i < len(r) and k < len(r) and _num(_txt(r[i])) == _num(_txt(r[k])))
    ints = sum(1 for v in vals if v == int(v))
    if k != i and same > len(body) / 2:
        return True
    # ainult täisarvud ja veerg on esimene/korteri veerg → pigem number kui pind
    return ints == len(vals) and i == k


def _guess_pind_col(body, cols):
    """Vali veerg, kus väärtused on enamasti kümnendmurrud vahemikus 15–400 m²."""
    used = {v for k, v in cols.items() if k != "pind"} | {cols.get("pind")}
    best, best_score = None, 0
    n = max(len(r) for r in body)
    for i in range(n):
        if i in used:
            continue
        vals = [_txt(r[i]) for r in body if i < len(r)]
        score = sum(1 for v in vals if re.fullmatch(r"\d{2,3}[.,]\d{1,2}(\s*m²)?", v) and 15 <= (_num(v) or 0) <= 400)
        if score > best_score:
            best, best_score = i, score
    return best if best_score > len(body) / 2 else None


def parse_units(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    units: list[dict] = []
    seen_tables = set()
    for ti, table in enumerate(soup.find_all("table")):
        trs = table.find_all("tr")
        if len(trs) < 2:
            continue
        sig = tuple(_txt(tr) for tr in trs)
        if sig in seen_tables:  # sama tabel teist korda (nt mobiilivaade)
            continue
        seen_tables.add(sig)
        head = trs[0].find_all(["th", "td"])
        headers = [_txt(c) for c in head]
        cols = _classify(headers)
        body = [tr.find_all(["td", "th"]) for tr in trs[1:]]
        body = [r for r in body if len(r) >= 3]
        if not body:
            continue
        if "pind" not in cols or ("hind" not in cols and "staatus" not in cols):
            cols = {**_infer_cols(body), **cols}
        if "pind" not in cols or ("hind" not in cols and "staatus" not in cols):
            continue
        # maja nimi: tabelile eelnev pealkiri (mitme maja korral)
        maja_default = ""
        if len(soup.find_all("table")) > 1:
            for h in table.find_all_previous(["h1", "h2", "h3", "h4", "h5"], limit=6):
                t = _txt(h)
                if t and not re.search(r"vab|korterid|hinnad|plaanid|müü|^\d", t, re.I):
                    maja_default = t[:60]
                    break
        # kontroll: kui „pinna“ veerg on tegelikult korteri number, otsi teine veerg
        if _pind_is_number_col(body, cols):
            alt = _guess_pind_col(body, cols)
            if alt is None:
                continue
            cols["pind"] = alt
        table_units = []
        for ri, cells in enumerate(body):
            def cell(k):
                i = cols.get(k)
                return cells[i] if i is not None and i < len(cells) else None

            pind = _num(_txt(cell("pind"))) if cell("pind") is not None else None
            if not pind or pind < 10 or pind > 1000:
                continue
            row_text = " ".join(_txt(c) for c in cells)
            hind = _price(cell("hind")) if cell("hind") is not None else None
            st = _status(_txt(cell("staatus")) if cell("staatus") is not None else "") or \
                _status(_txt(cell("hind")) if cell("hind") is not None else "") or \
                _status(" ".join(_txt(c) for c in cells[-2:]))
            staatus = st or ("vaba" if hind else "")
            if not staatus:
                continue
            korter = _txt(cell("korter")) if cell("korter") is not None else _txt(cells[0])
            maja = _txt(cell("maja")) if cell("maja") is not None else maja_default
            tube = _num(_txt(cell("tube"))) if cell("tube") is not None else None
            korrus = _txt(cell("korrus")) if cell("korrus") is not None else ""
            tyyp = "äripind" if re.search(r"\b(ÄP|äri)", korter + " " + maja, re.I) else "korter"
            table_units.append({
                "maja": maja, "korter": korter[:40] or str(ri + 1), "tyyp": tyyp, "korrus": korrus,
                "tube": int(tube) if tube and tube < 15 else "", "pind": pind,
                "hind": int(hind) if hind and staatus != "müüdud" else "",
                "eur_m2": round(hind / pind) if hind and staatus != "müüdud" else "",
                "staatus": staatus, "_rida": row_text[:120], "_tabel": ti,
            })
        # sama tabeli sees peab korteri tunnus olema unikaalne
        cnt: dict = {}
        for u in table_units:
            cnt[(u["maja"], u["korter"])] = cnt.get((u["maja"], u["korter"]), 0) + 1
        seen_local: set = set()
        for ri, u in enumerate(table_units):
            if cnt[(u["maja"], u["korter"])] > 1:
                u["korter"] = f"{u['korter']} / {u['korrus']} / {u['pind']}"[:60]
            if (u["maja"], u["korter"]) in seen_local:
                u["korter"] = f"{u['korter']} #{ri + 1}"
            seen_local.add((u["maja"], u["korter"]))
        units.extend(table_units)
        if os.environ.get("ARENDAJAD_DEBUG") or __name__ == "__main__":
            print(f"    tabel {ti}: {len(table_units)} rida, veerud {cols}, päis {headers[:9]}", flush=True)
    # sama korterinumber teises tabelis = teine maja
    seen_keys, out = {}, []
    for u in units:
        k = (u["maja"], u["korter"])
        if k in seen_keys and seen_keys[k] != u["_tabel"]:
            u["maja"] = f"{u['maja']} (tabel {u['_tabel'] + 1})".strip()
        seen_keys.setdefault(k, u["_tabel"])
        out.append(u)
    return out


def candidate_links(html: str, base: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    host = urlparse(base).netloc.replace("www.", "")

    def same_site(h: str) -> bool:  # sama domeen või sama alamdomeen (nt kivi.bigshh.ee → kivi.bigs.ee)
        h = h.replace("www.", "")
        return h == host or h.split(".")[-2:] == host.split(".")[-2:] or \
            (h.count(".") >= 2 and h.split(".")[0] == host.split(".")[0])

    out = []
    for a in soup.find_all("a", href=True):
        href = urljoin(base, a["href"]).split("#")[0]
        if not same_site(urlparse(href).netloc):
            continue
        if re.search(r"\.(pdf|jpe?g|png|webp|svg|mp4)$", href, re.I):
            continue
        if LINK_WORDS.search(href) or LINK_WORDS.search(_txt(a)):
            if href.rstrip("/") != base.rstrip("/") and href not in out:
                out.append(href)
    return out[:4]


SITE_BUDGET_S = 90  # ühe saidi peale kulub kõige rohkem nii palju aega


def scrape_site(site: dict, browser: Browser, log=print) -> tuple[str, list[dict]]:
    """Tagastab (kasutatud url, korterid). Kui hinnalehel tabelit pole, proovib linke."""
    import time
    t0 = time.monotonic()
    html, start, last_err = "", site["url"], None
    for url in [site["url"], *site.get("alt", [])]:
        try:
            page_html = browser.get(url)
        except Exception as e:  # noqa: BLE001
            last_err = e
            continue
        units = parse_units(page_html)
        if units:
            return url, units
        if not html:  # esimene avanenud leht – sealt otsitakse linke
            html, start = page_html, url
    if not html and last_err:
        raise last_err
    for link in candidate_links(html, start):
        if time.monotonic() - t0 > SITE_BUDGET_S:
            log(f"  {site['id']}: ajapiir täis, ülejäänud lingid jäävad proovimata")
            break
        try:
            u = parse_units(browser.get(link))
        except Exception as e:  # noqa: BLE001
            log(f"  {link}: {e}")
            continue
        if u:
            return link, u
    return site["url"], []


# ---------- andmete uuendamine ----------

def update(results: dict[str, tuple[str, list[dict]]], errors: dict[str, str], today: str | None = None,
           log=print):
    today = today or dt.date.today().isoformat()
    sites = {s["id"]: s for s in SITES}
    state = {r["key"]: r for r in read_csv("saidid_korterid.csv")}
    events = []

    def ev(tyyp, u, vana_hind="", uus_hind="", vana_st="", uus_st=""):
        muutus = pct = ""
        if vana_hind and uus_hind:
            muutus = int(float(uus_hind)) - int(float(vana_hind))
            pct = round(muutus / float(vana_hind) * 100, 2)
        events.append({"kuupaev": today, "tyyp": tyyp, "key": u["key"], "sait": u["sait"], "piirkond": u["piirkond"],
                       "maja": u["maja"], "korter": u["korter"], "tube": u["tube"], "pind": u["pind"],
                       "vana_hind": vana_hind, "uus_hind": uus_hind, "muutus": muutus, "muutus_pct": pct,
                       "vana_staatus": vana_st, "uus_staatus": uus_st})

    ok_sites = {sid for sid, (_, units) in results.items() if units}
    status = {r["sait"]: r for r in read_csv("saidid_olek.csv")}
    baseline = {sid for sid in ok_sites if status.get(sid, {}).get("parser") != PARSER_VERSION}
    for key in [k for k, r in state.items() if r["sait"] in baseline]:
        del state[key]
    seen = set()
    for sid in ok_sites:
        _, units = results[sid]
        quiet = sid in baseline  # algseis: kirjeid ei tehta
        for u in units:
            key = f"{sid}|{u['maja']}|{u['korter']}"
            u = {k: v for k, v in u.items() if not k.startswith("_")}
            u.update(key=key, sait=sid, piirkond=sites[sid]["piirkond"])
            seen.add(key)
            old = state.get(key)
            if old is None:
                if not quiet:
                    ev("uus", u, uus_hind=u["hind"], uus_st=u["staatus"])
                state[key] = {**u, "esmakordselt": today}
            else:
                if old.get("aktiivne") == "0":
                    ev("tagasi", u, vana_hind=old.get("hind", ""), uus_hind=u["hind"], uus_st=u["staatus"])
                else:
                    if old.get("staatus") != u["staatus"]:
                        ev("staatus", u, vana_hind=old.get("hind", ""), uus_hind=u["hind"],
                           vana_st=old.get("staatus", ""), uus_st=u["staatus"])
                    elif old.get("hind") and u["hind"] and str(old["hind"]) != str(u["hind"]):
                        ev("hind", u, vana_hind=old["hind"], uus_hind=u["hind"],
                           vana_st=u["staatus"], uus_st=u["staatus"])
                # müüdud korteril hinda ei näidata – jäta viimane teadaolev hind alles
                keep_price = old.get("hind") if not u["hind"] else u["hind"]
                state[key] = {**old, **u, "hind": keep_price,
                              "eur_m2": u["eur_m2"] or old.get("eur_m2", "")}
            state[key]["viimati"] = today
            state[key]["aktiivne"] = "1"

    for key, r in state.items():
        if r.get("aktiivne") == "1" and key not in seen and r["sait"] in ok_sites:
            ev("eemaldatud", r, vana_hind=r.get("hind", ""), vana_st=r.get("staatus", ""))
            r["aktiivne"] = "0"

    write_csv("saidid_korterid.csv", sorted(state.values(), key=lambda r: r["key"]), UNIT_FIELDS)
    append_csv("saidid_muutused.csv", events, EVENT_FIELDS)

    day = [r for r in read_csv("saidid_paev.csv") if r["kuupaev"] != today]
    for sid in ok_sites:
        units = [u for u in results[sid][1] if u.get("tyyp", "korter") == "korter"]
        free = [u for u in units if u["staatus"] == "vaba"]
        prices = [u["hind"] for u in free if u["hind"]]
        m2 = [u["eur_m2"] for u in free if u["eur_m2"]]
        day.append({"kuupaev": today, "sait": sid, "kokku": len(units), "vaba": len(free),
                    "broneeritud": sum(u["staatus"] == "broneeritud" for u in units),
                    "myydud": sum(u["staatus"] == "müüdud" for u in units),
                    "min_hind": min(prices) if prices else "", "max_hind": max(prices) if prices else "",
                    "mediaan_eur_m2": round(statistics.median(m2)) if m2 else ""})
    day.sort(key=lambda r: (r["kuupaev"], r["sait"]))
    write_csv("saidid_paev.csv", day, DAY_FIELDS)

    for sid, s in sites.items():
        if sid not in results and sid not in errors:
            continue
        prev = status.get(sid, {})
        url, units = results.get(sid, ("", []))
        status[sid] = {"sait": sid, "nimi": s["nimi"], "arendaja": s["arendaja"], "piirkond": s["piirkond"],
                       "url": s["url"], "leht": url or prev.get("leht", ""), "korteried": len(units),
                       "viimane_edu": today if units else prev.get("viimane_edu", ""), "viimane_katse": today,
                       "viga": errors.get(sid, "" if units else "korterite tabelit ei leitud"),
                       "parser": PARSER_VERSION if units else prev.get("parser", ""),
                       "baas": today if sid in baseline else prev.get("baas", "")}
    write_csv("saidid_olek.csv", sorted(status.values(), key=lambda r: (r["piirkond"], r["nimi"])), STATUS_FIELDS)

    c = {t: sum(e["tyyp"] == t for e in events) for t in ("uus", "hind", "staatus", "eemaldatud")}
    if baseline:
        log(f"algseis (parser v{PARSER_VERSION}): {', '.join(sorted(baseline))}")
    log(f"{today}: {len(ok_sites)}/{len(results) + len(errors)} saiti loetud | "
        + ", ".join(f"{k}: {v}" for k, v in c.items()))
    return events


TOTAL_BUDGET_S = 20 * 60  # pärast seda uusi saite ei alustata, loetu salvestatakse


def main(only: list[str] | None = None):
    import time
    t0 = time.monotonic()
    browser = Browser()
    results, errors = {}, {}
    try:
        for s in SITES:
            if only and s["id"] not in only:
                continue
            if time.monotonic() - t0 > TOTAL_BUDGET_S:
                print(f"Üldine ajapiir täis – {s['nimi']} ja järgmised jäävad seekord vahele.", flush=True)
                break
            try:
                url, units = scrape_site(s, browser)
                results[s["id"]] = (url, units)
                print(f"{s['nimi']:<25} {len(units):>3} korterit  {url}", flush=True)
            except Exception as e:  # noqa: BLE001
                errors[s["id"]] = str(e)[:200]
                print(f"{s['nimi']:<25} VIGA {e}")
    finally:
        browser.close()
    if only:  # testkäivitus – andmeid ei salvestata
        for sid, (_, units) in results.items():
            for u in units[:50]:
                print("  ", {k: u[k] for k in ("maja", "korter", "tyyp", "korrus", "tube", "pind", "hind", "staatus")})
        return
    update(results, errors)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
