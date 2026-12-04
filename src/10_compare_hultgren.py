"""Side-by-side comparison of Jägermeyr et al. 2021 (GGCMI phase 3, process-based crop models, this repo's replication)
and Hultgren et al. 2025 (empirical, with producer adaptation), with the historical yield trend added back.

Neither study includes future yield growth from breeding / technology: GGCMI holds management and cultivars at 2015
levels; Hultgren et al. project "deviations from a future trend in average yields that is driven by other factors,
including innovation". Here the trend is taken from FAOSTAT world yields and multiplied by each study's climate impact:

    yield_2100 = trend(2100) x (1 + impact_2100 / 100)

Trend (central): ordinary least-squares line through FAOSTAT world yield (production / harvested area), 1961-2024.
A straight line describes the world series well (Grassini et al. 2013, Nat Commun 4:2918); it adds a constant
kg/ha each year, so its percentage growth rate falls over time, as it has historically (fig_trend_choice.png).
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
    cur = y.loc[CUR[0]:CUR[1]].mean()
    trend[crop] = dict(current=cur, slope=sl, intercept=ic, lin2100=ic + sl * Y_END, last_year=int(t[-1]))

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
        rows.append(dict(
            crop=crop, key=key, tier=tier, scenario=label, source=src, n_runs=imp["n"],
            impact_2100_pct=imp["mean"], impact_q25=imp["q25"], impact_q75=imp["q75"],
            impact_q5=imp["q5"], impact_q95=imp["q95"],
            current_t_ha=T["current"], yield_2100_t_ha=y_lin,
            pct_of_current_2100=100 * y_lin / T["current"],
            pct_of_current_2100_q25=100 * T["lin2100"] * (1 + imp["q25"] / 100) / T["current"],
            pct_of_current_2100_q75=100 * T["lin2100"] * (1 + imp["q75"] / 100) / T["current"],
            growth_pct_per_yr=100 * ((y_lin / T["current"]) ** (1 / span) - 1),
            gain_kg_ha_per_yr=1000 * (y_lin - T["current"]) / span))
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
       "trend yield 2100 (t/ha) |", "|---|---|---|---|---|"]
md += [f"| {c} | {T['current']:.2f} | {1000 * T['slope']:.0f} | {100 * T['slope'] / T['current']:.2f} % | "
       f"{T['lin2100']:.2f} |" for c, T in trend.items()]
for crop in CROPS:
    md += [f"\n## {crop.capitalize()}: yields in 2100 with the trend added back\n",
           "| scenario | climate impact in 2100 (%) [IQR] | yield 2100 (t/ha) | 2100 as % of today | "
           "avg growth 2024–2100 (%/yr) | avg gain (kg/ha/yr) |",
           "|---|---|---|---|---|---|"]
    for r in tab[tab.crop == crop].itertuples():
        iqr = "" if r.key == "trend" else f" [{r.impact_q25:+.0f} to {r.impact_q75:+.0f}]"
        md.append(f"| {r.scenario} | {f1(r.impact_2100_pct)}{iqr} | {r.yield_2100_t_ha:.2f} | "
                  f"{r.pct_of_current_2100:.0f} % | {r.growth_pct_per_yr:+.2f} | {r.gain_kg_ha_per_yr:+.0f} |")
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
SHOW = [("g25", "GGCMI +2.5 °C (+CO2)"), ("h45", "Hultgren RCP4.5 (adapt.)"),
        ("g85", "GGCMI SSP5-8.5 (+CO2)"), ("h85", "Hultgren RCP8.5 (adapt.)")]
for ax, crop in zip(axs, CROPS):
    T, y = trend[crop], obs[crop]
    ax.plot(y.index, y.values, ".", color="k", ms=4, label="FAOSTAT world yield")
    tt = np.arange(1961, Y_END + 1)
    ax.plot(tt, T["intercept"] + T["slope"] * tt, color="#555555", lw=1.5, label="linear trend 1961–2024 (no climate change)")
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

# ---------------- figure 3: why a linear trend ----------------
WIN = 15  # years in each rolling trend window
fig, axs = plt.subplots(2, 2, figsize=(12, 7.5), sharex="col")
for j, crop in enumerate(CROPS):
    T, y = trend[crop], obs[crop]
    ax = axs[0, j]
    ax.plot(y.index, y.values, "o", color="k", ms=3, label="FAOSTAT world yield")
    ax.plot(y.index, T["intercept"] + T["slope"] * y.index, color="#555555", lw=1.5,
            label=f"straight line 1961–{T['last_year']}: {1000 * T['slope']:.0f} kg/ha per year")
    ax.set_title(f"{crop.capitalize()}: world yield", fontsize=10)
    ax.set_ylabel("t/ha")
    ax.legend(fontsize=8, loc="upper left")
    roll = []
    for s0 in range(int(y.index[0]), T["last_year"] - WIN + 2):
        w = y.loc[s0:s0 + WIN - 1]
        b = np.polyfit(w.index.values.astype(float), w.values, 1)[0]
        roll.append((s0 + (WIN - 1) / 2, 1000 * b, 100 * b / w.mean()))
    roll = np.array(roll)
    ax = axs[1, j]
    ax.plot(roll[:, 0], roll[:, 1], color="#333333", lw=1.8, label="gain in kg/ha per year (left axis)")
    ax.axhline(1000 * T["slope"], color="#333333", lw=0.8, ls=":")
    ax.set_ylim(0, None)
    ax.set_ylabel("kg/ha per year")
    ax2 = ax.twinx()
    ax2.plot(roll[:, 0], roll[:, 2], color="#2a8c55", lw=1.8, label="gain in % of that period's yield (right axis)")
    ax2.set_ylim(0, None)
    ax2.set_ylabel("% per year", color="#2a8c55")
    ax2.tick_params(axis="y", colors="#2a8c55")
    ax.set_title(f"Growth over rolling {WIN}-year windows (plotted at window centre)", fontsize=9)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="lower left")
fig.suptitle("Yields have grown by a roughly constant amount per year, so the growth rate in % keeps falling",
             fontsize=11)
fig.tight_layout()
fig.savefig(OUT / "fig_trend_choice.png", dpi=170)

# ---------------- figure 4: impacts through time ----------------
SMOOTH = 11  # centred running mean, years
fig, axs = plt.subplots(1, 2, figsize=(13, 5.2), sharey=False)
for ax, crop in zip(axs, CROPS):
    ts = pd.read_csv(DATA / "processed" / f"{crop}_global_ts.csv")
    ts = ts[ts.model.isin(PAPER_MODELS)]
    base = ts[(ts.scenario == "historical") & ts.year.between(1983, 2013)].groupby(["model", "gcm"]).prod_Mt.mean()
    for scen, lab, col, ls in (("ssp585", "GGCMI SSP5-8.5, with CO₂", "#3b6ea8", "-"),
                               ("ssp585-2015co2", "GGCMI SSP5-8.5, CO₂ fixed at 2015", "#3b6ea8", "--"),
                               ("ssp126", "GGCMI SSP1-2.6, with CO₂", "#8fb3dc", "-")):
        d = ts[ts.scenario == scen].pivot_table(index="year", columns=["model", "gcm"], values="prod_Mt")
        imp = 100 * (d / base.reindex(d.columns).values - 1)
        imp = imp.loc[imp.notna().all(axis=1)].rolling(SMOOTH, center=True).mean().dropna(how="all")
        ax.plot(imp.index, imp.mean(axis=1), color=col, ls=ls, lw=2, label=lab)
        if scen == "ssp585":
            ax.fill_between(imp.index, imp.quantile(0.25, axis=1), imp.quantile(0.75, axis=1), color=col, alpha=0.15)
    for rcp, adapt, lab, col, ls in (("rcp85", "fulladaptcosts", "Hultgren RCP8.5, with adaptation", "#b5452f", "-"),
                                     ("rcp85", "noadapt", "Hultgren RCP8.5, no adaptation", "#b5452f", "--"),
                                     ("rcp45", "fulladaptcosts", "Hultgren RCP4.5, with adaptation", "#e09a7f", "-")):
        h = H[(H.crop == crop) & (H.rcp == rcp) & (H.adapt == adapt) & (H.year >= 2015)].set_index("year")
        hs = h[["mean", "q25", "q75"]].rolling(SMOOTH, center=True).mean().dropna()
        ax.plot(hs.index, hs["mean"], color=col, ls=ls, lw=2, label=lab)
        if (rcp, adapt) == ("rcp85", "fulladaptcosts"):
            ax.fill_between(hs.index, hs.q25, hs.q75, color=col, alpha=0.15)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xlim(2015, 2100)
    ax.set_title(crop.capitalize(), fontsize=11)
    ax.set_ylabel(f"Global yield change from climate (%)\n{SMOOTH}-year running mean")
    ax.grid(lw=0.3)
axs[0].legend(fontsize=8, loc="lower left")
fig.suptitle("Climate impact through the century (bands: interquartile range across runs, for the solid dark lines)",
             fontsize=10)
fig.tight_layout()
fig.savefig(OUT / "fig_impacts_over_time.png", dpi=170)

# ---------------- figure 5: impact against global warming ----------------
# Warming of each GCM in 2089-2098 under SSP5-8.5, estimated by a straight line through the mid-years of its
# 2.0 / 2.5 / 3.0 / 4.0 C windows (Hauser et al.), extrapolated to 2093.5.
import yaml  # noqa: E402

GCM_CMIP = {"gfdl-esm4": ("GFDL-ESM4", "r1i1p1f1"), "ipsl-cm6a-lr": ("IPSL-CM6A-LR", "r1i1p1f1"),
            "mpi-esm1-2-hr": ("MPI-ESM1-2-HR", "r1i1p1f1"), "mri-esm2-0": ("MRI-ESM2-0", "r1i1p1f1"),
            "ukesm1-0-ll": ("UKESM1-0-LL", "r1i1p1f2")}
gw = yaml.safe_load(open(DATA / "gwl" / "cmip6_warming_levels_all_ens_1850_1900.yml"))
late_warm = {}
for g, (m, ens) in GCM_CMIP.items():
    pts = [(float(k.split("_")[-1]) / 10, (e["start_year"] + e["end_year"]) / 2)
           for k in ("warming_level_20", "warming_level_25", "warming_level_30", "warming_level_40")
           for e in gw[k] if e["model"] == m and e["ensemble"] == ens and e["exp"] == "ssp585"]
    lv, yr = np.array(pts).T
    a, b = np.polyfit(yr, lv, 1)
    late_warm[g] = a * 2093.5 + b
gp_all = {c: pd.read_csv(DATA / "processed" / f"{c}_global_paper.csv") for c in CROPS}
x85 = np.mean(list(late_warm.values()))
pd.Series(late_warm, name="approx_warming_2089_2098_C").round(2).to_csv(OUT / "ggcmi_gcm_warming_2089_2098.csv")

fig, axs = plt.subplots(1, 2, figsize=(13, 5.4))
for ax, crop in zip(axs, CROPS):
    for sfx, lab, mk, fc in (("", "GGCMI, with CO₂", "o", "#3b6ea8"), ("_2015co2", "GGCMI, CO₂ fixed at 2015", "o", "white")):
        pers = [f"gwl20{sfx}", f"gwl25{sfx}", f"gwl30{sfx}", "late_ssp585" if not sfx else "late_2015co2"]
        st = [ggcmi(crop, p, require=["late_2015co2"]) for p in pers]
        xs = [2.0, 2.5, 3.0, x85]
        ax.plot(xs, [s["mean"] for s in st], color="#3b6ea8", lw=1.2, ls="-" if not sfx else "--")
        for xv, s in zip(xs, st):
            ax.plot([xv, xv], [s["q25"], s["q75"]], color="#3b6ea8", lw=4, alpha=0.3)
        ax.plot(xs, [s["mean"] for s in st], mk, mfc=fc, mec="#3b6ea8", mew=1.5, ms=7, label=lab, ls="none")
    for adapt, co2, lab, fc, ls in (("fulladaptcosts", False, "Hultgren, with adaptation", "#b5452f", "-"),
                                    ("noadapt", False, "Hultgren, no adaptation", "white", "--"),
                                    ("fulladaptcosts", True, "Hultgren, with adaptation + their CO₂ adj.", "#f0c0b0", ":")):
        st = [hrow(crop, r, adapt, co2=co2) for r in ("rcp45", "rcp85")]
        xs = [2.5, 4.9]
        ax.plot(xs, [s["mean"] for s in st], color="#b5452f", lw=1.2, ls=ls)
        for xv, s in zip(xs, st):
            ax.plot([xv + 0.06, xv + 0.06], [s["q25"], s["q75"]], color="#b5452f", lw=4, alpha=0.25)
        ax.plot(xs, [s["mean"] for s in st], "s", mfc=fc, mec="#b5452f", mew=1.5, ms=7, label=lab, ls="none")
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xlabel("Global warming above 1850–1900 (°C)")
    ax.set_ylabel("Global yield change from climate (%)")
    ax.set_title(crop.capitalize(), fontsize=11)
    ax.grid(lw=0.3)
axs[0].legend(fontsize=8, loc="lower left")
fig.suptitle(f"Yield impact against warming. GGCMI: +2.0/2.5/3.0 °C windows and SSP5-8.5 2089–2098 "
             f"(≈{x85:.1f} °C, mean over its 5 GCMs); Hultgren: 2098 (RCP4.5 ≈2.5 °C, RCP8.5 ≈4.9 °C). "
             f"Bars: IQR", fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "fig_warming_response.png", dpi=170)

# ---------------- figure 6: what CO2 and adaptation each add ----------------
fig, axs = plt.subplots(1, 2, figsize=(14, 5.2))
ROWS = [("Moderate (≈ +2.5 °C)", "gwl25", "rcp45"), ("Extreme (SSP5-8.5 / RCP8.5)", "late", "rcp85")]
for ax, crop in zip(axs, CROPS):
    ylab, ypos = [], []
    for i, (tier, gper, rcp) in enumerate(ROWS):
        yg, yh = 3 * (1 - i) + 1.6, 3 * (1 - i) + 0.8
        on = ggcmi(crop, gper if gper != "late" else "late_ssp585", require=[f"{gper}_2015co2" if gper != "late" else "late_2015co2"])
        off = ggcmi(crop, f"{gper}_2015co2" if gper != "late" else "late_2015co2")
        ax.plot(off["mean"], yg, "o", mfc="white", mec="#3b6ea8", mew=1.5, ms=8)
        ax.annotate("", (on["mean"], yg), (off["mean"], yg),
                    arrowprops=dict(arrowstyle="-|>", color="#3b6ea8", lw=2, shrinkA=5, shrinkB=0))
        ax.text((on["mean"] + off["mean"]) / 2, yg + 0.18, f"+CO₂: {on['mean'] - off['mean']:+.0f} pp",
                ha="center", fontsize=8, color="#3b6ea8")
        na, fa, fc = (hrow(crop, rcp, a, co2=c)["mean"] for a, c in
                      (("noadapt", False), ("fulladaptcosts", False), ("fulladaptcosts", True)))
        ax.plot(na, yh, "s", mfc="white", mec="#b5452f", mew=1.5, ms=8)
        ax.annotate("", (fa, yh), (na, yh), arrowprops=dict(arrowstyle="-|>", color="#b5452f", lw=2, shrinkA=5, shrinkB=0))
        ax.text((na + fa) / 2, yh - 0.38, f"+adaptation: {fa - na:+.0f} pp", ha="center", fontsize=8, color="#b5452f")
        ax.annotate("", (fc, yh), (fa, yh), arrowprops=dict(arrowstyle="-|>", color="#e09a7f", lw=1.5, ls=":",
                                                            shrinkA=0, shrinkB=0))
        ax.text(fc, yh + 0.18, f"+their CO₂ adj.: {fc - fa:+.0f}", ha="center", fontsize=7, color="#c07050")
        ylab += [f"GGCMI\n{tier}", f"Hultgren\n{tier}"]
        ypos += [yg, yh]
        xs_all = xs_all + [on["mean"], off["mean"], na, fa, fc] if i else [on["mean"], off["mean"], na, fa, fc]
    ax.set_xlim(min(xs_all) - 6, max(max(xs_all), 0) + 6)
    ax.axvline(0, color="k", lw=0.6)
    ax.set_yticks(ypos, ylab, fontsize=8)
    ax.set_ylim(-0.2, 5.1)
    ax.set_title(crop.capitalize(), fontsize=11)
    ax.set_xlabel("Global yield change from climate (%)\nopen marker = climate alone (no CO₂ effect, no adaptation)")
    ax.grid(axis="x", lw=0.3)
fig.suptitle("Same starting point, different add-ons: GGCMI adds CO₂ fertilization, Hultgren adds adaptation",
             fontsize=10)
fig.tight_layout()
fig.savefig(OUT / "fig_decomposition.png", dpi=170)

# ---------------- figure 7: how much of the trend gain is left in 2100 ----------------
KEEP = [("trend", "No climate change (trend only)"),
        ("g25", "Moderate: GGCMI +2.5 °C"), ("h45", "Moderate: Hultgren RCP4.5"),
        ("g85", "Extreme: GGCMI SSP5-8.5"), ("h85", "Extreme: Hultgren RCP8.5"),
        ("h85n", "Extreme: Hultgren RCP8.5, no adaptation")]
fig, axs = plt.subplots(1, 2, figsize=(15, 4.8), sharey=True)
for ax, crop in zip(axs, CROPS):
    d = tab[tab.crop == crop].set_index("key")
    full = d.loc["trend", "pct_of_current_2100"]
    yy = np.arange(len(KEEP))[::-1]
    for y, (k, lab) in zip(yy, KEEP):
        r = d.loc[k]
        c = COL[r.source]
        ax.barh(y, r.pct_of_current_2100 - 100, left=100, color=c, alpha=0.75, height=0.6)
        ax.plot([r.pct_of_current_2100_q25, r.pct_of_current_2100_q75], [y, y], color="k", lw=1)
        kept = (r.pct_of_current_2100 - 100) / (full - 100)
        txt = f"{r.pct_of_current_2100:.0f} %" + ("" if k == "trend" else
                                                  f"  (keeps {100 * kept:.0f} % of the trend gain)" if kept >= 0 else
                                                  "  (below today)")
        ax.text(max(r.pct_of_current_2100, r.pct_of_current_2100_q75) + 3, y, txt, va="center", fontsize=8)
    ax.axvline(100, color="k", lw=0.8)
    ax.axvline(full, color="#555555", lw=0.8, ls=":")
    ax.set_yticks(yy, [lab for _, lab in KEEP], fontsize=8)
    ax.set_xlim(60, 330)
    ax.set_title(f"{crop.capitalize()} (today {trend[crop]['current']:.2f} t/ha)", fontsize=11)
fig.suptitle("Yield in 2100 with the 1961–2024 trend continued, after each study's climate impact", fontsize=10)
fig.supxlabel("World yield in 2100 as % of today (bars start at today = 100 %; black line = IQR across runs; "
              "dotted = trend only)", fontsize=9)
fig.tight_layout()
fig.savefig(OUT / "fig_gain_retained.png", dpi=170)
print("late-century GCM warming (approx):", {k: round(v, 2) for k, v in late_warm.items()}, round(x85, 2))
