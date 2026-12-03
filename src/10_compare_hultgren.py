"""Side-by-side comparison of Jägermeyr et al. 2021 (GGCMI phase 3, process-based crop models, this repo's replication)
and Hultgren et al. 2025 (empirical, with producer adaptation), with the historical yield trend added back.

Neither study includes future yield growth from breeding / technology: GGCMI holds management and cultivars at 2015
levels; Hultgren et al. project "deviations from a future trend in average yields that is driven by other factors,
including innovation". Here the trend is taken from FAOSTAT world yields and multiplied by each study's climate impact:

    yield_2100 = trend(2100) x (1 + impact_2100 / 100)

Trend (central): ordinary least-squares line through FAOSTAT world yield (production / harvested area), 1961-2024.
A straight line describes the world series well (Grassini et al. 2013, Nat Commun 4:2918); it adds a constant
kg/ha each year, so its percentage growth rate falls over time. Sensitivity: compound growth at the 1991-2024
exponential rate.
"Current" yield = FAOSTAT 2022-2024 mean.

Scenarios (end of century = 2098 for Hultgren, the last year of their projections; 2089-2098 mean for GGCMI):
  moderate: Hultgren RCP4.5 (+2.5 C above 1850-1900 in 2098, their SMME-weighted 33-model mean)
            GGCMI +2.5 C warming level (same warming), and +2.7 C (current policies, as in the earlier tables)
  extreme:  Hultgren RCP8.5 (+4.9 C in 2098); GGCMI SSP5-8.5 2089-2098
  low:      GGCMI SSP1-2.6 2089-2098 (Hultgren has no low scenario)
CO2: GGCMI default runs include CO2 fertilization; the SSP5-8.5 "2015co2" runs hold CO2 at 2015 levels.
     Hultgren's headline numbers exclude it; their post-hoc CO2 adjustment is shown as a separate row.

usage: 10_compare_hultgren.py   (after 05 for both crops and 09)
Writes out/comparison/*.csv, *.md, *.png
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import DATA, ROOT

OUT = ROOT / "out" / "comparison"
OUT.mkdir(parents=True, exist_ok=True)
CROPS = ["maize", "wheat"]
PAPER_MODELS = ["acea", "crover", "cygma1p74", "dssat-pythia", "epic-iiasa", "isam", "ldndc", "lpjml",
                "pdssat", "pepic", "promet", "simplace-lintul5"]
GWL27_FRAC = (2.7 - 2.5) / (3.0 - 2.5)
HULTGREN_PAPER = {  # main text, "Impacts on global yields": RCP8.5 / RCP4.5, 2098, with adaptation, no CO2
    ("maize", "rcp85"): -27.8, ("maize", "rcp45"): -12.0, ("wheat", "rcp85"): -28.2, ("wheat", "rcp45"): -13.5}
Y_END = 2100
CUR = (2022, 2024)

# ---------------- FAOSTAT world yields and trend ----------------
obs, trend = {}, {}
for crop in CROPS:
    f = pd.read_csv(DATA / "faostat" / f"faostat_{crop}.csv", low_memory=False)
    w = f[f["Area Code"] == 5000].pivot_table(index="Year", columns="Element", values="Value")
    y = (w["Production"] / w["Area harvested"]).dropna()  # t/ha
    obs[crop] = y
    t = y.index.values.astype(float)
    sl, ic = np.polyfit(t, y.values, 1)
    s91 = y.loc[1991:]
    g91 = np.polyfit(s91.index.values.astype(float), np.log(s91.values), 1)[0]
    cur = y.loc[CUR[0]:CUR[1]].mean()
    trend[crop] = dict(current=cur, slope=sl, intercept=ic, lin2100=ic + sl * Y_END, exp_rate=np.exp(g91) - 1,
                       exp2100=cur * np.exp(g91 * (Y_END - np.mean(CUR))), last_year=int(t[-1]))

# ---------------- Hultgren ----------------
H = pd.read_csv(DATA / "hultgren" / "hultgren_world.csv")


def hrow(crop, rcp, adapt, co2=False, year=2098):
    r = H[(H.crop == crop) & (H.rcp == rcp) & (H.adapt == adapt) & (H.year == year)].iloc[0]
    add = r.co2_pp if co2 else 0.0
    return dict(mean=r["mean"] + add, q25=r.q25 + add, q75=r.q75 + add, q5=r.q5 + add, q95=r.q95 + add, n=np.nan)


# ---------------- GGCMI ----------------
def ggcmi(crop, period, models=PAPER_MODELS, require=None):
    gp = pd.read_csv(DATA / "processed" / f"{crop}_global_paper.csv").set_index(["model", "gcm", "period"]).global_pct
    mem = sorted({(m, g) for m, g, p in gp.index if m in models})
    if require:  # restrict to members that also have these periods (paired comparisons)
        mem = [k for k in mem if all((*k, p) in gp.index for p in require)]

    def val(m, g, p):
        if p.startswith("gwl27"):
            sfx = p[len("gwl27"):]
            a, b = (m, g, "gwl25" + sfx), (m, g, "gwl30" + sfx)
            return (1 - GWL27_FRAC) * gp[a] + GWL27_FRAC * gp[b] if a in gp.index and b in gp.index else np.nan
        return gp.get((m, g, p), np.nan)

    v = np.array([val(m, g, period) for m, g in mem])
    v = v[np.isfinite(v)]
    return dict(mean=v.mean(), q25=np.percentile(v, 25), q75=np.percentile(v, 75), q5=np.percentile(v, 5),
                q95=np.percentile(v, 95), n=len(v))


# ---------------- reproduction check ----------------
chk = []
for (crop, rcp), pv in HULTGREN_PAPER.items():
    chk.append(dict(crop=crop, rcp=rcp, paper=pv, reproduced=round(hrow(crop, rcp, "fulladaptcosts")["mean"], 1)))
chk = pd.DataFrame(chk)
chk.to_csv(OUT / "hultgren_reproduction_check.csv", index=False)

# ---------------- scenario rows ----------------
SCEN = [  # (key, tier, label, source, getter)
    ("trend", "no climate change", "Trend only (no climate change)", "FAOSTAT 1961-2024", None),
    ("g126", "low", "GGCMI SSP1-2.6 (+CO2)", "Jägermeyr", lambda c: ggcmi(c, "late_ssp126")),
    ("g25", "moderate", "GGCMI +2.5 °C (+CO2)", "Jägermeyr", lambda c: ggcmi(c, "gwl25")),
    ("g27", "moderate", "GGCMI +2.7 °C, current policies (+CO2)", "Jägermeyr", lambda c: ggcmi(c, "gwl27")),
    ("g25f", "moderate", "GGCMI +2.5 °C, CO2 fixed at 2015", "Jägermeyr",
     lambda c: ggcmi(c, "gwl25_2015co2")),
    ("h45", "moderate", "Hultgren RCP4.5 (+2.5 °C), with adaptation", "Hultgren",
     lambda c: hrow(c, "rcp45", "fulladaptcosts")),
    ("h45n", "moderate", "Hultgren RCP4.5, no adaptation", "Hultgren", lambda c: hrow(c, "rcp45", "noadapt")),
    ("h45c", "moderate", "Hultgren RCP4.5, with adaptation + CO2 adj.", "Hultgren",
     lambda c: hrow(c, "rcp45", "fulladaptcosts", co2=True)),
    ("g85", "extreme", "GGCMI SSP5-8.5 (+CO2)", "Jägermeyr", lambda c: ggcmi(c, "late_ssp585")),
    ("g85f", "extreme", "GGCMI SSP5-8.5, CO2 fixed at 2015", "Jägermeyr", lambda c: ggcmi(c, "late_2015co2")),
    ("h85", "extreme", "Hultgren RCP8.5 (+4.9 °C), with adaptation", "Hultgren",
     lambda c: hrow(c, "rcp85", "fulladaptcosts")),
    ("h85n", "extreme", "Hultgren RCP8.5, no adaptation", "Hultgren", lambda c: hrow(c, "rcp85", "noadapt")),
    ("h85c", "extreme", "Hultgren RCP8.5, with adaptation + CO2 adj.", "Hultgren",
     lambda c: hrow(c, "rcp85", "fulladaptcosts", co2=True)),
]

rows = []
for crop in CROPS:
    T = trend[crop]
    span = Y_END - T["last_year"]
    for key, tier, label, src, get in SCEN:
        imp = dict(mean=0.0, q25=0.0, q75=0.0, q5=0.0, q95=0.0, n=np.nan) if get is None else get(crop)
        y_lin = T["lin2100"] * (1 + imp["mean"] / 100)
        y_exp = T["exp2100"] * (1 + imp["mean"] / 100)
        rows.append(dict(
            crop=crop, key=key, tier=tier, scenario=label, source=src, n_runs=imp["n"],
            impact_2100_pct=imp["mean"], impact_q25=imp["q25"], impact_q75=imp["q75"],
            impact_q5=imp["q5"], impact_q95=imp["q95"],
            current_t_ha=T["current"], yield_2100_t_ha=y_lin,
            pct_of_current_2100=100 * y_lin / T["current"],
            pct_of_current_2100_q25=100 * T["lin2100"] * (1 + imp["q25"] / 100) / T["current"],
            pct_of_current_2100_q75=100 * T["lin2100"] * (1 + imp["q75"] / 100) / T["current"],
            growth_pct_per_yr=100 * ((y_lin / T["current"]) ** (1 / span) - 1),
            gain_kg_ha_per_yr=1000 * (y_lin - T["current"]) / span,
            pct_of_current_2100_compound_trend=100 * y_exp / T["current"],
            growth_pct_per_yr_compound_trend=100 * ((y_exp / T["current"]) ** (1 / span) - 1)))
tab = pd.DataFrame(rows)
tab.round(2).to_csv(OUT / "yield_2100_with_trend.csv", index=False)
pd.DataFrame(trend).T.round(4).to_csv(OUT / "faostat_trend.csv")

# GGCMI: same members with and without CO2 fertilization (paired), to isolate the CO2 effect
pair = []
for crop in CROPS:
    for p_on, p_off, lab in (("gwl25", "gwl25_2015co2", "+2.5 °C"), ("late_ssp585", "late_2015co2", "SSP5-8.5 2089-2098")):
        a, b = ggcmi(crop, p_on, require=[p_off]), ggcmi(crop, p_off, require=[p_on])
        pair.append(dict(crop=crop, scenario=lab, n_runs=a["n"], with_co2=a["mean"], co2_fixed=b["mean"],
                         co2_effect_pp=a["mean"] - b["mean"]))
pair = pd.DataFrame(pair)
pair.round(1).to_csv(OUT / "ggcmi_co2_effect.csv", index=False)

# ---------------- markdown tables ----------------
def f1(x, signed=True):
    return "" if not np.isfinite(x) else (f"{x:+.1f}" if signed else f"{x:.1f}")


md = ["## Reproduction of Hultgren et al. 2025 headline numbers (2098, with adaptation, no CO2)\n",
      "| crop | scenario | paper | reproduced |", "|---|---|---|---|"]
md += [f"| {r.crop} | {r.rcp.upper()} | {r.paper:+.1f} | {r.reproduced:+.1f} |" for r in chk.itertuples()]
md += ["\n## FAOSTAT world yield trend\n",
       "| crop | 2022–24 yield (t/ha) | linear trend 1961–2024 (kg/ha/yr) | as % of current yield | "
       "trend yield 2100 (t/ha) | compound rate 1991–2024 (%/yr) |", "|---|---|---|---|---|---|"]
md += [f"| {c} | {T['current']:.2f} | {1000 * T['slope']:.0f} | {100 * T['slope'] / T['current']:.2f} % | "
       f"{T['lin2100']:.2f} | {100 * T['exp_rate']:.2f} |" for c, T in trend.items()]
for crop in CROPS:
    md += [f"\n## {crop.capitalize()}: yields in 2100 with the trend added back\n",
           "| scenario | climate impact in 2100 (%) [IQR] | yield 2100 (t/ha) | 2100 as % of today | "
           "avg growth 2024–2100 (%/yr) | avg gain (kg/ha/yr) | 2100 as % of today, compound trend |",
           "|---|---|---|---|---|---|---|"]
    for r in tab[tab.crop == crop].itertuples():
        iqr = "" if r.key == "trend" else f" [{r.impact_q25:+.0f} to {r.impact_q75:+.0f}]"
        md.append(f"| {r.scenario} | {f1(r.impact_2100_pct)}{iqr} | {r.yield_2100_t_ha:.2f} | "
                  f"{r.pct_of_current_2100:.0f} % | {r.growth_pct_per_yr:+.2f} | {r.gain_kg_ha_per_yr:+.0f} | "
                  f"{r.pct_of_current_2100_compound_trend:.0f} % |")
md += ["\n## GGCMI: effect of CO2 fertilization (same runs with transient vs 2015 CO2)\n",
       "| crop | scenario | runs | with CO2 | CO2 fixed at 2015 | CO2 effect (pp) |", "|---|---|---|---|---|---|"]
md += [f"| {r.crop} | {r.scenario} | {r.n_runs} | {r.with_co2:+.1f} | {r.co2_fixed:+.1f} | {r.co2_effect_pp:+.1f} |"
       for r in pair.itertuples()]
(OUT / "tables.md").write_text("\n".join(md) + "\n")
print("\n".join(md))

# ---------------- figure 1: climate impacts side by side ----------------
COL = {"Jägermeyr": "#3b6ea8", "Hultgren": "#b5452f", "FAOSTAT 1961-2024": "#555555"}
fig, axs = plt.subplots(1, 2, figsize=(13, 6.2), sharex=True)
order = [k for k, *_ in SCEN if k != "trend"]
for ax, crop in zip(axs, CROPS):
    d = tab[(tab.crop == crop) & (tab.key != "trend")].set_index("key").loc[order]
    yy = np.arange(len(d))[::-1]
    for y, r in zip(yy, d.itertuples()):
        c = COL[r.source]
        ax.plot([r.impact_q5, r.impact_q95], [y, y], color=c, lw=1, alpha=0.5)
        ax.plot([r.impact_q25, r.impact_q75], [y, y], color=c, lw=5, alpha=0.6, solid_capstyle="butt")
        ax.plot(r.impact_2100_pct, y, "o", color=c, mec="k", mew=0.5, ms=6)
    for (k, _, _, _, _), y in zip([s for s in SCEN if s[0] != "trend"], yy):
        if k in ("g25", "g85"):
            ax.axhline(y + 0.5, color="#bbbbbb", lw=0.6)
    ax.axvline(0, color="k", lw=0.7)
    ax.set_yticks(yy, d.scenario, fontsize=8)
    ax.set_title(crop.capitalize(), fontsize=11)
    ax.set_xlabel("Global yield change from climate change in 2100 (%)\n(dot = mean, bar = IQR, line = 5–95 %)")
    ax.grid(axis="x", lw=0.3)
axs[1].tick_params(labelleft=False)
fig.suptitle("Climate impact on global yields at end of century: process-based (GGCMI, blue) vs "
             "empirical with adaptation (Hultgren et al. 2025, red)", fontsize=10)
fig.tight_layout()
fig.savefig(OUT / "fig_impacts_side_by_side.png", dpi=170)

# ---------------- figure 2: yield paths with trend ----------------
fig, axs = plt.subplots(1, 2, figsize=(13, 5.2))
SHOW = [("g27", "GGCMI +2.7 °C (+CO2)"), ("h45", "Hultgren RCP4.5 (adapt.)"),
        ("g85", "GGCMI SSP5-8.5 (+CO2)"), ("h85", "Hultgren RCP8.5 (adapt.)")]
for ax, crop in zip(axs, CROPS):
    T, y = trend[crop], obs[crop]
    ax.plot(y.index, y.values, ".", color="k", ms=4, label="FAOSTAT world yield")
    tt = np.arange(1961, Y_END + 1)
    ax.plot(tt, T["intercept"] + T["slope"] * tt, color="#555555", lw=1.5, label="linear trend 1961–2024 (no climate change)")
    tf = np.arange(T["last_year"], Y_END + 1)
    ax.plot(tf, T["current"] * np.exp(np.log(1 + T["exp_rate"]) * (tf - np.mean(CUR))), "--", color="#999999", lw=1,
            label="compound trend (1991–2024 rate)")
    for i, (k, lab) in enumerate(SHOW):
        r = tab[(tab.crop == crop) & (tab.key == k)].iloc[0]
        c = COL[r.source]
        x = Y_END + 1.5 * (i - 1.5)
        lo = T["lin2100"] * (1 + r.impact_q25 / 100)
        hi = T["lin2100"] * (1 + r.impact_q75 / 100)
        ax.plot([x, x], [lo, hi], color=c, lw=4, alpha=0.5)
        ax.plot(x, r.yield_2100_t_ha, "o" if "+2" in lab or "4.5" in lab else "s", color=c, mec="k", mew=0.5,
                label=f"{lab}: {r.pct_of_current_2100:.0f} % of today")
        if r.source == "Hultgren":  # their annual path times the trend
            hh = H[(H.crop == crop) & (H.rcp == ("rcp45" if "4.5" in lab else "rcp85"))
                   & (H.adapt == "fulladaptcosts") & (H.year >= T["last_year"])]
            ax.plot(hh.year, (T["intercept"] + T["slope"] * hh.year) * (1 + hh["mean"] / 100), color=c, lw=0.8,
                    ls="-" if "4.5" in lab else ":")
    ax.axhline(T["current"], color="k", lw=0.5, ls=":")
    ax.set_xlim(1958, Y_END + 6)
    ax.set_ylim(0, None)
    ax.set_title(f"{crop.capitalize()}: world yield, trend × climate impact", fontsize=10)
    ax.set_ylabel("t/ha")
    ax.legend(fontsize=7, loc="upper left")
fig.tight_layout()
fig.savefig(OUT / "fig_yield_paths_with_trend.png", dpi=170)
