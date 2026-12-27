"""Invented worlds where the right answer is known, to measure accuracy.

A world (data/worlds.json) is a hidden program in the engine's own language, with every parameter known. From it we compute
  - the truth: P(claim) for this person, by the engine, with nothing left to guess
  - the documents: "studies" whose numbers come from people sampled from the same hidden program
Agents see only the claim, the story and the documents. All get the same ones, so this tests reasoning, not search.

The hard worlds (data/worlds_hard.json) also have a person who knows something the documents don't. So there are two right
answers: `truth` uses everything, and `unasked` is the best anyone can do without asking. SETUPS separates two skills:
finding out what to ask (ask against told), and reasoning once you know it (told against synth-told).

In the trail worlds (data/worlds_trail.json) one page must be read to know what to search for next.

The library (data/library.json) hides the studies of the hard worlds among pages that are beside the point, and traps: pages that are old,
withdrawn, about another town, or adverts. The truths stay the same, so what a setup loses here it loses by searching or by trusting.

uv run python -m whatif.worlds show --set hard           claims, truths and documents. No LLM
uv run python -m whatif.worlds run --only tea knee       live; skips runs that exist
uv run python -m whatif.worlds score                     from saved runs. No LLM. --how direct synth compares only those
"""
import argparse
import asyncio
import json
import zlib
from functools import cache
from pathlib import Path
from statistics import mean

import numpy as np

from .__main__ import RUNS, load
from .agent import investigate, stand_in
from .engine import Program, calculate, draw, live, solve
from .library import Library

DATA = Path(__file__).resolve().parent.parent / "data"
SETS = {name: json.loads((DATA / file).read_text())["worlds"] for name, file in {"easy": "worlds.json", "hard": "worlds_hard.json", "trail": "worlds_trail.json"}.items()}
SHELVES = json.loads((DATA / "library.json").read_text())
SETS["library"] = SETS["hard"]  # the same worlds, but the studies must be found
OUT = RUNS / "worlds"
# setup -> architecture, may it ask the person, is it handed the person's card at the start?
SETUPS = {"direct": ("direct", False, False), "synth": ("synth", False, False), "agent": ("agent", False, False),
          "told": ("direct", False, True), "synth-told": ("synth", False, True), "ask": ("agent", True, False),
          "quick": ("quick", True, False), "quick-small": ("quick", True, False)}
# setup -> architecture, may it use the library, other options. All of these may ask the person.
SEARCHING = {"no-pages": ("quick", False, {}), "all-pages": ("quick", True, {"read_all": True}), "search-once": ("quick", True, {}),
             "search-twice": ("quick", True, {"rounds": 2}), "search-on": ("quick", True, {"rounds": 6}),
             "lone-agent": ("agent", True, {}), "lib-team": ("team", True, {}), "team-surprise": ("team", True, {"surprises": True})}
DEFAULT = {"easy": ["direct", "synth", "agent"], "hard": ["direct", "told", "synth-told", "ask", "quick", "quick-small"], "library": ["no-pages", "all-pages", "search-once", "lone-agent", "lib-team"],
           "trail": ["all-pages", "search-once", "search-twice", "search-on"]}  # the default leaves out what costs $0.90 a run
AT_ONCE = 9
STATISTICS = {"mean": np.mean, "sd": np.std, "sum": np.sum, "count": len,
              "lower quarter": lambda x: np.quantile(x, 0.25), "upper quarter": lambda x: np.quantile(x, 0.75)}


