"""Print the eight exact tables behind the README findings.

Run: python3 -m benchmarks.bench

Canonical scene unless stated: p_damage = 1, mu = 1/2, k = 10,
load = 4, so friction needs squeeze s >= 4/5 and crush starts at
s/2 + |e| > 1.
"""

from fractions import Fraction as F

from imagtac.core import (
    best_fixed,
    best_fixed_aperture,
    blind_census,
    closing_table,
    contact_patch,
    error_grid_census,
    grasp_outcome,
    imagined_window_squeeze,
    max_offset,
    oracle_rate,
    outcome_rates,
    pose_error_census,
    pressure_ratio,
    safety_factor_table,
    width_error_census,
    window_table,
)

MU, K, LOAD, PD = F(1, 2), F(10), F(4), F(1)


def pct(fr):
    return f"{float(fr) * 100:.2f}%"


def rates_str(rates):
    order = ["success", "slip", "one_sided", "crush", "no_contact",
             "infeasible"]
    return " ".join(f"{o} {pct(rates[o])}" for o in order if o in rates)


def table1():
    print("== 1. Feasible squeeze window vs centre offset ==")
    for e, width, ok in window_table(
            [F(i, 20) for i in range(0, 13)], MU, K, LOAD, PD):
        print(f"  |e|={float(e):.2f}: width {float(width):.3f} "
              f"{'feasible' if ok else 'INFEASIBLE'}")
    print(f"  max |e| supremum = {max_offset(MU, K, LOAD, PD)} "
          f"(contact bound strict)")
    for mu in (F(1, 5), F(3, 10), F(1, 2), F(1)):
        print(f"  mu={float(mu):.2f}: max |e| = "
              f"{float(max_offset(mu, K, LOAD, PD)):.3f}")


def table2():
    print("== 2. Geometry-blind census: perfect geometry, (mu,k,load) grid ==")
    s, rates, n = blind_census(
        F(1, 4), F(1, 2),
        mus=[F(1, 5), F(3, 10), F(1, 2), F(4, 5)],
        ks=[2, 5, 10, 20], loads=[2, 4, 8], p_damage=PD)
    print(f"  e=1/4, p_star=1/2 -> s={s}; {n} cells, identical "
          f"pseudo-tactile signal in every cell")
    print(f"  {rates_str(rates)}")
    print("  safety factor on nominal-mu squeeze (e=1/4, mu grid):")
    mus = [F(i, 20) for i in range(2, 21, 2)]
    for factor, s, rates in safety_factor_table(
            F(1, 4), MU, K, LOAD, PD, mus,
            [F(1), F(5, 4), F(3, 2), F(7, 4), F(2), F(5, 2)]):
        print(f"    factor {float(factor):.2f} s={float(s):.3f}: "
              f"{rates_str(rates)}")


def table3():
    print("== 3. Estimation error -> failure mode (p_star=1/2) ==")
    deltas = [F(i, 8) for i in range(-4, 5)]
    print("  pose error, e_true=1/4:")
    for d, s, out in pose_error_census(F(1, 4), deltas, F(1, 2),
                                       MU, K, LOAD, PD):
        print(f"    delta={float(d):+.3f} s={float(s):.3f} {out}")
    print("  pose error, e_true=0:")
    for d, s, out in pose_error_census(F(0), deltas, F(1, 2),
                                       MU, K, LOAD, PD):
        print(f"    delta={float(d):+.3f} s={float(s):.3f} {out}")
    print("  width error (w_true - w_hat), e=1/4:")
    for dw, s, out in width_error_census(
            F(1, 4), [F(i, 8) for i in range(-6, 7)], F(1, 2),
            MU, K, LOAD, PD):
        print(f"    dw={float(dw):+.3f} s={float(s):.3f} {out}")


def table4():
    print("== 4. Error grid census (e x pose error x width error) ==")
    rates, n = error_grid_census(
        [F(i, 8) for i in range(-3, 4)],
        [F(i, 8) for i in range(-2, 3)],
        [F(i, 8) for i in range(-2, 3)],
        F(1, 2), MU, K, LOAD, PD)
    print(f"  {n} cells, p_star policy: {rates_str(rates)}")
    # Same grid, window-midpoint imagined policy.
    cases = []
    for e in [F(i, 8) for i in range(-3, 4)]:
        for d in [F(i, 8) for i in range(-2, 3)]:
            for dw in [F(i, 8) for i in range(-2, 3)]:
                s = imagined_window_squeeze(e + d, dw, MU, K, LOAD, PD)
                cases.append(grasp_outcome(s, e, MU, K, LOAD, PD))
    print(f"  {len(cases)} cells, window policy: "
          f"{rates_str(outcome_rates(cases))}")


