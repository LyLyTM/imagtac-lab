"""Exact toy models of imagined touch from visual geometry.

Every quantity is a Fraction.  The lab is inspired by the abstract of
4DTac (arXiv:2612.36281): pseudo-tactile signals are synthesized from
object geometry and pose, a renderer infers them from camera-derived
scene geometry and robot kinematics alone (no tactile sensor at
deployment), and the authors report UniVTAC 78.8% -> 82.8%,
Code-as-Policies 64.0% -> 97.4%, and zero-shot real UR5 success
63.3% -> 73.3%.  Nothing here reproduces the authors' system, renderer,
tasks, or numbers; the grasp model below is defined from scratch so
that every census can be enumerated exactly.

Model (two-finger parallel gripper, one cross-section):

- Object of true width ``w`` centred at true offset ``e`` from the
  gripper centre.  The policy commands an aperture; equivalently it
  commands a *squeeze* ``s = w - aperture`` (s > 0 means the fingers
  would overlap the object by s in total).
- Finger penetrations are ``p_left = s/2 - e`` and ``p_right = s/2 + e``
  (negative means a gap).  Normal force per finger is ``k * max(p, 0)``
  for contact stiffness ``k``.
- A grasp succeeds iff both fingers touch (min penetration > 0),
  friction holds the tangential load ``W``: ``mu * (N_left + N_right)
  >= W``, and neither side is crushed: ``max penetration <= p_damage``.
  One-sided contact pushes the object away and counts as failure.

Policies differ only in what they know when choosing ``s``:

- ``fixed``       -- geometry-only open loop: one squeeze for all scenes.
- ``imagined``    -- pseudo-tactile from estimated geometry: knows
  estimates ``e_hat``, ``w_hat`` (camera pose/width, possibly wrong),
  targets a minimum penetration ``p_star`` on the estimated scene, and
  assumes nominal friction/stiffness/load.  It cannot observe the true
  ``mu``, ``k`` or ``W`` -- those are not geometry.
- ``oracle``      -- true tactile: knows e, w, mu, k, W and picks a
  feasible squeeze whenever one exists.
- ``no_contact``  -- squeeze <= 0 baseline (never touches).

Questions the models isolate:

1. How wide is the feasible squeeze window, and what eats it?
2. Which failures are invisible to geometry by construction
   (friction / stiffness / load identifiability)?
3. How do pose- and width-estimation errors map into slip vs crush?
4. When does imagined touch beat a well-tuned fixed squeeze, and when
   does estimate noise make it worse?
5. Does closing in many imagined-feedback steps correct a biased
   geometry estimate the way true tactile feedback would?
6. What does quantizing the rendered pseudo-tactile signal cost?
"""

from fractions import Fraction
from itertools import product

F = Fraction


# --------------------------------------------------------------------------
# Grasp primitives (exact)
# --------------------------------------------------------------------------

def penetrations(s, e):
    """(p_left, p_right) for squeeze s and centre offset e."""
    s, e = F(s), F(e)
    return s / 2 - e, s / 2 + e


def grasp_outcome(s, e, mu, k, load, p_damage):
    """Classify one grasp: 'success', 'no_contact', 'one_sided',
    'slip' or 'crush'.  Crush is checked before slip: a crushed object
    is a failure even if friction would have held it."""
    s, e, mu, k, load, p_damage = map(F, (s, e, mu, k, load, p_damage))
    p_lo = s / 2 - abs(e)
    p_hi = s / 2 + abs(e)
    if p_hi <= 0:
        return "no_contact"
    if p_lo <= 0:
        return "one_sided"
    if p_hi > p_damage:
        return "crush"
    # Both fingers touch: N_left + N_right = k * s exactly, independent
    # of the offset e.  Offset eats the contact/crush margins, not the
    # total friction budget.
    if mu * k * s < load:
        return "slip"
    return "success"


