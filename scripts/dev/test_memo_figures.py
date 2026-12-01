"""Offline check that the memo pages and homepage cards show what the models compute.

The figures in memos/*.html and the memo cards in index.html are typed in by hand from
scripts/rtx_dcf.py and scripts/ttwo_model.py. Change a model input and this fails until
every page is updated. Run: python scripts/dev/test_memo_figures.py
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import rtx_dcf as rtx  # noqa: E402
import ttwo_model as tt  # noqa: E402

failed = []


def need(page, values, fmt):
    text = (REPO / page).read_text(encoding="utf-8")
    for v in values:
        s = fmt(v)
        if s not in text:
            failed.append(f"{page}: missing {s}")


two = lambda v: f"{v:.2f}"
card = lambda v: f"${v:.0f}"

# RTX: scenarios, multiples cross check, both grid rows the page prints
r = {k: rtx.dcf(p) for k, p in rtx.PATHS.items()}
pe_val = rtx.multiples(rtx.W_COMMERCIAL)[1]
grid = [rtx.dcf(rtx.PATHS["Base"], w, g) for w in (rtx.WACC - 0.01, rtx.WACC, rtx.WACC + 0.01)
        for g in (0.02, 0.025, 0.03, 0.035, 0.04)]
need("memos/rtx.html", [*r.values(), pe_val, *grid], two)
need("index.html", [r["Bear"], r["Base"], r["Bull"], pe_val], card)

# TTWO: scenarios, weighted value, EA cross check, both grids
t = {k: tt.dcf(*v) for k, v in tt.SCENARIOS.items()}
weighted = sum(tt.WEIGHTS[k] * t[k] for k in t)
base_b = tt.SCENARIOS["Base"][0]
ea = (base_b[0] * tt.SCENARIOS["Base"][1] * 55.0 / 2.323 * 168.32 / 210 - tt.NET_DEBT) / tt.SHARES_DILUTED
waccs = [tt.WACC + d for d in (-0.01, -0.005, 0, 0.005, 0.01)]
grid_m = [tt.dcf(base_b, m, w) for w in waccs for m in (0.16, 0.19, 0.22, 0.25, 0.28)]
grid_g = [tt.dcf(*tt.SCENARIOS["Base"], w, g) for w in waccs for g in (0.02, 0.025, 0.03, 0.035, 0.04)]
need("memos/ttwo.html", [*t.values(), weighted, ea, *grid_m, *grid_g], two)
need("memos/ttwo.html", [tt.WACC * 100], lambda v: f"{v:.2f}%")
need("index.html", [t["Bear"], t["Base"], t["Bull"], weighted, ea], card)

if failed:
    print("FAIL\n  " + "\n  ".join(failed))
    sys.exit(1)
print("PASS: memo pages and homepage cards match both models.")