def table5():
    print("== 5. Where imagined touch earns: adapting aperture to width ==")
    e_values = [F(i, 16) for i in range(-8, 9)]
    s_grid = [F(i, 20) for i in range(0, 41)]
    s_best, succ, _ = best_fixed(e_values, s_grid, MU, K, LOAD, PD)
    print(f"  one width, offsets -1/2..1/2: best fixed squeeze "
          f"s={s_best} success {pct(succ)} = oracle "
          f"{rates_str(oracle_rate(e_values, MU, K, LOAD, PD))}")
    w_values = [F(3) + F(i, 4) for i in range(9)]
    a_best, succ_a, rates_a = best_fixed_aperture(
        w_values, e_values, [F(i, 20) for i in range(0, 121)],
        MU, K, LOAD, PD)
    print(f"  widths 3..5 step 1/4: best fixed aperture a={a_best} "
          f"success {pct(succ_a)} ({rates_str(rates_a)})")
    for d in [F(i, 16) for i in range(0, 9)]:
        cases = []
        for e in e_values:
            for sign in (1, -1):
                s = imagined_window_squeeze(e + sign * d, 0, MU, K, LOAD, PD)
                cases.append(grasp_outcome(s, e, MU, K, LOAD, PD))
        print(f"  imagined window, pose noise |delta|={float(d):.4f}: "
              f"{rates_str(outcome_rates(cases))}")
    for d in [F(i, 8) for i in range(0, 7)]:
        cases = []
        for e in e_values:
            for sign in (1, -1):
                s = imagined_window_squeeze(e, sign * d, MU, K, LOAD, PD)
                cases.append(grasp_outcome(s, e, MU, K, LOAD, PD))
        print(f"  imagined window, width error |dw|={float(d):.3f}: "
              f"{rates_str(outcome_rates(cases))}")


def table6():
    print("== 6. Multi-step closing: biased geometry vs tactile feedback ==")
    for bias in (F(1, 8), F(1, 4), F(-1, 4)):
        print(f"  bias={bias}, e=1/4, p_star=3/8:")
        for n, out_img, out_tac, resid in closing_table(
                bias, F(1, 2), [1, 2, 4, 8, 16], F(1, 4), F(3, 8),
                MU, K, LOAD, PD):
            print(f"    steps={n:2d}: imagined {out_img}, "
                  f"tactile {out_tac} (residual {float(resid):.4f})")


def table7():
    print("== 7. Quantized rendered signal ==")
    from imagtac.core import quantize
    # Pose quantization only bites when the feasible window is narrow
    # (low friction): mu=3/10 needs s >= 4/3.
    e_values = [F(i, 64) for i in range(-32, 33)]
    for mu in (F(1, 2), F(3, 10)):
        for q in [F(1, 16), F(1, 8), F(1, 4), F(1, 2)]:
            cases = []
            for e in e_values:
                s = imagined_window_squeeze(quantize(e, q), 0, mu, K,
                                            LOAD, PD)
                cases.append(grasp_outcome(s, e, mu, K, LOAD, PD))
            print(f"  pose q={float(q):.4f} mu={float(mu):.2f}: "
                  f"{rates_str(outcome_rates(cases))}")
    # Width quantization: w_hat = quantize(w_true, q).
    for q in [F(1, 4), F(1, 2), F(1)]:
        cases = []
        for ei in range(-8, 9):
            e = F(ei, 32)
            for wi in range(0, 33):
                w = F(4) + F(wi, 32)
                s = imagined_window_squeeze(e, w - quantize(w, q),
                                            MU, K, LOAD, PD)
                cases.append(grasp_outcome(s, e, MU, K, LOAD, PD))
        print(f"  width q={float(q):.3f}: {rates_str(outcome_rates(cases))}")


def table8():
    print("== 8. Pressure concentration & patch saturation (s=6/5) ==")
    s = F(6, 5)
    for e in [F(i, 20) for i in range(0, 12)]:
        ratio = pressure_ratio(s, e)
        a_lo, a_hi = contact_patch(s, e, 1)
        print(f"  |e|={float(e):.2f}: p_max/p_min="
              f"{'--' if ratio is None else f'{float(ratio):.2f}'} "
              f"patch areas {float(a_lo):.2f}/{float(a_hi):.2f} "
              f"outcome {grasp_outcome(s, e, MU, K, LOAD, PD)}")


if __name__ == "__main__":
    for fn in (table1, table2, table3, table4, table5, table6, table7,
               table8):
        fn()
        print()
