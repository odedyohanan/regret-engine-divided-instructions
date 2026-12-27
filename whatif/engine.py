"""Runs a small probabilistic program that an agent wrote. Knows nothing about any topic, and has no LLM.

The method is Pearl's three steps for counterfactuals:
  1. abduction   draw many worlds, weight each by how well its ACTUAL life fits the known facts
  2. action      change only the decision
  3. prediction  replay the same worlds, with the same luck, and count where the claim holds
"""
import ast
import operator
import zlib
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

N = 20_000
MIN_EFFECTIVE = 200  # fewer effective worlds than this and the percentages are noise


# ---------------------------------------------------------------- the language the agent writes in

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Input(Strict):
    """An uncertain (or fixed) quantity."""

    name: str
    kind: Literal["fixed", "normal", "lognormal", "uniform", "triangular", "beta", "bernoulli"]
    params: list[float] = Field(description="fixed [value]; normal [mean, sd]; lognormal [median, sigma of the log]; "
                                "uniform [low, high]; triangular [low, mode, high]; beta [a, b]; bernoulli [p]")
    per_step: bool = Field(description="true = a new draw at every step, such as yearly returns")
    uncertainty: Literal["luck", "ignorance"] = Field(
        description="luck = chance no research could remove; ignorance = a fact someone could look up or measure")
    basis: str = Field(description="names of recorded evidence, separated by commas; 'stated' if in the claim; else 'judgement'")
    why: str = Field(description="unit, and how the numbers follow from the basis")


class Series(Strict):
    """Known values, one per step, such as a yearly rate. Its name means the current step's value."""

    name: str
    values: list[float]
    basis: str
    why: str


class Decision(Strict):
    name: str
    actual: float
    alternative: float


class Equation(Strict):
    name: str
    expr: str


class State(Strict):
    """Something that evolves. `update` sees this step's values of the states listed before it."""

    name: str
    initial: str
    update: str


class Fact(Strict):
    """Something known about the ACTUAL life, used to weight worlds."""

    expr: str
    value: float | None = Field(description="observed value; null if expr is a yes/no condition that is true")
    sd: float | None = Field(description="how far off the observation may be; null for a yes/no condition")
    basis: str


class Program(Strict):
    name: str
    idea: str = Field(description="the mechanism in one or two sentences, and what it leaves out")
    decisions: list[Decision] = Field(description="the ONLY things that differ between the two lives")
    inputs: list[Input]
    series: list[Series]
    before: list[Equation] = Field(description="computed once, in order, before the steps")
    steps: int = Field(ge=0, le=600, description="0 if nothing evolves over time")
    states: list[State] = Field(description="updated in order at every step; `t` is 0, 1, 2, ...")
    after: list[Equation] = Field(description="computed once, in order, after the steps")
    facts: list[Fact]
    claim: str = Field(description="yes/no expression about the ALTERNATIVE life; actual_NAME is NAME in the real life")
    outcome: str = Field(description="name of the main quantity, reported for both lives")
    plot: str = Field("", description="the state to draw over time, so the person can see the possible lives; '' if steps is 0")
    x_start: float = Field(0, description="value of the time axis at the start, such as 2016")
    x_step: float = Field(1, description="how much the time axis moves per step, such as 1 for years or 0.25 for quarters")
    unit: str = Field("", description="unit of `plot`, such as 'EUR' or 'days'")
    outcome_unit: str = Field("", description="unit of `outcome`")


# ---------------------------------------------------------------- safe arithmetic, instead of eval()

BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
          ast.Pow: operator.pow, ast.Mod: operator.mod}
COMPARE = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
           ast.Eq: operator.eq, ast.NotEq: operator.ne}
FUNCTIONS = {"exp": np.exp, "log": np.log, "sqrt": np.sqrt, "abs": np.abs, "floor": np.floor,
             "min": np.minimum, "max": np.maximum, "where": np.where, "clip": np.clip}


