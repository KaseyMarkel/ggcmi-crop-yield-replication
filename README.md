# Crop yields under climate change: a replication of Jägermeyr et al. 2021 (maize and wheat)

This repo reproduces the global maize and wheat results of

> Jägermeyr, J., Müller, C., Ruane, A.C. et al. *Climate impacts on global agriculture emerge earlier in new
> generation of climate and crop models.* **Nature Food** 2, 873–885 (2021). doi:10.1038/s43016-021-00400-y

from the public GGCMI phase 3 / ISIMIP3b simulations (12 crop models × 5 climate models). It then adds what the
paper does not show:
- results at the warming expected around 2050 and 2100 (+2.0 °C and +2.7 °C), instead of only the high-emissions
  SSP5-8.5 scenario;
- several alternative ensembles and weightings.

Everything here can be rebuilt from public data with one script.

## Results

Global production change (%) relative to 1983–2013, holding today's cropland fixed. Each entry is the mean over
crop model × climate model runs; brackets give the interquartile range (IQR) across runs.

| | SSP1-2.6, 2069–99 | SSP5-8.5, 2069–99 | **+2.0 °C (central ~2050)** | **+2.7 °C (central ~2100)** | +3.0 °C |
|---|---|---|---|---|---|
| **Maize** | −6.9 (−13 to 0) | −25.4 (−38 to −8) | **−8.7 (−15 to −1)** | **−13.3 (−21 to −2)** | −15.2 (−24 to −3) |
| *Paper, maize* | *−6.4* | *−24.1 (−38 to −7)* | | | |
| **Wheat** | +5.6 (+2 to +10) | +13.2 (−4 to +29) | **+7.7 (+3 to +10)** | **+11.6 (+3 to +14)** | +13.1 (+3 to +19) |
| *Paper, wheat* | *+9* | *+18 (−2 to +39)* | | | |

![maize vs wheat](out/fig_crop_comparison.png)

**Maize loses production and wheat gains in every scenario.** Wheat (a C3 crop) gains much more from higher CO₂,
and warming lengthens the growing season in cold wheat regions. Maize (a C4 crop) gets little CO₂ benefit and is
more sensitive to heat.