def hidden(world: dict, private: bool = True) -> Program:
    """Expand the short form in the data file. The person's own choice is a fact too: it says something about them."""
    h, note = world["hidden"], {"basis": "stated", "why": ""}
    inputs = []
    for name, (kind, *params) in h["inputs"].items():
        each = params[-1] == "each step"
        inputs.append({"name": name, "kind": kind, "params": params[:-1] if each else params, "per_step": each, "uncertainty": "luck"} | note)
    facts = [[f"not ({world['choice']})"], *h["facts"], *(h.get("private", []) if private else [])]
    pairs = lambda key: [{"name": k, "expr": v} for k, v in h.get(key, {}).items()]
    return Program.model_validate({
        "name": world["id"], "idea": world["tests"], "inputs": inputs, "steps": h.get("steps", 0),
        "decisions": [{"name": k, "actual": a, "alternative": b} for k, (a, b) in h["decisions"].items()],
        "series": [{"name": k, "values": v} | note for k, v in h.get("series", {}).items()],
        "before": pairs("before"), "after": pairs("after"),
        "states": [{"name": k, "initial": a, "update": b} for k, (a, b) in h.get("states", {}).items()],
        "facts": [{"expr": e, "value": v[0] if v else None, "sd": v[1] if v else None, "basis": "stated"} for e, *v in facts],
        "claim": h["claim"], "outcome": h["outcome"]})


def truth(world: dict, n: int = 400_000) -> dict[str, float]:
    """The right answer, and what two common mistakes would give."""
    p = hidden(world)
    z = solve(p, n)
    chose = calculate(world["choice"], z["draws"]).astype(bool)
    unasked = solve(hidden(world, private=False), n) if "private" in world["hidden"] else z
    p_claim = lambda z: float((z["w"] * z["holds"]).sum())
    return {"truth": p_claim(z), "unasked": p_claim(unasked),
            "choosers": float(z["holds"][chose].mean()),  # trusts the raw rate among people who chose the alternative
            "anyone": float(z["holds"].mean())}           # right about causes, but ignores what is known about the person


def document(world: dict, k: int) -> str:
    """One study: sample people, let them choose (or assign them), and report on the lives they led."""
    d = world["documents"][k]
    numbers = {label: ", ".join(map(str, world["hidden"]["series"][name[0]])) for label, (kind, *name) in d.get("numbers", {}).items() if kind == "series"}
    if "people" in d:
        p, n = hidden(world), d["people"]
        draws = draw(p, n, seed=zlib.crc32(f"{world['id']} {k}".encode()))
        chose = np.broadcast_to(calculate(d.get("assign", world["choice"]), draws), (n,)).astype(float)
        life = live(p, draws, {x.name: x.actual + (x.alternative - x.actual) * chose for x in p.decisions}, n)
        for label, (statistic, expr, condition) in d["numbers"].items():
            where = np.broadcast_to(calculate(condition, life), (n,)).astype(bool)
            numbers[label] = STATISTICS[statistic](np.broadcast_to(calculate(expr, life), (n,)).astype(float)[where])
    return f"[{d['title']}] {d['text'].format(**numbers)}"


def prompt(world: dict, told: bool = False) -> str:
    papers = "\n\n".join(document(world, k) for k in range(len(world["documents"])))
    story = world["story"] + (f"\n\nWhat else is known about me: {world['person']}" if told else "")
    only = "Apart from what I may remember about myself, these" if "person" in world and not told else "These"
    return (f"{world['claim']}\n\n{story}\n\n{only} documents are all that is known. The world is invented, so knowledge from outside "
            f"does not apply. The documents are honest, but may be incomplete or beside the point.\n\n{papers}")


@cache
def shelves(name: str = "library") -> tuple[Library, dict[str, tuple[str, str]]]:
    """The library, and for scoring only: address -> (world, needed | extra | trap). Addresses are shuffled, so they give nothing away.
    The trail worlds have a library of their own, with the first one's pages in it too, so older runs stay comparable."""
    pages = [(w["id"], "other", document(w, k)[1:].replace("] ", "\n", 1)) for w in SETS["easy"] for k in range(len(w["documents"]))]
    for w in SETS["hard"]:
        shelf = SHELVES["worlds"][w["id"]]
        for k, x in enumerate(shelf["studies"]):
            text = document(w, k).split("] ", 1)[1]
            pages.append((w["id"], "needed" if x["needed"] else "extra", f"{x['title']}\n{x['opening']} {text}"))
        pages += [(w["id"], "trap", f"{x['title']}\n{x['text']}") for x in shelf["traps"]]
    for w in SETS["trail"] if name == "trail" else []:
        pages += [(w["id"], "deciding" if d.get("deciding") else "needed", document(w, k)[1:].replace("] ", "\n", 1)) for k, d in enumerate(w["documents"])]
        pages += [(w["id"], "trap", f"{x['title']}\n{x['text']}") for x in w["traps"]]
    order = np.random.default_rng(1).permutation(len(pages))
    named = {f"library/{n:02}": pages[k] for n, k in enumerate(order)}
    return Library({a: text for a, (_, _, text) in named.items()}), {a: (i, kind) for a, (i, kind, _) in named.items()}


