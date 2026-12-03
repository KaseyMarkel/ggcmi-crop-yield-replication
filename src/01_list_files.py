"""List GGCMI phase 3 yield files for one crop via the data.isimip.org API.

usage: 01_list_files.py <crop>
ISIMIP3b: yield-<code>-{firr,noirr}, historical + ssp126 + ssp585, all crop models x 5 GCMs, default
sensitivity scenario (transient CO2, 2015soc) -> data/manifest_<crop>.csv, plus the SSP5-8.5 runs with CO2 held at
2015 levels ("2015co2" sensitivity runs, labelled scenario "ssp585-2015co2"), used for the like-for-like comparison
with Hultgren et al. 2025, whose headline numbers exclude CO2 fertilization
ISIMIP3a obsclim (GSWP3-W5E5), for FAOSTAT skill scoring -> data/manifest_3a_<crop>.csv
Total sizes -> out/<crop>/download_size.txt
"""
import pandas as pd
import requests

from config import DATA, ROOT, get_crop

crop, cfg = get_crop()
API = "https://data.isimip.org/api/v1/files/"


def query(**params):
    rows, url = [], API
    params = dict(params, page_size=1000)
    while url:
        j = requests.get(url, params=params, timeout=120).json()
        for f in j["results"]:
            s = f["specifiers"]
            rows.append(dict(crop=s["crop"], model=s["model"], gcm=s["climate_forcing"],
                             scenario=s["climate_scenario"], irrigation=s["irrigation"],
                             soc=s.get("soc_scenario"), sens=s.get("sens_scenario"),
                             start=s.get("start_year"), end=s.get("end_year"), version=f["version"],
                             size=f["size"], name=f["name"], path=f["path"], url=f["file_url"],
                             sha512=f["checksum"]))
        url, params = j["next"], None
    return rows


rows, rows3a = [], []
for code in cfg["codes"]:
    for irr in ("firr", "noirr"):
        for scen in ("historical", "ssp126", "ssp585"):
            rows += query(simulation_round="ISIMIP3b", sector="agriculture", variable="yield", crop=code,
                          irrigation=irr, climate_scenario=scen)
        rows3a += query(simulation_round="ISIMIP3a", sector="agriculture", variable="yield", crop=code,
                        irrigation=irr, climate_scenario="obsclim", climate_forcing="gswp3-w5e5")

df = pd.DataFrame(rows)
fix = (df.sens == "2015co2") & (df.scenario == "ssp585")
df.loc[fix, "scenario"] = "ssp585-2015co2"
df = df[(df.sens == "default") | fix]
df = df.sort_values("version").drop_duplicates(["crop", "model", "gcm", "scenario", "irrigation"], keep="last")
df.to_csv(DATA / f"manifest_{crop}.csv", index=False)
d3a = pd.DataFrame(rows3a)
d3a = d3a[d3a.sens == "default"]
d3a.to_csv(DATA / f"manifest_3a_{crop}.csv", index=False)

cov = df.pivot_table(index="model", columns=["crop", "scenario", "irrigation"], values="gcm", aggfunc="nunique")
print(f"{crop}: {len(df)} ISIMIP3b files, models: {sorted(df.model.unique())}")
print("GCM coverage:\n", cov.fillna(0).astype(int).to_string())
cov.to_csv(ROOT / "out" / crop / "coverage_table.csv")
msg = (f"ISIMIP3b: {len(df)} files, {df['size'].sum():,} bytes ({df['size'].sum()/1e9:.2f} GB)\n"
       f"ISIMIP3a obsclim: {len(d3a)} files, {d3a['size'].sum():,} bytes ({d3a['size'].sum()/1e9:.2f} GB)\n")
print(msg)
(ROOT / "out" / crop / "download_size.txt").write_text(msg)