def calculate(expr: str, env: dict):
    """Evaluate arithmetic, comparisons, and/or/not, `a if c else b` and FUNCTIONS. Nothing else can run.

    Yes and no are the numbers 1 and 0. As numpy booleans, yes + yes would be yes (1) and not 2.
    """
    number = lambda x: np.asarray(x, float)

    def go(x):
        if isinstance(x, ast.Constant) and isinstance(x.value, (int, float)):
            return float(x.value)
        if isinstance(x, ast.Name):
            if x.id not in env:
                raise ValueError(f"unknown name {x.id!r} in {expr!r}; known here: {sorted(env)}")
            return env[x.id]
        if isinstance(x, ast.BinOp) and type(x.op) in BINARY:
            return BINARY[type(x.op)](go(x.left), go(x.right))
        if isinstance(x, ast.UnaryOp) and isinstance(x.op, ast.USub):
            return -go(x.operand)
        if isinstance(x, ast.UnaryOp) and isinstance(x.op, ast.Not):
            return number(np.logical_not(go(x.operand)))
        if isinstance(x, ast.BoolOp):
            join = np.logical_and if isinstance(x.op, ast.And) else np.logical_or
            out = go(x.values[0])
            for v in x.values[1:]:
                out = join(out, go(v))
            return number(out)
        if isinstance(x, ast.Compare) and all(type(o) in COMPARE for o in x.ops):
            out, left = True, go(x.left)
            for op, right in zip(x.ops, map(go, x.comparators)):
                out, left = np.logical_and(out, COMPARE[type(op)](left, right)), right
            return number(out)
        if isinstance(x, ast.IfExp):
            return np.where(go(x.test), go(x.body), go(x.orelse))
        if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in FUNCTIONS and not x.keywords:
            return FUNCTIONS[x.func.id](*map(go, x.args))
        raise ValueError(f"not allowed in {expr!r}: {ast.unparse(x)}; functions: {list(FUNCTIONS)}")

    try:
        return go(ast.parse(expr, mode="eval").body)
    except (SyntaxError, TypeError) as err:
        raise ValueError(f"cannot read {expr!r}: {err}") from None


# ---------------------------------------------------------------- statistics

def draw(p: Program, n: int, seed: int) -> dict[str, np.ndarray]:
    """All the luck and ignorance, drawn once and shared by both lives.

    Each input has its own random stream, so revising one input does not reshuffle the others.
    """
    out = {}
    for i in p.inputs:
        rng = np.random.default_rng([seed, zlib.crc32(i.name.encode())])
        size = (p.steps, n) if i.per_step else n
        a = i.params
        need = {"fixed": 1, "bernoulli": 1, "triangular": 3}.get(i.kind, 2)
        if len(a) != need:
            raise ValueError(f"{i.name}: {i.kind} needs {need} params, got {a}")
        try:
            out[i.name] = {
                "fixed": lambda: np.full(size, a[0]),
                "normal": lambda: rng.normal(a[0], a[1], size),
                "lognormal": lambda: a[0] * np.exp(rng.normal(0, a[1], size)),
                "uniform": lambda: rng.uniform(a[0], a[1], size),
                "triangular": lambda: rng.triangular(a[0], a[1], a[2], size),
                "beta": lambda: rng.beta(a[0], a[1], size),
                "bernoulli": lambda: (rng.random(size) < a[0]).astype(float),
            }[i.kind]()
        except ValueError as err:
            raise ValueError(f"{i.name}: {i.kind}{a}: {err}") from None
    return out


def live(p: Program, draws: dict, decisions: dict[str, float], n: int, path: list | None = None) -> dict[str, np.ndarray]:
    """One life in every world. If `path` is a list, the plotted state is added to it at the start and at every step."""
    steady = {i.name for i in p.inputs if not i.per_step}
    env = {k: draws[k] for k in steady} | decisions | {"steps": float(p.steps)}

    def store(name, value):
        value = np.broadcast_to(np.asarray(value, float), (n,))
        if not np.isfinite(value).all():
            raise ValueError(f"{name} is infinite or not a number in {(~np.isfinite(value)).mean():.0%} of worlds")
        env[name] = value

    with np.errstate(all="ignore"):
        for q in p.before:
            store(q.name, calculate(q.expr, env))
        for s in p.states:
            store(s.name, calculate(s.initial, env))
        if path is not None:
            path.append(env[p.plot])
        for t in range(p.steps):
            now = {"t": float(t)} | {s.name: s.values[t] for s in p.series}
            now |= {k: v[t] for k, v in draws.items() if k not in steady}
            for s in p.states:
                store(s.name, calculate(s.update, env | now))
            if path is not None:
                path.append(env[p.plot])
        for q in p.after:
            store(q.name, calculate(q.expr, env))
    return env


def check_names(p: Program) -> None:
    names = [x.name for group in (p.decisions, p.inputs, p.series, p.before, p.states, p.after) for x in group]
    twice = {x for x in names if names.count(x) > 1}
    if twice or {"t", "steps"} & set(names):
        raise ValueError(f"names must be unique, and not 't' or 'steps': {sorted(twice) or names}")
    for s in p.series:
        if len(s.values) != p.steps:
            raise ValueError(f"series {s.name} has {len(s.values)} values for {p.steps} steps")
    if p.plot and p.plot not in {s.name for s in p.states}:
        raise ValueError(f"plot {p.plot!r} is not a state")
    if not p.decisions or all(d.actual == d.alternative for d in p.decisions):
        raise ValueError("the two lives must differ in at least one decision")


