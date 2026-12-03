"""Core processing for one crop: for every crop model x GCM, combine the crop's systems
(irrigated / rainfed; for wheat also winter / spring) with harvested-area weights, then take period means.

    Y = sum_k A_k * Y_k / sum_k A_k,   k over (code, firr|noirr) with A_k from data/areas/<crop>_areas.nc
Only systems with area in a cell are needed there. If a crop model did not simulate one wheat type
(CYGMA1p74 has no winter wheat) its other type's yield is used on that area, and this is logged.

Periods (harvest year = reference year in time units + time value):
    base 1983-2013 (historical); end_ssp126 / end_ssp585 2069-2099; late_ssp126 / late_ssp585 2089-2098
    (the end-of-century years of Hultgren et al. 2025, for the comparison in src/hultgren/);
    *_2015co2: the same windows from the SSP5-8.5 runs with CO2 fixed at 2015 levels (late, end, gwl*);
    gwl20 / gwl25 / gwl30: 20-yr windows when each GCM reaches +2 / +2.5 / +3 C above 1850-1900
    (Hauser table), SSP5-8.5 (window may start in the historical run).
Paper-style aggregation (Jägermeyr et al. 2021 Methods, "Crop yield bias correction"): each run's fractional
yield change per cell and system, r_k = Y_k,period / Y_k,base, is applied to observed production
A_k * Yref_k (SPAM2005, data/areas/<crop>_refyield.nc); cells < 10 ha omitted.
Missing years: some models (pDSSAT, partly CROVER) write failed seasons as missing instead of 0. Main rule:
  in a cell where the system has valid years in the run's 1983-2014 baseline file, a missing year = 0 yield
  (crop failure); cells never valid are excluded. Alt rule ("skipna"): average valid years only.
Near-zero baselines: a cell/system enters the ratio only if its baseline mean yield >= BASE_MIN (0.1 t/ha);
  below that the ratio is meaningless (values to 1e17 seen). Global numbers for other rules are written as
  extra columns for the sensitivity table.
  ratio_cell  = sum_k A_k Yref_k r_k / sum_k A_k Yref_k            (stored as variable "ratio_paper")
  global      = sum_cells,k A_k Yref_k r_k / sum_cells,k A_k Yref_k - 1   (data/processed/<crop>_global_paper.csv)
usage: 05_process.py <crop>
Writes data/processed/<crop>_periods.nc, <crop>_global_paper.csv, <crop>_global_ts.csv, out/<crop>/system_substitutions.csv
"""
import warnings

import numpy as np
import pandas as pd
import xarray as xr
import yaml

from config import DATA, ROOT, get_crop

crop, cfg = get_crop()
OUTD = DATA / "processed"
OUTD.mkdir(exist_ok=True, parents=True)

man = pd.read_csv(DATA / f"manifest_{crop}.csv")
areas = xr.open_dataset(DATA / "areas" / f"{crop}_areas.nc")
SYSTEMS = [(c, i) for c in cfg["codes"] for i in ("firr", "noirr")]
AK = {s: areas[f"A_{s[0]}_{s[1]}"].values for s in SYSTEMS}
A = areas.A_total.values
ref = xr.open_dataset(DATA / "areas" / f"{crop}_refyield.nc")
PREF = {(c, i): AK[(c, i)] * ref[f"Yref_{i}"].values for c, i in SYSTEMS}  # observed production weights
FALLBACK = {"wwh": "swh", "swh": "wwh"}
BASE_MIN = 0.1  # t/ha, main rule
SENS = {"main": ("zero", 0.1), "zero_b>0": ("zero", 0.0), "zero_b>=0.01": ("zero", 0.01), "zero_b>=0.5": ("zero", 0.5),
        "skipna_b>=0.1": ("skipna", 0.1), "skipna_b>0": ("skipna", 0.0)}

GCM_CMIP = {"gfdl-esm4": ("GFDL-ESM4", "r1i1p1f1"), "ipsl-cm6a-lr": ("IPSL-CM6A-LR", "r1i1p1f1"),
            "mpi-esm1-2-hr": ("MPI-ESM1-2-HR", "r1i1p1f1"), "mri-esm2-0": ("MRI-ESM2-0", "r1i1p1f1"),
            "ukesm1-0-ll": ("UKESM1-0-LL", "r1i1p1f2")}
