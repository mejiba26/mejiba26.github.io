"""RTX free cash flow valuation, December 2026 update.

Every input is stated here with its source so the memo (memos/rtx.html) can be
rerun by hand: python scripts/rtx_dcf.py. No network calls; figures are as of
the dates noted. $ in billions unless stated.
"""

# Free cash flow, RTX releases: Q4 2025 3.195, Q1 2026 1.309 (6M less Q2), Q2 2.878, Q3 2.119
FCF_TTM = 3.195 + 1.309 + 2.878 + 2.119
# Normalization: add back Pratt powder metal compensation (about 1.0 + 0.17 + 0.15 + 0.165,
# earnings calls), remove the one off IEEPA tariff recovery in Q3 2026 (about 0.3, Q3 release).
POWDER_METAL = 1.0 + 0.17 + 0.15 + 0.165
IEEPA = 0.30
FCF0 = FCF_TTM + POWDER_METAL - IEEPA

# Growth paths 2027 to 2030: 2027 = consensus revenue growth (Yahoo, 23 analysts:
# low, average, high), tapered evenly to a long run nominal rate by 2030.
PATHS = {
    "Bear": [0.038, 0.035, 0.033, 0.030],
    "Base": [0.079, 0.066, 0.053, 0.040],
    "Bull": [0.110, 0.090, 0.070, 0.050],
}
G = 0.030  # terminal growth, same as the 2024 model

# Balance sheet, Sep 30, 2026 (Q3 2026 release)
DEBT = 0.210 + 5.679 + 31.490
CASH = 9.173
TAX = 0.187                      # TTM effective rate
PENSION = 1.913 * (1 - TAX)      # after tax
NCI = 1.714 + 0.028              # noncontrolling interest, book value
PM_LEFT = 0.4                    # remaining powder metal payments, estimate
CLAIMS = DEBT - CASH + PENSION + NCI + PM_LEFT
SHARES_DILUTED = 1.3681          # Q3 2026 diluted weighted average
SHARES_BASIC = 1.3494
PRICE = 199.17                   # close, Dec 1, 2026

# WACC: 10y Treasury 4.92%, Damodaran implied ERP 4.20% (Oct 1, 2026), 2y weekly beta 0.69,
# pre tax cost of debt 4.16% (TTM interest 1.62 / debt 38.9)
KE = 0.0492 + 0.69 * 0.0420
KD = 0.0416 * (1 - TAX)
E = PRICE * SHARES_BASIC
W_E = E / (E + DEBT)
WACC = W_E * KE + (1 - W_E) * KD


def dcf(growth, wacc=WACC, g=G, detail=False):
    assert g < wacc
    f, rows, pv = FCF0, [], 0.0
    for t, r in enumerate(growth, 1):  # 2027..2030, year end discounting
        f *= 1 + r
        rows.append((2026 + t, r, f, f / (1 + wacc) ** t))
        pv += rows[-1][3]
    tv = f * (1 + g) / (wacc - g)
    pv_tv = tv / (1 + wacc) ** len(growth)
    ev = pv + pv_tv
    per_share = (ev - CLAIMS) / SHARES_DILUTED
    if detail:
        return rows, tv, pv_tv, ev, per_share
    return per_share


# Peer multiples, Yahoo Finance Dec 1, 2026: forward P/E (next year EPS), EV/EBITDA (TTM)
DEFENSE = {"LMT": (18.20, 15.78), "GD": (19.17, 15.05), "NOC": (18.70, 12.72)}
COMMERCIAL = {"GE": (35.75, 30.46), "HWM": (33.48, 30.13), "SAF.PA": (23.94, 20.44)}
EPS_2027, EBITDA_TTM = 8.0916, 16.96
W_COMMERCIAL = 176 / 340  # commercial share of the $340B backlog, Q3 2026


def median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2]


def multiples(w_c):
    pe = w_c * median(v[0] for v in COMMERCIAL.values()) + (1 - w_c) * median(v[0] for v in DEFENSE.values())
    ev = w_c * median(v[1] for v in COMMERCIAL.values()) + (1 - w_c) * median(v[1] for v in DEFENSE.values())
    return pe, pe * EPS_2027, ev, (ev * EBITDA_TTM - CLAIMS) / SHARES_DILUTED


if __name__ == "__main__":
    # self check: one year, zero growth, zero terminal growth is a plain perpetuity
    assert abs(dcf([0.0], 0.10, 0.0) - (FCF0 / 0.10 - CLAIMS) / SHARES_DILUTED) < 1e-9

    print(f"FCF TTM {FCF_TTM:.3f}  normalized {FCF0:.3f}  claims {CLAIMS:.3f}")
    print(f"Ke {KE:.2%}  Kd after tax {KD:.2%}  E {E:.1f}  weight E {W_E:.1%}  WACC {WACC:.2%}")
    rows, tv, pv_tv, ev, ps = dcf(PATHS["Base"], detail=True)
    for y, r, f, p in rows:
        print(f"  {y}  {r:.1%}  {f:.3f}  pv {p:.3f}")
    print(f"TV {tv:.2f}  PV TV {pv_tv:.2f}  EV {ev:.2f}  equity {ev - CLAIMS:.2f}  per share {ps:.2f}")
    for k, p in PATHS.items():
        v = dcf(p)
        print(f"{k}: {v:.2f} ({v / PRICE - 1:+.1%})")
    print(f"12 months forward, base, before dividends: {dcf(PATHS['Base']) * (1 + KE):.2f}")
    print("Grid, base path, WACC by terminal growth")
    for w in (WACC - 0.01, WACC - 0.005, WACC, WACC + 0.005, WACC + 0.01):
        print(f"  {w:.2%} " + " ".join(f"{dcf(PATHS['Base'], w, g):7.2f}" for g in (0.02, 0.025, 0.03, 0.035, 0.04)))
    for lab, w in (("defense only", 0.0), ("backlog mix", W_COMMERCIAL)):
        pe, v_pe, evm, v_ev = multiples(w)
        print(f"{lab}: P/E {pe:.2f}x -> {v_pe:.2f}   EV/EBITDA {evm:.2f}x -> {v_ev:.2f}")
