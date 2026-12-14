"""Funnel v0 and baseline selectors, for offline replay on a reference sweep (D3, D7).

Setting: K configurations (here: generators alone). One evaluation = one matched pair answered once by one
configuration (2 model calls), scored 1 if both twins are right. A replay draws, for each configuration,
its sweep results in a random order without replacement, so a selector only "buys" results that were
really measured. Cost of an evaluation = that configuration's measured mean cost per pair in the sweep.

Selectors
- brute_force: every configuration on every item. The reference.
- arm_elimination: successive elimination (Even-Dar et al. 2006), the AgentOpt "Arm Elimination" baseline as
  described in its paper (no AgentOpt code used). Each round evaluates every surviving arm once and drops arms
  whose upper confidence bound is below the best lower bound (Hoeffding, union bound over arms and rounds).
- ucb_e: UCB-E (Audibert, Bubeck, Munos 2010), the AgentOpt baseline's single-role form. Pulls the arm with
  the highest mean + sqrt(a / n). No stopping rule of its own; it is given a budget and recommends the arm
  with the highest mean.
- funnel: Beta-Bernoulli posterior per arm with an optional prior from earlier runs (D2 step 2), top-two
  Thompson sampling to pick the next evaluation (D2 step 3), and a Monte Carlo stopping rule (D2 step 4):
  stop when the estimated probability that the leader is within eps of the best arm reaches 1 - delta.
"""
import math
import numpy as np


class Pool:
    """Measured results per arm, served in a random order without replacement."""

    def __init__(self, results: dict, cost: dict, rng: np.random.Generator):
        self.arms = sorted(results)
        self.queue = {a: list(rng.permutation(results[a])) for a in self.arms}
        self.cost = cost
        self.n_evals = 0
        self.spent = 0.0

    def left(self, a):
        return len(self.queue[a])

    def pull(self, a) -> int:
        self.n_evals += 1
        self.spent += self.cost[a]
        return int(self.queue[a].pop())


def brute_force(pool: Pool, **_):
    s = {a: 0 for a in pool.arms}
    n = {a: 0 for a in pool.arms}
    for a in pool.arms:
        while pool.left(a):
            s[a] += pool.pull(a); n[a] += 1
    return max(pool.arms, key=lambda a: s[a] / n[a])


def arm_elimination(pool: Pool, delta=0.05, eps=0.0, **_):
    alive = list(pool.arms)
    s = {a: 0 for a in alive}
    n = {a: 0 for a in alive}
    r = 0
    K = len(alive)
    while len(alive) > 1 and all(pool.left(a) for a in alive):
        r += 1
        for a in alive:
            s[a] += pool.pull(a); n[a] += 1
        rad = math.sqrt(math.log(4 * K * r * r / delta) / (2 * r))
        best_lcb = max(s[a] / n[a] for a in alive) - rad
        alive = [a for a in alive if s[a] / n[a] + rad >= best_lcb]
        lead = max(alive, key=lambda a: s[a] / n[a])
        if eps and all(s[a] / n[a] + rad <= s[lead] / n[lead] - rad + eps for a in alive if a != lead):
            break                            # epsilon-good stop: nobody can beat the leader by more than eps
    return max(alive, key=lambda a: s[a] / n[a])


def ucb_e(pool: Pool, budget: int, a_param=2.0, **_):
    s = {a: 0 for a in pool.arms}
    n = {a: 0 for a in pool.arms}
    for a in pool.arms:                      # one pull each to start
        s[a] += pool.pull(a); n[a] += 1
    while pool.n_evals < budget:
        cands = [a for a in pool.arms if pool.left(a)]
        if not cands:
            break
        a = max(cands, key=lambda x: s[x] / n[x] + math.sqrt(a_param / n[x]))
        s[a] += pool.pull(a); n[a] += 1
    return max(pool.arms, key=lambda a: s[a] / n[a])