def quantiles(x: np.ndarray, w: np.ndarray, qs=(0.1, 0.5, 0.9)) -> list[float]:
    order = np.argsort(x)
    at = np.searchsorted(np.cumsum(w[order]), qs)
    return [float(f"{x[order][min(i, len(x) - 1)]:.4g}") for i in at]


def solve(p: Program, n: int = N, seed: int = 0, same_person: bool = True, record: bool = False) -> dict:
    """Abduction, action, prediction. Returns every world, its weight, and whether the claim holds there.

    same_person=False is an ablation: "what happens to someone who decides this?" instead of "what would have
    happened to ME?". The other life gets fresh luck and circumstances, so the known facts teach it nothing.
    """
    check_names(p)
    draws = draw(p, n, seed)
    paths = ([], []) if record and p.plot else (None, None)
    actual = live(p, draws, {d.name: d.actual for d in p.decisions}, n, paths[0])
    other = live(p, draws if same_person else draw(p, n, seed + 1), {d.name: d.alternative for d in p.decisions}, n, paths[1])

    # 1. abduction: log-weight of each world, from the facts about the actual life
    log_w, fact_checks = np.zeros(n), []
    for f in p.facts:
        x = np.broadcast_to(calculate(f.expr, actual), (n,)).astype(float)
        if (f.value is None) != (f.sd is None) or (f.sd is not None and f.sd <= 0):
            raise ValueError(f"fact {f.expr!r}: give value and a positive sd, or neither")
        if f.value is None:
            log_w += np.where(x > 0, 0, -np.inf)
            fact_checks.append({"fact": f.expr, "share_of_worlds_where_true_before_using_it": round(float((x > 0).mean()), 3)})
        else:
            log_w += -0.5 * ((x - f.value) / f.sd) ** 2 - np.log(f.sd * np.sqrt(2 * np.pi))
            fact_checks.append({"fact": f.expr, "observed": f.value, "model_expected_p10_p50_p90": quantiles(x, np.full(n, 1 / n))})
    top = log_w.max()
    if not np.isfinite(top):
        raise ValueError(f"no world matches the facts, so the model contradicts them: {fact_checks}")
    w = np.exp(log_w - top)
    evidence = float(top + np.log(w.mean()))  # log marginal likelihood: how well the model predicted the facts
    w /= w.sum()
    effective = 1 / float((w**2).sum())
    if effective < MIN_EFFECTIVE:
        raise ValueError(f"only {effective:.0f} of {n} worlds fit the facts. The model finds them very surprising: "
                         f"revise the mechanism or the ranges. {fact_checks}")

    # 2 and 3. action and prediction: `other` is the same worlds with only the decision changed
    real = {f"actual_{k}": v for k, v in actual.items()}
    holds = np.broadcast_to(calculate(p.claim, other | real), (n,)).astype(float)
    if p.outcome not in other:
        raise ValueError(f"outcome {p.outcome!r} is not a computed name")
    return {"draws": draws, "actual": actual, "other": other, "w": w, "holds": holds, "paths": paths,
            "effective": effective, "evidence": evidence, "fact_checks": fact_checks}


def run(p: Program, n: int = N, seed: int = 0, same_person: bool = True) -> dict:
    """The numbers an agent sees."""
    z = solve(p, n, seed, same_person)
    draws, actual, other, w, holds = (z[k] for k in ("draws", "actual", "other", "w", "holds"))
    chance = lambda mask: float((w * holds)[mask].sum() / w[mask].sum()) if w[mask].sum() > 0 else None
    everywhere = np.full(n, True)
    computed = [q.name for q in p.before] + [s.name for s in p.states] + [q.name for q in p.after]
    return {
        "p_claim": round(chance(everywhere), 3),
        "p_claim_before_using_facts": round(float(holds.mean()), 3),
        "outcome": {"actual": quantiles(actual[p.outcome], w), "alternative": quantiles(other[p.outcome], w),
                    "difference": quantiles(other[p.outcome] - actual[p.outcome], w)},
        "effective_worlds": round(z["effective"]),
        "log_evidence": round(z["evidence"], 2) if p.facts else None,
        "fact_checks": z["fact_checks"],
        "influence": influence(p, draws, w, chance),
        "all_values_p10_p50_p90": {k: {"actual": quantiles(actual[k], w), "alternative": quantiles(other[k], w)}
                                   for k in computed},
    }


