"""Auxiliary data:
 - ISIMIP3a fractional country masks at 30' (for country aggregation vs FAOSTAT)
 - FAOSTAT QCL bulk (yield/area/production by country, 1961-) -> data/faostat/faostat_<crop>.csv
 - CMIP6 warming-level windows (Hauser, github.com/mathause/cmip_warming_levels), 1850-1900 ref
"""
import io
import zipfile
from pathlib import Path

import pandas as pd
import requests

from config import CROPS

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data"


def get(url, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        return out
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(out, "wb") as fh:
            for c in r.iter_content(1 << 20):
                fh.write(c)
    return out


get("https://files.isimip.org/ISIMIP3a/InputData/geo_conditions/countrymasks/countrymasks-fractional_30arcmin.nc",
    D / "geo" / "countrymasks-fractional_30arcmin.nc")
get("https://raw.githubusercontent.com/mathause/cmip_warming_levels/main/warming_levels/cmip6_all_ens/"
    "cmip6_warming_levels_all_ens_1850_1900.yml", D / "gwl" / "cmip6_warming_levels_all_ens_1850_1900.yml")

fz = get("https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip",
         D / "faostat" / "Production_Crops_Livestock_E_All_Data_(Normalized).zip")
z = zipfile.ZipFile(fz)
csvname = [n for n in z.namelist() if n.endswith("(Normalized).csv")][0]
df = pd.read_csv(z.open(csvname), encoding="latin-1", low_memory=False)
codes = pd.read_csv(z.open([n for n in z.namelist() if "AreaCodes" in n][0]), encoding="latin-1")
for crop, cfg in CROPS.items():
    d = df[(df["Item"] == cfg["fao_item"]) & (df["Element"].isin(["Yield", "Area harvested", "Production"]))]
    d = d.merge(codes, on="Area Code", how="left")
    d.to_csv(D / "faostat" / f"faostat_{crop}.csv", index=False)
    print(crop, d.groupby("Element").size().to_dict())