def funnel(pool: Pool, rng: np.random.Generator, prior: dict | None = None, eps=0.02, delta=0.05,
           draws=2000, check_every=8, max_evals=None, **_):
    arms = pool.arms
    alpha = np.array([1.0 + (prior or {}).get(a, (0, 0))[0] for a in arms])
    beta = np.array([1.0 + (prior or {}).get(a, (0, 0))[1] for a in arms])
    n = np.zeros(len(arms))
    step = 0
    while True:
        avail = np.array([pool.left(a) > 0 for a in arms])
        if not avail.any() or (max_evals and pool.n_evals >= max_evals):
            break
        step += 1
        if step % check_every == 0:
            th = rng.beta(alpha, beta, size=(draws, len(arms)))
            lead = int(np.argmax(alpha / (alpha + beta)))
            p_ok = np.mean(th[:, lead] >= th.max(axis=1) - eps)
            if p_ok >= 1 - delta:
                break
        # top-two Thompson sampling: the arm best in one draw, or (half the time) the best other arm
        th = rng.beta(alpha, beta)
        th[~avail] = -1
        first = int(np.argmax(th))
        pick = first
        if rng.random() < 0.5:
            for _ in range(100):
                th2 = rng.beta(alpha, beta); th2[~avail] = -1
                second = int(np.argmax(th2))
                if second != first:
                    pick = second
                    break
        x = pool.pull(arms[pick])
        alpha[pick] += x; beta[pick] += 1 - x; n[pick] += 1
    return arms[int(np.argmax(alpha / (alpha + beta)))]


def funnel_vs_current(pool: Pool, rng: np.random.Generator, current: str, margin=0.05, delta=0.05,
                      prior: dict | None = None, draws=2000, check_every=8, **_):
    """D1 form: is there a configuration that beats the developer's current one by at least `margin`?

    The current configuration is measured like the others. Stops when either the leader beats the current one
    by the margin with probability >= 1 - delta (recommend the leader), or the chance that any configuration
    beats it by the margin falls to delta or below (keep the current one). Returns the recommendation or None.
    """
    arms = pool.arms
    ci = arms.index(current)
    alpha = np.array([1.0 + (prior or {}).get(a, (0, 0))[0] for a in arms])
    beta = np.array([1.0 + (prior or {}).get(a, (0, 0))[1] for a in arms])
    step = 0
    while True:
        avail = np.array([pool.left(a) > 0 for a in arms])
        if not avail.any():
            break
        step += 1
        if step % check_every == 0:
            th = rng.beta(alpha, beta, size=(draws, len(arms)))
            gain = th - th[:, [ci]] - margin
            gain[:, ci] = -np.inf
            p_any = np.mean(gain.max(axis=1) > 0)
            mean = alpha / (alpha + beta); mean[ci] = -1
            lead = int(np.argmax(mean))
            p_lead = np.mean(gain[:, lead] > 0)
            if p_lead >= 1 - delta:
                return arms[lead]
            if p_any <= delta:
                return None
        # sample the current setup and the arms most likely to beat it (Thompson on the gain)
        th = rng.beta(alpha, beta); th[~avail] = -1
        other = th.copy(); other[ci] = -1
        pick = ci if (avail[ci] and rng.random() < 0.25) else int(np.argmax(other))
        if not avail[pick]:
            pick = int(np.argmax(th))
        x = pool.pull(arms[pick])
        alpha[pick] += x; beta[pick] += 1 - x
    mean = alpha / (alpha + beta)
    lead = int(np.argmax(np.where(np.arange(len(arms)) == ci, -1, mean)))
    return arms[lead] if mean[lead] >= mean[ci] + margin else None


def funnel_v1(pool: Pool, rng: np.random.Generator, current: str, margin=0.05, zone=0.02, delta=0.05,
              budget=None, prior: dict | None = None, draws=2000, check_every=8, check_frac=0.0, **_):
    """D22: funnel_vs_current plus an indifference zone and a developer budget cap.

    Returns (decision, arm, p): decision is "switch", "keep" or "undecided"; arm is the recommendation
    (the leader when undecided); p is the estimated chance the leader beats the current setup by `margin`.
    """
    arms = pool.arms
    ci = arms.index(current)
    alpha = np.array([1.0 + (prior or {}).get(a, (0, 0))[0] for a in arms])
    beta = np.array([1.0 + (prior or {}).get(a, (0, 0))[1] for a in arms])
    step = 0

    def leader():
        m = alpha / (alpha + beta); m[ci] = -1
        return int(np.argmax(m))

    def check():
        th = rng.beta(alpha, beta, size=(draws, len(arms)))
        gain = th - th[:, [ci]]
        gain[:, ci] = -np.inf
        lead = leader()
        if np.mean(gain[:, lead] > margin - zone) >= 1 - delta:
            return "switch", lead, float(np.mean(gain[:, lead] > margin))
        if np.mean(gain.max(axis=1) > margin + zone) <= delta:
            return "keep", lead, float(np.mean(gain[:, lead] > margin))
        return None, lead, float(np.mean(gain[:, lead] > margin))

    next_check = check_every          # used only when check_frac > 0 (D25)
    while True:
        avail = np.array([pool.left(a) > 0 for a in arms])
        if not avail.any() or (budget and pool.n_evals >= budget):
            d, lead, p = check()
            return (d or "undecided"), arms[lead], p
        step += 1
        due = (step % check_every == 0) if not check_frac else (step >= next_check)
        if due:
            if check_frac:
                next_check = step + max(check_every, int(check_frac * step))
            d, lead, p = check()
            if d:
                return d, arms[lead], p
        th = rng.beta(alpha, beta); th[~avail] = -1
        other = th.copy(); other[ci] = -1
        pick = ci if (avail[ci] and rng.random() < 0.25) else int(np.argmax(other))
        if not avail[pick]:
            pick = int(np.argmax(th))
        x = pool.pull(arms[pick])
        alpha[pick] += x; beta[pick] += 1 - x


