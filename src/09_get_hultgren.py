"""Hultgren et al. 2025 (Nature 642, doi:10.1038/s41586-025-09085-w): global yield projections for maize and wheat,
from the authors' replication package (Zenodo 14511340 -> gitlab.com/ClimateImpactLab/cil-ag-replication-package,
impact data on UChicago Box, 14.4 GB zip; CC BY 4.0).

Reads the world rows ("region" == "") of the Monte Carlo "extracted ... -aggregated.csv" files: area-weighted global
log-yield impacts relative to a no-climate-change counterfactual with the same income growth (SSP3), across 33
climate models x Monte Carlo draws. Converted to % exactly as the package's Table 1 / Fig. 3 code does
(Table1/background_code/figures_mac.R, Main()):
    pct = 100 * [ exp(x) * exp(residvcv / 2) - 1  -  mean_{2001-2010}( same ) ]
with residvcv from the crop's csvv file (wheat uses wheat_spring, as their code does).
CO2 fertilization adjustment (their Supplementary J; Fig3/.../miscutils.R CO2_fertilization): percentage points
added to the impact,  g(C) = beta (C-360) / (C-360+A) - g(C_2015),  C3: beta 17.2, A 100; C4: beta 10.82, A 50,
C = RCP mid-year CO2 concentration.

usage: 09_get_hultgren.py   ->  data/hultgren/hultgren_world.csv (crop, rcp, adapt, year, stat columns in %, co2_pp)
"""
import zipfile

import numpy as np
import pandas as pd
import requests

from config import DATA

D = DATA / "hultgren"
D.mkdir(parents=True, exist_ok=True)
ZIP = D / "impact_data.zip"
BOX = ("https://uchicago.app.box.com/index.php?rm=box_download_shared_file"
       "&shared_name=a1ni7tthdtw5qqss5iifpe1mc7otqmte&file_id=f_1917120983647")
ZIP_SIZE = 14353529539
GITLAB = "https://gitlab.com/ClimateImpactLab/cil-ag-replication-package/-/raw/main/"

CROPS = {"maize": dict(folder="corn", csvv="corn-160221", c4=True),
         "wheat": dict(folder="wheat_combined", csvv="wheat_spring-280823", c4=False)}
RCPS = ("rcp45", "rcp85")
ADAPTS = ("fulladaptcosts", "noadapt")  # with adaptation & income growth, net of costs / producer behaviour unchanged
STATS = ["mean", "q5", "q10", "q25", "q50", "q75", "q90", "q95"]

if not ZIP.exists() or ZIP.stat().st_size != ZIP_SIZE:
    print("downloading Hultgren impact data (14.4 GB) ...", flush=True)
    with requests.get(BOX, stream=True, timeout=600,
                      headers={"Range": f"bytes={ZIP.stat().st_size}-"} if ZIP.exists() else {}) as r:
        r.raise_for_status()
        with open(ZIP, "ab" if r.status_code == 206 else "wb") as fh:
            for c in r.iter_content(1 << 22):
                fh.write(c)
assert ZIP.stat().st_size == ZIP_SIZE, "incomplete download; re-run to resume"

co2 = {}
for rcp in RCPS:
    p = D / f"{rcp}_MIDYEAR_CONCENTRATIONS.csv"
    if not p.exists():
        r = requests.get(GITLAB + f"Table1/data/co2/{rcp}_MIDYEAR_CONCENTRATIONS.csv", timeout=120)
        r.raise_for_status()
        p.write_bytes(r.content)
    c = pd.read_csv(p, skiprows=37)
    co2[rcp] = c.set_index(c.columns[0])["CO2"]


def co2_gain(rcp, c4):
    beta, A = (10.82, 50) if c4 else (17.2, 100)
    c = co2[rcp]
    g = beta * (c - 360) / (c - 360 + A)
    return g - g.loc[2015]


rows = []
with zipfile.ZipFile(ZIP) as z:
    for crop, cfg in CROPS.items():
        txt = z.read(f"impact_data/csvv/{cfg['csvv']}.csvv").decode().splitlines()
        residvcv = float(txt[txt.index("residvcv") + 1])
        for rcp in RCPS:
            gain = co2_gain(rcp, cfg["c4"])
            for adapt in ADAPTS:
                name = (f"impact_data/montecarlo-{cfg['folder']}-021224_winsorized/montecarlo/extracted/{rcp}/low/SSP3/"
                        f"{rcp}-SSP3_low_total_{adapt}-aggregated.csv")
                with z.open(name) as fh:
                    d = pd.read_csv(fh, dtype={"region": str}, keep_default_na=False, na_values=[""])
                d = d[d.region.isna() | (d.region == "")].drop(columns="region").set_index("year").astype(float)
                pct = np.exp(d[STATS]) * np.exp(0.5 * residvcv) - 1
                pct = 100 * (pct - pct.loc[2001:2010].mean())
                pct = pct.assign(crop=crop, rcp=rcp, adapt=adapt, co2_pp=gain.reindex(pct.index).fillna(0.0))
                rows.append(pct.reset_index())
out = pd.concat(rows)
out.to_csv(D / "hultgren_world.csv", index=False)
print(out[out.year == 2098].round(1).to_string(index=False))