def feasible_window(e, mu, k, load, p_damage):
    """(s_min_exclusive_or_inclusive bounds) as (low, high, low_strict).

    Success needs s > 2|e| (both touch), s >= load/(mu*k) (friction),
    s <= 2*(p_damage - |e|) (no crush).  Returns None when empty.
    """
    e, mu, k, load, p_damage = map(F, (e, mu, k, load, p_damage))
    contact = 2 * abs(e)
    friction = load / (mu * k)
    high = 2 * (p_damage - abs(e))
    low = max(contact, friction)
    low_strict = contact >= friction
    if low > high or (low == high and low_strict):
        return None
    return low, high, low_strict


def window_width(e, mu, k, load, p_damage):
    w = feasible_window(e, mu, k, load, p_damage)
    if w is None:
        return F(0)
    return w[1] - w[0]


def max_offset(mu, k, load, p_damage):
    """Largest |e| for which any squeeze can succeed.

    Needs 2|e| < 2(p_damage - |e|) i.e. |e| < p_damage/2, and
    load/(mu k) <= 2(p_damage - |e|).  Returns the supremum of |e|
    (the contact bound itself is strict)."""
    mu, k, load, p_damage = map(F, (mu, k, load, p_damage))
    return min(p_damage / 2, p_damage - load / (2 * mu * k))


# --------------------------------------------------------------------------
# Policies: how s is chosen
# --------------------------------------------------------------------------

def imagined_squeeze(e_hat, w_hat, w_true, p_star):
    """Squeeze actually realised when the policy targets min penetration
    p_star on the estimated scene.

    The policy sets aperture = w_hat - 2*(p_star + |e_hat|); the true
    squeeze is w_true - aperture, so a width underestimate adds to the
    squeeze one-for-one."""
    e_hat, w_hat, w_true, p_star = map(F, (e_hat, w_hat, w_true, p_star))
    return 2 * (p_star + abs(e_hat)) + (w_true - w_hat)


def imagined_window_squeeze(e_hat, width_error, mu_nom, k_nom, load_nom,
                            p_damage):
    """Realised squeeze when the policy picks the midpoint of the
    *estimated* feasible window (estimated offset, nominal physics).

    This is the strongest geometry-only policy in the lab: with perfect
    geometry and nominal physics equal to the truth it coincides with
    the tactile oracle.  If the estimated window is empty it falls back
    to the largest squeeze that would not crush on the estimated scene.
    A width error (w_true - w_hat) shifts the realised squeeze 1:1."""
    s_est = oracle_squeeze(e_hat, mu_nom, k_nom, load_nom, p_damage)
    if s_est is None:
        s_est = max(F(0), 2 * (F(p_damage) - abs(F(e_hat))))
    return s_est + F(width_error)


def oracle_squeeze(e, mu, k, load, p_damage):
    """Midpoint of the feasible window, or None if infeasible."""
    w = feasible_window(e, mu, k, load, p_damage)
    if w is None:
        return None
    low, high, strict = w
    if low == high:
        return low
    return (low + high) / 2


def outcome_rates(cases):
    """cases: iterable of outcome strings -> dict outcome -> Fraction."""
    cases = list(cases)
    n = len(cases)
    out = {}
    for c in cases:
        out[c] = out.get(c, F(0)) + F(1, n)
    return out


# --------------------------------------------------------------------------
# Census 1: feasible window vs offset / friction
# --------------------------------------------------------------------------

def window_table(offsets, mu, k, load, p_damage):
    return [(F(e), window_width(e, mu, k, load, p_damage),
             feasible_window(e, mu, k, load, p_damage) is not None)
            for e in offsets]


# --------------------------------------------------------------------------
# Census 2: geometry-blind variables (mu, k, load) identifiability
# --------------------------------------------------------------------------

def blind_census(e, p_star, mus, ks, loads, p_damage):
    """Imagined touch with PERFECT geometry (e_hat=e, w_hat=w) over a
    grid of (mu, k, load).  The pseudo-tactile signal is identical in
    every cell -- geometry does not contain mu, k or load -- so any
    success variation across the grid is invisible to the policy."""
    s = imagined_squeeze(e, 0, 0, p_star)  # width cancels: w_hat=w_true
    cases = [grasp_outcome(s, e, mu, k, load, p_damage)
             for mu, k, load in product(mus, ks, loads)]
    return s, outcome_rates(cases), len(cases)


