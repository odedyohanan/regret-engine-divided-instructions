"""Compare the architectures on the same claims. Saves every run, and skips runs that already exist.

uv run python -m whatif.experiment run        live: about 85 runs. Uses a lot of your plan's quota
uv run python -m whatif.experiment summary    from saved runs, no LLM
uv run python -m whatif.experiment roles      live: who should do the research, and do questions help? About 16 runs
"""
import argparse
import asyncio
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from typing import Literal

from pydantic import BaseModel

from .__main__ import RUNS, load, recompute
from .agent import LARGE, MIDDLE, MODELS, SMALL, ask, investigate, stand_in
from .engine import Program, run, verdict

CLAIMS = json.loads((Path(__file__).resolve().parent.parent / "data/claims.json").read_text())["claims"]
OUT = RUNS / "experiment"
REPEATS = {"direct": 3, "synth": 3, "agent": 1, "critic": 1}
AT_ONCE = 6


def plan() -> list[tuple[dict, str, int]]:
    jobs = [(c, how, k) for how, n in REPEATS.items() for c in CLAIMS for k in range(n)
            if how != "critic" or c["truth"] is None]  # the reviewer is tried on the open claims only
    jobs += [(c, "agent", k) for c in CLAIMS if c["truth"] is None for k in (1, 2)]  # how much do repeats differ?
    return jobs


async def run_all() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(c, how, k):
        path = OUT / f"{c['id']}-{how}-{k}.json"
        if path.exists():
            return
        async with gate:
            try:
                o = await investigate(c["claim"], how)
            except Exception as err:  # a failed run is a result too: report it, keep the rest going
                print(f"FAILED {path.stem}: {type(err).__name__}: {str(err)[:200]}", flush=True)
                return
        path.write_text(json.dumps(o, ensure_ascii=False, indent=1))
        print(f"{path.stem}: {o['label']} {o['p_claim']:.0%} in {o['seconds']} s, ${o['usd_at_api_prices']}", flush=True)

    await asyncio.gather(*(one(*job) for job in plan()))


# architecture, researcher's model, may it ask the person?
ROLES = {"alone": ("agent", LARGE, False), "small": ("team", SMALL, True), "middle": ("team", MIDDLE, True), "small-silent": ("team", SMALL, False),
         "quick": ("quick", LARGE, True)}  # quick has no researcher


async def roles(only: list[str]) -> None:
    """One setting after another, because MODELS is shared; the claims within a setting run together."""
    folder = RUNS / "roles"
    folder.mkdir(parents=True, exist_ok=True)
    decisions = json.loads((Path(__file__).resolve().parent.parent / "data/decisions.json").read_text())["claims"]

    async def one(c, name, how, asks):
        path = folder / f"{c['id']}-{name}.json"
        if path.exists():
            return
        try:
            o = await investigate(c["claim"], how, **({"person": stand_in(c["person"])} if asks else {}))
        except Exception as err:
            print(f"FAILED {path.stem}: {type(err).__name__}: {str(err)[:200]}", flush=True)
            return
        path.write_text(json.dumps(o, ensure_ascii=False, indent=1))

    for name in only:
        how, model, asks = ROLES[name]
        MODELS["researcher"] = model
        await asyncio.gather(*(one(c, name, how, asks) for c in decisions))
    roles_table(folder)


def roles_table(folder: Path) -> None:
    print(f"{'run':24}{'label':26}{'P':>5}{'range':>12}{'seconds':>9}{'$ lead':>8}{'$ others':>9}{'tasks':>7}{'asked':>7}{'evidence':>10}{'used':>6}{'rejected':>10}")
    for path in sorted(folder.glob("*.json")):
        o = load(path)
        cost = defaultdict(float)
        for t in o["trace"]:
            if t["step"] == "cost":
                cost[t["who"] == "lead"] += t["usd"]
        used = {b.strip() for p in o["programs"].values() for x in p["inputs"] + p["series"] + p["facts"] for b in x["basis"].split(",")} & set(o["evidence"])
        rejected = sum(t["step"] == "tool" and t["tool"] == "record_evidence" and t["failed"] for t in o["trace"])
        print(f"{path.stem:24}{o['label']:26}{o['p_claim']:5.0%}{o['low']:7.0%}-{o['high']:4.0%}{o['seconds']:9}{cost[True]:8.2f}{cost[False]:9.2f}"
              f"{len(o['tasks']):7}{len(o['dialogue']):7}{len(o['evidence']):10}{len(used):6}{rejected:10}")


def before_review(o: dict) -> float | None:
    """P(claim) of the programs offered in the first attempt to finish, before the reviewer spoke."""
    latest = {}
    for t in o["trace"]:
        if t["step"] == "tool" and t["tool"] == "run_program" and not t["failed"]:
            latest[t["args"]["name"]] = t["result"]["p_claim"]
        if t["step"] == "tool" and t["tool"] == "finish" and set(t["args"].get("models", [])) <= set(latest):
            return latest[t["args"]["models"][0]]
    return None


