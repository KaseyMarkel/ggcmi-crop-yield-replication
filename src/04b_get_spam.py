"""Observed reference yields for the paper's production weighting (Jägermeyr et al. 2021 Methods,
"Crop yield bias correction"): SPAM2005 v3.2 (doi:10.7910/DVN/DHXBJX) irrigated (TI) and rainfed (TR)
yields, aggregated from 5' to 0.5' as sum(production) / sum(harvested area).

Gap filling for cells with MIRCA area but no SPAM yield for that system: the paper uses Ray et al. 2012;
here SPAM all-technology yield (TA) in the cell, then the FAOSTAT 2003-2007 national yield
(nearest-country by fractional mask), then the FAOSTAT world median.
Units: t/ha fresh weight (only relative weights matter).
usage: 04b_get_spam.py <crop>   ->  data/areas/<crop>_refyield.nc  (Yref_firr, Yref_noirr)
"""
import zipfile

import numpy as np
import pandas as pd
import pycountry
import rasterio
import requests
import xarray as xr
from rasterio.io import MemoryFile

from config import DATA, get_crop

crop, cfg = get_crop()
SPAM = {"maize": "MAIZ", "wheat": "WHEA"}[crop]
D = DATA / "spam"
D.mkdir(exist_ok=True)
FILES = {"prod": (3086560, "geotiff_global_prod", "P"), "harv": (3086558, "geotiff_global_harv_area", "H")}


def zpath(fid):
    p = D / f"f_{fid}.zip"
    if not p.exists():
        with requests.get(f"https://dataverse.harvard.edu/api/access/datafile/{fid}", stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(p, "wb") as fh:
                for c in r.iter_content(1 << 20):
                    fh.write(c)
    return p


def read(var, tech):
    fid, folder, code = FILES[var]
    name = f"{folder}/SPAM2005V3r2_global_{code}_T{tech}_{SPAM}_{tech}.tif"
    with zipfile.ZipFile(zpath(fid)) as z, MemoryFile(z.read(name)) as mf, mf.open() as src:
        a = src.read(1).astype("float64")
        t = src.transform
        assert a.shape[1] == 4320 and abs(t.a - 1 / 12) < 1e-9 and abs(t.c + 180) < 1e-6 and abs(t.f - 90) < 1e-6, (a.shape, t)
        a[(a < 0) | ~np.isfinite(a) | (a == src.nodata)] = 0.0
        a = np.vstack([a, np.zeros((2160 - a.shape[0], 4320))])  # rasters stop near 64S; pad to 90S
    return a.reshape(360, 6, 720, 6).sum(axis=(1, 3))  # 5' -> 0.5' block sums


areas = xr.open_dataset(DATA / "areas" / f"{crop}_areas.nc")
lat, lon = areas.lat.values, areas.lon.values

# FAOSTAT 2003-2007 national yields (fresh t/ha) on the grid, for gap filling
fao = pd.read_csv(DATA / "faostat" / f"faostat_{crop}.csv", low_memory=False)
fao = fao[(fao["Area Code"] < 5000) & (fao["Area Code"] != 351) & (fao.Element == "Yield") & fao.Year.between(2003, 2007)]


def iso3(m):
    try:
        c = pycountry.countries.get(numeric=str(m).strip("'").zfill(3))
        return c.alpha_3 if c else None
    except Exception:
        return None


fao["iso3"] = fao["Area Code (M49)"].map(iso3)
fy = fao.dropna(subset=["iso3"]).groupby("iso3").Value.mean() / 1000
cm = xr.open_dataset(DATA / "geo" / "countrymasks-fractional_30arcmin.nc")
num = np.zeros((360, 720))
den = np.zeros((360, 720))
for c, y in fy.items():
    if f"m_{c}" in cm and np.isfinite(y):
        f = np.nan_to_num(cm[f"m_{c}"].values)
        num += f * y
        den += f
fao_grid = np.where(den > 0, num / np.where(den > 0, den, 1), np.nanmedian(fy.values))

yA = None
out = {}
pa, ha = read("prod", "A"), read("harv", "A")
yA = np.where(ha > 0, pa / np.where(ha > 0, ha, 1), np.nan)
for irr, tech in (("firr", "I"), ("noirr", "R")):
    p, h = read("prod", tech), read("harv", tech)
    y = np.where(h > 0, p / np.where(h > 0, h, 1), np.nan)
    need = sum(areas[f"A_{c}_{irr}"].values for c in cfg["codes"]) > 0
    miss = need & ~np.isfinite(y)
    a_need = sum(areas[f"A_{c}_{irr}"].values for c in cfg["codes"])
    y = np.where(miss & np.isfinite(yA), yA, y)
    miss2 = need & ~np.isfinite(y)
    y = np.where(miss2, fao_grid, y)
    print(f"{crop} {irr}: SPAM covers {1 - a_need[miss].sum() / a_need.sum():.1%} of MIRCA area; "
          f"filled with SPAM-all {a_need[miss].sum() - a_need[miss2].sum():.0f} ha, FAOSTAT {a_need[miss2].sum():.0f} ha; "
          f"area-weighted mean yield {np.nansum(y * a_need) / a_need.sum():.2f} t/ha")
    out[f"Yref_{irr}"] = (("lat", "lon"), y)

xr.Dataset(out, coords=dict(lat=lat, lon=lon), attrs=dict(
    source="SPAM2005 v3.2 doi:10.7910/DVN/DHXBJX, gap-filled (SPAM TA, FAOSTAT 2003-07)", units="t/ha fresh")
).to_netcdf(DATA / "areas" / f"{crop}_refyield.nc")
