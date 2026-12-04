# How much will climate change slow the growth of maize and wheat yields?

Two of the most-cited recent studies of climate change and global crop yields use opposite methods:
- **Jägermeyr et al. 2021** (*Nature Food* 2:873) runs 12 process-based crop models under future climates. The
  models include the yield boost from extra CO₂ but assume farmers keep farming as they did in 2015.
- **Hultgren et al. 2025** (*Nature* 642:644) fits a statistical model to observed yields in 12,658 regions. It lets
  farmers adapt as they get warmer and richer, but leaves the CO₂ boost out of its headline numbers.

Neither study includes the steady yield gains from breeding and better farming. Those gains have roughly tripled
world maize and wheat yields since 1961, and they matter more for future food supply than either climate estimate
on its own.

This repo rebuilds both studies from their public data, puts them side by side on the same warming levels, and
then adds the historical yield trend back in. The result is an estimate of where world yields could be in 2100.
Everything can be rebuilt from public data with one script ([Reproduce](#reproduce)).

## Summary

![yield in 2100](out/comparison/fig_gain_retained.png)

*Figure 1. World yield in 2100 as a percentage of today, if the 1961–2024 trend continues and each study's climate
impact is applied to it. "Moderate" is about +2.5 °C, roughly where current policies lead. "Extreme" is the
high-emissions scenario, about +4.8 to +4.9 °C in both studies.*

- **If yields keep rising as they have since 1961, they are still higher in 2100 than today in almost every
  scenario.** Climate change takes away part of the gain; it does not reverse the trend. Without climate change,
  maize would reach about 190 % of today's yield and wheat about 185 %.
- **Maize: the two studies agree closely.** Moderate warming costs about 12 %, leaving 167 % of today's yield
  (three quarters of the trend gain). Extreme warming costs about 30 %, leaving 132–136 % (under 40 % of the
  gain). Only Hultgren's extreme case *without* adaptation ends below today (90 %).
- **Wheat: the studies disagree, almost entirely because of CO₂.** In the crop models, extra CO₂ outweighs the heat
  damage and wheat ends up above trend. Hultgren's wheat loses 13 % (moderate) to 30 % (extreme). With the CO₂
  effect removed from the crop models, the two agree.
- **They agree on maize for different reasons.** The crop models get a small CO₂ benefit but no adaptation.
  Hultgren gets a large adaptation benefit but no CO₂. The two roughly cancel out.

The full table is in [section 5](#5-adding-the-trend-back-yields-in-2100).

## 1. The starting point: yields have climbed in a straight line

![trend choice](out/comparison/fig_trend_choice.png)

*Figure 2. Top: FAOSTAT world yields with a straight-line fit. Bottom: the gain within each 15-year window, in
kg/ha per year (black) and as a percentage of that window's yield (green).*

Since 1961, world maize yields have risen by about **65 kg/ha every year** and wheat by about **40 kg/ha every
year**. The gain has neither sped up nor slowed down over the period as a whole.
- The gain per year in kg/ha has wandered around a flat average.
- The percentage rate has fallen, from 2.5–3 %/yr in the 1960s and 70s to about 1–1.3 %/yr in the latest windows.
- That is the signature of a straight line, not of compound growth: compound growth would keep the green line
  flat. Grassini et al. 2013 (*Nat Commun* 4:2918) found the same for most major producing countries.
- The slope barely depends on the start year: 58–69 kg/ha/yr for maize, starting anywhere from 1961 to 2004.

So the "no climate change but continued science" baseline used throughout is the 1961–2024 straight line,
continued to 2100.

| | Today (2022–24) | Trend gain | As % of today's yield | Trend yield in 2100 |
|---|---|---|---|---|
| Maize | 5.78 t/ha | 65 kg/ha/yr | 1.13 %/yr now, falling | 10.98 t/ha (190 %) |
| Wheat | 3.66 t/ha | 40 kg/ha/yr | 1.11 %/yr now, falling | 6.78 t/ha (185 %) |

Over 2024–2100 this averages +0.85 %/yr for maize and +0.81 %/yr for wheat. The 1961–2024 trend already contains
the damage from warming so far, which is a caveat discussed in [section 6](#6-caveats).

## 2. The crop-model view: replicating Jägermeyr et al. 2021

> Jägermeyr, J., Müller, C., Ruane, A.C. et al. *Climate impacts on global agriculture emerge earlier in new
> generation of climate and crop models.* **Nature Food** 2, 873–885 (2021). doi:10.1038/s43016-021-00400-y

The paper uses the GGCMI phase 3 simulations: 12 crop models, each run with 5 CMIP6 climate models (GCMs). I
rebuilt its global maize and wheat numbers from the public ISIMIP3b data. I also added the warming levels that
the paper does not show: about +2 °C (around 2050) and +2.7 °C (around 2100 under current policies).

Global production change (%) relative to 1983–2013, holding today's cropland fixed. Each entry is the mean over all
crop model × GCM runs, with the interquartile range (IQR) across runs in brackets.

| | SSP1-2.6, 2069–99 | SSP5-8.5, 2069–99 | **+2.0 °C (central ~2050)** | **+2.7 °C (central ~2100)** | +3.0 °C |
|---|---|---|---|---|---|
| **Maize** | −6.9 (−13 to 0) | −25.4 (−38 to −8) | **−8.7 (−15 to −1)** | **−13.3 (−21 to −2)** | −15.2 (−24 to −3) |
| *Paper, maize* | *−6.4* | *−24.1 (−38 to −7)* | | | |
| **Wheat** | +5.6 (+2 to +10) | +13.2 (−4 to +29) | **+7.7 (+3 to +10)** | **+11.6 (+3 to +14)** | +13.1 (+3 to +19) |
| *Paper, wheat* | *+9* | *+18 (−2 to +39)* | | | |

![maize vs wheat](out/fig_crop_comparison.png)

*Figure 3. Global change for each scenario (mean and IQR across runs). Crosses mark the paper's values.*

**The replication is close.**
- Maize matches the paper to within about 1 percentage point.
- Wheat comes out about 5 points lower. Wheat is sensitive to one rule the paper's main text does not state: the
  minimum baseline yield a cell needs before its ratio is used ([method details](#method-details)).

**In the crop models, maize loses and wheat gains in every scenario.** Wheat is a C3 crop, so it gains much more
from extra CO₂ than maize (a C4 crop). Warming also lengthens the season in cold wheat regions. Maize is more
sensitive to heat.

![maize replication](out/maize/fig1_replication_maize.png)

*Figure 4. Replica of the paper's Fig. 3 for maize: median yield change per grid cell. Hatching marks cells where
fewer than 70 % of runs agree on the sign.*

![maize where](out/maize/fig3_production_weighted_maize.png)

*Figure 5. Where the maize losses matter. Top: the same map, faded where little maize is grown. Bottom: each
cell's contribution to the change in global production. Most of the global loss comes from the US Corn Belt, the
North China Plain, southeastern Europe and southern Brazil.*

![maize central](out/maize/fig6_central_estimates_maize.png)
![wheat central](out/wheat/fig6_central_estimates_wheat.png)

*Figure 6. Maps at the central warming levels: +2.0 °C (~2050) and +2.7 °C (~2100), maize then wheat.*

**The averages hide a very wide range.**

![member spread](out/maize/fig5_member_spread_global_maize.png)

*Figure 7. Global maize change for every crop model × GCM run under SSP5-8.5 and SSP1-2.6. Under SSP5-8.5, single
runs range from −80 % to +15 %.*

Much of that range comes from which crop model is used. Some of it comes from two "hot" GCMs (UKESM1-0-LL and
IPSL-CM6A-LR), which reach any given warming level decades earlier than the others. Re-weighting or trimming the
ensemble changes the date at which a warming level arrives much more than the impact at that level:

| Maize | SSP1-2.6 | SSP5-8.5 | +2.0 °C | +2.7 °C | +3.0 °C |
|---|---|---|---|---|---|
| replication (12 crop models × 5 GCMs) | −6.9 | −25.4 | −8.7 | −13.3 | −15.2 |
| drop UKESM1-0-LL & IPSL-CM6A-LR (the hot GCMs) | −2.9 | −17.5 | −8.1 | −11.5 | −13.1 |
| weighted by skill against FAOSTAT (interannual r) | −6.2 | −23.6 | −7.9 | −12.1 | −13.9 |
| weighted by skill against FAOSTAT (yield level) | −7.0 | −25.7 | −8.8 | −13.4 | −15.4 |
| + LPJ-GUESS (13 crop models; released after the paper) | −6.0 | −22.6 | −7.7 | −11.7 | −13.5 |
| drop ACEA (balanced 11 × 5) | −6.8 | −25.6 | −8.8 | −13.3 | −15.2 |

| Wheat | SSP1-2.6 | SSP5-8.5 | +2.0 °C | +2.7 °C | +3.0 °C |
|---|---|---|---|---|---|
| replication (12 crop models × 5 GCMs) | +5.6 | +13.2 | +7.7 | +11.6 | +13.1 |
| drop UKESM1-0-LL & IPSL-CM6A-LR | +7.7 | +21.4 | +10.6 | +16.4 | +18.8 |
| weighted by skill against FAOSTAT (interannual r) | +6.7 | +15.4 | +8.6 | +12.8 | +14.4 |
| weighted by skill against FAOSTAT (yield level) | +5.3 | +12.0 | +7.4 | +11.1 | +12.5 |
| + LPJ-GUESS | +6.5 | +15.4 | +8.8 | +13.2 | +14.9 |
| drop ACEA | +5.1 | +11.4 | +7.1 | +10.7 | +12.0 |

Each crop has six figures in `out/<crop>/` (the wheat versions end in `_wheat`):

| | |
|---|---|
| `fig1_replication_*` | Paper Fig. 3 replica, SSP5-8.5 and SSP1-2.6 |
| `fig2_alternatives_*` | The same map for each alternative ensemble above |
| `fig3_production_weighted_*` | Where the changes matter for global production |
| `fig4_crash_cells_*` | Cells with a median loss worse than −50 %, and which crop models drive them |
| `fig5_member_spread_global_*` | Global change for every run |
| `fig6_central_estimates_*` | Maps at +2.0 °C and +2.7 °C |

IQRs for every cell of the tables are in `out/<crop>/summary_table.csv`; both crops side by side are in
`out/crop_comparison.csv`.

## 3. The statistical view: reproducing Hultgren et al. 2025

> Hultgren, A., Carleton, T., Delgado, M. et al. *Impacts of climate change on global agriculture accounting for
> adaptation.* **Nature** 642, 644–652 (2025). doi:10.1038/s41586-025-09085-w

Hultgren et al. start from data instead of plant physiology. They estimate how yields in 12,658 subnational
regions (54 countries) have responded to weather, and how that response differs between hot and cool places and
between rich and poor ones. Farmers in a region that becomes warmer and richer are assumed to respond like farmers
already in such conditions, net of what adapting costs.

| | Jägermeyr et al. 2021 (GGCMI phase 3) | Hultgren et al. 2025 |
|---|---|---|
| Approach | 12 process-based crop models on a 0.5° grid | Statistical model fitted to observed yields in 12,658 regions |
| Climate | 5 CMIP6 GCMs; SSP1-2.6 / SSP5-8.5 | 33 CMIP5 GCMs and surrogates, weighted; RCP4.5 / RCP8.5 |
| Farmer adaptation | None: sowing dates, varieties and management held at 2015 | Yes, net of the costs of adapting |
| CO₂ fertilization | Included | Excluded from headline numbers; given as a separate adjustment |
| Breeding and technology trend | Excluded | Excluded ("deviations from a future trend … driven by other factors, including innovation") |
| Baseline | 1983–2013 | The same year without climate change (same income growth) |
| End of century | 2069–2099 in the paper; 2089–2098 here, to match | 2098 |

Their replication package includes the projected global series. `src/09_get_hultgren.py` reads them and converts
them to percentages exactly as their code does. The headline numbers (2098, with adaptation, no CO₂) come out
within 2 points:

| | Paper | Reproduced |
|---|---|---|
| Maize RCP8.5 / RCP4.5 | −27.8 / −12.0 | −28.5 / −11.8 |
| Wheat RCP8.5 / RCP4.5 | −28.2 / −13.5 | −30.0 / −13.1 |

## 4. The two studies side by side

### Same warming levels

By 2098, Hultgren's moderate scenario (RCP4.5) is about +2.5 °C above 1850–1900 and the extreme one (RCP8.5) about
+4.9 °C. On the GGCMI side:
- The moderate comparison uses the +2.5 °C warming-level window.
- The extreme one uses SSP5-8.5 in 2089–2098. That averages about +4.8 °C across its five GCMs (3.8 to 6.3 °C,
  `out/comparison/ggcmi_gcm_warming_2089_2098.csv`).

So both comparisons are at matched warming.

Both GGCMI comparisons are also shown with CO₂ held at 2015 levels. GGCMI phase 3 includes a set of SSP5-8.5 runs
with CO₂ fixed at 2015, so the CO₂ effect can be switched off exactly as Hultgren's headline numbers do.

![impacts over time](out/comparison/fig_impacts_over_time.png)

*Figure 8. Climate impact on global yield through the century (11-year running means). Blue: GGCMI crop models.
Red: Hultgren. Dashed: GGCMI without the CO₂ effect, Hultgren without adaptation.*

For maize the two studies follow almost the same path to 2100. For wheat they split from the start: the crop
models rise above zero with CO₂ and fall below it without.

The GGCMI curves in this figure add up total production year by year. That differs slightly from the paper's
headline method, which uses per-cell ratios with a minimum baseline yield. The difference is negligible for maize;
for wheat it lowers the late-century value by several points.

![warming response](out/comparison/fig_warming_response.png)

*Figure 9. Impact against global warming. Circles: GGCMI at the +2.0/2.5/3.0 °C windows and at SSP5-8.5 2089–2098.
Squares: Hultgren in 2098. Filled markers are each study's headline setting. Bars show the IQR.*

Plotted against warming, the comparison is clearer:
- **Climate alone** (open markers: no CO₂ effect, no adaptation): the two studies agree at +2.5 °C for both crops.
  At about +4.8 °C, Hultgren is harsher on maize (−52 % against −41 %). It is slightly milder on wheat (−20 %
  against −24 %).
- **Headline settings** (filled markers): the maize lines nearly coincide. For wheat, the crop models' line stays
  above zero at every warming level, while Hultgren's falls steadily.

### Why they agree on maize and disagree on wheat

![decomposition](out/comparison/fig_decomposition.png)

*Figure 10. Each study starts from "climate alone" (open marker) and adds what it includes: CO₂ fertilization for
the crop models, adaptation for Hultgren. Pale dotted arrows show Hultgren's own post-hoc CO₂ adjustment.*

- **CO₂ fertilization is the wheat story.** The crop models give CO₂ +16 points at +2.5 °C and +35 points at the
  extreme (paired runs, `ggcmi_co2_effect.csv`). Hultgren's adjustment gives only +6 and +10.
  - Free-air CO₂ enrichment (FACE) field experiments generally find smaller gains than crop models assume (Long et
    al. 2006, *Science* 312:1918), so the truth is probably nearer the low end. This is the single largest
    unresolved difference.
  - For maize the two CO₂ estimates are both small (+4 to +10 points).
- **Adaptation is the maize story.** In Hultgren's data adaptation adds +5 points at moderate warming and
  +24 points at the extreme, halving the RCP8.5 loss. The crop models have no adaptation, but their small CO₂
  benefit and milder climate-alone damage land them in the same place.
- **For wheat, adaptation makes things worse** (−6 and −10 points). The authors attribute this to wheat farmers
  taking on more weather risk as their incomes rise.

The full set of variants, with 5–95 % ranges, is in this figure:

![impacts side by side](out/comparison/fig_impacts_side_by_side.png)

*Figure 11. Every scenario variant from both studies. Dot = mean, thick bar = IQR, thin line = 5–95 %.*

## 5. Adding the trend back: yields in 2100

The climate impacts in sections 2–4 are percentages relative to a world without climate change. To turn them into
yields, apply each one to the trend from section 1:

  yield in 2100 = trend yield in 2100 × (1 + climate impact)

![yield paths](out/comparison/fig_yield_paths_with_trend.png)

*Figure 12. FAOSTAT world yields, the straight-line trend, and where each scenario lands in 2100 (bars: IQR across
runs). Thin red lines apply Hultgren's year-by-year impact to the trend (solid RCP4.5, dotted RCP8.5).*

**The headline table.** "Average growth" is the constant annual rate that takes today's yield to the 2100 yield.

| Crop | Scenario | Climate impact in 2100 | Avg growth 2024–2100 | Avg gain per year | 2100 yield as % of today |
|---|---|---|---|---|---|
| Maize | **No climate change, trend continues** | — | **+0.85 %/yr** | +68 kg/ha | **190 %** |
| Maize | Moderate: GGCMI (+2.5 °C, with CO₂, no adaptation) | −12 % | +0.68 %/yr | +51 kg/ha | 167 % |
| Maize | Moderate: Hultgren (RCP4.5, with adaptation, no CO₂) | −12 % | +0.68 %/yr | +51 kg/ha | 167 % |
| Maize | Extreme: GGCMI (SSP5-8.5, with CO₂) | −30 % | +0.37 %/yr | +25 kg/ha | 132 % |
| Maize | Extreme: Hultgren (RCP8.5, with adaptation) | −28 % | +0.40 %/yr | +27 kg/ha | 136 % |
| Wheat | **No climate change, trend continues** | — | **+0.81 %/yr** | +41 kg/ha | **185 %** |
| Wheat | Moderate: GGCMI (+2.5 °C, with CO₂) | +11 % | +0.95 %/yr | +50 kg/ha | 205 % |
| Wheat | Moderate: Hultgren (RCP4.5, with adaptation) | −13 % | +0.63 %/yr | +29 kg/ha | 161 % |
| Wheat | Extreme: GGCMI (SSP5-8.5, with CO₂) | +13 % | +0.97 %/yr | +53 kg/ha | 209 % |
| Wheat | Extreme: Hultgren (RCP8.5, with adaptation) | −30 % | +0.34 %/yr | +14 kg/ha | 130 % |

`out/comparison/tables.md` and `yield_2100_with_trend.csv` also include:
- GGCMI with CO₂ fixed;
- Hultgren without adaptation, and with their CO₂ adjustment;
- GGCMI at SSP1-2.6 and at +2.7 °C;
- interquartile ranges for every row.

The no-adaptation and no-CO₂ rows are the ones to watch:
- Hultgren's RCP8.5 without adaptation leaves maize at **90 %** of today in 2100. That is the only scenario where
  yields fall despite the trend.
- GGCMI's SSP5-8.5 maize without CO₂ leaves **112 %**.
- Without the crop models' CO₂ effect, extreme-case wheat ends at 130–148 % in both studies: GGCMI 141 %, and
  Hultgren 130 % with adaptation or 148 % without.

## 6. Caveats

- **The trend already contains some climate change.** The 1961–2024 trend was measured on yields already reduced
  by past warming. Lobell et al. 2011 (*Science* 333:616) estimated the effect at −3.8 % for maize and −5.5 % for
  wheat over 1980–2008. A true no-climate-change trend would therefore be slightly steeper.
- **Some of the impact is counted twice.** Both studies measure impacts from a 1990s–2000s climate, so about
  0.4–0.7 °C of their warming has already happened and is in today's yields. In Hultgren's series this is worth
  1.6–3.6 % by 2024.
- **Hultgren's counterfactual already includes income growth (SSP3).** This partly overlaps with the technology
  trend.
- **The trend may not continue.** A straight line has held for 60 years. It needs continued investment in
  breeding and agronomy, and some regions are approaching biophysical yield ceilings.
- **Impacts are assumed to scale with yield.** A percentage impact applied to a much higher future yield assumes
  high-input systems are as sensitive as today's. They could be more or less sensitive.
- **Cropland and crop mix are fixed in both studies.**
- **Neither study covers every adaptation.** Hultgren excludes shifting planting dates outside today's windows and
  switching crops. The crop models include no adaptation at all.

## Method details

**Crop-model replication**, following the paper's Methods (preprint, Research Square rs-101657/v1):
1. For each crop model × GCM run, grid cell and production system, divide the mean yield in the target period by
   the mean yield in 1983–2013.
   - The systems are irrigated and rainfed, plus winter and spring for wheat.
   - The default runs are used: transient CO₂, 2015 management.
2. Multiply that ratio by observed production (SPAM2005 yield × MIRCA2000 harvested area), leaving out cells with
   less than 10 ha.
   - Winter and spring wheat areas follow the GGCMI phase 3 classification (Zenodo 4321276).
3. A run's global change is total production in the period divided by the baseline, minus 1. The headline is the
   mean across runs; maps show the median.

**Rules the paper's main text does not state:**
- **Missing years.** pDSSAT (and partly CROVER) record failed seasons as missing values rather than 0. A missing
  year in a cell with valid baseline years counts as a crop failure (yield 0).
- **Minimum baseline yield.** A cell/system is used only if its baseline mean yield is at least 0.1 t/ha. Without
  this floor, near-zero baselines give ratios up to 10¹⁷.
  - Maize barely depends on the floor (−24.0 % to −25.9 % under SSP5-8.5).
  - Wheat does: +11.5 % with a 0.5 t/ha floor, +17.7 % with 0.01 t/ha (`out/<crop>/sensitivity_aggregation_rules.csv`).

**Unavoidable differences from the paper:**
- The ISIMIP server now serves 2023–24 data versions, and four crop models were re-released in 2023 (DSSAT-Pythia,
  LPJmL, pDSSAT, SIMPLACE-LINTUL5).
- SPAM gaps were filled with SPAM's all-technology yield or FAOSTAT 2003–07 national yields. The paper used Ray et
  al. 2012, which is not openly distributed.
- CYGMA1p74 has no winter wheat, so its spring wheat is used on winter-wheat area (`out/wheat/system_substitutions.csv`).
- ACEA ran only 2 of the 5 GCMs.
- DSSAT-Pythia's historical run ends in 2013.

**Warming levels.** These are 20-year windows from each GCM's SSP5-8.5 run, taken from
[mathause/cmip_warming_levels](https://github.com/mathause/cmip_warming_levels); GGCMI phase 3 has no SSP2-4.5.
- +2.7 °C is interpolated linearly between the +2.5 and +3.0 °C windows.
- The 2089–2098 warming of each GCM is a straight line through its +2.0/2.5/3.0/4.0 °C window mid-years,
  extrapolated forward.
- The fixed-CO₂ runs use the same windows as the transient-CO₂ runs, since they share the same climate.

**FAOSTAT skill weights.** Computed from the ISIMIP3a observed-climate runs against FAOSTAT national yields.
- `r` is the correlation of quadratically detrended year-to-year yields.
- `level` scores the bias in mean yield.

**Hultgren conversion.**
- The world rows of their Monte Carlo "aggregated" files are log yield changes. They are converted as their code
  does:

  % = 100 × [exp(x)·exp(σ²/2) − 1 − (the same, averaged over 2001–2010)]

  where σ² is the residual variance from the crop's model file.
- Their CO₂ adjustment is β(C−360)/(C−360+A), measured relative to 2015:
  - C3 crops: β = 17.2, A = 100;
  - C4 crops: β = 10.82, A = 50.

**Trend.**
- The trend is an ordinary least-squares line through FAOSTAT world production ÷ harvested area, 1961–2024.
- "Today" is the 2022–24 mean.

## Reproduce

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt
sh src/run_all.sh          # or PY=python sh src/run_all.sh to use another interpreter
```

The full run downloads about 40 GB into `data/`:

| Download | Size |
|---|---|
| ISIMIP3b maize (incl. fixed-CO₂ SSP5-8.5 runs) | 8.3 GB |
| ISIMIP3b wheat (incl. fixed-CO₂ SSP5-8.5 runs) | 15.5 GB |
| ISIMIP3a observed-climate runs | 1.3 GB |
| MIRCA2000, SPAM2005, FAOSTAT, masks | about 0.5 GB |
| Hultgren et al. 2025 replication data (UChicago Box) | 14.4 GB |

Processing then takes about 10–20 minutes per crop. Steps 1–7 take the crop name (`maize` or `wheat`) as their
argument and can be run on their own:

| step | script | what it does |
|---|---|---|
| 1 | `01_list_files.py` | Lists files via the data.isimip.org API → `data/manifest_<crop>.csv` (ISIMIP3b) and `manifest_3a_<crop>.csv` (ISIMIP3a) |
| 2 | `02_download.py` | Downloads from files.isimip.org, checking each file's sha512 |
| 3 | `03_get_areas.py` | MIRCA2000 v1.1 irrigated and rainfed harvested area (Zenodo 7422506); wheat split into winter and spring |
| 4 | `04_get_aux.py` | ISIMIP country masks, FAOSTAT production data, CMIP6 warming-level windows |
| 4b | `04b_get_spam.py` | SPAM2005 v3.2 irrigated and rainfed yields at 0.5° (doi:10.7910/DVN/DHXBJX) |
| 5 | `05_process.py` | For each crop model × GCM: period means, production ratios per cell, global change per run, annual global series |
| 6 | `06_faostat_skill.py` | Crop-model skill against FAOSTAT → weights |
| 7 | `07_analysis.py` | Section 2 maps, tables, alternative ensembles, crash-cell diagnostics |
| 8 | `08_compare_crops.py` | Maize vs wheat table and Figure 3 |
| 9 | `09_get_hultgren.py` | Hultgren et al. 2025 replication data → global maize and wheat series → `data/hultgren/hultgren_world.csv` |
| 10 | `10_compare_hultgren.py` | Sections 1, 3–5: trend, side-by-side comparison, 2100 tables, Figures 1, 2 and 8–12 → `out/comparison/` |

- The manifests list the exact ISIMIP file names and checksums used, so the inputs are pinned.
- Per-run global changes are in `data/processed/<crop>_global_paper.csv`, and annual global series in
  `<crop>_global_ts.csv`.
- Large gridded intermediates are not committed; step 5 rebuilds them.
- Adding a crop (rice, soybean) should mostly mean adding an entry in `src/config.py` and a SPAM code in
  `04b_get_spam.py`.

## Data sources

No raw data are redistributed here. The scripts download them from the original providers, whose terms apply.
- **GGCMI phase 3 crop simulations.** ISIMIP3b and ISIMIP3a, data.isimip.org (Jägermeyr et al. 2021; Müller et al.).
- **MIRCA2000 v1.1.** Portmann et al. 2010; Zenodo 7422506.
- **GGCMI phase 3 winter/spring wheat areas.** Zenodo 4321276.
- **SPAM2005 v3.2.** IFPRI & IIASA; doi:10.7910/DVN/DHXBJX.
- **FAOSTAT production (QCL).** FAO.
- **ISIMIP country masks.**
- **CMIP6 warming-level windows.** Hauser et al., github.com/mathause/cmip_warming_levels.
- **Hultgren et al. 2025 projections.** Replication package, Zenodo 14511340 /
  gitlab.com/ClimateImpactLab/cil-ag-replication-package (CC BY 4.0). `data/hultgren/hultgren_world.csv`, the
  global series derived from it, is included here.

## License

Code: MIT (see `LICENSE`). Figures and tables in `out/`: CC BY 4.0. Please also cite the original papers and the
data sources above.