class PairedPool:
    """D25: every arm answers the same items in one shared random order (common items, so item difficulty
    cancels out in comparisons). results: {arm: {item: 0/1}}; only items present for every arm are used."""

    def __init__(self, results: dict, cost: dict, rng: np.random.Generator):
        self.arms = sorted(results)
        common = set.intersection(*(set(v) for v in results.values()))
        items = sorted(common, key=str)
        self.order = [items[i] for i in rng.permutation(len(items))]   # tuples stay tuples
        self.res = results
        self.cost = cost
        self.pos = {a: 0 for a in self.arms}
        self.n_evals = 0
        self.spent = 0.0

    def left(self, a):
        return len(self.order) - self.pos[a]

    def pull(self, a) -> int:
        item = self.order[self.pos[a]]
        self.pos[a] += 1
        self.n_evals += 1
        self.spent += self.cost[a]
        return int(self.res[a][item])


def funnel_v2_paired(pool: PairedPool, rng: np.random.Generator, current: str, margin=0.05, zone=0.02,
                     delta=0.05, budget=None, draws=2000, check_every=8, check_frac=0.0, **_):
    """D25: D1 question on shared items. The current setup answers every item any challenger has reached.
    For challenger a over its n_a shared items: b = only a right, c = only current right. Gain posterior
    Dirichlet(1 + b, 1 + c, 1 + n_a - b - c) -> gain = p_b - p_c. Decision rules as funnel_v1.
    Returns (decision, arm, p)."""
    arms = pool.arms
    ci = arms.index(current)
    K = len(arms)
    cur_hist = []                                   # current's results in item order
    hist = {i: [] for i in range(K) if i != ci}     # challenger results in item order
    alpha = np.ones(K); beta = np.ones(K)           # marginal Beta posteriors, for choosing what to test

    def cells():
        b = np.zeros(K); c = np.zeros(K); n = np.zeros(K)
        for i, h in hist.items():
            m = len(h)
            if m:
                x = np.array(h); y = np.array(cur_hist[:m])
                b[i] = np.sum((x == 1) & (y == 0)); c[i] = np.sum((x == 0) & (y == 1)); n[i] = m
        return b, c, n

    def check():
        b, c, n = cells()
        g = rng.gamma(np.stack([1 + b, 1 + c, 1 + n - b - c], -1)[None].repeat(draws, 0))   # draws x K x 3
        p = g / g.sum(-1, keepdims=True)
        gain = p[..., 0] - p[..., 1]
        gain[:, ci] = -np.inf
        mean = (1 + b) / (3 + n) - (1 + c) / (3 + n); mean[ci] = -np.inf
        lead = int(np.argmax(mean))
        p_m = float(np.mean(gain[:, lead] > margin))
        if np.mean(gain[:, lead] > margin - zone) >= 1 - delta:
            return "switch", lead, p_m
        if np.mean(gain.max(axis=1) > margin + zone) <= delta:
            return "keep", lead, p_m
        return None, lead, p_m

    step = 0
    next_check = check_every
    while True:
        avail = np.array([i != ci and pool.left(arms[i]) > 0 for i in range(K)])
        if not avail.any() or (budget and pool.n_evals >= budget):
            d, lead, p = check()
            return (d or "undecided"), arms[lead], p
        step += 1
        due = (step % check_every == 0) if not check_frac else (step >= next_check)
        if due:
            if check_frac:
                next_check = step + max(check_every, int(check_frac * step))
            d, lead, p = check()
            if d:
                return d, arms[lead], p
        th = rng.beta(alpha, beta); th[~avail] = -1
        pick = int(np.argmax(th))
        x = pool.pull(arms[pick])
        hist[pick].append(x); alpha[pick] += x; beta[pick] += 1 - x
        while len(cur_hist) < len(hist[pick]):     # current answers every item a challenger has reached
            cur_hist.append(pool.pull(current))


