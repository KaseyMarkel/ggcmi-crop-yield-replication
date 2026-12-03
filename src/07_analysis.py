"""Replication of Jagermeyr et al. 2021 Fig. 3 (one crop) + alternatives. usage: 07_analysis.py <crop>
Reads data/processed/<crop>_periods.nc; writes out/<crop>/.

Definitions (following Jägermeyr et al. 2021 Methods; see README)
  per member (crop model x GCM), per cell: production ratio r = sum_k A_k Yref_k (Y_k,per / Y_k,base) / sum_k A_k Yref_k
      over crop systems k (irrigated/rainfed; winter/spring wheat), A_k MIRCA2000, Yref_k SPAM2005 observed yields;
      cells with < 10 ha masked.  relative change = 100 (r - 1).
  ensemble map   = median over crop model x GCM members; hatching = < 70% of members agree with its sign
  global change  = per member: sum_cells,k A_k Yref_k Y_per/Y_base / sum A_k Yref_k - 1 (05_process.py);
                   headline = MEAN over members (as in the paper's Fig. 1), with median and IQR.
  secondary      = earlier method: per member sum(A * Y_model,per) / sum(A * Y_model,base) - 1 (model yields as
                   weights), median over members -> column global_median_modelyield_pct in summary_table_long.csv
"""
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr

from config import DATA, ROOT, get_crop

CROP, CFG = get_crop()
OUT = ROOT / "out" / CROP
CNAME = CROP.capitalize()
PAPER = CFG["paper"]
PAPER_MODELS = ["acea", "crover", "cygma1p74", "dssat-pythia", "epic-iiasa", "isam", "ldndc", "lpjml",
                "pdssat", "pepic", "promet", "simplace-lintul5"]
HOT_GCMS = ["ukesm1-0-ll", "ipsl-cm6a-lr"]

ds = xr.open_dataset(DATA / "processed" / f"{CROP}_periods.nc")
Y = ds["yield"]
A = xr.open_dataset(DATA / "areas" / f"{CROP}_areas.nc").A_total.values
MASK = A >= 10
lat, lon = ds.lat.values, ds.lon.values
weights = pd.read_csv(OUT / "faostat_model_weights.csv", index_col=0)

# ---------- observed production grid (SPAM2005 yields x MIRCA area), country ids ----------
_ar = xr.open_dataset(DATA / "areas" / f"{CROP}_areas.nc")
_ry = xr.open_dataset(DATA / "areas" / f"{CROP}_refyield.nc")
PROD = sum(np.nan_to_num(_ar[v].values * _ry["Yref_" + v.split("_")[-1]].values)
           for v in _ar.data_vars if v.startswith("A_") and v != "A_total")
PROD = np.where(MASK, PROD, 0.0)  # t (fresh), circa 2005 yields on MIRCA2000 area
cm = xr.open_dataset(DATA / "geo" / "countrymasks-fractional_30arcmin.nc")
cid = np.full(A.shape, "", dtype=object)
best = np.zeros_like(A)
for v in [v for v in cm.data_vars if v.startswith("m_") and v != "m_world"]:
    f = np.nan_to_num(cm[v].values)
    upd = f > best
    cid[upd] = v[2:]
    best = np.where(upd, f, best)
R = ds["ratio_paper"]
GPALL = pd.read_csv(DATA / "processed" / f"{CROP}_global_paper.csv").set_index(["model", "gcm", "period"])
GP = GPALL.global_pct


# ---------- helpers ----------
def members(models=PAPER_MODELS, gcms=None):
    gcms = gcms or list(ds.gcm.values)
    out = []
    for m in models:
        for g in gcms:
            if np.isfinite(Y.sel(model=m, gcm=g, period="base").values).any():
                out.append((m, g))
    return out


GWL27_FRAC = (2.7 - 2.5) / (3.0 - 2.5)  # +2.7 C interpolated between the +2.5 and +3.0 C windows


