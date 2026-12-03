"""Score each crop model against FAOSTAT yields of one crop, 1983-2013, using ISIMIP3a obsclim (GSWP3-W5E5)
runs (ISIMIP3b historical runs are GCM-forced, so their year-to-year weather is not the real one).

Per country (top producers covering ~95% of 1983-2013 world production):
  model yield = area-weighted mean of the system-combined grid yield (same areas as 05_process.py,
                fractional country masks)
  r     = Pearson correlation of quadratically detrended model vs FAOSTAT yield series
  level = |log(model mean / FAOSTAT mean)|, FAOSTAT converted to dry matter (x dm, kg->t)
Model scores = production-weighted means across countries.
Weights:  w_r = max(score_r, 0) / mean ;  w_level = exp(-score_level) / mean
usage: 06_faostat_skill.py <crop>
Writes out/<crop>/faostat_skill_by_country.csv, out/<crop>/faostat_model_weights.csv
"""
import numpy as np
import pandas as pd
import pycountry
import xarray as xr

from config import DATA, ROOT, get_crop

crop, cfg = get_crop()
Y0, Y1 = 1983, 2013

man = pd.read_csv(DATA / f"manifest_3a_{crop}.csv")
areas = xr.open_dataset(DATA / "areas" / f"{crop}_areas.nc")
SYSTEMS = [(c, i) for c in cfg["codes"] for i in ("firr", "noirr")]
AK = {s: areas[f"A_{s[0]}_{s[1]}"].values for s in SYSTEMS}
A = areas.A_total.values
FALLBACK = {"wwh": "swh", "swh": "wwh"}
cm = xr.open_dataset(DATA / "geo" / "countrymasks-fractional_30arcmin.nc")
assert np.allclose(cm.lat.values, areas.lat.values)

# --- FAOSTAT ---
fao = pd.read_csv(DATA / "faostat" / f"faostat_{crop}.csv", low_memory=False)
fao = fao[(fao["Area Code"] < 5000) & (fao["Area Code"] != 351)]  # countries only; drop "China" aggregate


def iso3(m49):
    try:
        c = pycountry.countries.get(numeric=str(m49).strip("'").zfill(3))
        return c.alpha_3 if c else None
    except Exception:
        return None


fao["iso3"] = fao["Area Code (M49)"].map(iso3)
fao = fao.dropna(subset=["iso3"])
fy = fao[fao.Element == "Yield"].pivot_table(index="Year", columns="iso3", values="Value") * cfg["dm"] / 1000
fp = fao[fao.Element == "Production"].pivot_table(index="Year", columns="iso3", values="Value")
prod = fp.loc[Y0:Y1].mean().sort_values(ascending=False)
share = prod / prod.sum()
countries = [c for c in share.index[share.cumsum() <= 0.95] if f"m_{c}" in cm]
print(f"{len(countries)} countries, {share[countries].sum():.1%} of production")


def detrend(y):
    t = np.arange(len(y))
    ok = np.isfinite(y)
    if ok.sum() < 10:
        return np.full_like(y, np.nan)
    p = np.polyfit(t[ok], y[ok], 2)
    return y - np.polyval(p, t)


rows = []
years = np.arange(Y0, Y1 + 1)
for model in sorted(man.model.unique()):
    num = 0.0
    for code, irr in SYSTEMS:
        r = man[(man.model == model) & (man.crop == code) & (man.irrigation == irr)]
        if len(r) == 0 and code in FALLBACK:
            r = man[(man.model == model) & (man.crop == FALLBACK[code]) & (man.irrigation == irr)]
        r = r.iloc[0]
        ds = xr.open_dataset(DATA / "isimip" / r["name"], decode_times=False)
        da = ds[list(ds.data_vars)[0]]
        assert da.time.attrs["units"].startswith("growing seasons since")
        ref = int(da.time.attrs["units"].split("since")[1].strip()[:4])
        da = da.assign_coords(year=("time", (ref + da.time.values).astype(int))).swap_dims(time="year")
        v = da.sel(year=slice(Y0, Y1)).values.astype("float64")
        assert v.shape[0] == Y1 - Y0 + 1
        v[(v > 1e10) | (v < 0)] = np.nan
        num = num + np.where(AK[(code, irr)] > 0, v * AK[(code, irr)], 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        Y = num / np.where(A > 0, A, np.nan)
    for c in countries:
        w = cm[f"m_{c}"].values * A
        ok = np.isfinite(Y).all(axis=0) & (w > 0)
        if w[ok].sum() == 0:
            continue
        my = (Y[:, ok] * w[ok]).sum(axis=1) / w[ok].sum()
        oy = fy[c].reindex(years).values
        a, b = detrend(my), detrend(oy)
        good = np.isfinite(a) & np.isfinite(b)
        rr = np.corrcoef(a[good], b[good])[0, 1] if good.sum() >= 10 else np.nan
        rows.append(dict(model=model, iso3=c, share=share[c], r=rr,
                         model_mean=np.nanmean(my), fao_mean=np.nanmean(oy),
                         abs_log_ratio=abs(np.log(np.nanmean(my) / np.nanmean(oy)))))
    print("scored", model, flush=True)

sk = pd.DataFrame(rows)
sk.to_csv(ROOT / "out" / crop / "faostat_skill_by_country.csv", index=False)


def wmean(g, col):
    g = g.dropna(subset=[col])
    return (g[col] * g.share).sum() / g.share.sum()


ms = sk.groupby("model").apply(lambda g: pd.Series(dict(
    r_prodweighted=wmean(g, "r"), abs_log_bias_prodweighted=wmean(g, "abs_log_ratio"),
    n_countries=g.r.notna().sum())), include_groups=False)
ms["w_r"] = ms.r_prodweighted.clip(lower=0)
ms["w_r"] /= ms["w_r"].mean()
ms["w_level"] = np.exp(-ms.abs_log_bias_prodweighted)
ms["w_level"] /= ms["w_level"].mean()
ms.to_csv(ROOT / "out" / crop / "faostat_model_weights.csv")
print(ms.round(3).to_string())