**How well it replicates.**
- Maize matches the paper to within about 1 percentage point.
- Wheat comes out about 5 points below the paper. It also depends on a rule the paper's main text does not state:
  the minimum baseline yield a cell needs before its ratio is used. See [Caveats](#caveats-and-choices).

**The warming-level columns.** SSP5-8.5 is a high-emissions scenario. Under current policies, warming is expected to
reach about +2 °C around mid-century and about +2.7 °C by 2100. For each climate model I took the 20-year window in
which it reaches that warming above 1850–1900.

### Alternative ensembles (same columns)

| Maize | SSP1-2.6 | SSP5-8.5 | +2.0 °C | +2.7 °C | +3.0 °C |
|---|---|---|---|---|---|
| replication (12 crop models × 5 GCMs) | −6.9 | −25.4 | −8.7 | −13.3 | −15.2 |
| drop UKESM1-0-LL & IPSL-CM6A-LR (the "hot" GCMs) | −2.9 | −17.5 | −8.1 | −11.5 | −13.1 |
| FAOSTAT-skill weighted (interannual r) | −6.2 | −23.6 | −7.9 | −12.1 | −13.9 |
| FAOSTAT-skill weighted (yield level) | −7.0 | −25.7 | −8.8 | −13.4 | −15.4 |
| + LPJ-GUESS (13 crop models; released after the paper) | −6.0 | −22.6 | −7.7 | −11.7 | −13.5 |
| drop ACEA (balanced 11 × 5) | −6.8 | −25.6 | −8.8 | −13.3 | −15.2 |

| Wheat | SSP1-2.6 | SSP5-8.5 | +2.0 °C | +2.7 °C | +3.0 °C |
|---|---|---|---|---|---|
| replication (12 crop models × 5 GCMs) | +5.6 | +13.2 | +7.7 | +11.6 | +13.1 |
| drop UKESM1-0-LL & IPSL-CM6A-LR | +7.7 | +21.4 | +10.6 | +16.4 | +18.8 |
| FAOSTAT-skill weighted (interannual r) | +6.7 | +15.4 | +8.6 | +12.8 | +14.4 |
| FAOSTAT-skill weighted (yield level) | +5.3 | +12.0 | +7.4 | +11.1 | +12.5 |
| + LPJ-GUESS | +6.5 | +15.4 | +8.8 | +13.2 | +14.9 |
| drop ACEA | +5.1 | +11.4 | +7.1 | +10.7 | +12.0 |

At a fixed warming level, dropping the two hottest GCMs changes little; their main effect is to reach a given
warming earlier. IQRs for every cell are in `out/<crop>/summary_table.csv`, and both crops side by side are in
`out/crop_comparison.csv`.

### Figures

Each crop has its own set of figures in `out/<crop>/` (shown here for maize; the wheat files have the same names
ending in `_wheat`):

| | |
|---|---|
| `fig1_replication_*` | Paper Fig. 3 replica: median yield change per grid cell, SSP5-8.5 and SSP1-2.6, hatched where fewer than 70 % of runs agree on the sign |
| `fig2_alternatives_*` | The same map for each alternative ensemble |
| `fig3_production_weighted_*` | SSP5-8.5 median change with opacity scaled by each cell's share of baseline production, showing where the changes matter |
| `fig4_crash_cells_*` | Cells where the median is below −50 %, and which crop models drive them |
| `fig5_member_spread_global_*` | Global change for every crop model × GCM run |
| `fig6_central_estimates_*` | Maps at +2.0 °C (~2050) and +2.7 °C (~2100) |

![maize replication](out/maize/fig1_replication_maize.png)
![maize central estimates](out/maize/fig6_central_estimates_maize.png)
![wheat central estimates](out/wheat/fig6_central_estimates_wheat.png)

## Method

Following the paper's Methods section (preprint, Research Square rs-101657/v1):
1. For each crop model × GCM run, each grid cell and each production system, compute the ratio of the mean yield
   in the target period to the mean yield in 1983–2013. The systems are irrigated and rainfed, and for wheat also
   winter and spring.
2. Apply that ratio to observed production: SPAM2005 yield × MIRCA2000 harvested area. Leave out cells with less
   than 10 ha.
3. The global number for a run is total weighted production in the period divided by total in the baseline, minus 1.
   The headline value is the **mean** across runs.
4. Maps show the **median** across runs.

The runs used are the default simulations (transient CO₂, 2015 management). Winter and spring wheat areas follow
the GGCMI phase 3 classification (Zenodo 4321276), applied to MIRCA2000 wheat area.

## Caveats and choices

These rules are my own choices; the paper's main text does not state them.
- **Missing years.** pDSSAT (and partly CROVER) record failed seasons as missing values rather than 0. A missing
  year in a cell that has valid baseline years counts as a crop failure (yield 0).
- **Near-zero baselines.** A cell/system is used only if its run's 1983–2013 mean yield is at least 0.1 t/ha.
  Without this floor, near-zero baselines give ratios up to 10¹⁷ and the mean becomes meaningless.
  - Maize hardly depends on the floor: −24.0 % to −25.9 % under SSP5-8.5.
  - Wheat does: +11.5 % with a 0.5 t/ha floor, +17.7 % with 0.01 t/ha.

  The full comparison is in `out/<crop>/sensitivity_aggregation_rules.csv`.

These differences from the paper were unavoidable:
- The ISIMIP server now serves 2023–24 data versions, and four crop models were re-released in 2023 (DSSAT-Pythia,
  LPJmL, pDSSAT, SIMPLACE-LINTUL5).
- Where SPAM2005 has no yield for a system, I filled the gap with SPAM's all-technology yield or FAOSTAT 2003–07
  national yields. The paper used Ray et al. 2012, which is not openly distributed.
- CYGMA1p74 has no winter wheat, so its spring wheat is used on winter-wheat area (logged in
  `out/wheat/system_substitutions.csv`).
- ACEA ran only 2 of the 5 GCMs.
- DSSAT-Pythia's historical run ends in 2013.

Other modelling choices:
- **Warming levels.** Windows are taken from each GCM's SSP5-8.5 run (GGCMI phase 3 has no SSP2-4.5), using the
  20-year windows in [mathause/cmip_warming_levels](https://github.com/mathause/cmip_warming_levels). +2.7 °C is
  interpolated linearly between the +2.5 and +3.0 °C windows.
- **FAOSTAT skill weights.** Weights come from the ISIMIP3a observed-climate runs and FAOSTAT national yields.
  `r` is the correlation of quadratically detrended interannual yields; `level` scores the bias in mean yield.

## Reproduce

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt
sh src/run_all.sh          # or PY=python sh src/run_all.sh to use another interpreter
```

The full run downloads about 20 GB into `data/`:

| Download | Size |
|---|---|
| ISIMIP3b maize | 6.6 GB |
| ISIMIP3b wheat | 12.5 GB |
| ISIMIP3a observed-climate runs | 1.3 GB |
| MIRCA2000, SPAM2005, FAOSTAT, masks | about 0.5 GB |

Processing then takes about 10–20 minutes per crop. Every step takes the crop name (`maize` or `wheat`) as its
argument and can be run on its own:

| step | script | what it does |
|---|---|---|
| 1 | `01_list_files.py` | Lists files via the data.isimip.org API → `data/manifest_<crop>.csv` (ISIMIP3b) and `manifest_3a_<crop>.csv` (ISIMIP3a); writes the total size to `out/<crop>/download_size.txt` |
| 2 | `02_download.py` | Downloads from files.isimip.org, checking each file's sha512 |
| 3 | `03_get_areas.py` | MIRCA2000 v1.1 irrigated and rainfed harvested area (Zenodo 7422506); wheat split into winter and spring |
| 4 | `04_get_aux.py` | ISIMIP country masks, FAOSTAT production data, CMIP6 warming-level windows |
| 4b | `04b_get_spam.py` | SPAM2005 v3.2 irrigated and rainfed yields at 0.5° (doi:10.7910/DVN/DHXBJX) |
| 5 | `05_process.py` | For each crop model × GCM: period means, production ratios per cell, global change per run |
| 6 | `06_faostat_skill.py` | Crop-model skill against FAOSTAT → weights |
| 7 | `07_analysis.py` | Maps, tables, alternative ensembles, crash-cell diagnostics |
| 8 | `08_compare_crops.py` | Maize vs wheat table and figure |

The manifests list the exact ISIMIP file names and checksums used, so the input data are pinned. The global change
for each run is in `data/processed/<crop>_global_paper.csv`, and annual global production series are in
`<crop>_global_ts.csv`. Large gridded intermediates are not committed; step 5 rebuilds them.

Adding a crop (rice, soybean) should mostly mean adding an entry in `src/config.py` and a SPAM code in `04b_get_spam.py`.

## Data sources

No raw data are redistributed here; the scripts download them from the original providers, whose terms apply.
- **GGCMI phase 3 crop simulations.** ISIMIP3b and ISIMIP3a, from data.isimip.org. Jägermeyr et al. 2021;
  Müller et al.
- **MIRCA2000 v1.1.** Portmann et al. 2010; Zenodo 7422506.
- **GGCMI phase 3 winter/spring wheat areas.** Zenodo 4321276.
- **SPAM2005 v3.2.** IFPRI & IIASA; doi:10.7910/DVN/DHXBJX.
- **FAOSTAT production (QCL).** FAO.
- **ISIMIP country masks.**
- **CMIP6 warming-level windows.** Hauser et al., github.com/mathause/cmip_warming_levels.

## License

Code: MIT (see `LICENSE`). Figures and tables in `out/`: CC BY 4.0. Please also cite the original paper and the
data sources above.