def stack(mem, period):
    b = np.stack([Y.sel(model=m, gcm=g, period="base").values for m, g in mem])
    if period == "gwl27":
        p25 = np.stack([Y.sel(model=m, gcm=g, period="gwl25").values for m, g in mem])
        p30 = np.stack([Y.sel(model=m, gcm=g, period="gwl30").values for m, g in mem])
        return b, (1 - GWL27_FRAC) * p25 + GWL27_FRAC * p30
    p = np.stack([Y.sel(model=m, gcm=g, period=period).values for m, g in mem])
    return b, p


def stack_ratio(mem, period):
    if period == "gwl27":
        r25 = np.stack([R.sel(model=m, gcm=g, period="gwl25").values for m, g in mem])
        r30 = np.stack([R.sel(model=m, gcm=g, period="gwl30").values for m, g in mem])
        return (1 - GWL27_FRAC) * r25 + GWL27_FRAC * r30
    return np.stack([R.sel(model=m, gcm=g, period=period).values for m, g in mem])


def global_paper(mem, period):
    if period == "gwl27":  # global ratio is linear in period yields -> linear interpolation
        return np.array([(1 - GWL27_FRAC) * GP[(m, g, "gwl25")] + GWL27_FRAC * GP[(m, g, "gwl30")] for m, g in mem])
    return np.array([GP[(m, g, period)] for m, g in mem])


def rel_change(b, p):
    with np.errstate(divide="ignore", invalid="ignore"):
        rc = 100 * (p / b - 1)
    rc[(b <= 0) | ~np.isfinite(b) | ~np.isfinite(p)] = np.nan
    rc[:, ~MASK] = np.nan
    return rc


def global_change(b, p, cellmask=None):
    cm_ = MASK if cellmask is None else (MASK & cellmask)
    out = []
    for bi, pi in zip(b, p):
        ok = cm_ & np.isfinite(bi) & np.isfinite(pi)
        out.append(100 * ((A[ok] * pi[ok]).sum() / (A[ok] * bi[ok]).sum() - 1))
    return np.array(out)


def wquantile(x, w, q=0.5, axis=0):
    """Weighted quantile along axis 0, NaN-aware. x: (n, ...), w: (n,)."""
    x = np.asarray(x, float)
    w = np.broadcast_to(np.asarray(w, float).reshape((-1,) + (1,) * (x.ndim - 1)), x.shape).copy()
    w[~np.isfinite(x)] = 0
    xs = np.where(np.isfinite(x), x, np.inf)
    idx = np.argsort(xs, axis=0)
    xs = np.take_along_axis(xs, idx, 0)
    ws = np.take_along_axis(w, idx, 0)
    cw = np.cumsum(ws, 0)
    tot = cw[-1]
    k = (cw < q * tot[None]).sum(0)
    k = np.minimum(k, x.shape[0] - 1)
    res = np.take_along_axis(xs, k[None], 0)[0]
    return np.where(tot > 0, res, np.nan)


def summarize(name, mem, period, w=None):
    b, p = stack(mem, period)
    g_my = global_change(b, p)
    rc = 100 * (stack_ratio(mem, period) - 1)
    rc[:, ~MASK] = np.nan
    g = global_paper(mem, period)
    ww = np.ones(len(mem)) if w is None else np.asarray(w, float)
    if w is None:
        med_map = np.nanmedian(rc, axis=0)
    else:
        med_map = wquantile(rc, w)
    gmean = np.average(g, weights=ww)
    gmed, q25, q75 = (wquantile(g[:, None], ww, q)[0] for q in (0.5, 0.25, 0.75))
    gmy = wquantile(g_my[:, None], ww, 0.5)[0]
    agree = (np.sign(rc) == np.sign(med_map)[None]).sum(0) / np.isfinite(rc).sum(0)
    okm = MASK & np.isfinite(med_map)
    prodw = (PROD[okm] * med_map[okm]).sum() / PROD[okm].sum()
    row = dict(variant=name, period=period, n_members=len(mem),
               n_cropmodels=len({m for m, _ in mem}), n_gcms=len({g_ for _, g_ in mem}),
               global_mean_pct=gmean, global_median_pct=gmed, global_q25=q25, global_q75=q75,
               global_median_modelyield_pct=gmy,
               prodweighted_mean_of_median_map_pct=prodw,
               area_frac_median_below_m50=(A[okm] * (med_map[okm] < -50)).sum() / A[okm].sum(),
               prod_frac_median_below_m50=(PROD[okm] * (med_map[okm] < -50)).sum() / PROD[okm].sum())
    return row, med_map, agree, rc, g


