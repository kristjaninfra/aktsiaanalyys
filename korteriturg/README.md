# Uusarenduste hinnajälgija – Tartu ja Pärnu

Jälgib iga päev Tartumaa ja Pärnumaa uusarenduste korterihindu kahest allikast:

1. **kv.ee uusarendused** – kõik portaali kuulutused (hind, pind, tube, korrus).
2. **Arendajate kodulehed** (~35 arendust) – iga korteri hind **ja staatus** (vaba / broneeritud / müüdud).
   See näitab ka müügikiirust: mitu korterit nädalas müüdi või broneeriti.

Töölaud näitab, **kes ja millal hinda muutis**, mis müüdi ja mis lisandus.

## Kuidas see töötab

1. **kv.ee** (`scraper.py`) – käivitub sinu arvutis, kui avad töölaua (`start.command`), kord päevas.
   kv.ee lükkab GitHubi serverite päringud tagasi (HTTP 403), seepärast ei saa seda pilves teha.
   Loeb kv.ee uusarenduste nimekirja (Tartumaa, Pärnumaa), avab iga arenduse lehe ja salvestab iga korteri
   (kuulutuse ID, tube, pind, korrus, hind, €/m²). Ajalugu tekib ainult päevadel, mil töölaud avati.
2. **Arendajate lehed** (`arendajad.py`) – GitHub Actions käivitab iga päev ~06:17 ja commitib andmed kausta `data/`. avab iga arenduse hinnalehe brauseris (Playwright), leiab korterite
   tabeli ja loeb veerud päise järgi (korter, korrus, tube, pind, hind, staatus). Kui antud lehel tabelit pole,
   proovib lehe linke („Hinnad“, „Korterid“, „Plaanid“, „Müügiinfo“).
3. **Töölaud** (`app.py`) – topeltklõpsa `start.command` (esimesel korral paremklõps → Open). Tõmbab värsked
   andmed ja avab brauseris http://localhost:8501.

## Töölaua vaated

| Vahekaart | Mida näitab |
|---|---|
| Hinnamuutused | Iga hinnamuutus (kv.ee + kodulehed): arendus, arendaja, korter, vana → uus hind, € ja % |
| Müügiseis | Arenduste kaupa kokku/vaba/broneeritud/müüdud, müüdud %, perioodil müüdud ja broneeritud, staatuse muutused |
| Arendajad | Arendaja kohta: mitu langust/tõusu, keskmine muutus %, kokku € |
| Arendused | Vabu kortereid, min/max hind, mediaan €/m² ja selle muutus; arenduse ajalugu graafikul |
| Uued ja eemaldatud | Lisandunud ja kadunud kv.ee kuulutused (kadunud ≈ müüdud või broneeritud) |
| Jälgitavad lehed | Iga arendaja lehe olek: kas viimati õnnestus lugeda, mitu korterit leiti |

Filtrid: piirkond, periood (täna / 7 / 30 / 90 päeva), arendaja.

## Andmefailid (`data/`)

- `kuulutused.csv` – iga korteri viimane seis (esmakordselt nähtud, viimati nähtud, aktiivne)
- `muutused.csv` – sündmuste logi: `uus`, `hind`, `eemaldatud`, `tagasi`
- `arendused.csv` – arendused (nimi, arendaja, asukoht)
- `arendused_paev.csv` – arenduse päevaseis (vabu, min/max hind, keskmine ja mediaan €/m²)

- `saidid_korterid.csv` – arendajate lehtedelt: iga korteri viimane seis koos staatusega
- `saidid_muutused.csv` – sündmused: `uus`, `hind`, `staatus` (nt vaba → broneeritud → müüdud), `eemaldatud`
- `saidid_paev.csv` – arenduse päevaseis (kokku, vaba, broneeritud, müüdud, hinnad, €/m²)
- `saidid_olek.csv` – iga lehe viimase lugemise tulemus

Failid avanevad ka Excelis.

## Uue arenduse lisamine

Ava `arendajad.py`, lisa nimekirja `SITES` üks rida (nimi, arendaja, piirkond, hinnalehe aadress) ja kontrolli:

```bash
python arendajad.py <id>     # näitab leitud korterid, andmeid ei salvesta
```

## Piirangud

- Esimesel päris käivitusel (15.12.2026) loeti 28 arendaja lehte 35-st, ~1100 korterit. Ei õnnestunud:
  Pärnu Bellevue, Riia mnt 60, Ujula 51 (korterite tabelit pole) ja Raadi Roosipark (vigane turvasertifikaat).
- Kui arendaja muudab lehe ülesehitust, võib selle lehe lugemine katkeda (näha „Jälgitavad lehed“ all).
- Hinda ei näidata müüdud korteril – siis jääb alles viimane teadaolev hind.
- „Arendaja“ on kv.ee kaardil näidatud nimi – vahel on see maakler (nt Pindi, Domus), mitte arendaja ise.
- „Eemaldatud“ võib tähendada müüki, broneeringut või lihtsalt kuulutuse mahavõtmist.
- Kui kv.ee lehe ülesehitus muutub, võib kogumine katkeda – siis tuleb `scraper.py` parsimist kohendada.
- Ajastatud käivitus töötab ainult repo vaikeharul (main).

## Käsitsi käivitamine

```bash
pip install -r requirements.txt
python -m playwright install chromium
python scraper.py        # kv.ee
python arendajad.py      # arendajate kodulehed
streamlit run app.py     # töölaud
```
