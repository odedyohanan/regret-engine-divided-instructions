# Plan and progress

**Goal:** learn to build agentic systems by testing "what if I had decided differently" claims
on any topic. Learning comes first; this is not a product.

## Where we are (2026-12-25)

**`whatif/` works on any decision, with a team of agents, questions to the person, and a picture of the possible lives.** Tests: 63
pass. All 75 saved runs with programs give the same P(claim) again. 24 invented worlds with known answers (12 easy, 8 hard, 4 with a trail of clues) now measure accuracy. Results, limits and technology choices: `LEARNINGS.md`.

**Next step, waiting for the user:** `team-surprise` three times on salve (about $3), the only world where the team really lost a clue, and `search-on`
on the 8 hard worlds (about $1). The user may publish the project later: see "Before publishing" in `AGENTS.md`.
Still open too: the user trying it on a real decision of their own.

| Stage of `whatif/` | State |
|---|---|
| Agent writes a model for each claim; generic engine | done |
| Architectures compared on 10 claims, 82 runs | done |
| Team with small-model researchers, questions, picture | done, 16 runs on 4 decisions |
| Official data servers (MCP) for the researchers | proposed |
| Invented worlds with known answers, to measure accuracy | done: 12 worlds, 27 runs. Too easy |
| Harder worlds: facts only the person knows, conflicting studies, long histories | done: 8 worlds, 38 runs |
| `quick`: ask first, then one program | done: 20 runs. Matches the agent when evidence is given; overconfident without |
| Worlds with a library to search, to test finding evidence | done: 34 runs. The loop pays when one finding leads to the next; the team lost clues |
| Worlds with a trail of clues; searching again | done: 4 worlds, 20 runs. Searching again repairs the workflow for 5 cents |
| Researchers report surprises (`team-surprise`) | 3 runs. Unclear: the plain team lost no clue in these worlds either |
| Give `search-on` the real web instead of the library | idea, if it holds up against the agents |
| Should P be the average of the best program and its rival? | done: no, P now comes from the best program |
| Langfuse for reading runs; PyMC as a rival engine; GEPA for prompts | ideas |

Version 1 lives in `v1/` (on this machine only, not in git) and is finished. The plan and open items below are about it.

## High-level plan

| Stage | What it teaches | State |
|---|---|---|
| 0. `guess` | the baseline: a fluent number with nothing behind it | done |
| 1. `workflow` | structured output; the LLM translates, code is in control | done |
| 2. `agent` | a tool loop, error recovery, a turn limit, an explicit finish | done |
| 3. Retrieval | the agent finds data for a new region; code rejects numbers it cannot verify | done |
| 4. Evaluation | measure before adding complexity: is `agent` better than `workflow`? | **now**: 26 claims, `workflow` 26 of 26 after a fix. For translation, `agent` was no better |
| 5. Critic | a second model attacks the assumptions; keep it only if stage 4 shows it helps | idea |

## Open items

- [ ] Put real numbers in `v1/data/profile.json`. It is still a copy of the invented example.
- [x] Grow the claim set to about 20 (26 now).
- [ ] Get claims written by someone else. All 26 have the same author.
- [ ] Support other end dates ("by 2022"). Refused today.
- [ ] Repeat agent runs on one claim to see how much its choices vary. So far: one run each.
- [x] Find evidence on what movers really earn. Range is now 0.2 to 0.8, from studies.
- [x] Let the profile state pay before and after the move, and the flat's price.
- [x] Find evidence for the yearly pay drift. Now 0.10 to 0.24, from studies; the 7% guess was too low.
- [ ] Read Koval and Polbin 2020 when its site responds: lasting shocks to Russian incomes.
- [ ] Pay rises at once after a move in the simulator. One study suggests it takes years.
- [ ] Tighten the number check: it does not verify that a number belongs to its year or region.
- [ ] Run the hand-written loop live (`--via api`, needs an API key). Tested with canned replies only.
- [x] Decide on version control. Git since 2026-12-25, with the personal noreply address. Pushed 2026-12-27 to a public GitHub repository (`origin`).

## Log

Newest first. One entry per session: what changed, what we learned, what is next.

### 2026-12-27, a smaller public repository
- **Changed:** version 1 is no longer in git. One demo run is, in `demo/`. History was rewritten so the earlier public commits' files are not in it.
- **Note:** `uv.lock` and `pyproject.toml` still list `anthropic`, which only version 1 uses.

### 2026-12-25, the headline number, and ready to publish
- **Changed:** P comes from the best program, rivals only widen the range. Saved files stay as they were; `load` applies the rule when reading them.
- **Checked:** closer to the truth on 23 invented-world runs (4.9 points against 6.6) and 6 real known claims (0.9 against 2.7). 52 of 52 runs recompute the same.
- **Privacy:** the git repository was created after these checks, with the personal noreply address set first. `.gitignore` keeps out runs, the profile and compiled files. A test fails if a user name or home path enters a file
  that would be published. **Not tested:** a live run with the new wording for `finish`.