# ---------- mapping ----------
LEVELS = [-50, -40, -30, -20, -10, -5, 5, 10, 20, 30, 40, 50]
CMAP = mpl.colormaps["RdBu"].resampled(len(LEVELS) + 1)
NORM = mpl.colors.BoundaryNorm(LEVELS, CMAP.N, extend="both")


def draw(ax, field, title, agree=None, cmap=CMAP, norm=NORM):
    ax.set_global()
    ax.set_extent([-180, 180, -60, 75], ccrs.PlateCarree())
    ax.add_feature(cfeature.LAND, facecolor="#e6e6e6", zorder=0)
    ax.add_feature(cfeature.COASTLINE, linewidth=0.3, zorder=3)
    f = np.where(MASK, field, np.nan)
    im = ax.pcolormesh(lon, lat, f, cmap=cmap, norm=norm, transform=ccrs.PlateCarree(), zorder=1,
                       rasterized=True)
    if agree is not None:
        h = np.where(MASK & (agree < 0.7), 1.0, np.nan)
        ax.contourf(lon, lat, h, levels=[0.5, 1.5], hatches=["////"], colors="none",
                    transform=ccrs.PlateCarree(), zorder=2)
    ax.set_title(title, fontsize=9)
    return im


def paper_txt(key):
    return f"   [paper: {PAPER[key]:+g}%]" if key in PAPER else ""


def fmt(r):
    return f"mean {r['global_mean_pct']:+.1f}% (IQR {r['global_q25']:+.0f}…{r['global_q75']:+.0f})"


rows = []
M12 = members()
r585, map585, ag585, rc585, g585 = summarize("replication (12 crop models x 5 GCMs)", M12, "end_ssp585")
r126, map126, ag126, rc126, g126 = summarize("replication (12 crop models x 5 GCMs)", M12, "end_ssp126")
rows += [r585, r126]

# Fig 1: replication
fig, axs = plt.subplots(2, 1, figsize=(9, 9.5), subplot_kw=dict(projection=ccrs.Robinson()))
im = draw(axs[0], map585, f"{CNAME}, SSP5-8.5, 2069–2099 vs 1983–2013 — median of {len(M12)} members\n"
          f"global (SPAM-weighted): {fmt(r585)}{paper_txt('end_ssp585')}", ag585)
draw(axs[1], map126, f"{CNAME}, SSP1-2.6 — global: {fmt(r126)}{paper_txt('end_ssp126')}", ag126)
cb = fig.colorbar(im, ax=axs, orientation="horizontal", fraction=0.04, pad=0.04, ticks=LEVELS)
cb.set_label("Relative yield change (%)")
fig.text(0.5, 0.01, "Hatched: <70% of members agree on sign. Grey: <10 ha (MIRCA2000). "
         "Systems weighted by SPAM2005 yield x MIRCA2000 area.", ha="center", fontsize=7)
fig.savefig(OUT / f"fig1_replication_{CROP}.png", dpi=200, bbox_inches="tight")
plt.close(fig)

# ---------- alternatives: every variant x every scenario column ----------
COLUMNS = {  # period key -> column label
    "end_ssp126": "SSP1-2.6, 2069-2099",
    "end_ssp585": "SSP5-8.5, 2069-2099",
    "gwl20": "+2.0 C (central ~2050)",
    "gwl27": "+2.7 C (central ~2100, current policies)",
    "gwl30": "+3.0 C",
}
Mcool = members(gcms=[g for g in ds.gcm.values if g not in HOT_GCMS])
VARIANTS = [
    ("replication (12 crop models x 5 GCMs)", M12, None),
    ("drop UKESM1-0-LL & IPSL-CM6A-LR", Mcool, None),
    ("FAOSTAT-weighted: interannual r", M12, "w_r"),
    ("FAOSTAT-weighted: yield level", M12, "w_level"),
    ("+ LPJ-GUESS (13 crop models; post-paper)", members(models=PAPER_MODELS + ["lpj-guess"]), None),
    ("drop ACEA (balanced 11 x 5)", members(models=[m for m in PAPER_MODELS if m != "acea"]), None),
]
rows, alts = [], {}
for vname, mem, wcol in VARIANTS:
    w = None if wcol is None else np.array([weights.loc[m, wcol] for m, _ in mem])
    for per in COLUMNS:
        if (vname, per) == (VARIANTS[0][0], "end_ssp585"):
            r, mp, ag = r585, map585, ag585
        elif (vname, per) == (VARIANTS[0][0], "end_ssp126"):
            r, mp, ag = r126, map126, ag126
        else:
            r, mp, ag, _, _ = summarize(vname, mem, per, w=w)
        r["column"] = COLUMNS[per]
        rows.append(r)
        alts[(vname, per)] = (r, mp, ag)
