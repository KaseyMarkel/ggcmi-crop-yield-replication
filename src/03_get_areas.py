"""Harvested-area weights per crop system, 30 arc-min, ha/cell -> data/areas/<crop>_areas.nc
Variables A_<code>_<firr|noirr>; a crop's yield is sum_k A_k Y_k / sum_k A_k.

maize: MIRCA2000 v1.1 (Portmann et al. 2010, Zenodo 7422506) crop02 irrigated / rainfed.
wheat: MIRCA2000 crop01 irrigated / rainfed, assigned to winter or spring wheat by the GGCMI phase 3
       rule-based mask (Müller et al. 2021 pipeline, Zenodo 4321276, winter_and_spring_wheat_areas_phase3.nc4).
usage: 03_get_areas.py <crop>
"""
import gzip
import io
import zipfile

import numpy as np
import requests
import xarray as xr

from config import DATA, get_crop

crop, cfg = get_crop()
D = DATA / "mirca"
D.mkdir(parents=True, exist_ok=True)
(DATA / "areas").mkdir(exist_ok=True)


def download(url, out):
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(out, "wb") as fh:
                for c in r.iter_content(1 << 20):
                    fh.write(c)
    return out


z = zipfile.ZipFile(download("https://zenodo.org/api/records/7422506/files/harvested_area_grids.zip/content",
                             D / "harvested_area_grids.zip"))


def mirca(tag):
    name = f"harvested_area_grids/annual_area_harvested_{tag}_{cfg['mirca']}_ha_30mn.asc.gz"
    lines = gzip.decompress(z.read(name)).decode().splitlines()
    hdr = {}
    i = 0
    while lines[i].split()[0].lower() in ("ncols", "nrows", "xllcorner", "yllcorner", "cellsize", "nodata_value"):
        k, v = lines[i].split()
        hdr[k.lower()] = float(v)
        i += 1
    arr = np.loadtxt(io.StringIO("\n".join(lines[i:])))
    if "nodata_value" in hdr:
        arr[arr == hdr["nodata_value"]] = 0.0
    assert arr.shape == (360, 720)
    return arr


lat = 89.75 - 0.5 * np.arange(360)   # MIRCA ascii rows run north -> south
lon = -179.75 + 0.5 * np.arange(720)
ir, rf = mirca("irc"), mirca("rfc")
print(f"MIRCA2000 {crop}: irrigated {ir.sum()/1e6:.1f} Mha, rainfed {rf.sum()/1e6:.1f} Mha")

if crop == "maize":
    v = {"A_mai_firr": ir, "A_mai_noirr": rf}
elif crop == "wheat":
    # The GGCMI ph3 file's areas do not reproduce MIRCA2000 v1.1 cell by cell (19k vs 28k cells,
    # 256 vs 215 Mha), so use MIRCA areas (as for maize) and take only the rule-based winter/spring
    # classification from it. MIRCA cells outside both masks get the nearest classified cell's type.
    from scipy import ndimage
    f = download("https://zenodo.org/api/records/4321276/files/winter_and_spring_wheat_areas_phase3.nc4/content",
                 DATA / "ggcmi" / "winter_and_spring_wheat_areas_phase3.nc4")
    w = xr.open_dataset(f)
    assert np.allclose(w.lat.values, lat) and np.allclose(w.lon.values, lon)
    wm = np.nan_to_num(w.wwh_mask.values) > 0
    sm = np.nan_to_num(w.swh_mask.values) > 0
    assert not (wm & sm).any()
    known = wm | sm
    idx = ndimage.distance_transform_edt(~known, return_distances=False, return_indices=True)
    winter = wm[idx[0], idx[1]]
    tot = ir + rf
    filled = (tot > 0) & ~known
    print(f"winter/spring type filled by nearest neighbour for {filled.sum()} cells, "
          f"{tot[filled].sum()/1e6:.1f} Mha ({tot[filled].sum()/tot.sum():.1%} of MIRCA wheat area)")
    v = {"A_wwh_firr": np.where(winter, ir, 0.0), "A_wwh_noirr": np.where(winter, rf, 0.0),
         "A_swh_firr": np.where(winter, 0.0, ir), "A_swh_noirr": np.where(winter, 0.0, rf)}
    print(f"winter wheat {(v['A_wwh_firr'] + v['A_wwh_noirr']).sum()/1e6:.1f} Mha, "
          f"spring wheat {(v['A_swh_firr'] + v['A_swh_noirr']).sum()/1e6:.1f} Mha")

ds = xr.Dataset({k: (("lat", "lon"), a) for k, a in v.items()}, coords=dict(lat=lat, lon=lon))
ds["A_total"] = sum(ds[k] for k in v)
ds.attrs["source"] = "MIRCA2000 v1.1 (doi:10.5281/zenodo.7422506)" + (
    "; winter/spring split doi:10.5281/zenodo.4321276" if crop == "wheat" else "")
ds.to_netcdf(DATA / "areas" / f"{crop}_areas.nc")
print(f"total {float(ds.A_total.sum())/1e6:.1f} Mha; cells >= 10 ha: {int((ds.A_total >= 10).sum())}")