def question(world: dict, setup: str) -> str:
    """What a setup is told at the start."""
    if setup not in SEARCHING:
        return prompt(world, SETUPS[setup][2])
    known = "Nothing else is known about it" if not SEARCHING[setup][1] else "All that is known about it is in one library"
    return (f"{world['claim']}\n\n{world['story']} I live in {SHELVES['town']}, and it all happened here.\n\n"
            f"The world is invented, so knowledge from outside does not apply. {known}, apart from what I may remember about myself.")


async def run_all(worlds: list[dict], setups: list[str], repeats: int, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    gate, library = asyncio.Semaphore(AT_ONCE), shelves(name)[0]

    async def one(world, setup, k):
        path = OUT / f"{world['id']}-{setup}-{k}.json"
        if path.exists():
            return
        if setup in SEARCHING:
            how, use, extra = SEARCHING[setup]
            options = {"person": stand_in(world["person"])} | ({"library": library} if use else {}) | extra
        else:
            how, asks, _ = SETUPS[setup]
            options = ({"closed": True} if how == "agent" else {"asker": "small asker"} if setup == "quick-small" else {}) | ({"person": stand_in(world["person"])} if asks else {})
        async with gate:
            try:
                o = await investigate(question(world, setup), how, **options)
            except Exception as err:  # a failed run is a result too
                print(f"FAILED {path.stem}: {type(err).__name__}: {str(err)[:200]}", flush=True)
                return
        if setup in SEARCHING:
            o["shelves"] = fingerprint(library)
        path.write_text(json.dumps(o, ensure_ascii=False, indent=1))

    await asyncio.gather(*(one(w, s, k) for w in worlds for s in setups for k in range(repeats) if "person" in w or s in ("direct", "synth", "agent")))


def fingerprint(library: Library) -> int:
    return zlib.crc32(json.dumps(library.pages).encode())


def reading(world: str, o: dict, kinds: dict) -> dict[str, float]:
    """Which pages a run saw, and whether its final programs rest on a trap. Only runs that record evidence show the last one."""
    seen = lambda kind: [a in o["pages"] for a, (i, k) in kinds.items() if (i, k) == (world, kind)]
    cited = {b.strip() for p in o["programs"].values() for x in [*p["inputs"], *p["series"], *p["facts"]] for b in x["basis"].split(",")}
    return {"needed": mean(seen("needed") + seen("deciding")), "deciding": mean(seen("deciding") or [0]), "traps": sum(seen("trap")), "opened": len(o["pages"]),
            "relied": sum(kinds[e["url"]][1] == "trap" for name, e in o["evidence"].items() if name in cited)}


def score(worlds: list[dict], setups: list[str], name: str = "library") -> None:
    rows, runs = [], {s: [] for s in setups}
    library, kinds = shelves("trail" if name == "trail" else "library")
    now = fingerprint(library)
    print(f"{'world':10}{'truth':>6}{'unasked':>9}{'choosers':>10}{'anyone':>8}   " + "".join(f"{s:20}" for s in setups))
    for w in worlds:
        t, cells = truth(w), []
        for setup in setups:
            saved = [load(p) for p in sorted(OUT.glob(f"{w['id']}-{setup}-?.json"))]
            fresh = [o for o in saved if o["claim"] == question(w, setup) and o.get("shelves", now) == now]  # a run on an older text does not count
            if len(fresh) < len(saved):
                print(f"  {len(saved) - len(fresh)} {setup} runs of {w['id']} used an older text and are left out")
            runs[setup] += [(w["id"], t, o) for o in fresh]
            cells.append(" ".join(f"{o['p_claim']:.0%}" + (f" ({100 * o['low']:.0f}-{100 * o['high']:.0f})" if "low" in o else "") for o in fresh) or "-")
        rows.append(t)
        print(f"{w['id']:10}{t['truth']:6.0%}{t['unasked']:9.0%}{t['choosers']:10.0%}{t['anyone']:8.0%}   " + "".join(f"{c:20}" for c in cells))

    print("\nAverage distance from the truth, in points, over all these worlds, without any LLM:")
    for guess in ("always 50%", "choosers", "anyone", "unasked"):
        print(f"  {guess:12}{100 * mean(abs(t.get(guess, 0.5) - t['truth']) for t in rows):5.1f}")

    # Compare setups only on worlds that every one of them has tried; each world counts once, however often it was run.
    tried = [{i for i, _, _ in rr} for rr in runs.values() if rr]
    common = set.intersection(*tried) if tried else set()
    print(f"\nOn the {len(common)} worlds that every setup with runs has tried:")
    print(f"  {'':12}{'runs':>5}{'from truth':>12}{'worst':>7}{'from unasked':>14}{'truth in range':>16}{'width':>7}{'seconds':>9}{'$ API':>7}")
    for setup, rr in runs.items():
        rr = [r for r in rr if r[0] in common]
        if not rr:
            continue
        away = lambda i, key: 100 * mean(abs(o["p_claim"] - t[key]) for j, t, o in rr if j == i)
        ranged = [(t["truth"], o) for _, t, o in rr if "low" in o]
        inside = f"{sum(o['low'] - 0.005 <= t <= o['high'] + 0.005 for t, o in ranged)} of {len(ranged)}" if ranged else "-"
        width = f"{100 * mean(o['high'] - o['low'] for _, o in ranged):.0f}" if ranged else "-"
        print(f"  {setup:12}{len(rr):5}{mean(away(i, 'truth') for i in common):12.1f}{max(away(i, 'truth') for i in common):7.1f}"
              f"{mean(away(i, 'unasked') for i in common):14.1f}{inside:>16}{width:>7}"
              f"{mean(o['seconds'] for *_, o in rr):9.0f}{mean(o['usd_at_api_prices'] for *_, o in rr):7.2f}")

    searched = {s: [reading(i, o, kinds) for i, _, o in rr if i in common] for s, rr in runs.items() if s in SEARCHING and SEARCHING[s][1]}
    if any(searched.values()):
        print(f"\n  {'':12}{'needed pages seen':>19}{'deciding':>10}{'pages seen':>12}{'traps seen':>12}{'traps relied on':>17}")
    for setup, rr in searched.items():
        if rr:
            m = {k: mean(r[k] for r in rr) for k in rr[0]}
            relied = f"{m['relied']:.1f}" if SEARCHING[setup][0] != "quick" else "not recorded"
            print(f"  {setup:12}{m['needed']:19.0%}{f"{m['deciding']:.0%}" if name == "trail" else "-":>10}{m['opened']:12.1f}{m['traps']:12.1f}{relied:>17}")


def show(worlds: list[dict]) -> None:
    for w in worlds:
        t = truth(w)
        print(f"=== {w['id']}: {w['tests']}\ntruth {t['truth']:.1%}, unasked {t['unasked']:.1%}, choosers {t['choosers']:.1%}, anyone {t['anyone']:.1%}\n{prompt(w)}\n" + (f"\n(Only the person knows: {w['person']})\n" if "person" in w else ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="whatif.worlds")
    ap.add_argument("command", choices=["show", "run", "score"])
    ap.add_argument("--set", choices=SETS, default="easy")
    ap.add_argument("--only", nargs="+", choices=[w["id"] for ws in SETS.values() for w in ws], help="ids of worlds in the set")
    ap.add_argument("--how", nargs="+", choices=[*SETUPS, *SEARCHING], help="which setups")
    ap.add_argument("--repeats", type=int, default=1)
    args = ap.parse_args()
    chosen = [w for w in SETS[args.set] if not args.only or w["id"] in args.only]
    setups = args.how or DEFAULT[args.set]
    if args.command == "show":
        show(chosen)
    else:
        if args.command == "run":
            asyncio.run(run_all(chosen, setups, args.repeats, "trail" if args.set == "trail" else "library"))
        score(chosen, setups, args.set)