alts[("drop_hot", "end_ssp585")] = alts[(VARIANTS[1][0], "end_ssp585")]
alts[("gwl20", "gwl20")] = alts[(VARIANTS[0][0], "gwl20")]
alts[("gwl30", "gwl30")] = alts[(VARIANTS[0][0], "gwl30")]
alts[("w_r", "end_ssp585")] = alts[(VARIANTS[2][0], "end_ssp585")]
alts[("w_level", "end_ssp585")] = alts[(VARIANTS[3][0], "end_ssp585")]

# Fig 6: central-estimate maps
fig, axs = plt.subplots(2, 1, figsize=(9, 9.5), subplot_kw=dict(projection=ccrs.Robinson()))
for ax, per, t in ((axs[0], "gwl20", "Central ~2050: +2.0 °C"),
                   (axs[1], "gwl27", "Central ~2100 under current policies: +2.7 °C")):
    r, mp, ag = alts[(VARIANTS[0][0], per)]
    im = draw(ax, mp, f"{CNAME}, {t} (vs 1983–2013), median of {r['n_members']} members\nglobal: {fmt(r)}", ag)
cb = fig.colorbar(im, ax=axs, orientation="horizontal", fraction=0.04, pad=0.04, ticks=LEVELS)
cb.set_label("Relative yield change (%)")
fig.text(0.5, 0.01, "Warming-level windows: 20-yr periods when each GCM's SSP5-8.5 run reaches the given warming "
         "above 1850–1900; +2.7 °C interpolated between +2.5 and +3.0 °C windows.", ha="center", fontsize=7)
fig.savefig(OUT / f"fig6_central_estimates_{CROP}.png", dpi=200, bbox_inches="tight")
plt.close(fig)

# Fig 2: alternative maps
panels = [("Replication, SSP5-8.5 end-century", r585, map585, ag585),
          ("Drop UKESM & IPSL, SSP5-8.5", *alts[("drop_hot", "end_ssp585")]),
          ("+2 °C global warming", *alts[("gwl20", "gwl20")]),
          ("+3 °C global warming", *alts[("gwl30", "gwl30")]),
          ("FAOSTAT-skill weighted (r), SSP5-8.5", *alts[("w_r", "end_ssp585")]),
          ("FAOSTAT-level weighted, SSP5-8.5", *alts[("w_level", "end_ssp585")])]
fig, axs = plt.subplots(3, 2, figsize=(13, 10.5), subplot_kw=dict(projection=ccrs.Robinson()))
for ax, (t, r, mp, ag) in zip(axs.flat, panels):
    im = draw(ax, mp, f"{t}\nglobal: {fmt(r)}", ag)
cb = fig.colorbar(im, ax=axs, orientation="horizontal", fraction=0.03, pad=0.03, ticks=LEVELS)
cb.set_label(f"Median relative {CROP} yield change (%) vs 1983–2013")
fig.savefig(OUT / f"fig2_alternatives_{CROP}.png", dpi=170, bbox_inches="tight")
plt.close(fig)