def _gain_stats(b, c, n):
    """Mean and sd of p_b - p_c under Dirichlet(1 + b, 1 + c, 1 + n - b - c) (exact moments)."""
    a1, a2 = 1 + b, 1 + c
    a0 = 3 + n
    mean = (a1 - a2) / a0
    var = (a1 * (a0 - a1) + a2 * (a0 - a2) + 2 * a1 * a2) / (a0 * a0 * (a0 + 1))
    return mean, np.sqrt(var)


def _upper_tail(x):
    """P(Z > x) for a standard normal, vectorised."""
    from math import erfc, sqrt
    return np.vectorize(lambda v: 0.5 * erfc(v / sqrt(2)))(x)


def funnel_v3(pool: PairedPool, rng: np.random.Generator, current: str, margin=0.05, zone=0.02, delta=0.05,
              budget=None, check_every=8, check_frac=0.0, **_):
    """D26: v2 (shared items) plus a correction for comparing many options at once.

    Gain of challenger a over the current setup on shared items: normal approximation to the Dirichlet
    posterior of p_b - p_c (b = only a right, c = only current right).
    - switch: the leader's P(gain > margin - zone) >= 1 - delta / (K - 1)   (Bonferroni over challengers)
    - keep:   sum over challengers of P(gain > margin + zone) <= delta     (union bound)
    Choosing what to test: half the time Thompson sampling on the challengers' own success rates (find the
    leader), half the time the challenger with the largest P(gain > margin + zone) (rule out the rest).
    The current setup answers every item any challenger has reached. Returns (decision, arm, p)."""
    arms = pool.arms
    ci = arms.index(current)
    K = len(arms)
    cur_hist = []
    hist = {i: [] for i in range(K) if i != ci}
    b = np.zeros(K); c = np.zeros(K); n = np.zeros(K)
    alpha = np.ones(K); beta = np.ones(K)
    others = np.array([i != ci for i in range(K)])

    def stats():
        mean, sd = _gain_stats(b, c, n)
        p_switch = _upper_tail((margin - zone - mean) / sd)
        p_beat = _upper_tail((margin + zone - mean) / sd)
        p_m = _upper_tail((margin - mean) / sd)
        mean = np.where(others, mean, -np.inf)
        return mean, p_switch, p_beat, p_m

    def check():
        mean, p_switch, p_beat, p_m = stats()
        lead = int(np.argmax(mean))
        if p_switch[lead] >= 1 - delta / (K - 1):
            return "switch", lead, float(p_m[lead])
        if np.sum(p_beat[others]) <= delta:
            return "keep", lead, float(p_m[lead])
        return None, lead, float(p_m[lead])

    def record(i, x):
        hist[i].append(x); alpha[i] += x; beta[i] += 1 - x
        while len(cur_hist) < len(hist[i]):
            cur_hist.append(pool.pull(current))
        y = cur_hist[len(hist[i]) - 1]
        n[i] += 1; b[i] += (x == 1 and y == 0); c[i] += (x == 0 and y == 1)

    step = 0
    next_check = check_every
    while True:
        avail = np.array([i != ci and pool.left(arms[i]) > 0 for i in range(K)])
        if not avail.any() or (budget and pool.n_evals >= budget):
            d, lead, p = check()
            return (d or "undecided"), arms[lead], p
        step += 1
        due = (step % check_every == 0) if not check_frac else (step >= next_check)
        if due:
            if check_frac:
                next_check = step + max(check_every, int(check_frac * step))
            d, lead, p = check()
            if d:
                return d, arms[lead], p
        if rng.random() < 0.5:
            th = rng.beta(alpha, beta); th[~avail] = -1
            pick = int(np.argmax(th))
        else:
            _, _, p_beat, _ = stats()
            p_beat = np.where(avail, p_beat, -1)
            pick = int(np.argmax(p_beat))
        record(pick, pool.pull(arms[pick]))
