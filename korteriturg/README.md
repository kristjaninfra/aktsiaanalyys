# Uusarenduste hinnajälgija – Tartu ja Pärnu

Jälgib iga päev kv.ee uusarenduste korterihindu Tartumaal ja Pärnumaal (sh Raadi, Ülenurme jt linnalähedased alad)
ning näitab, **kes ja millal hinda muutis**, millised korterid lisandusid ja millised kadusid müügist.

## Kuidas see töötab

1. **Kogumine** (`scraper.py`) – GitHub Actions käivitab selle iga päev ~06:17.
   Loeb kv.ee uusarenduste nimekirja (Tartumaa, Pärnumaa), avab iga arenduse lehe ja salvestab iga korteri
   (kuulutuse ID, tube, pind, korrus, hind, €/m²). Andmed salvestatakse kausta `data/` ja commititakse reposse.
2. **Töölaud** (`app.py`) – topeltklõpsa `start.command` (esimesel korral paremklõps → Open). Tõmbab värsked
   andmed ja avab brauseris http://localhost:8501.

## Töölaua vaated

| Vahekaart | Mida näitab |
|---|---|
| Hinnamuutused | Iga hinnamuutus: arendus, arendaja, korter, vana → uus hind, € ja % |
| Arendajad | Arendaja kohta: mitu langust/tõusu, keskmine muutus %, kokku € |
| Arendused | Vabu kortereid, min/max hind, mediaan €/m² ja selle muutus; arenduse ajalugu graafikul |
| Uued ja eemaldatud | Lisandunud ja kadunud kuulutused (kadunud ≈ müüdud või broneeritud) |

Filtrid: piirkond, periood (täna / 7 / 30 / 90 päeva), arendaja.

## Andmefailid (`data/`)

- `kuulutused.csv` – iga korteri viimane seis (esmakordselt nähtud, viimati nähtud, aktiivne)
- `muutused.csv` – sündmuste logi: `uus`, `hind`, `eemaldatud`, `tagasi`
- `arendused.csv` – arendused (nimi, arendaja, asukoht)
- `arendused_paev.csv` – arenduse päevaseis (vabu, min/max hind, keskmine ja mediaan €/m²)

Failid avanevad ka Excelis.

## Piirangud

- Allikas on ainult kv.ee. Arendused, mis kv.ee-s pole (ainult oma kodulehel või city24-s), ei kajastu.
- „Arendaja“ on kv.ee kaardil näidatud nimi – vahel on see maakler (nt Pindi, Domus), mitte arendaja ise.
- „Eemaldatud“ võib tähendada müüki, broneeringut või lihtsalt kuulutuse mahavõtmist.
- Kui kv.ee lehe ülesehitus muutub, võib kogumine katkeda – siis tuleb `scraper.py` parsimist kohendada.
- Ajastatud käivitus töötab ainult repo vaikeharul (main).

## Käsitsi käivitamine

```bash
pip install -r requirements.txt
python scraper.py        # kogub tänased andmed
streamlit run app.py     # töölaud
```