# Fig 3: production-weighted views
share = PROD / PROD.sum()
dprod = PROD * map585 / 100 / 1e3  # kt change per cell (median change x baseline production)
fig, axs = plt.subplots(2, 1, figsize=(9, 9.5), subplot_kw=dict(projection=ccrs.Robinson()))
rgba = CMAP(NORM(np.where(MASK, map585, np.nan)))
alpha = np.clip(np.sqrt(share / np.nanpercentile(share[MASK], 99)), 0.05, 1)
rgba[..., 3] = np.where(MASK & np.isfinite(map585), alpha, 0)
ax = axs[0]
ax.set_extent([-180, 180, -60, 75], ccrs.PlateCarree())
ax.add_feature(cfeature.LAND, facecolor="#f2f2f2", zorder=0)
ax.add_feature(cfeature.COASTLINE, linewidth=0.3, zorder=3)
ax.imshow(rgba, origin="upper", extent=[-180, 180, -90, 90], transform=ccrs.PlateCarree(), zorder=1)
ax.set_title("SSP5-8.5 median change, opacity ∝ √(share of baseline production)\n"
             f"production-weighted mean of median map: {r585['prodweighted_mean_of_median_map_pct']:+.1f}%; "
             f"{r585['prod_frac_median_below_m50']:.1%} of production in cells < −50%", fontsize=9)
vmax = np.nanpercentile(np.abs(dprod[MASK]), 99)
dn = mpl.colors.SymLogNorm(linthresh=vmax / 50, vmin=-vmax, vmax=vmax)
im2 = draw(axs[1], dprod, "Contribution to global production change (kt per 0.5° cell, median change × SPAM-based production)",
           cmap=mpl.colormaps["RdBu"], norm=dn)
fig.colorbar(im2, ax=axs[1], orientation="horizontal", fraction=0.05, pad=0.04, label="kt / cell")
fig.colorbar(mpl.cm.ScalarMappable(norm=NORM, cmap=CMAP), ax=axs[0], orientation="horizontal",
             fraction=0.05, pad=0.04, ticks=LEVELS, label="%")
fig.savefig(OUT / f"fig3_production_weighted_{CROP}.png", dpi=200, bbox_inches="tight")
plt.close(fig)

# ---------- crash cells: who drives the median below -50%? ----------
crash = MASK & (map585 < -50)
cms = [m for m, _ in M12]
gcs = [g for _, g in M12]
iy, ix = np.where(crash)
tab = pd.DataFrame({"lat": lat[iy], "lon": lon[ix], "country": cid[iy, ix], "area_ha": A[iy, ix],
                    "prod_t": PROD[iy, ix], "median_pct": map585[iy, ix],
                    "n_members_below_m50": (rc585[:, iy, ix] < -50).sum(0),
                    "n_members": np.isfinite(rc585[:, iy, ix]).sum(0)})
for k, (m, g) in enumerate(M12):
    tab[f"{m}|{g}"] = rc585[k, iy, ix]
tab.sort_values("prod_t", ascending=False).to_csv(OUT / "crash_cells_member_values.csv", index=False,
                                                    float_format="%.1f")

# per crop model: share of crash cells (area-weighted) where its GCM-median is below -50%
cm_med = {}
for m in PAPER_MODELS:
    idx = [k for k, mm in enumerate(cms) if mm == m]
    cm_med[m] = np.nanmedian(rc585[idx][:, crash], axis=0)
crash_model = pd.DataFrame({m: dict(
    frac_crash_area_below_m50=np.nansum(A[crash] * (v < -50)) / A[crash].sum(),
    frac_crash_area_positive=np.nansum(A[crash] * (v > 0)) / A[crash].sum(),
    median_change_in_crash_cells=np.nanmedian(v)) for m, v in cm_med.items()}).T
# member-level aggregate change over crash cells (fixed area)
rat585 = stack_ratio(M12, "end_ssp585")
gcrash = np.array([100 * (np.nansum(PROD[crash] * ri[crash]) / PROD[crash][np.isfinite(ri[crash])].sum() - 1)
                   for ri in rat585])
mat = pd.DataFrame({"model": cms, "gcm": gcs, "agg": gcrash}).pivot(index="model", columns="gcm", values="agg")
# leave-one-crop-model-out: fraction of crash cells whose median stays below -50
loo = {}
for m in PAPER_MODELS:
    keep = [k for k, mm in enumerate(cms) if mm != m]
    med = np.nanmedian(rc585[keep][:, crash], axis=0)
    loo[m] = (A[crash] * (med < -50)).sum() / A[crash].sum()
