"""Uusarenduste hinnajälgija – töölaud.  Käivita: streamlit run app.py"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from arendajad import SITES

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
    s_units, s_events, s_days, s_status = (rd("saidid_korterid.csv"), rd("saidid_muutused.csv"),
                                           rd("saidid_paev.csv"), rd("saidid_olek.csv"))
    for df, cols in ((s_units, ["maja", "korter", "korrus"]), (s_events, ["maja", "korter", "vana_staatus",
                                                                         "uus_staatus"])):
        for c in cols:
            if c in df:
                df[c] = df[c].fillna("").astype(str)
    for df in (events, days, s_events, s_days):
        if not df.empty:
            df["kuupaev"] = pd.to_datetime(df["kuupaev"])
    # saidi algseisu päeval ja varem (nt parseri muudatuse järel) tekkinud kirjed pole turu muutused
    if not s_events.empty and "baas" in s_status:
        baas = pd.to_datetime(s_status.set_index("sait")["baas"], errors="coerce")
        s_events = s_events[~(s_events["kuupaev"] <= s_events["sait"].map(baas))]
    return devs, units, events, days, s_units, s_events, s_days, s_status


devs, units, events, days, s_units, s_events, s_days, s_status = load()
site_info = pd.DataFrame(SITES).set_index("id")[["nimi", "arendaja", "piirkond", "url"]]

st.title("Uusarenduste hinnad – Tartu ja Pärnu")
if devs.empty and s_days.empty:
    st.info("Andmeid veel pole. Käivita `python scraper.py` ja `python arendajad.py` "
            "või oota esimest automaatset käivitust.")
    st.stop()
if devs.empty:
    devs = pd.DataFrame(columns=["dev_id", "nimi", "arendaja", "asukoht", "piirkond", "url"])
    units = pd.DataFrame(columns=["listing_id", "dev_id", "piirkond", "aktiivne"])

dates = [d["kuupaev"].max() for d in (days, s_days) if not d.empty]
last = max(dates) if dates else None
st.caption("Allikad: kv.ee uusarendused ja arendajate kodulehed"
           + (f" · viimati uuendatud {last:%d.%m.%Y}" if last is not None else ""))

# ---------- filtrid ----------
c1, c2, c3 = st.columns([1, 1, 2])
region = c1.segmented_control("Piirkond", ["Kõik", "Tartumaa", "Pärnumaa"], default="Kõik")
period = c2.segmented_control("Periood", ["Täna", "7 päeva", "30 päeva", "90 päeva"], default="7 päeva")
arendajad = sorted(set(devs["arendaja"].dropna()) | set(site_info["arendaja"]))
pick_dev = c3.multiselect("Arendaja", arendajad, placeholder="Kõik arendajad")

days_back = {"Täna": 0, "7 päeva": 7, "30 päeva": 30, "90 päeva": 90}[period or "7 päeva"]
since = last - pd.Timedelta(days=int(days_back)) if last is not None else None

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


def sfilt(df):
    """Arendajate lehtede andmed: lisa nimi/arendaja ja rakenda filtrid."""
    if df.empty:
        return df
    df = df.join(site_info[["nimi", "arendaja"] + ([] if "piirkond" in df else ["piirkond"])], on="sait")
    if region and region != "Kõik":
        df = df[df["piirkond"] == region]
    if pick_dev:
        df = df[df["arendaja"].isin(pick_dev)]
    return df


sev = sfilt(s_events)
if not sev.empty and since is not None:
    sev = sev[sev["kuupaev"] >= since] if days_back else sev[sev["kuupaev"] == last]
s_first = s_events["kuupaev"].min() if not s_events.empty else None
if not sev.empty:
    sev = sev[~((sev["tyyp"] == "uus") & (sev["kuupaev"] == s_first))]
sold = sev[(sev["tyyp"] == "staatus") & (sev["uus_staatus"] == "müüdud")] if not sev.empty else sev
booked = sev[(sev["tyyp"] == "staatus") & (sev["uus_staatus"] == "broneeritud")] if not sev.empty else sev

# ---------- kokkuvõte ----------
pc = ev[ev["tyyp"] == "hind"] if not ev.empty else ev
spc = sev[sev["tyyp"] == "hind"] if not sev.empty else sev
pc_all = pd.concat([
    pc.assign(allikas="kv.ee", korter="") if not pc.empty else pd.DataFrame(),
    spc.assign(allikas="koduleht", url=spc["sait"].map(site_info["url"])) if not spc.empty else pd.DataFrame(),
], ignore_index=True)
s_act = sfilt(s_units[(s_units["aktiivne"] == 1) & (s_units["tyyp"].fillna("korter") == "korter")]) \
    if not s_units.empty else s_units
s_free = s_act[s_act["staatus"] == "vaba"] if not s_act.empty else s_act
n_sites = s_act["sait"].nunique() if not s_act.empty else 0
k = st.columns(6)
k[0].metric("Müügis kortereid", f"{len(act) + len(s_free):,}".replace(",", " "),
            help=f"kv.ee kuulutused: {len(act)} · arendajate kodulehtedel vabu: {len(s_free)}")
k[1].metric("Arendusi", (act["dev_id"].nunique() if not act.empty else 0) + n_sites,
            help="kv.ee arendused + loetud arendajate kodulehed (võivad kattuda)")
k[2].metric("Hinnalangusi", int((pc_all["muutus"] < 0).sum()) if not pc_all.empty else 0)
k[3].metric("Hinnatõuse", int((pc_all["muutus"] > 0).sum()) if not pc_all.empty else 0)
def n_type(df, t):
    return int((df["tyyp"] == t).sum()) if not df.empty else 0


k[4].metric("Uusi / eemaldatud", f"{n_type(ev, 'uus') + n_type(sev, 'uus')} / "
                                 f"{n_type(ev, 'eemaldatud') + n_type(sev, 'eemaldatud')}")
k[5].metric("Müüdud / broneeritud", f"{len(sold)} / {len(booked)}",
            help="Arendajate kodulehtedel perioodi jooksul müüdud või broneeritud staatuse saanud korterid")


def fmt_eur(x):
    return "" if pd.isna(x) or x == "" else f"{int(x):,} €".replace(",", " ")


def show_events(df, cols, names):
    if df.empty:
        st.caption("Muutusi pole.")
        return
    df = df.copy()
    if "tube" in df:
        df["tube"] = pd.to_numeric(df["tube"], errors="coerce").map(lambda x: "" if pd.isna(x) else f"{x:g}")
    out = df.sort_values(["kuupaev", "muutus_pct"] if "muutus_pct" in cols else ["kuupaev"],
                         ascending=[False, True] if "muutus_pct" in cols else [False])[cols].rename(columns=names)
    st.dataframe(
        out, hide_index=True, width="stretch",
        column_config={
            "Kuupäev": st.column_config.DateColumn(format="DD.MM.YYYY"),
            "Vana hind": st.column_config.NumberColumn(format="%d €"),
            "Uus hind": st.column_config.NumberColumn(format="%d €"),
            "Hind": st.column_config.NumberColumn(format="%d €"),
            "Viimane hind": st.column_config.NumberColumn(format="%d €"),
            "Muutus": st.column_config.NumberColumn(format="%+d €"),
            "Muutus %": st.column_config.NumberColumn(format="%+.1f %%"),
            "Pind m²": st.column_config.NumberColumn(format="%.1f"),
            "Link": st.column_config.LinkColumn(display_text="ava"),
        },
    )


NAMES = {"kuupaev": "Kuupäev", "nimi": "Arendus", "arendaja": "Arendaja", "tube": "Tube", "pind": "Pind m²",
         "korrus": "Korrus", "vana_hind": "Vana hind", "uus_hind": "Uus hind", "muutus": "Muutus",
         "muutus_pct": "Muutus %", "url": "Link", "allikas": "Allikas", "korter": "Korter",
         "maja": "Maja", "vana_staatus": "Oli", "uus_staatus": "Nüüd"}

t1, t5, t2, t3, t4, t6 = st.tabs(["Hinnamuutused", "Müügiseis", "Arendajad", "Arendused (kv.ee)",
                                  "Uued ja eemaldatud", "Jälgitavad lehed"])

with t1:
    st.subheader("Kes muutis hinda")
    show_events(pc_all, ["kuupaev", "nimi", "arendaja", "korter", "tube", "pind", "vana_hind", "uus_hind",
                         "muutus", "muutus_pct", "allikas", "url"], NAMES)

with t5:
    st.subheader("Müügiseis arendajate kodulehtedel")
    sd = sfilt(s_days)
    if sd.empty:
        st.caption("Arendajate lehtede andmeid veel pole.")
    else:
        cur = sd[sd["kuupaev"] == sd.groupby("sait")["kuupaev"].transform("max")].copy()
        cur["myydud_pct"] = cur["myydud"] / cur["kokku"] * 100
        cur["myydi_perioodil"] = cur["sait"].map(sold.groupby("sait").size()).fillna(0).astype(int) \
            if not sold.empty else 0
        cur["bron_perioodil"] = cur["sait"].map(booked.groupby("sait").size()).fillna(0).astype(int) \
            if not booked.empty else 0
        cur["url"] = cur["sait"].map(site_info["url"])
        cur = cur.sort_values("myydi_perioodil", ascending=False)
        st.dataframe(
            cur[["nimi", "arendaja", "kokku", "vaba", "broneeritud", "myydud", "myydud_pct", "myydi_perioodil",
                 "bron_perioodil", "min_hind", "max_hind", "mediaan_eur_m2", "url"]]
            .rename(columns={"nimi": "Arendus", "arendaja": "Arendaja", "kokku": "Kortereid", "vaba": "Vaba",
                             "broneeritud": "Broneeritud", "myydud": "Müüdud", "myydud_pct": "Müüdud %",
                             "myydi_perioodil": "Müüdi perioodil", "bron_perioodil": "Broneeriti perioodil",
                             "min_hind": "Min hind", "max_hind": "Max hind",
                             "mediaan_eur_m2": "Mediaan €/m² (vabad)", "url": "Link"}),
            hide_index=True, width="stretch",
            column_config={"Müüdud %": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=100),
                           "Min hind": st.column_config.NumberColumn(format="%d €"),
                           "Max hind": st.column_config.NumberColumn(format="%d €"),
                           "Mediaan €/m² (vabad)": st.column_config.NumberColumn(format="%d"),
                           "Link": st.column_config.LinkColumn(display_text="ava")})
        st.markdown("#### Staatuse muutused perioodil")
        stc = sev[sev["tyyp"] == "staatus"] if not sev.empty else sev
        show_events(stc, ["kuupaev", "nimi", "arendaja", "maja", "korter", "tube", "pind", "vana_hind",
                          "vana_staatus", "uus_staatus"], {**NAMES, "vana_hind": "Viimane hind"})
        st.caption("Müüdud korteri hinda lehel enam ei näidata – „Viimane hind“ on viimane teadaolev hind.")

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

with t6:
    st.subheader("Jälgitavad arendajate lehed")
    if s_status.empty:
        st.caption("Arendajate lehtede kogujat pole veel käivitatud.")
    else:
        ss = s_status.copy()
        ss[["viga", "leht", "viimane_edu"]] = ss[["viga", "leht", "viimane_edu"]].fillna("")
        ss["Olek"] = ss["korteried"].apply(lambda n: "✅ loetud" if n > 0 else "⚠️ ei õnnestunud")
        st.dataframe(ss[["Olek", "nimi", "arendaja", "piirkond", "korteried", "viimane_edu", "viga", "leht"]]
                     .rename(columns={"nimi": "Arendus", "arendaja": "Arendaja", "piirkond": "Piirkond",
                                      "korteried": "Kortereid", "viimane_edu": "Viimati loetud",
                                      "viga": "Märkus", "leht": "Leht"}),
                     hide_index=True, width="stretch",
                     column_config={"Leht": st.column_config.LinkColumn()})
        st.caption("Kui leht ei õnnestu, on tavaliselt korterid lehel pildi/plaani kujul või muutus lehe ülesehitus. "
                   "Hinnalehe aadressi saab muuta failis arendajad.py (SITES).")

st.caption("Eemaldatud kuulutus ei tähenda kindlasti müüki – see võib olla ka broneeritud või portaalist maha võetud.")
