"""Shared crop configuration. Every step script takes the crop name as argv[1] (default: maize)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

CROPS = {
    # codes: GGCMI/ISIMIP crop codes combined into one crop (area-weighted)
    # paper: Jägermeyr et al. 2021 global end-century change, mean over crop x climate model combinations
    #        (Fig. 1 / Results; maize decimals from Fig. 1 labels, wheat from Results text: "+18% (-2 to +39%)",
    #        "SSP126 from +5 to +9%")
    "maize": dict(codes=["mai"], mirca="crop02", fao_item="Maize (corn)", dm=0.88,
                  paper={"end_ssp585": -24.1, "end_ssp126": -6.4}),
    "wheat": dict(codes=["wwh", "swh"], mirca="crop01", fao_item="Wheat", dm=0.88,
                  paper={"end_ssp585": 18, "end_ssp126": 9}),
}


def get_crop():
    crop = sys.argv[1] if len(sys.argv) > 1 else "maize"
    if crop not in CROPS:
        sys.exit(f"unknown crop {crop}; choose from {list(CROPS)}")
    (ROOT / "out" / crop).mkdir(parents=True, exist_ok=True)
    return crop, CROPS[crop]