def safety_factor_table(e, mu_nom, k, load, p_damage, mus, factors):
    """Target squeeze = factor * (squeeze that exactly holds mu_nom).
    Raising the factor buys low-friction success with crush risk."""
    rows = []
    for factor in factors:
        s = F(factor) * load / (F(mu_nom) * F(k))
        # keep both fingers touching in this table
        s = max(s, 2 * abs(F(e)) + F(1, 100))
        rates = outcome_rates(
            grasp_outcome(s, e, mu, k, load, p_damage) for mu in mus)
        rows.append((F(factor), s, rates))
    return rows


# --------------------------------------------------------------------------
# Census 3: estimation error -> failure mode asymmetry
# --------------------------------------------------------------------------

def pose_error_census(e_true, deltas, p_star, mu, k, load, p_damage):
    """e_hat = e_true + delta for each delta; perfect width."""
    rows = []
    for d in deltas:
        s = imagined_squeeze(F(e_true) + F(d), 0, 0, p_star)
        rows.append((F(d), s,
                     grasp_outcome(s, e_true, mu, k, load, p_damage)))
    return rows


def width_error_census(e, width_errors, p_star, mu, k, load, p_damage):
    """width_errors are (w_true - w_hat); perfect pose."""
    rows = []
    for dw in width_errors:
        s = imagined_squeeze(e, 0, dw, p_star)
        rows.append((F(dw), s,
                     grasp_outcome(s, e, mu, k, load, p_damage)))
    return rows


def error_grid_census(e_values, delta_values, dw_values, p_star,
                      mu, k, load, p_damage):
    """Full census over true offset x pose error x width error."""
    cases = []
    for e, d, dw in product(e_values, delta_values, dw_values):
        s = imagined_squeeze(F(e) + F(d), 0, dw, p_star)
        cases.append(grasp_outcome(s, e, mu, k, load, p_damage))
    return outcome_rates(cases), len(cases)


# --------------------------------------------------------------------------
# Census 4: imagined vs best fixed squeeze, as estimate noise grows
# --------------------------------------------------------------------------

def best_fixed(e_values, s_grid, mu, k, load, p_damage):
    """Best fixed squeeze over the offset population (oracle-tuned
    open loop -- the strongest geometry-only baseline)."""
    best = None
    for s in s_grid:
        rates = outcome_rates(
            grasp_outcome(s, e, mu, k, load, p_damage) for e in e_values)
        succ = rates.get("success", F(0))
        if best is None or succ > best[1]:
            best = (F(s), succ, rates)
    return best


def imagined_vs_fixed(e_values, noise_values, p_star, mu, k, load,
                      p_damage, s_grid):
    """For each pose-noise magnitude d, e_hat = e + d and e - d are
    equally likely (two-point noise).  Compare against best fixed."""
    _, fixed_succ, _ = best_fixed(e_values, s_grid, mu, k, load, p_damage)
    rows = []
    for d in noise_values:
        cases = []
        for e in e_values:
            for sign in (1, -1):
                s = imagined_squeeze(F(e) + sign * F(d), 0, 0, p_star)
                cases.append(grasp_outcome(s, e, mu, k, load, p_damage))
        rows.append((F(d), outcome_rates(cases).get("success", F(0)),
                     fixed_succ))
    return rows


def best_fixed_aperture(w_values, e_values, a_grid, mu, k, load,
                        p_damage):
    """Best single commanded aperture over a population of object
    widths and offsets.  Unlike a fixed *squeeze* (which already
    adapts to width), a fixed aperture cannot: squeeze = w - aperture
    drifts one-for-one with object width."""
    best = None
    for a in a_grid:
        rates = outcome_rates(
            grasp_outcome(F(w) - F(a), e, mu, k, load, p_damage)
            for w in w_values for e in e_values)
        succ = rates.get("success", F(0))
        if best is None or succ > best[1]:
            best = (F(a), succ, rates)
    return best


