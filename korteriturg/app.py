"""Uusarenduste hinnajälgija – töölaud.  Käivita: streamlit run app.py"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(os.environ.get("KORTERITURG_DATA", Path(__file__).parent / "data"))
ACCENT = "#8b6b45"
DOWN, UP = "#2f7d5b", "#b4472f"  # langus / tõus (tekstis alati koos märgiga)

st.set_page_config(page_title="Uusarenduste hinnad", page_icon="🏢", layout="wide")


@st.cache_data(ttl=600)
def load():
    def rd(name):
        p = DATA / name
        return pd.read_csv(p, dtype={"listing_id": str, "dev_id": str}) if p.exists() else pd.DataFrame()

    devs, units, events, days = rd("arendused.csv"), rd("kuulutused.csv"), rd("muutused.csv"), rd("arendused_paev.csv")
    if not devs.empty:
        devs["arendaja"] = devs["arendaja"].fillna("—")
        devs["asukoht"] = devs["asukoht"].fillna("")
    for df in (events, days):
        if not df.empty:
            df["kuupaev"] = pd.to_datetime(df["kuupaev"])
    return devs, units, events, days


devs, units, events, days = load()

st.title("Uusarenduste hinnad – Tartu ja Pärnu")
if devs.empty:
    st.info("Andmeid veel pole. Käivita `python scraper.py` või oota esimest automaatset käivitust.")
    st.stop()

last = days["kuupaev"].max() if not days.empty else None
st.caption(f"Allikas: kv.ee uusarendused · viimati uuendatud {last:%d.%m.%Y}" if last is not None else "")

# ---------- filtrid ----------
c1, c2, c3 = st.columns([1, 1, 2])
region = c1.segmented_control("Piirkond", ["Kõik", "Tartumaa", "Pärnumaa"], default="Kõik")
period = c2.segmented_control("Periood", ["Täna", "7 päeva", "30 päeva", "90 päeva"], default="7 päeva")
arendajad = sorted(devs["arendaja"].dropna().unique())
pick_dev = c3.multiselect("Arendaja", arendajad, placeholder="Kõik arendajad")

days_back = {"Täna": 0, "7 päeva": 7, "30 päeva": 30, "90 päeva": 90}[period or "7 päeva"]
since = last - pd.Timedelta(days=days_back) if last is not None else None

dev_info = devs.set_index("dev_id")[["nimi", "arendaja", "asukoht", "piirkond", "url"]]


def filt(df):
    if df.empty:
        return df
    df = df.join(dev_info[["nimi", "arendaja", "asukoht"]], on="dev_id")
    if region and region != "Kõik":
        df = df[df["piirkond"] == region]
    if pick_dev:
        df = df[df["arendaja"].isin(pick_dev)]
    return df


ev = filt(events)
if not ev.empty and since is not None:
    ev = ev[ev["kuupaev"] >= since] if days_back else ev[ev["kuupaev"] == last]
# esimese päeva "uus" kirjed on algseis, mitte turul toimunud muutus
first_day = events["kuupaev"].min() if not events.empty else None
if not ev.empty:
    ev = ev[~((ev["tyyp"] == "uus") & (ev["kuupaev"] == first_day))]

act = filt(units[units["aktiivne"] == 1]) if not units.empty else units

# ---------- kokkuvõte ----------
pc = ev[ev["tyyp"] == "hind"] if not ev.empty else ev
k = st.columns(5)
k[0].metric("Müügis kortereid", f"{len(act):,}".replace(",", " "))
k[1].metric("Arendusi", act["dev_id"].nunique() if not act.empty else 0)
k[2].metric("Hinnalangusi", int((pc["muutus"] < 0).sum()) if not pc.empty else 0)
k[3].metric("Hinnatõuse", int((pc["muutus"] > 0).sum()) if not pc.empty else 0)
k[4].metric("Uusi / eemaldatud",
            f"{int((ev['tyyp'] == 'uus').sum()) if not ev.empty else 0} / "
            f"{int((ev['tyyp'] == 'eemaldatud').sum()) if not ev.empty else 0}")


def fmt_eur(x):
    return "" if pd.isna(x) or x == "" else f"{int(x):,} €".replace(",", " ")


def show_events(df, cols, names):
    if df.empty:
        st.caption("Muutusi pole.")
        return
    out = df.sort_values(["kuupaev", "muutus_pct"] if "muutus_pct" in cols else ["kuupaev"],
                         ascending=[False, True] if "muutus_pct" in cols else [False])[cols].rename(columns=names)
    st.dataframe(
        out, hide_index=True, width="stretch",
        column_config={
            "Kuupäev": st.column_config.DateColumn(format="DD.MM.YYYY"),
            "Vana hind": st.column_config.NumberColumn(format="%d €"),
            "Uus hind": st.column_config.NumberColumn(format="%d €"),
            "Hind": st.column_config.NumberColumn(format="%d €"),
            "Muutus": st.column_config.NumberColumn(format="%+d €"),
            "Muutus %": st.column_config.NumberColumn(format="%+.1f %%"),
            "Pind m²": st.column_config.NumberColumn(format="%.1f"),
            "Link": st.column_config.LinkColumn(display_text="kv.ee"),
        },
    )


NAMES = {"kuupaev": "Kuupäev", "nimi": "Arendus", "arendaja": "Arendaja", "tube": "Tube", "pind": "Pind m²",
         "korrus": "Korrus", "vana_hind": "Vana hind", "uus_hind": "Uus hind", "muutus": "Muutus",
         "muutus_pct": "Muutus %", "url": "Link"}

t1, t2, t3, t4 = st.tabs(["Hinnamuutused", "Arendajad", "Arendused", "Uued ja eemaldatud"])

with t1:
    st.subheader("Kes muutis hinda")
    show_events(pc, ["kuupaev", "nimi", "arendaja", "tube", "pind", "korrus", "vana_hind", "uus_hind",
                     "muutus", "muutus_pct", "url"], NAMES)

with t2:
    st.subheader("Arendajate hinnapoliitika valitud perioodil")
    if pc.empty:
        st.caption("Valitud perioodil hinnamuutusi pole.")
    else:
        g = pc.groupby("arendaja").agg(
            langusi=("muutus", lambda s: int((s < 0).sum())),
            touse=("muutus", lambda s: int((s > 0).sum())),
            kesk_pct=("muutus_pct", "mean"),
            summa=("muutus", "sum"),
            arendusi=("dev_id", "nunique"),
        ).reset_index().sort_values("kesk_pct")
        st.dataframe(g.rename(columns={"arendaja": "Arendaja", "langusi": "Langusi", "touse": "Tõuse",
                                       "kesk_pct": "Keskmine muutus %", "summa": "Muutus kokku €",
                                       "arendusi": "Arendusi"}),
                     hide_index=True, width="stretch",
                     column_config={"Keskmine muutus %": st.column_config.NumberColumn(format="%+.1f %%"),
                                    "Muutus kokku €": st.column_config.NumberColumn(format="%+d €")})

with t3:
    st.subheader("Arendused praegu")
    if act.empty:
        st.caption("Andmed puuduvad.")
    else:
        cur = act.groupby("dev_id").agg(vabu=("listing_id", "count"), min_hind=("hind", "min"),
                                        max_hind=("hind", "max"), mediaan_m2=("eur_m2", "median")).reset_index()
        # €/m² muutus perioodi algusest
        if not days.empty and days_back:
            base = days[days["kuupaev"] >= since].sort_values("kuupaev").groupby("dev_id").first()["mediaan_eur_m2"]
            cur["m2_muutus"] = (cur["mediaan_m2"] / cur["dev_id"].map(base) - 1) * 100
        else:
            cur["m2_muutus"] = None
        cur = cur.join(dev_info, on="dev_id").sort_values(["piirkond", "mediaan_m2"], ascending=[True, False])
        st.dataframe(
            cur[["nimi", "arendaja", "asukoht", "vabu", "min_hind", "max_hind", "mediaan_m2", "m2_muutus", "url"]]
            .rename(columns={"nimi": "Arendus", "arendaja": "Arendaja", "asukoht": "Asukoht", "vabu": "Vabu",
                             "min_hind": "Min hind", "max_hind": "Max hind", "mediaan_m2": "Mediaan €/m²",
                             "m2_muutus": "€/m² muutus %", "url": "Link"}),
            hide_index=True, width="stretch",
            column_config={"Min hind": st.column_config.NumberColumn(format="%d €"),
                           "Max hind": st.column_config.NumberColumn(format="%d €"),
                           "Mediaan €/m²": st.column_config.NumberColumn(format="%d"),
                           "€/m² muutus %": st.column_config.NumberColumn(format="%+.1f %%"),
                           "Link": st.column_config.LinkColumn(display_text="kv.ee")})

        st.markdown("#### Arenduse ajalugu")
        opts = cur.sort_values("nimi")
        sel = st.selectbox("Vali arendus", opts["dev_id"], format_func=lambda d: f"{dev_info.at[d, 'nimi']} – {dev_info.at[d, 'arendaja']}")
        if sel:
            h = days[days["dev_id"] == sel].sort_values("kuupaev")
            a, b = st.columns(2)
            for col, field, title in ((a, "mediaan_eur_m2", "Mediaan €/m²"), (b, "vabu", "Vabu kortereid")):
                fig = go.Figure(go.Scatter(x=h["kuupaev"], y=h[field], mode="lines+markers",
                                           line=dict(color=ACCENT, width=2), marker=dict(size=8),
                                           hovertemplate="%{x|%d.%m.%Y}: %{y:,.0f}<extra></extra>"))
                fig.update_layout(title=title, height=280, margin=dict(l=10, r=10, t=40, b=10),
                                  plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                  hovermode="x unified", separators=", ",
                                  yaxis=dict(gridcolor="#e8dfd0"), xaxis=dict(showgrid=False))
                col.plotly_chart(fig, width="stretch")
            uh = act[act["dev_id"] == sel].sort_values(["tube", "pind"])
            st.dataframe(uh[["tube", "pind", "korrus", "hind", "eur_m2", "esmakordselt", "url"]]
                         .rename(columns={"tube": "Tube", "pind": "Pind m²", "korrus": "Korrus", "hind": "Hind",
                                          "eur_m2": "€/m²", "esmakordselt": "Esmakordselt nähtud", "url": "Link"}),
                         hide_index=True, width="stretch",
                         column_config={"Hind": st.column_config.NumberColumn(format="%d €"),
                                        "Link": st.column_config.LinkColumn(display_text="kv.ee")})
            hist = events[(events["dev_id"] == sel) & (events["tyyp"] == "hind")]
            if not hist.empty:
                st.caption("Selle arenduse hinnamuutused kogu ajaloo jooksul")
                show_events(hist.join(dev_info[["nimi", "arendaja"]], on="dev_id"),
                            ["kuupaev", "tube", "pind", "korrus", "vana_hind", "uus_hind", "muutus", "muutus_pct", "url"],
                            NAMES)

with t4:
    a, b = st.columns(2)
    with a:
        st.subheader("Uued kuulutused")
        show_events(ev[ev["tyyp"].isin(["uus", "tagasi"])] if not ev.empty else ev,
                    ["kuupaev", "nimi", "arendaja", "tube", "pind", "uus_hind", "url"],
                    {**NAMES, "uus_hind": "Hind"})
    with b:
        st.subheader("Eemaldatud (müüdud/broneeritud?)")
        show_events(ev[ev["tyyp"] == "eemaldatud"] if not ev.empty else ev,
                    ["kuupaev", "nimi", "arendaja", "tube", "pind", "vana_hind", "url"],
                    {**NAMES, "vana_hind": "Viimane hind"})

st.caption("Eemaldatud kuulutus ei tähenda kindlasti müüki – see võib olla ka broneeritud või portaalist maha võetud.")
