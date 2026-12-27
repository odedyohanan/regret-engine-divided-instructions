"""Command line: ask a claim, or read and recompute a saved investigation."""
import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from .agent import ARCHITECTURES, Question, investigate
from .engine import Program, run, verdict
from .picture import draw

RUNS = Path(__file__).resolve().parent.parent / "runs/whatif"


async def at_the_terminal(questions: list[Question]) -> list[str]:
    """Put the agent's questions to the person at the keyboard. Enter alone means "I don't know"."""
    answers = []
    for q in questions:
        print(f"\n{q.question}\n  (why it matters: {q.why})")
        for k, option in enumerate(q.options, 1):
            print(f"  {k}. {option}")
        text = (await asyncio.to_thread(input, "> ")).strip()
        chosen = text.isdigit() and 1 <= int(text) <= len(q.options)
        answers.append(q.options[int(text) - 1] if chosen else text or "I don't know")
    return answers


def numbers(e: dict) -> str:
    """Runs saved before evidence could hold a series have a single `value`."""
    return ", ".join(f"{k} {v:g}" for k, v in e["values"].items()) if "values" in e else f"{e['value']:g}"


def show(o: dict) -> None:
    print(f"\nCLAIM\n  {o['claim']}\n\nANSWER ({o['architecture']})\n  {o['label']}: P(claim) = {o['p_claim']:.0%}", end="")
    if "programs" not in o:
        print(f"\n\nOPINION (not computed)\n  {o['explanation']}")
        return
    print(f", from {o['low']:.0%} to {o['high']:.0%}. Depends most on {o['depends_most_on']}")
    for name, p in o["programs"].items():
        r = o["results"][name]
        print(f"\nPROGRAM {name}: P(claim) = {r['p_claim']:.0%} ({r['p_claim_before_using_facts']:.0%} before using the known facts)\n  {p['idea']}")
        for d in p["decisions"]:
            print(f"  decision {d['name']}: {d['actual']:g} in real life, {d['alternative']:g} instead")
        for i in p["inputs"] + p["series"]:
            values = i.get("params") or i["values"]
            print(f"  {i['name']} ~ {i.get('kind', 'known series')} {values}  [{i['basis']}{', ' + i['uncertainty'] if 'kind' in i else ''}] {i['why']}")
        for q in p["before"]:
            print(f"    {q['name']} = {q['expr']}")
        for q in p["states"]:
            print(f"    {q['name']}: starts {q['initial']}; each of {p['steps']} steps: {q['update']}")
        for q in p["after"]:
            print(f"    {q['name']} = {q['expr']}")
        print(f"    claim: {p['claim']}")
        for f in p["facts"]:
            print(f"    known: {f['expr']}" + (f" = {f['value']} give or take {f['sd']}" if f["value"] is not None else ""))
        print(f"  {p['outcome']} (10%, 50%, 90%): " + "; ".join(f"{k} {v}" for k, v in r["outcome"].items()))
        print("  what moves the answer: " + "; ".join(
            f"{i['input']} {i['p_if_low']:.0%}-{i['p_if_high']:.0%} ({i['uncertainty']})" for i in r["influence"][:4]))
    if o.get("dialogue"):
        print("\nTHE PERSON SAID", *(f"- {d['question']}\n      {d['answer']}" for d in o["dialogue"]), sep="\n  ")
    if o["evidence"]:
        print("\nEVIDENCE (the quote was found on the page by code; its meaning is the model's reading)")
        for k, e in o["evidence"].items():
            print(f"  {k}: {numbers(e)}; {e['meaning']}\n      \"{e['quote']}\"\n      {e['url']}")
    if o["review"]:
        print("\nREVIEWER", *(f"- {f['flaw']} ({f['direction']})" for f in o["review"]["flaws"]), sep="\n  ")
    if o["explanation"]:
        print(f"\nTHE AGENT'S EXPLANATION (not computed)\n  {o['explanation']}")
    for x in o["not_known"]:
        print(f"  - not known: {x}")


def story(o: dict) -> None:
    """What the agent did, step by step."""
    for k, t in enumerate(o["trace"], 1):
        if t["step"] == "tool":
            a, r = t["args"], t["result"]
            if t["failed"]:
                what = f"FAILED {str(r)[:300]}"
            elif t["tool"] == "run_program":
                top = r["influence"][0] if r["influence"] else None
                what = f"{a['name']}: P(claim) {r['p_claim']:.0%}" + (f", most moved by {top['input']} ({top['p_if_low']:.0%}-{top['p_if_high']:.0%})" if top else "")
            elif t["tool"] == "record_evidence":
                what = f"{r}: {numbers(a)[:100]}; {a['meaning'][:120]}"
            elif t["tool"] == "ask_person":
                what = " | ".join(f"{d['question']} -> {d['answer']}" for d in r)
            elif t["tool"] == "research":
                what = " | ".join(f"{d['question'][:90]}: {len(d['evidence'])} pieces" for d in r)
            else:
                what = str(a.get("url") or a.get("models"))
            print(f"{k:3} {t.get('who', ''):14}{t['tool']:16} {what}")
        else:
            print(f"{k:3} {t.get('who', ''):14}{t['step']:16} {str(t.get('text') or t.get('query') or t.get('result') or t.get('usd'))[:400]}")


def load(path: Path) -> dict:
    """A saved run, judged by today's rule, so that old and new runs can be compared. The file itself does not change."""
    o = json.loads(path.read_text())
    return o | verdict(o["results"]) if "programs" in o else o


def recompute(o: dict) -> bool:
    """Repeat every number without an LLM. P and the range follow from these results. Rare doubts are no longer listed under influence, so only listed ones are compared."""
    results = {m: run(Program.model_validate(p)) for m, p in o["programs"].items()}
    for m, r in results.items():
        listed = {i["input"] for i in r["influence"]}
        o["results"][m]["influence"] = [i for i in o["results"][m]["influence"] if i["input"] in listed]
    return results == o["results"]


def save(o: dict) -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{o['architecture']}.json"
    path.write_text(json.dumps(o, ensure_ascii=False, indent=1))
    return path


def main() -> None:
    ap = argparse.ArgumentParser(prog="whatif")
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("ask", help="investigate a claim (live)")
    a.add_argument("claim")
    a.add_argument("--how", choices=ARCHITECTURES, default="team")
    a.add_argument("--no-questions", action="store_true", help="do not ask me anything")
    for name, text in (("show", "print a saved investigation"), ("story", "print what the agent did"), ("recompute", "repeat its numbers without an LLM"),
                       ("picture", "draw its possible lives as a web page")):
        sub.add_parser(name, help=text).add_argument("file", type=Path)
    args = ap.parse_args()
    if args.command == "ask":
        o = asyncio.run(investigate(args.claim, args.how, **({"person": at_the_terminal} if args.how in ("team", "quick") and not args.no_questions else {})))
        show(o)
        print(f"\n{o['seconds']} s, about ${o['usd_at_api_prices']} at API prices. Saved to {(path := save(o))}")
        if "programs" in o:
            print(f"The possible lives: open {draw(o, path.with_suffix('.html'))}")
        return
    o = load(args.file)
    if args.command == "picture":
        print(draw(o, args.file.with_suffix(".html")))
    elif args.command == "recompute":
        print("SAME numbers" if recompute(o) else "DIFFERENT numbers")
    else:
        {"show": show, "story": story}[args.command](o)


if __name__ == "__main__":
    main()
