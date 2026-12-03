"""Side-by-side crop comparison from out/<crop>/summary_table_long.csv.
Writes out/crop_comparison.csv (variant x scenario column x crop) and out/fig_crop_comparison.png
(mean and IQR of SPAM-weighted global change across crop model x GCM members, replication ensemble)."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import CROPS, ROOT

OUT = ROOT / "out"
crops = [c for c in CROPS if (OUT / c / "summary_table_long.csv").exists()]
long = pd.concat([pd.read_csv(OUT / c / "summary_table_long.csv").assign(crop=c) for c in crops])
long["txt"] = long.apply(lambda r: f"{r.global_mean_pct:+.1f} ({r.global_q25:+.0f} to {r.global_q75:+.0f})", axis=1)
cols = list(dict.fromkeys(long.column))
variants = list(dict.fromkeys(long.variant))
wide = long.pivot_table(index="variant", columns=["column", "crop"], values="txt", aggfunc="first")
wide = wide.reindex(index=variants, columns=pd.MultiIndex.from_product([cols, crops]))
wide.to_csv(OUT / "crop_comparison.csv")

rep = long[long.variant == variants[0]]
fig, ax = plt.subplots(figsize=(9, 4.2))
x = np.arange(len(cols))
colors = dict(maize="#d08c00", wheat="#3b6ea8")
for k, c in enumerate(crops):
    d = rep[rep.crop == c].set_index("column").loc[cols]
    off = (k - (len(crops) - 1) / 2) * 0.25
    ax.errorbar(x + off, d.global_mean_pct,
                yerr=[(d.global_mean_pct - d.global_q25).clip(lower=0), (d.global_q75 - d.global_mean_pct).clip(lower=0)],
                fmt="o", capsize=4, color=colors.get(c), label=f"{c} (mean; bars = IQR over members)")
    for p, key in (("SSP5-8.5, 2069-2099", "end_ssp585"), ("SSP1-2.6, 2069-2099", "end_ssp126")):
        if key in CROPS[c]["paper"] and p in cols:
            ax.plot(cols.index(p) + off, CROPS[c]["paper"][key], marker="x", color=colors.get(c), ms=9)
ax.axhline(0, color="k", lw=0.6)
ax.set_xticks(x, [c.replace(" (", "\n(") for c in cols], fontsize=8)
ax.set_ylabel("Global production change (%)\nvs 1983–2013")
ax.set_title("GGCMI phase 3 ensemble (12 crop models × 5 GCMs); × = Jägermeyr et al. 2021 value", fontsize=9)
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(OUT / "fig_crop_comparison.png", dpi=170)

with pd.option_context("display.width", 250, "display.max_columns", 20, "display.max_colwidth", 22):
    for c in crops:
        print(f"\n=== {c} ===")
        print(wide.xs(c, axis=1, level=1).to_string())
