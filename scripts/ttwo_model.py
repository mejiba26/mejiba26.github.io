"""Take-Two Interactive (TTWO) free cash flow valuation, December 2026.

Every input is stated here with its source so the memo (memos/ttwo.html) can be
rerun by hand: python scripts/ttwo_model.py. No network calls; figures are as of
the dates noted. $ in billions unless stated. Take-Two's fiscal year ends March 31
(FY28 = April 2027 to March 2028).
"""

PRICE = 237.61  # close Nov 30, 2026, Take-Two IR stock page
SHARES_DILUTED = 0.1895  # billions, FY27 GAAP diluted share count, Q2 FY27 release (Nov 9, 2026)
SHARES_BASIC = 0.1872    # outstanding Sep 30, 2026, Q2 FY27 release

# Balance sheet Sep 30, 2026 (Q2 FY27 release): short term + long term debt, cash + short term investments
DEBT = 0.6292 + 1.8906
CASH = 1.1494 + 0.5242
NET_DEBT = DEBT - CASH

# FY27 remaining cash flow (Oct 2026 to Mar 2027). Guide: operating cash flow "over $1,000M", capex ~$290M;
# first half operating cash flow was -$173.5M (Q2 FY27 release). Capex assumed split evenly by half.
# shortcut: uses the guide's floor, so a beat in the launch quarter is not counted.
FCF_H2_FY27 = (1.000 + 0.1735) - 0.290 / 2

# Scenario drivers, FY28 to FY31: net bookings ($B) and free cash flow margin on net bookings.
# Margin anchor: in the GTA V Online peak years Take-Two turned 28.8% (FY19: 843.5 / 2,929) and
# 22.9% (FY20: 685.7 / 2,990) of net bookings into operating cash (FY20 8-K, May 20, 2020);
# FY27 guidance implies ~12%. Capex runs ~3.6% of bookings (FY27 guide 290 / 8,100).
SCENARIOS = {
    #        FY28  FY29  FY30  FY31   FCF margin   what it requires
    "Bear": ([9.0, 8.8, 8.8, 9.0], 0.15),   # Online modest, core keeps shrinking
    "Base": ([9.8, 9.3, 9.6, 9.9], 0.22),   # Online 2-3x GTA V Online, GTA V era cash margins
    "Bull": ([11.0, 12.0, 12.5, 13.0], 0.28),  # Online 5x+ GTA V Online, margins above the GTA V era
}
WEIGHTS = {"Bear": 0.20, "Base": 0.40, "Bull": 0.40}
G = 0.030  # terminal growth, same as the RTX memo

# WACC: 10y Treasury 4.92% and Damodaran implied ERP 4.20% (same as the RTX memo, Dec 1, 2026);
# beta 0.92 (Admirals, Nov 19, 2026). Pre tax cost of debt = FY26 interest expense 151.4 / 2,500
# senior notes (10-K FY26). Statutory 21% tax: the GAAP effective rate (-50.8%) is not meaningful.
KE = 0.0492 + 0.92 * 0.0420
KD = (0.1514 / 2.500) * (1 - 0.21)
E = PRICE * SHARES_BASIC
W_E = E / (E + DEBT)
WACC = W_E * KE + (1 - W_E) * KD

# Valuation date Dec 1, 2026: H2 FY27 cash lands ~0.33 years out, FY28 ~1.33, and so on.
T0 = 0.33


def dcf(bookings, margin, wacc=WACC, g=G, detail=False):
    assert g < wacc
    pv = FCF_H2_FY27 / (1 + wacc) ** T0
    rows = []
    for i, b in enumerate(bookings):
        t = T0 + 1 + i
        f = b * margin
        rows.append((2028 + i, b, f, f / (1 + wacc) ** t))
        pv += rows[-1][3]
    tv = rows[-1][2] * (1 + g) / (wacc - g)
    pv_tv = tv / (1 + wacc) ** (T0 + len(bookings))
    ev = pv + pv_tv
    per_share = (ev - NET_DEBT) / SHARES_DILUTED
    if detail:
        return rows, tv, pv_tv, ev, per_share
    return per_share