def influence(p: Program, draws: dict, w: np.ndarray, chance) -> list[dict]:
    """How much would learning an input move the answer? P(claim) in its lowest and highest third of worlds."""
    out = []
    for i in p.inputs:
        if i.kind == "fixed":
            continue
        x = draws[i.name].sum(axis=0) if i.per_step else draws[i.name]
        if i.kind == "bernoulli" and not i.per_step:
            low, high = x == 0, x == 1
        else:
            order = np.argsort(x)
            at = np.empty(len(x))
            at[order] = np.cumsum(w[order])
            low, high = at <= 1 / 3, at > 2 / 3
        if min(w[low].sum(), w[high].sum()) < 0.1:
            continue  # a rare doubt is already in P(claim); judging the answer "if it were true" would exaggerate it
        a, b = chance(low), chance(high)
        if a is None or b is None:
            continue
        out.append({"input": i.name, "p_if_low": round(a, 3), "p_if_high": round(b, 3),
                    "uncertainty": i.uncertainty, "basis": i.basis})
    return sorted(out, key=lambda r: -abs(r["p_if_high"] - r["p_if_low"]))


def verdict(results: dict[str, dict]) -> dict:
    """Combine models without an LLM. P comes from the first model, which is the agent's best. Its rivals can only widen the range:
    averaging them in moved right answers away from the truth. Luck belongs in P; ignorance and the choice of model belong in the range."""
    ps = {name: r["p_claim"] for name, r in results.items()}
    ends = [(p, p, f"the choice of model ({name})") for name, p in ps.items()]
    ends += [(min(i["p_if_low"], i["p_if_high"]), max(i["p_if_low"], i["p_if_high"]), f"{i['input']} ({name})")
             for name, r in results.items() for i in r["influence"] if i["uncertainty"] == "ignorance"]
    low, high = min(e[0] for e in ends), max(e[1] for e in ends)
    spread = max(ps.values()) - min(ps.values())
    widest = max(ends, key=lambda e: e[1] - e[0])
    reason = "the choice of model" if spread >= widest[1] - widest[0] else widest[2]
    if low >= 0.8:
        label = "SUPPORTED"
    elif high <= 0.2:
        label = "NOT SUPPORTED"
    elif high - low < 0.25:
        label = "PINNED DOWN, NOT DECIDED"  # we know the odds to within 25 points, but they are not near 0 or 1
    else:
        label = "UNDECIDED"
    return {"label": label, "p_claim": round(next(iter(ps.values())), 3), "low": low, "high": high, "p_by_model": ps,
            "depends_most_on": reason}


def picture(p: Program, lives: int = 150) -> dict:
    """Data for drawing: some possible lives, the same worlds in both versions, and where all of them end up."""
    z = solve(p, record=True)
    w, rng = z["w"], np.random.default_rng(1)
    short = lambda x: float(f"{x:.4g}")
    tell = lambda i, x: ("no", "yes")[int(x)] if i.kind == "bernoulli" else short(x)
    pick = rng.choice(len(w), size=lives, p=w)  # likely worlds are drawn more often
    ends = {k: z[k][p.outcome] for k in ("actual", "other")}
    both = np.concatenate(list(ends.values()))
    weight2 = np.concatenate([w, w]) / 2
    low, high = quantiles(both, weight2, (0.01, 0.99))
    edges = np.linspace(low, high if high > low else low + 1, 31)
    out = {"name": p.name, "idea": p.idea, "unit": p.unit, "outcome_unit": p.outcome_unit or (p.unit if p.outcome == p.plot else ""), "outcome": p.outcome, "claim": p.claim,
           "edges": [short(x) for x in edges],
           "ends": {k: [short(x) for x in np.histogram(np.clip(v, edges[0], edges[-1]), edges, weights=w)[0]] for k, v in ends.items()},
           "end_quantiles": {k: quantiles(v, w) for k, v in ends.items()},
           "lives": [{"holds": bool(z["holds"][i]), "end": [short(ends["actual"][i]), short(ends["other"][i])],
                      "luck": {x.name: tell(x, z["draws"][x.name][i]) for x in p.inputs if x.kind != "fixed" and not x.per_step}} for i in pick],
           "why": {x.name: x.why for x in p.inputs}}
    if p.plot:
        for key, steps in zip(("actual", "other"), z["paths"]):
            out[f"band_{key}"] = [quantiles(x, w) for x in steps]
            table = np.array(steps)[:, pick]
            for k, life in enumerate(out["lives"]):
                life[key] = [short(x) for x in table[:, k]]
        out["plot"], out["x"] = p.plot, [round(p.x_start + k * p.x_step, 4) for k in range(p.steps + 1)]
    return out