GWLS = (("gwl20", "warming_level_20"), ("gwl25", "warming_level_25"), ("gwl30", "warming_level_30"))
gwl = yaml.safe_load(open(DATA / "gwl" / "cmip6_warming_levels_all_ens_1850_1900.yml"))


def gwl_window(gcm, level_key, exp="ssp585"):
    m, ens = GCM_CMIP[gcm]
    for e in gwl[level_key]:
        if e["model"] == m and e["ensemble"] == ens and e["exp"] == exp:
            return e["start_year"], e["end_year"]
    return None


pd.DataFrame([dict(gcm=g, level=lk, start=(w := gwl_window(g, lk)) and w[0], end=w and w[1])
              for g in GCM_CMIP for _, lk in GWLS]).to_csv(ROOT / "out" / crop / "gwl_windows.csv", index=False)

PERIODS = (["base", "end_ssp126", "end_ssp585"] + [k for k, _ in GWLS] + ["late_ssp126", "late_ssp585"]
           + ["end_2015co2", "late_2015co2"] + [f"{k}_2015co2" for k, _ in GWLS])
subs = []


def load(model, gcm, scen, code, irr):
    r = man[(man.model == model) & (man.gcm == gcm) & (man.scenario == scen) & (man.crop == code)
            & (man.irrigation == irr)]
    if len(r) != 1:
        return None
    ds = xr.open_dataset(DATA / "isimip" / r.iloc[0]["name"], decode_times=False)
    da = ds[list(ds.data_vars)[0]]
    assert da.time.attrs["units"].startswith("growing seasons since")
    ref = int(da.time.attrs["units"].split("since")[1].strip()[:4])
    da = da.assign_coords(year=("time", (ref + da.time.values).astype(int))).swap_dims(time="year")
    assert np.allclose(da.lat.values, areas.lat.values) and np.allclose(da.lon.values, areas.lon.values)
    return da