### 2026-12-25, agents on the trails
- **Predicted before any run**, on well, loom and splint, one run per cell: (1) `lone-agent` finds the deciding page 3 of 3 times and averages under 5
  points, but is not closer than `search-on` (0.2), because it must average in a rival. (2) In `lib-team` the lead misses the clue or the deciding number in at
  least 1 of 3. (3) In `team-surprise` the clue reaches the lead in 3 of 3, and its average distance is smaller than `lib-team`'s. (4) Every agent run costs at
  least 5 times `search-on`.
- **Measured:** 1 held (3 of 3, 1.3 points). 2 wrong: the plain team lost nothing. 3 held on paper (2.3 against 5.6), but the difference comes from one
  misplayed card, not from the repair. 4 held (about 6 times).
- **Learned:** the agents' first program was nearly always right, and averaging it with the forced rival moved it away.
- **What failed:** these worlds do not reproduce the way salve breaks the team. An idle detail on the loom card ("a bad knee") became a real cause.
- **Cost:** $8.53 at API prices for 9 runs.

### 2026-12-25, trails of clues
- **Predicted before any run**, 4 new worlds, one run per cell: (1) `search-once` finds the deciding page in at most 1 of 4 and is at least 20
  points off on average. (2) `search-twice` finds it in hives, loom and splint and not in well, which needs a third round. (3) `search-on` (up to 6 rounds)
  finds it in all 4, averages under 4 points, stops by itself, and costs under $0.25 a run. (4) `all-pages` stays under 3 points.
- **Measured** (after correcting the hives card): 1 half: 29 points off, but it found the page in 2 of 4 worlds, by lucky guesses. 2 wrong about well:
  a lucky query reached the third page in round 2. 3 held: 4 of 4, 0.2 points, $0.13, at most 3 rounds. 4 held: 0.1 points.
- **Learned:** when a loop is needed, its only open choice can be "what else should I search for?".
- **What failed:** two trails can be guessed. The hives card was hearsay while the truth took it as fact; its first 4 runs are in
  `runs/whatif/worlds/superseded/hives-hearsay/`. With them, prediction 4 failed (8.0 points).
- **Cost:** $2.37 at API prices for 20 runs. **Not tested:** `team-surprise`, any agent on these worlds, repeats, `search-on` on the 8 hard worlds.

### 2026-12-25, a library to search
- **Predicted before any run:** (1) `no-pages` is at least 15 points from the truth on average. (2) `all-pages` (the whole library in the
  prompt) stays under 3: Opus sees through the traps. (3) `search-once` sees at least 85% of the needed pages and averages under 5; its worst
  world is salve, because the blood census mentions neither salve nor rash. (4) On salve and guild `lone-agent` and `lib-team` see
  every needed page and rest on no trap, but are not closer to the truth than `search-once`, at 5 times its price or more.
  (5) At least one Haiku researcher records a number from a trap; the lead does not use it.
- **Measured:** 1, 2 and 5 held. 3 half: 96% of the needed pages in the first run of each world (90% with the salve repeats) and salve the worst, but 6.0 points on average. 4 half: every needed page seen and no
  trap used, at 9 times the price, but in salve the lone agent was 34 points closer than `search-once`. In guild it was not closer.
- **Learned:** a loop pays when one page tells you what to look for next. The team's researchers read the clue and did not pass it on.
- **What failed:** 11 runs stopped with "Not logged in" when two processes ran 18 calls at once; one process with 9 worked. The cause is a guess. In one team run
  the stand-in said "I don't know" to something on its card. Two of the salve repeats were run because the first result was surprising.
- **Cost:** $10.38 at API prices for 34 runs, more than the earlier pieces. **Not tested:** agents on the other 6 worlds.

### 2026-12-25, ask first, then one program
- **Predicted before any run:** (1) `quick` averages under 4 points from the truth on the 8 hard worlds, for about $0.10 a run.
  (2) Opus asks for the deciding fact in all 7 worlds that have one. (3) Haiku does so in at least 5 of 7.
- **Measured:** all three held. 1.1 points for $0.09 with Opus asking, 1.0 for $0.07 with Haiku; both asked for the fact in 7 of 7.
- **Learned:** on the four open decisions, with no documents, 66 of 75 inputs were guesses and yet the ranges were narrower than the team's.
- **Cost:** $2.51 at API prices for 20 runs. **Not tested:** repeats, search on invented worlds.

### 2026-12-25, harder worlds
- **Predicted before any run:** (1) `direct` lands near `unasked`, about 20 points from the truth, because it cannot ask.
  (2) `told` is good where there is a formula (salve, lock, baths) and at least 5 points off in stall, cistern, wool and guild.
  (3) `synth-told` beats `told` on those four. (4) `ask` asks for the right fact in stall and guild and comes within 5 points.