def summary() -> None:
    runs = defaultdict(list)
    for c, how, k in plan():
        path = OUT / f"{c['id']}-{how}-{k}.json"
        if path.exists():
            runs[c["id"], how].append(load(path))
    hows = list(REPEATS)
    cell = lambda rs: " ".join(f"{r['p_claim']:.0%}" for r in rs) or "-"
    print(f"{'claim':22}{'truth':7}" + "".join(f"{h:24}" for h in hows))
    for c in CLAIMS:
        print(f"{c['id']:22}{'' if c['truth'] is None else str(c['truth']):7}" + "".join(f"{cell(runs[c['id'], h]):24}" for h in hows))
    print("\narchitecture  runs  Brier score on known claims (0 best, 0.25 = always 50%)  spread between repeats  seconds  $ API  searches  evidence used")
    for h in hows:
        rs = [r for (i, how), rr in runs.items() if how == h for r in rr]
        if not rs:
            continue
        known = [mean((r["p_claim"] - c["truth"]) ** 2 for r in runs[c["id"], h]) for c in CLAIMS if c["truth"] is not None and runs[c["id"], h]]
        spreads = [max(p) - min(p) for (i, how), rr in runs.items() if how == h and len(p := [r["p_claim"] for r in rr]) > 1]
        looks = mean(sum(t["step"] == "search" for t in r["trace"]) for r in rs)
        used = [len({b for p in r.get("programs", {}).values() for i in p["inputs"] + p["series"] for b in i["basis"].split(",") if b.strip()not in ("stated", "judgement")}) for r in rs]
        print(f"{h:13} {len(rs):4}  {f'{mean(known):.3f} ({len(known)} claims)' if known else '-':20} {f'{mean(spreads):.0%}' if spreads else '-':>8}"
              f" {mean(r['seconds'] for r in rs):8.0f} {mean(r['usd_at_api_prices'] for r in rs):6.2f} {looks:6.1f} {mean(used):6.1f}")
    print("\nverdicts")
    for (i, h), rr in runs.items():
        if h != "direct":
            print(f"  {i:22}{h:7}", "; ".join(f"{verdict(r['results'])['label']} {r['p_claim']:.0%} ({r['low']:.0%}-{r['high']:.0%}) models {[round(x, 2) for x in r['p_by_model'].values()]}, hinges on {r['depends_most_on']}" for r in rr))
    print("\nreviewer: P(claim) before and after")
    for (i, h), rr in runs.items():
        for r in rr:
            if h == "critic" and (b := before_review(r)) is not None:
                print(f"  {i:22}{b:.0%} -> {r['p_claim']:.0%}   {len(r['review']['flaws'])} points raised")
    computed = [r for rr in runs.values() for r in rr if "programs" in r]
    print(f"\n{sum(map(recompute, computed))} of {len(computed)} computed runs give the same numbers when repeated without an LLM")


class Citation(BaseModel):
    input: str
    evidence: str
    verdict: Literal["supports", "stretched", "wrong"]
    why: str


class Audit(BaseModel):
    citations: list[Citation]


AUDITOR = """You check citations. For every input or series that cites evidence, and every piece it cites, answer:
supports = the evidence measures this quantity, or something its stated reasoning reasonably converts into it;
stretched = related, but a different population, period or quantity, and the stated reasoning does not deal with that;
wrong = the evidence is about something else entirely, such as a mixed-up id."""


async def audit(pattern: str) -> None:
    """A second model checks whether each citation fits its input. Code cannot judge meaning. Live."""
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(path):
        o = json.loads(path.read_text())
        cited = [{"input": i["name"], "basis": i["basis"], "params": i.get("params") or i.get("values"), "why": i["why"], "program": name}
                 for name, p in o["programs"].items() for i in p["inputs"] + p["series"] if i["basis"] not in ("stated", "judgement")]
        async with gate:
            a = await ask(AUDITOR, json.dumps({"evidence": o["evidence"], "cited": cited}, ensure_ascii=False), Audit, [])
        path.with_suffix(".audit").write_text(a.model_dump_json(indent=1))
        return path.stem, a.citations

    done = await asyncio.gather(*(one(p) for p in sorted(OUT.glob(pattern)) if json.loads(p.read_text()).get("evidence")))
    count = Counter(c.verdict for _, cs in done for c in cs)
    print(f"{len(done)} runs, {sum(count.values())} citations: {dict(count)}")
    for name, cs in done:
        for c in cs:
            if c.verdict == "wrong":
                print(f"  {name}: {c.input} cites {c.evidence}: {c.why[:200]}")


def ablate() -> None:
    """Same programs, different mathematics. No LLM."""
    print("P(claim)              program                             full   facts ignored   a stranger's luck")
    for path in sorted(OUT.glob("*.json")):
        o = json.loads(path.read_text())
        for name, p in o.get("programs", {}).items():
            r, other = o["results"][name], run(Program.model_validate(p), same_person=False)
            row = r["p_claim"], r["p_claim_before_using_facts"], other["p_claim"]
            if max(row) - min(row) >= 0.05:
                print(f"{path.stem:32} {name[:30]:32}" + "".join(f"{x:8.0%}      " for x in row))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="whatif.experiment")
    ap.add_argument("command", choices=["run", "summary", "ablate", "audit", "roles"])
    ap.add_argument("--folder", type=Path, default=OUT, help="where the runs are")
    ap.add_argument("--files", default="*-[ac][gr]*-?.json", help="which runs to audit")
    ap.add_argument("--only", nargs="+", choices=ROLES, default=list(ROLES), help="which settings of `roles` to run")
    args = ap.parse_args()
    command, OUT = args.command, args.folder
    if command == "roles":
        asyncio.run(roles(args.only))
    elif command in ("run", "audit"):
        asyncio.run(run_all() if command == "run" else audit(args.files))
    else:
        {"summary": summary, "ablate": ablate}[command]()
