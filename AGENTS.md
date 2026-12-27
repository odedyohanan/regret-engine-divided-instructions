# Guide for coding agents

Read `PROGRESS.md` first: it has the plan, the current stage and the next step.

## What this is
A learning project about agentic systems. It tests "what if I had decided differently" claims on any topic by
simulating both lives. The user wants to understand how it works, so prefer simple, readable code and explain trade-offs.
**`whatif/` is the current system.** `v1/` is version 1, a fixed simulator for Russia, kept for comparison: the
user found it too narrow and not agentic. Don't extend it. It is not in git: it exists only on the user's machine, and
its tests run with `uv run pytest v1/tests`.
`demo/` is the one published run. Other runs stay in `runs/`, which git ignores.

## Rules for `whatif/`
- **No topic knowledge in code or prompts.** If a claim fails, improve the general method, never add a domain.
- The LLM never states a result number. Programs go through `engine.run`; `verdict` makes the label.
- Statistics get a test against a known formula. So does the truth of every invented world that has one.
- Don't tune prompts on the invented worlds, and never show an agent `hidden` or `tests`,
  or `person` except in the `told` setups. Changing a world's text makes its saved runs count as old;
  changing only a `person` card does not, so then move its runs to `superseded/` yourself.
- P is the first program's, rivals only widen the range. Read saved runs with `load`, which applies this to old ones too.
- Compare architectures before adding one, and say how many runs a conclusion rests on.
- Write truths into `data/claims.json` or `data/decisions.json` before running. Don't tune prompts on those claims.
- Live runs cost real quota: about $1 per agent run, $30 for `experiment run`, $40 for `experiment roles`. Ask before
  the full experiment. `worlds run` costs about $0.90 per world for `agent`, `ask`,
  `lone-agent` or `lib-team`, and $0.05 to $0.15 for each other setup. Run one `worlds run` at a time: two at once gave "Not logged in".
- After changing `engine.py`, run `whatif.experiment summary`: saved runs should still give the same numbers.
- `whatif/` imports nothing from `v1/`. A test fails if a topic word (see `test_no_topic_is_built_in`) enters its code or prompts.
- Models are chosen per role in `MODELS`. Give a role a smaller model only where code can check its work.
- Text from the web or a model goes into `picture.html` with `textContent`, never `innerHTML`.

## Map
| Path | What is there |
|---|---|
| `whatif/engine.py` | program language, counterfactual engine, influence, verdict, data for the picture. No LLM |
| `whatif/agent.py` | architectures `direct`, `synth`, `quick`, `agent`, `critic`, `team`; `MODELS`; tools; prompts |
| `whatif/picture.py`, `picture.html` | the web page with the possible lives |
| `whatif/web.py` | fetching pages and PDFs, finding numbers in text |
| `whatif/experiment.py` | comparison of architectures, `roles` (who researches), ablation, citation audit |
| `whatif/worlds.py`, `data/worlds.json`, `data/worlds_hard.json` | invented worlds with a known true P, studies sampled from them, scoring |
| `whatif/library.py`, `data/library.json` | search box over the studies of the hard worlds, chaff and traps. `--set library`; changing any page makes its runs count as old |
| `data/worlds_trail.json` | worlds where one page names what to search for next, with their own larger library. `--set trail` |
| `data/claims.json` / `data/decisions.json` | claims with known answers / decisions with a made-up person to ask |
| `LEARNINGS.md` / `RESEARCH.md` | the review and next experiments / ideas from papers |

Version 1, all inside `v1/` (run its commands from that folder):

| Path | What is there |
|---|---|
| `regret/sim.py` | simulator, assumptions, `use_own_facts()`, `conclusion()`, `evidence()`. No LLM code here |
| `regret/agent.py` | prompts, tool definitions, `execute()`, the hand-written loop (`--via api`) |
| `regret/sdk.py` | the same modes through the Claude Agent SDK (default), and `fetch_page` |
| `regret/retrieve.py` | checks numbers against fetched pages, adds a region |
| `regret/score.py` | scores translations against `data/claims.json` |
| `regret/__main__.py` | command line, printed report, saving and `replay` |
| `data/history.json` | historical series with sources and observed/estimate labels |
| `data/profile.json` | the user's own numbers: private |
| `runs/` | saved runs; each contains a profile, so private |
| `EVIDENCE.md` | studies behind `wage_gap_captured` and `pay_drift`, and what could not be found |
| `README.md` | usage and limits |

`DECISIONS.md` in the main folder explains why things are the way they are, for both versions.

## Commands
```bash
uv run pytest -q                      # seconds, no network
uv run python -m whatif picture <saved run>   # redraw the possible lives, no LLM
uv run python -m whatif.worlds score          # distance from the known truth, no LLM. --set hard. Also: show, run (live)
cd v1                                 # everything below is version 1
uv run python -m regret demo          # no login needed
uv run python -m regret workflow "…"  # live, seconds
uv run python -m regret agent "…"     # live, up to about 3 minutes
uv run python -m regret.score         # live, 26 calls, under a minute; --set easy|hard|held_out
```
Live commands use the user's Claude Code login (`claude auth status`) and count as usage.

## Rules for `v1/`
- The LLM never produces a result number. It picks inputs; `sim.py` computes.
- Every input is labelled observed, estimate, retrieved, stated or assumed. A new constant in
  `sim.py` must also appear in `evidence()`.
- Never invent data. A series needs a source in `history.json`, and no source means "missing".
- Say when evidence is insufficient. Don't lead with a P(claim) that depends on one assumption.
- Both paths must reuse the same random draws (`draw_worlds`).
- Add complexity only for a need that was shown, and record it in `DECISIONS.md`.
- Tools shared by both loops go in `TOOLS` and `call_tool` in `agent.py`, not in one loop only.
- After changing `RULES`, `Experiment` or `Translation`, run `regret.score`. Write expected answers
  before running. If you tune on a `held_out` claim, move it to `hard` and write a new one.
- `regret.score --mode agent` costs far more usage than the default. Use it on few claims.

## Gotchas
- "Today" means the end of 2025, where the data stops.
- `retrieve.install()` changes `HISTORY` in memory only; tests restore it with `clean_history`.
- Changing `sim.py` or `history.json` can make `replay` report DIFFERENT for old runs. It says why.
- `Experiment` fields are required on purpose, so the LLM must choose. `replay` fills in newer
  fields for old runs; extend that when adding one.
- The "MCP servers blocked by enterprise policy" warning in live runs is harmless.
- audit-it.ru may return something other than the page to scripts. Use another source; don't work around it.

## Before publishing
- The user may push this to a personal GitHub account. No commit, file or path may show their work address, user name or an absolute path.
- Before the first commit, and after `git init`, set the GitHub noreply address in this repository and check `git config user.email`. The global setting is
  the wrong one. After committing, check authors and committers with `git log --format='%ae %ce' | sort -u`.
- `test_nothing_to_publish_names_this_machine_or_its_user` checks the files. Write paths relative to the project.

## Keeping track of progress
Before ending a session that changed something, update `PROGRESS.md`: the "Where we are" date and
next step, stage states, open items, and a short log entry with what was learned, including what
failed. Record design choices in `DECISIONS.md`. Write only what was actually checked.