crash_model["crash_area_still_below_m50_if_dropped"] = pd.Series(loo)
# drop the k most pessimistic crop models (by aggregate over crash cells)
order = mat.median(axis=1).sort_values().index.tolist()
dropk = {}
for k in range(0, 6):
    keep = [i for i, mm in enumerate(cms) if mm not in order[:k]]
    med = np.nanmedian(rc585[keep][:, crash], axis=0)
    dropk[k] = dict(dropped=",".join(order[:k]),
                    crash_area_still_below_m50=(A[crash] * (med < -50)).sum() / A[crash].sum(),
                    median_of_cellmedians=np.nanmedian(med))
dropk = pd.DataFrame(dropk).T
crash_model.to_csv(OUT / "crash_cells_by_cropmodel.csv", float_format="%.3f")
mat.to_csv(OUT / "crash_cells_member_aggregate.csv", float_format="%.1f")
dropk.to_csv(OUT / "crash_cells_drop_k_most_pessimistic.csv")

fig = plt.figure(figsize=(14, 9))
ax0 = fig.add_subplot(2, 2, 1, projection=ccrs.Robinson())
nb = np.where(crash, (rc585 < -50).sum(0) / np.isfinite(rc585).sum(0), np.nan)
im = draw(ax0, nb, f"Cells with median < −50% (n={crash.sum()}, {A[crash].sum()/1e6:.1f} Mha, "
          f"{PROD[crash].sum()/PROD.sum():.1%} of prod.)\ncolour = fraction of members < −50%",
          cmap=mpl.colormaps["viridis"], norm=mpl.colors.Normalize(0.5, 1))
fig.colorbar(im, ax=ax0, orientation="horizontal", fraction=0.05, pad=0.04)
ax1 = fig.add_subplot(2, 2, 2)
pal = dict(zip(sorted(set(gcs)), mpl.colormaps["tab10"].colors))
for i, m in enumerate(order):
    for g in mat.columns:
        v = mat.loc[m, g]
        if np.isfinite(v):
            ax1.scatter(v, i + (sorted(mat.columns).index(g) - 2) * 0.08, color=pal[g], s=22,
                        label=g if i == 0 else None)
ax1.axvline(-50, color="k", lw=0.6, ls="--")
ax1.set_yticks(range(len(order)), order)
ax1.set_xlabel("Aggregate change over crash cells (%), each dot = crop model × GCM")
ax1.legend(fontsize=7, loc="lower right")
ax2 = fig.add_subplot(2, 2, 3)
im = ax2.imshow(mat.loc[order].values, cmap=CMAP, norm=NORM, aspect="auto")
ax2.set_yticks(range(len(order)), order)
ax2.set_xticks(range(len(mat.columns)), mat.columns, rotation=30, fontsize=8)
for (i, j), v in np.ndenumerate(mat.loc[order].values):
    if np.isfinite(v):
        ax2.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7)
ax2.set_title("Aggregate % change over crash cells", fontsize=9)
ax3 = fig.add_subplot(2, 2, 4)
ax3.plot(dropk.index.astype(int), dropk.crash_area_still_below_m50.astype(float) * 100, "o-")
for k, r in dropk.iterrows():
    if k:
        ax3.annotate(r.dropped.split(",")[-1], (k, float(r.crash_area_still_below_m50) * 100),
                     fontsize=7, rotation=30, xytext=(3, 3), textcoords="offset points")
ax3.set_xlabel("# most pessimistic crop models removed")
ax3.set_ylabel("% of crash-cell area still with median < −50%")
ax3.set_ylim(0, 105)
fig.tight_layout()
fig.savefig(OUT / f"fig4_crash_cells_{CROP}.png", dpi=170, bbox_inches="tight")
plt.close(fig)

# Fig 5: member spread of global change per variant
fig, ax = plt.subplots(figsize=(8, 4))
for k, c in (("end_ssp585", "r"), ("end_ssp126", "b")):
    if k in PAPER:
        ax.axvline(PAPER[k], color=c, lw=0.8, ls=":", label=f"paper {k[4:]} ({PAPER[k]:+g}%)")