def implied_margin(bookings, target=PRICE):
    """FCF margin on the given bookings path at which the model equals the price (bisection)."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if dcf(bookings, mid) < target else (lo, mid)
    return mid


if __name__ == "__main__":
    # self check: no H2 cash, one year, zero growth is a plain perpetuity discounted from T0 + 1
    saved, FCF_H2_FY27 = FCF_H2_FY27, 0.0
    f = 10.0 * 0.2
    expect = (f / (1 + 0.10) ** (T0 + 1) + f / 0.10 / (1 + 0.10) ** (T0 + 1) - NET_DEBT) / SHARES_DILUTED
    assert abs(dcf([10.0], 0.2, 0.10, 0.0) - expect) < 1e-9
    FCF_H2_FY27 = saved
    assert abs(dcf(SCENARIOS["Base"][0], implied_margin(SCENARIOS["Base"][0])) - PRICE) < 0.01

    print(f"Net debt {NET_DEBT:.3f}  H2 FY27 FCF {FCF_H2_FY27:.3f}")
    print(f"Ke {KE:.2%}  Kd after tax {KD:.2%}  E {E:.1f}  weight E {W_E:.1%}  WACC {WACC:.2%}")
    rows, tv, pv_tv, ev, ps = dcf(*SCENARIOS["Base"], detail=True)
    for y, b, fcf, p in rows:
        print(f"  FY{y % 100}  bookings {b:.1f}  FCF {fcf:.3f}  pv {p:.3f}")
    print(f"TV {tv:.2f}  PV TV {pv_tv:.2f} ({pv_tv / ev:.0%} of EV)  EV {ev:.2f}  per share {ps:.2f}")
    vals = {k: dcf(*v) for k, v in SCENARIOS.items()}
    for k, v in vals.items():
        print(f"{k}: {v:.2f} ({v / PRICE - 1:+.1%})")
    w = sum(WEIGHTS[k] * vals[k] for k in vals)
    print(f"Weighted 20/40/40: {w:.2f} ({w / PRICE - 1:+.1%})")
    c = 0.25 * vals["Bear"] + 0.5 * vals["Base"] + 0.25 * vals["Bull"]
    print(f"Weighted 25/50/25: {c:.2f} ({c / PRICE - 1:+.1%})")
    m = implied_margin(SCENARIOS["Base"][0])
    print(f"Price implies FCF margin {m:.1%} on base bookings, FY31 FCF {SCENARIOS['Base'][0][-1] * m:.2f}")
    print("Grid, base bookings, WACC by FCF margin")
    for wc in (WACC - 0.01, WACC - 0.005, WACC, WACC + 0.005, WACC + 0.01):
        print(f"  {wc:.2%} " + " ".join(f"{dcf(SCENARIOS['Base'][0], mg, wc):7.2f}" for mg in (0.16, 0.19, 0.22, 0.25, 0.28)))
    print("Grid, base path, WACC by terminal growth")
    for wc in (WACC - 0.01, WACC - 0.005, WACC, WACC + 0.005, WACC + 0.01):
        print(f"  {wc:.2%} " + " ".join(f"{dcf(*SCENARIOS['Base'], wc, g):7.2f}" for g in (0.02, 0.025, 0.03, 0.035, 0.04)))
    print(f"Street check: price / Oppenheimer FY28 EPS 12.29 = {PRICE / 12.29:.1f}x")
    # Precedent: EA take-private, ~$55B EV at $210/share, closed Aug 2026 (Game Informer). EA FY26 FCF
    # 2.323 on 8.026 bookings (EA 8-K, May 5, 2026). Unaffected price 168.32 strips the control premium.
    # shortcut: scales the whole EV by the share premium, so EA's net debt is ignored; fine for a cross-check.
    ea_mult = 55.0 / 2.323
    ea_unaff = ea_mult * 168.32 / 210
    fcf28 = SCENARIOS["Base"][0][0] * SCENARIOS["Base"][1]
    print(f"EA FCF margin {2.323 / 8.026:.1%}  EV/FCF deal {ea_mult:.1f}x  unaffected {ea_unaff:.1f}x")
    for lab, mlt in (("deal", ea_mult), ("unaffected", ea_unaff)):
        print(f"  TTWO base FY28 FCF x EA {lab}: {(fcf28 * mlt - NET_DEBT) / SHARES_DILUTED:.2f}")