- **Measured:** (1) right, 22 points off. (2) right for stall and cistern, wrong for wool and guild. (3) true for stall and cistern
  (6.8 against 2.1 points over 6 runs), about equal elsewhere. (4) asked the right question in both; 1.5 and 6.5 points off.
- **Failed:** our salve world was rounded so much that its truth could not be recovered. Fixed and run again.
- **Open:** the range ignores sampling error when few worlds fit the facts; averaging with a rival can move P away from a right answer.
- **Not tested:** search and researchers on invented worlds; a person who is wrong or unsure. Cost: $4.44.

### 2026-12-25, invented worlds
- **Built:** `whatif/worlds.py` and `data/worlds.json`; `agent(closed=True)`, which has nothing to search with.
- **Measured:** distance from the truth: `direct` 1.0 points and `synth` 0.8 on 12 worlds, `agent` 1.4 on 3. Always saying 50% gives 23.
- **Learned:** with the evidence handed over, the model alone reasons well. Programs add a range and a check, not accuracy.
- **Found:** an engine bug, yes + yes = 1. Fixed; no saved run was affected.
- **Not tested:** search, questions and the team on invented worlds. Cost: $3.26 at API prices.

### 2026-12-25, the team
- **Why:** the user wants it generic, with agents that find and store data, questions, small models, and many possible lives.
- **Moved:** version 1 to `v1/`, whole. Its five saved runs still replay. `whatif/` no longer imports from it.
- **Built:** `team`, `MODELS` per role, evidence with several values, PDF reading, questions, `picture`.
- **Measured:** Haiku researchers cost $0.09 per task against $0.74 for Sonnet, with no visible loss. The team costs more than
  a single agent ($1.72 against $1.30) and finds about four times the evidence. Whether answers improve is unknown.
- **Cost surprise:** the 16 runs came to $40 at API prices; about $17 had been expected. Sonnet researchers alone were $17.
- **Failed:** the stand-in returned the wrong number of answers once; the picture showed a wrong unit. Both fixed.
- **Not tested:** nobody has yet answered the questions by hand in a live run.

### 2026-12-25, version 2
- **Why:** the user found version 1 too narrow (Russia, mortgages) and not really agentic.
- **Built:** `whatif/`, from ideas in five papers and related work (`RESEARCH.md`).
- **Measured:** the agent was right on all six claims with known answers; the model alone missed or hedged on one.
  Writing a program without looking anything up did not beat simply asking.
- **Failed:** one run swapped two evidence ids. Fixed by naming evidence; 4 later runs had no wrong citation.
- **Not shown:** whether answers on open claims are any good, or whether the reviewer helps.
- **Open:** PDFs can't be read; the verdict rule overreacts to rare doubts; the ACM paper could not be opened.

### 2026-12-25
- **Built:** 18 more claims (12 hard, 6 kept aside), a scorer for both modes, and three additions to
  the experiment format: "at most", "compared with real life" and "owns a flat".
- **Measured:** hard claims 9 of 12 before the fix, 12 of 12 after. Kept-aside claims 6 of 6 after
  (not run before). The agent failed the same three before the fix.
- **Learned:** "less than X" was silently tested as "at least X", the opposite question. Neither
  mode could avoid it, because the format could not express it.
- **Researched:** movers' pay. Two Russian studies suggest a mover keeps roughly 0.3 to 0.7 of the
  pay gap. The mortgage claim went from 63% to 48%, still "insufficient evidence".
- **Learned:** we found no study that follows the same Russians before and after moving.
- **Built:** `real_pay` and `real_flat` in the profile replace assumptions where they fit the claim.
- **Learned:** payslips are about this person, but less decisive than expected. With made-up facts the
  mortgage claim got a flat price that no longer varies, yet pay still left it "insufficient
  evidence" in all three cases tried, because one raise also contains luck.
- **Researched:** yearly pay drift. The guess of 7% was below every estimate found; Russian data suggest
  about 17 to 24%. The mortgage claim went from 48% to 58%, still "insufficient evidence".
- **Learned:** a fixed "simplification" can hide a wrong guess, because nothing ever varied it.
  With real drift, payslips barely move the answer, so they are now combined with the studies.
- **Next:** the user's real numbers.

### 2026-12-24
- **Built:** the simulator on 2018-2025 data, the three modes, checked web retrieval, conclusions
  that need to survive every guess, saved runs with `replay`, and clear profile errors.
- **Ran live:** translation 8 of 8. The agent found Novosibirsk data; 16 of 16 figures were right.
- **Learned:**
  - The first Moscow result was wrong because it ignored that the person already has a mortgage.
    Known facts must filter the simulated worlds.
  - A single calculation is enough far from the threshold; simulation matters close to it.
  - A likely claim can still be wrong about the cause: 5M in savings was as likely without moving.
  - The agent's own choices can change the conclusion (a 5M or a 10M yacht).
- **Next:** stage 4, harder claims.