def system_means(model, gcm, scen, windows, evervalid=None):
    """Per-system period means {rule: {window: {system: (lat, lon)}}} for rules 'zero' and 'skipna',
    annual production series on fixed area (missing = 0), and the per-system ever-valid masks."""
    out = {"zero": {w: {} for w in windows}, "skipna": {w: {} for w in windows}}
    prod, valid = None, {}
    for code, irr in SYSTEMS:
        da = load(model, gcm, scen, code, irr)
        if da is None and code in FALLBACK:
            da = load(model, gcm, scen, FALLBACK[code], irr)
            if da is not None:
                subs.append(dict(model=model, gcm=gcm, scenario=scen, missing=f"{code}-{irr}",
                                 used=f"{FALLBACK[code]}-{irr}"))
        if da is None:
            return None, None, None
        y0 = min(w[0] for w in windows.values())
        y1 = max(w[1] for w in windows.values())
        sel = da.sel(year=slice(y0, y1))
        v = sel.values.astype("float64")
        v[(v > 1e10) | (v < 0)] = np.nan
        yrs = sel.year.values
        ev = np.isfinite(v).any(axis=0) if evervalid is None else evervalid[(code, irr)]
        valid[(code, irr)] = ev
        vz = np.where(ev[None] & ~np.isfinite(v), 0.0, v)  # missing year in a valid cell = crop failure
        for w, (a, b) in windows.items():
            m = (yrs >= a) & (yrs <= b)
            if not w.startswith("_"):  # "_" windows are annual bookkeeping series; may be shorter
                assert m.sum() == b - a + 1, (model, gcm, scen, w, m.sum())
            out["zero"][w][(code, irr)] = vz[m].mean(axis=0)
            with np.errstate(invalid="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                out["skipna"][w][(code, irr)] = np.nanmean(v[m], axis=0)
        a = AK[(code, irr)]
        p = np.nansum(np.where(msk & (a > 0), vz * a, 0.0), axis=(1, 2))
        prod = p if prod is None else prod + p
    return out, (yrs, prod), valid


def combine(sysmean):
    num = sum(np.where(AK[k] > 0, sysmean[k] * AK[k], 0.0) for k in SYSTEMS)
    with np.errstate(invalid="ignore", divide="ignore"):
        return num / np.where(A > 0, A, np.nan)


def paper_ratio(base, per, bmin=BASE_MIN):
    """Production-weighted ratio per cell and global change (%), SPAM-weighted, per Methods."""
    num = np.zeros_like(A)
    den = np.zeros_like(A)
    for k in SYSTEMS:
        b, p = base[k], per[k]
        ok = (msk & (AK[k] > 0) & np.isfinite(b) & np.isfinite(p) & (b > 0) & (b >= bmin)
              & np.isfinite(PREF[k]))
        num += np.where(ok, PREF[k] * p / np.where(ok, b, 1), 0.0)
        den += np.where(ok, PREF[k], 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = np.where(den > 0, num / den, np.nan)
    cov = den.sum() / PTOT
    return ratio, 100 * (num.sum() / den.sum() - 1), cov


models = sorted(man.model.unique())
gcms = sorted(GCM_CMIP)
msk = A >= 10
PTOT = sum(np.nansum(np.where(msk, PREF[k], 0.0)) for k in SYSTEMS)
arr = np.full((len(models), len(gcms), len(PERIODS), 360, 720), np.nan, dtype="float32")
rat = np.full((len(models), len(gcms), len(PERIODS), 360, 720), np.nan, dtype="float32")
ts_rows, glob_rows = [], []
for i, m in enumerate(models):
    for j, g in enumerate(gcms):
        hist, hts, ev = system_means(m, g, "historical", {"base": (1983, 2013), "_hist_ts": (1983, 2014)})
        if hist is None:
            continue
        base = {rule: hist[rule]["base"] for rule in hist}
        arr[i, j, 0] = combine(base["zero"])
        series = [("historical", hts)]
        for s in ("ssp126", "ssp585", "ssp585-2015co2"):
            sfx = "2015co2" if s == "ssp585-2015co2" else s
            win = {f"end_{sfx}": (2069, 2099), f"late_{sfx}": (2089, 2098), f"_ts_{sfx}": (2015, 2100)}
            if s.startswith("ssp585"):
                for k, lk in GWLS:
                    w = gwl_window(g, lk)  # warming windows from the transient-CO2 SSP5-8.5 climate (same climate)
                    if w:
                        assert w[0] >= 2015, "GWL window starts in historical run"
                        win[k if s == "ssp585" else f"{k}_2015co2"] = w
            fut, fts, _ = system_means(m, g, s, win, evervalid=ev)
            if fut is None:
                continue
            series.append((s, fts))
            for k in win:
                if k.startswith("_"):
                    continue
                pi = PERIODS.index(k)
                arr[i, j, pi] = combine(fut["zero"][k])
                row = dict(model=m, gcm=g, period=k)
                for name, (rule, bmin) in SENS.items():
                    r, gl, cov = paper_ratio(base[rule], fut[rule][k], bmin)
                    if name == "main":
                        rat[i, j, pi] = r
                        row.update(global_pct=gl, prod_coverage=cov)
                    else:
                        row[f"global_pct_{name}"] = gl
                glob_rows.append(row)
        for s, (yy, pp) in series:
            ts_rows += [dict(model=m, gcm=g, scenario=s, year=int(y), prod_Mt=p / 1e6) for y, p in zip(yy, pp)]
        print("done", crop, m, g, flush=True)

ds = xr.Dataset({"yield": (("model", "gcm", "period", "lat", "lon"), arr),
                 "ratio_paper": (("model", "gcm", "period", "lat", "lon"), rat)},
                coords=dict(model=models, gcm=gcms, period=PERIODS, lat=areas.lat, lon=areas.lon))
ds["yield"].attrs["units"] = "t/ha dry matter, area-weighted over crop systems"
ds["ratio_paper"].attrs["long_name"] = "period/base production ratio per cell, SPAM2005-weighted over systems"
ds.to_netcdf(OUTD / f"{crop}_periods.nc", encoding={v: dict(zlib=True, complevel=4) for v in ds.data_vars})
pd.DataFrame(glob_rows).to_csv(OUTD / f"{crop}_global_paper.csv", index=False)
pd.DataFrame(ts_rows).to_csv(OUTD / f"{crop}_global_ts.csv", index=False)
pd.DataFrame(subs).drop_duplicates().to_csv(ROOT / "out" / crop / "system_substitutions.csv", index=False)