def oracle_rate(e_values, mu, k, load, p_damage):
    cases = []
    for e in e_values:
        s = oracle_squeeze(e, mu, k, load, p_damage)
        cases.append("infeasible" if s is None else
                     grasp_outcome(s, e, mu, k, load, p_damage))
    return outcome_rates(cases)


# --------------------------------------------------------------------------
# Census 5: multi-step closing -- biased estimate vs true feedback
# --------------------------------------------------------------------------

def closing_final_error(bias, steps, step_noise=0):
    """Final |e_hat - e| after `steps` closing increments.

    Imagined feedback re-renders from the same geometry estimate, so a
    constant bias b survives every step unchanged; only independent
    per-step noise averages down (modelled as step_noise / steps for
    the mean of the renders).  True tactile feedback measures the real
    penetration each step, so its residual is one step increment,
    modelled here by the caller passing bias=0, step_noise=increment.
    """
    return abs(F(bias)) + F(step_noise) / steps


def closing_table(bias, increment, step_counts, e, p_star, mu, k, load,
                  p_damage):
    """Success of imagined-feedback closing (bias b, no averaging gain)
    vs tactile-feedback closing (residual = increment / steps is NOT
    assumed; tactile residual is the last increment size, and the
    increment itself shrinks as increment/steps under a halving-free
    schedule of equal increments summing to the same travel)."""
    rows = []
    for n in step_counts:
        # Imagined: estimate error stays b however many steps.
        s_img = imagined_squeeze(F(e) + F(bias), 0, 0, p_star)
        out_img = grasp_outcome(s_img, e, mu, k, load, p_damage)
        # Tactile: controller stops when measured min penetration hits
        # p_star; with equal increments of size increment/n the final
        # overshoot is at most one increment, taken as exactly
        # increment/n in this toy (worst case alignment).
        s_tac = 2 * (F(p_star) + abs(F(e))) + F(increment) / n
        out_tac = grasp_outcome(s_tac, e, mu, k, load, p_damage)
        rows.append((n, out_img, out_tac, F(increment) / n))
    return rows


# --------------------------------------------------------------------------
# Census 6: quantizing the rendered pseudo-tactile signal
# --------------------------------------------------------------------------

def quantize(x, q):
    """Round x to the nearest multiple of q (ties toward zero)."""
    x, q = F(x), F(q)
    n = x / q
    floor = n.numerator // n.denominator
    frac = n - floor
    if frac > F(1, 2):
        floor += 1
    elif frac == F(1, 2) and x < 0:
        floor += 1
    return floor * q


def quantization_census(e_values, q_values, p_star, mu, k, load, p_damage):
    """Policy sees e_hat = quantize(e, q) (rendered signal resolution)
    with otherwise perfect geometry."""
    rows = []
    for q in q_values:
        cases = []
        for e in e_values:
            s = imagined_squeeze(quantize(e, q), 0, 0, p_star)
            cases.append(grasp_outcome(s, e, mu, k, load, p_damage))
        rows.append((F(q), outcome_rates(cases)))
    return rows


# --------------------------------------------------------------------------
# Census 7: pressure concentration -- what the signal shape hides
# --------------------------------------------------------------------------

def pressure_ratio(s, e):
    """p_max / p_min (both touching); None otherwise.  Total friction
    is offset-independent, but peak pressure is not."""
    p_lo = F(s) / 2 - abs(F(e))
    p_hi = F(s) / 2 + abs(F(e))
    if p_lo <= 0:
        return None
    return p_hi / p_lo


def contact_patch(s, e, finger_width):
    """Toy contact area: each finger's patch grows linearly with its
    penetration up to the finger width, area_i = width * min(p_i, 1)
    in units where penetration 1 saturates the patch.  Returns
    (area_left, area_right); a saturated patch stops reporting deeper
    penetration -- the rendered signal clips exactly where crush risk
    grows."""
    areas = []
    for p in penetrations(s, e):
        areas.append(F(finger_width) * min(max(p, F(0)), F(1)))
    return tuple(areas)
