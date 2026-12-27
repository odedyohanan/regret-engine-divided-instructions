# regret-engine

An experiment in agentic systems. Give it a claim about a decision you didn't make, on any topic:

> If I had spent my 30 minutes a day on Spanish instead of Japanese since January 2023, I would be able to hold a
> comfortable everyday conversation by now.

It works for any decision: a country, a university, a business, a hobby. A lead agent decides how to model it, asks you a few
questions, and sends small-model researchers to find data. It then writes at least two small probabilistic programs. A generic
engine with no LLM and no topic knowledge runs them, and you get a probability, its range, and a picture in which **every
line is one life that could have happened**.

- [LEARNINGS.md](LEARNINGS.md): what is agentic and what isn't, results, limits, next experiments. **Start here**
- [RESEARCH.md](RESEARCH.md): ideas taken from papers

## Demo
One saved investigation by the team, with a made-up person answering the questions:

> In 2015 I moved from Kraków to London. If I had stayed in Kraków, I would have spent at least 500 more days with my parents by now.

**UNDECIDED: P(claim) = 47%, range 9% to 79%.** It took 142 s and about $1.11 at API prices.

- [demo/krakow-london.html](demo/krakow-london.html): the possible lives. Download it and open it in a browser; GitHub shows only its source
- `uv run python -m whatif show demo/krakow-london.json`: the programs, the answers and the evidence
- `uv run python -m whatif story demo/krakow-london.json`: what the agent did, step by step
- `uv run python -m whatif recompute demo/krakow-london.json`: repeat every number without an LLM

Text copied from web pages was removed from this copy; the quotes that back the numbers, and their links, are kept.

## Use
```bash
uv run python -m whatif ask "If I had ..."                 # the team. About 4 minutes and $1.70 at API prices
uv run python -m whatif ask "If I had ..." --no-questions  # don't ask me anything
uv run python -m whatif ask "If I had ..." --how quick     # asks once, looks nothing up. A fast first look, about 90 s and $0.30
uv run python -m whatif ask "If I had ..." --how agent     # one agent, no team. Also: critic, synth, direct
uv run python -m whatif picture runs/whatif/<file>.json    # draw the possible lives again, as a web page
uv run python -m whatif show runs/whatif/<file>.json       # the full report again
uv run python -m whatif story runs/whatif/<file>.json      # what the agent did, step by step
uv run python -m whatif recompute runs/whatif/<file>.json  # repeat every number without an LLM
uv run python -m whatif.experiment summary                 # the comparison. Also: ablate, audit (live), run (live, about $30)
uv run python -m whatif.worlds show                        # 12 invented worlds and their true answers
uv run python -m whatif.worlds score                       # how close each architecture came. Add --set hard for the 8 harder ones, --set library or --set trail to make them search
uv run pytest -q
```
Live commands use your Claude Code login and count towards your plan. Your claim goes to the model, and the agent
searches the web. It is told not to put personal details in searches, but nothing enforces that.

## How it works
```
you ──claim──> LEAD (Opus) ──questions──> you
                 │  ├──research──> RESEARCHER (Haiku) x 1-5 ──> web ──> CODE checks quote and numbers ──> evidence store
                 │  └──program───> ENGINE (no LLM): 20,000 worlds, both lives ──> P(claim), what moves it
                 └──finish───────> verdict and picture (no LLM)
```
1. **Sketch.** The lead writes a program from its own judgement and runs it, to see which unknowns move the answer.
2. **Ask and look up.** What only you know, it asks you. What the world knows goes to researchers, in parallel.
   A number is stored only if code finds it, with its quote, on the page.
3. **Replay.** The engine draws 20,000 worlds, weights them by the known facts, changes only the decision, and replays
   them with the same luck. The lead revises and repeats as long as it thinks that helps.
4. **Challenge.** It must also run a rival program with a different mechanism.
5. **Conclude.** Code, not an LLM, turns the results into a label: SUPPORTED, NOT SUPPORTED, UNDECIDED, or PINNED DOWN,
   NOT DECIDED (the odds are known to within 25 points, but are not near 0 or 1).

## Files to study
| File | What is in it |
|---|---|
| `whatif/engine.py` | the statistics: the program language, the counterfactual, influence, the verdict |
| `whatif/agent.py` | the six architectures, which model does what, prompts, tools and their rules |
| `whatif/picture.py`, `picture.html` | the picture of possible lives |
| `whatif/experiment.py` | the comparison, the ablation and the citation audit |
| `whatif/worlds.py`, `data/worlds.json` | invented worlds where the true answer is known, to measure accuracy |
| `whatif/library.py`, `data/library.json` | a small library with a search box, where the evidence is hidden among useless and misleading pages |
| `data/claims.json`, `data/decisions.json` | claims with known answers; decisions with a made-up person to ask |
| `tests/test_whatif.py` | the statistics checked against formulas |