for i, (lab, g) in enumerate([("SSP1-2.6 end", g126), ("SSP5-8.5 end", g585)]):
    ax.scatter(g, np.full_like(g, i) + np.random.default_rng(0).uniform(-.15, .15, len(g)), s=12)
    ax.plot(np.mean(g), i, "k|", ms=20)
ax.set_yticks([0, 1], ["SSP1-2.6 end", "SSP5-8.5 end"])
ax.set_xlabel(f"Global {CROP} production change (%, SPAM-weighted); each dot = crop model × GCM, bar = mean")
ax.legend(fontsize=7)
fig.tight_layout()
fig.savefig(OUT / f"fig5_member_spread_global_{CROP}.png", dpi=170)
plt.close(fig)

pd.DataFrame({"model": cms, "gcm": gcs, "ssp585_end_pct": g585, "ssp126_end_pct": g126}).to_csv(
    OUT / "global_change_by_member.csv", index=False, float_format="%.2f")
summary = pd.DataFrame(rows)
summary.to_csv(OUT / "summary_table_long.csv", index=False, float_format="%.3f")
cell = summary.assign(txt=summary.apply(
    lambda r: f"{r.global_mean_pct:+.1f} ({r.global_q25:+.0f} to {r.global_q75:+.0f})", axis=1))
wide = cell.pivot(index="variant", columns="column", values="txt")
wide = wide.loc[[v[0] for v in VARIANTS], list(COLUMNS.values())]
wide.to_csv(OUT / "summary_table.csv")
for col, fn in (("global_median_pct", "summary_table_median.csv"),
                ("global_median_modelyield_pct", "summary_table_old_modelyield_median.csv"),
                ("prodweighted_mean_of_median_map_pct", "summary_table_prodweighted_median_map.csv")):
    w2 = summary.pivot(index="variant", columns="column", values=col)
    w2.loc[[v[0] for v in VARIANTS], list(COLUMNS.values())].to_csv(OUT / fn, float_format="%.1f")
# sensitivity of the global number to the missing-year and near-zero-baseline rules (replication ensemble)
RULES = {"global_pct": "main: missing year in valid cell = 0; baseline >= 0.1 t/ha",
         "global_pct_zero_b>0": "missing = 0; any baseline > 0",
         "global_pct_zero_b>=0.01": "missing = 0; baseline >= 0.01 t/ha",
         "global_pct_zero_b>=0.5": "missing = 0; baseline >= 0.5 t/ha",
         "global_pct_skipna_b>=0.1": "missing years skipped; baseline >= 0.1 t/ha",
         "global_pct_skipna_b>0": "missing years skipped; any baseline > 0"}
sens = []
idx = pd.MultiIndex.from_tuples([(m, g) for m, g in M12])
for per in ("end_ssp585", "end_ssp126"):
    sub = GPALL.xs(per, level="period").reindex(idx)
    for col, lab in RULES.items():
        v = sub[col].values
        sens.append(dict(period=per, rule=lab, mean=np.mean(v), median=np.median(v),
                         q25=np.percentile(v, 25), q75=np.percentile(v, 75), max=np.max(v),
                         paper=PAPER.get(per, np.nan)))
sens = pd.DataFrame(sens)
sens.to_csv(OUT / "sensitivity_aggregation_rules.csv", index=False, float_format="%.1f")
cov = GPALL.xs("end_ssp585", level="period").reindex(idx).prod_coverage
cov.groupby(level=0).agg(["min", "max"]).to_csv(OUT / "production_coverage_by_cropmodel.csv", float_format="%.3f")

summary = wide
with pd.option_context("display.width", 250, "display.max_columns", 20):
    print(summary.to_string())
    print("\ncrash cells by crop model:\n", crash_model.round(3).to_string())
    print("\naggregate over crash cells:\n", mat.round(0).to_string())
    print("\ndrop-k:\n", dropk.to_string())
    print("\naggregation-rule sensitivity:\n", sens.round(1).to_string(index=False))
