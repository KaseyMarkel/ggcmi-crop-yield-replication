#!/bin/sh
# Full pipeline for maize and wheat (~40 GB download incl. Hultgren data, ~10-20 min processing per crop).
set -e
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}
$PY src/04_get_aux.py
for CROP in maize wheat; do
  $PY src/01_list_files.py $CROP
  $PY src/02_download.py data/manifest_$CROP.csv
  $PY src/02_download.py data/manifest_3a_$CROP.csv
  $PY src/03_get_areas.py $CROP
  $PY src/04b_get_spam.py $CROP
  $PY src/05_process.py $CROP
  $PY src/06_faostat_skill.py $CROP
  $PY src/07_analysis.py $CROP | tee out/$CROP/analysis_log.txt
done
$PY src/08_compare_crops.py
# Comparison with Hultgren et al. 2025 (14.4 GB download) and yield-trend projections
$PY src/09_get_hultgren.py
$PY src/10_compare_hultgren.py
