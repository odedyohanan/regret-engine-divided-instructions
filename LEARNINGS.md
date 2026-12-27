# What we built and what it taught us

**Since 2026-12-25 the headline P comes from the agent's best program,** not from the average with its rivals. The tables below were written before that
and show the average; `score`, `summary` and `roles` now apply the new rule to old runs, so they print slightly different numbers.

**Newest part first:** the headline number, agents on the trails, trails of clues, a library to search, ask first then one program, the harder worlds, the first invented worlds, then the team, then the first comparison of architectures.

## The headline number now comes from the best program
Agents must finish with a best program and a rival. P used to be their average; now it is the first program's, and rivals only widen the range.

| Runs with a known truth | Runs | Average, old rule | Best program, new rule | Clearly closer: new, old |
|---|---|---|---|---|
| Invented worlds | 23 | 6.6 points off | 4.9 | 15, 3 |
| Real claims with a known answer | 6 | 2.7 | 0.9 | 4, 0 |

- We proposed the change after seeing the first row. **The second row is a fairer test,** because we had not looked at it before, but it is only 6 runs
  on claims with clear answers.
- P changed in 66 saved runs, by 5 points or more in 23 of them. Ranges and the verdict labels did not change through this rule.
- **It can also hurt:** in loom the team put the doubtful "bad knee" program first, and its answer moved from 56% to 41% (truth 71%).
- **What it cannot tell:** 19 of the 23 big changes are on questions without a known answer, such as `country-middle`, 39% to 47%. There the
  range matters more than P.
- The agents that made these runs were asked for "your best one and its rival(s)". The text now says that the first gives the probability. No live run has used the new
  text yet.

## Agents on the trails: the small loop was enough, and the forced rival costs accuracy
The lone agent, the team, and the team whose researchers report surprises, on three of the trail worlds. One run per cell.

| | well | loom | splint | Average distance | Cost | Time |
|---|---|---|---|---|---|---|
| **Truth** | 17% | 71% | 87% | | | |
| `search-on`, the workflow | 18% | 71% | 87% | 0.2 points | $0.14 | 54 s |
| `lone-agent` | 18% | 69% | 89% | 1.3 | $0.88 | 71 s |
| `lib-team` | 18% | 56% | 89% | 5.6 | $0.96 | 138 s |
| `team-surprise` | 16% | 68% | 85% | 2.3 | $1.00 | 154 s |

1. **`search-on` was at least as accurate as the agents, for a sixth of the price.** Every setup found every deciding page and none rested on a trap.
2. **We cannot say whether reporting surprises helps.** The plain team lost no clue here, so there was nothing to repair. In these worlds the clue
   stands on the page that answers the lead's own first question. In salve it stood on a page about something else. That was the hard part, and our
   new worlds do not have it. The notes also repeated much the lead already knew.
3. **The team's miss in loom is our test's fault.** The person's card says "you have a bad knee", meant as an idle detail. The stand-in turned that into "it would make the
   tall loom hard", and the lead sensibly modelled it. Without loom the plain team was 0.8 points off and the repaired one 2.0.

**The forced rival pulls right answers away.** Agents must finish with a best program and a rival, and our rule averages them. Over all 23 agent
and team runs on invented worlds:

| | Average distance from the truth | Closer to the truth, by over half a point |
|---|---|---|
| The program the agent listed first | 4.9 points | 15 runs |
| The average of its programs, our rule | 6.6 | 3 runs |

The truth was inside the range in 23 of 23. So the rival does its job in the range, and harm in the headline number. **Caution:** we looked at this after
seeing the results, and "first" is our reading of "your best one and its rival(s)". Invented documents spell out the mechanism, so a rival is usually wrong there. For a real decision nobody knows the
mechanism, and an average may be the more honest number.

**Our predictions:** right that the lone agent finds every page but is no closer than `search-on`, and on the price. Wrong that the plain team would lose a clue. The repaired team
was closer than the plain one, as predicted, but because of the knee and not because of the repair.

Limits: one run per cell, three worlds, two of which can be guessed. 9 runs, $8.53, not counting the model that plays the person.

## Trails of clues: a loop with one narrow choice was enough
Salve suggested that a loop pays when one page tells you what to look for next. So we built four new worlds of that kind
(`data/worlds_trail.json`), in a library of 83 pages. In well the trail has two steps: the well page names a vein, and that page names what feeds it.

The repair is small. After reading the pages of the first search, the model may write more queries, or none. `search-twice` stops after 2 rounds,
`search-on` when it has no more queries (at most 6). The model does not choose tools or revise programs: search, read, search again, ask, one program.

| One run per cell | hives | well | loom | splint | Average distance | Cost | Time |
|---|---|---|---|---|---|---|---|
| **Truth** | 75% | 17% | 71% | 87% | | | |
| `search-once` | 75% | 17% | 18% | 24% | 29.0 points | $0.08 | 39 s |
| `search-twice` | 75% | 18% | 71% | 87% | 0.1 | $0.10 | 46 s |
| `search-on` | 75% | 18% | 71% | 87% | 0.2 | $0.13 | 54 s |
| `all-pages` | 75% | 17% | 71% | 88% | 0.1 | $0.16 | 31 s |

What this suggests:
1. **Searching again repairs the workflow** for about 5 cents. In 5 of these 8 runs the deciding page came only in a later round, by a query
   with the clue's own word ("varrin", "Talmer grade", "Ister").
2. **`search-on` stopped by itself,** after 2 rounds, or 3 in the world with two steps. It never needed the limit of 6.
3. **Missing the page is expensive and hard to notice.** In loom, `search-once` used a hundred-year average and said 18% (range 1-46); the truth is 71%.
   In splint it even asked for the right grade, but had no table to read it with.

**Our trails leak.** `search-once` found the deciding page in 2 of 4 worlds without the clue. In well, the guess "drought records river spring recharge"
happened to match it. A small library with word search always returns something. So only loom and splint show what a second search is worth, and
`search-twice` reached the third page of well, and the loom log, partly by luck.

**A flaw in our test again:** the hives card first said the seller "swore" the queen was a Sorrel, while the truth took it as certain. The
stand-in said "I don't know" in 2 of 4 runs, which is fair. We changed the card to a plain fact and ran that world again. With the old card the averages were
8.0 (`all-pages`), 35.3 (`search-once`), 8.4 (`search-twice`) and 2.7 (`search-on`).

**The other repair,** `team-surprise`: researchers add what they were not asked about but the answer seems to depend on. Results are in the section above.

Limits: one run per cell, worlds written by us right after seeing salve, clues that name the next word outright. 20 runs including the 4
replaced ones, $2.37, not counting the model that plays the person.

## A library to search: the agent finally earns its price, in one kind of world
The 8 hard worlds again, with the same truths, but their studies now sit in a library of 66 pages (`data/library.json`). The others are pages
about something else and 16 traps: pages that are old, withdrawn, about another town, or adverts. The search box matches words, not meanings.

| Setup | What it does | Worlds (runs) | Distance from the truth | Needed pages seen | Cost per run |
|---|---|---|---|---|---|
| `no-pages` | asks the person, has no evidence | 8 (8) | 36.9 points | | $0.09 |
| `all-pages` | the whole library in the prompt | 8 (8) | 1.4 | all | $0.15 |
| `search-once` | writes 6 queries, reads the results, asks, one program | 8 (10) | 6.0; 1.8 without salve | 90%; all of them outside salve | $0.10 |
| `lone-agent` | searches as often as it likes | 2 (4) | 4.4 | all | $0.89 |
| `lib-team` | Opus leads, Haiku searches | 2 (4) | 17.2 | all, but by the researchers | $0.99 |

**Salve is the world that matters.** The page that decides it, a census of blood, mentions neither salve nor rash. You learn to look
for it only by reading another page: "gorse is known to act on the blood".

| Salve, truth 84% | Runs | What happened |
|---|---|---|
| `search-once` | 42, 47, 57% | never found the census. It read the clue, even asked about blood, but could not search again |
| `lone-agent` | 86, 84, 84% | read the clue, searched for "amber blood", found the census, asked the person. All three times |
| `lib-team` | 41, 63, 51% | went wrong in three different ways, see below |
| `all-pages` | 85% | nothing to find |

Why the team failed, from the traces:
- **41%: the clue was lost in the handover.** Four of five researchers opened the page with the clue, and one opened the census. None mentioned
  blood in its report, because it was not what they had been asked. The lead never knew.
- **63%: the average spoiled it.** The lead found the right program (83%), wrote that it trusted it more, and our rule then averaged it with
  a rival (42%) that ignores the person's blood. Second time we see this, after guild.
- **51%: our test failed, not the team.** The lead asked the right question, and the small model playing the person said "I don't know" although its card
  says amber. This run should not count against the team.

What this suggests:
1. **A loop is worth paying for when one finding tells you what to look for next.** That is the first case in this project where an agent clearly
   beat a workflow. Where the needed pages share words with the claim, six queries written in advance found them all.
2. **Splitting the work can lose what nobody asked for.** The researcher saw something important and had no reason to say so.
3. **If everything fits in the prompt, don't search.** `all-pages` was the most accurate and cost a sixth of an agent. The real web does not fit.
4. **Opus was not fooled.** No final agent program rests on a trap, and the errors of the other setups show no sign of one. Haiku did record trap
   numbers as evidence (3 in guild, 1 in salve), and the lead left them out. The traps do say what is wrong with them; real pages often don't.

**Our predictions** (written before the runs): right on `no-pages`, on `all-pages`, that salve would be the worst world for `search-once`
and why, and on Haiku recording traps. Wrong that `search-once` would average under 5, and wrong that the agent would be no closer to the truth: in salve
it was 34 points closer. In guild it was not (84% against 90%, truth 91%).

Limits: **the case for the agent rests on one world, 3 runs.** Only one of our worlds hides a page behind a clue, and we wrote it. The library is small and tidy, and agents ran on 2
of 8 worlds. 34 runs, $10.38, not counting the model that plays the person.

## Ask first, then one program: as good as the agent when the evidence is there
`quick` is two steps. One call reads the claim and asks the person up to 4 questions; a second call writes one program. The order is fixed,
so it is a workflow and not an agent. `quick-small` lets Haiku choose the questions; Opus still writes the program.

| Hard worlds, one run each | Worlds | Distance from the truth | Worst | Asked for the deciding fact | Cost per run | Time |
|---|---|---|---|---|---|---|
| `quick` | 8 | 1.1 points | 2.4 | 7 of 7 | $0.09 | 48 s |
| `quick-small` | 8 | 1.0 | 3.0 | 7 of 7 | $0.07 | 52 s |
| `ask`, the agent | 3 | 3.1 | 6.5 | 2 of 2 | $0.90 | 78 s |
| `quick` on the agent's 3 worlds | 3 | 1.5 | 2.4 | 2 of 2 | $0.10 | 54 s |

All three predictions held (under 4 points at about $0.10; Opus 7 of 7; Haiku at least 5 of 7).

**On the four open decisions it is another story.** There the truth is unknown, so we can only compare:

| | `quick` | Haiku team |
|---|---|---|
| More savings in Portugal | 50% (31-68) | 20% (0-42) |
| Debt-free after the state university | 43% (19-88) | 23% (0-52) |
| Coffee truck still open | 28% (10-47) | 25% (2-52) |
| 500 more days with parents | 19% (8-33) | 44% (21-85) |
| Average width of the range | 42 points | 52 points |
| Average cost, time | $0.32, 90 s | $1.72, 262 s |
| Pieces of evidence | 0 | 73 |

What this suggests:
1. **When all evidence is in hand, the loop buys nothing.** Two calls did as well as the agent for a ninth of the price.
2. **Haiku can choose the questions here.** But the documents name the variable ("amber or grey blood"), which makes asking easy.
3. **Without evidence, `quick` is confident for no good reason.** 66 of its 75 inputs on the open decisions were its own judgement, and still its
   ranges were narrower than the team's. No rival program challenged it. Three of four answers differ from the team's by 20 points or more.
   Use it for a fast first look, not for a verdict.
4. **So the remaining case for an agent is finding evidence.** That is the one skill no invented world has tested yet.

Limits: one run per cell; the person always knew the fact; 20 runs, $2.51, not counting the small model that plays the person.

## Harder worlds: asking matters most
Eight new worlds (`data/worlds_hard.json`). The mechanism has to be worked out, studies disagree or leave people out, some
histories run for 36 months, and in seven of them **one fact that decides the answer is known only to the person**. So there are two right
answers: `truth` uses everything, `unasked` is the best possible without that fact.

| World | What makes it hard | Truth | Unasked | `direct` | `told` | `synth-told` | `ask` |
|---|---|---|---|---|---|---|---|
| stall | running out of money before the profit comes | 48% | 65% | 67% | 57 57 55% | 51 52 50% | 46% |
| cistern | the same rain in both lives; nothing useful to ask | 49% | 49% | 48% | 41 51 44% | 48 48 48% | 48% |
| salve | two honest trials disagree | 84% | 58% | 59% | 84% | 85% | |
| guild | a career reveals ability | 91% | 35% | 40% | 90% | 90% | 85% |
| lock | protection depends on habit | 41% | 17% | 17% | 41% | 40% | |
| wool | twelve years of known prices | 67% | 40% | 40% | 67% | 66% | |
| baths | those who did not heal never came back | 30% | 50% | 50% | 33% | 33% | |
| race | the injured are not on the results list | 54% | 64% | 65% | 56% | 56% | |

`direct` sees the documents only. `told` is `direct` handed the person's card. `synth-told` also has the card, and writes a program.
`ask` is the agent, which must find out what to ask. A small model plays the person.

| | Worlds | Distance from the truth | Worst world | Cost per run |
|---|---|---|---|---|
| Always 50% | 8 | 16.0 | | |
| `direct` | 8 | 22.3 (but 1.2 from `unasked`) | 51 | $0.04 |
| `told` | 8 | 2.6 | 9 | $0.05 |
| `synth-told` | 8 | 1.5 | 3 | $0.06 |
| `ask` | 3 | 3.1 | 7 | $0.90 |

What this suggests:
1. **Knowing the right fact is worth far more than any architecture.** It moves the error from 22 points to about 2. `direct`
   reasoned almost perfectly from what it had, and was still worse than always saying 50%.
2. **The agent found out what to ask.** In stall and guild its first question was the decisive one, though nothing told it that something was
   missing. On those 3 worlds `direct` was 24 points off and `ask` 3. The large cost is the loop, not the questions.
3. **Programs beat reasoning by hand where a history is long and depends on its path.** In stall and cistern, `told` was 6.8
   points off over 6 runs and `synth-told` 2.1, with almost no spread between repeats. In the other six they were about equal.
4. **A forced rival can cost accuracy.** In guild the agent's best program said 91%, the truth. Averaging it with a rival at 79% gave
   85%. The range was right to include both; whether P should be their average is an open question.
5. **Ranges can still be too narrow.** The cistern programs gave 48-48% for a truth of 49%. They are right, but only a few
   hundred of the 20,000 worlds fit the known facts, and the range ignores that sampling error.

**Our predictions, written before the runs** (`PROGRESS.md`): right that `direct` would land near `unasked`, that `told`
would struggle with stall and cistern, and that `ask` would find the right question. Wrong that `told` would struggle with wool and guild:
it did both by hand. `ask` missed our 5 point target in guild (6.5).

**A flaw in our own test:** in the first runs `told` and `synth-told` both said 93% for salve. Their algebra was right: we had rounded
the studies too much to recover the spread. We printed more digits and ran that world again (now 84% and 85%). The table uses the new
runs; with the old ones, one run per world, the averages were 4.1 and 2.5. The old runs are in `runs/whatif/worlds/superseded/`.

Limits: one run per cell except stall and cistern; `ask` ran on 3 worlds only. The person always knew the fact and answered
truthfully. We wrote the worlds so that one private fact decides, so the size of the gain from asking is our choice, not a discovery about
real decisions. 38 runs, $4.44.

## Invented worlds: can it reason, when we know the answer?
A world is a hidden program with every parameter known. The engine computes the true counterfactual from it, and "studies"
are sampled from the same program. The agent sees the claim, the person's story and the studies. The same documents go to
every architecture, so this tests **reasoning, not searching**. 12 worlds, each with its own trap (`data/worlds.json`).

| World | Trap | Truth | Raw rate | `direct` | `synth` |
|---|---|---|---|---|---|
| tea | healthier people choose the alternative | 9% | 75% | 9% | 8% |
| glass | skill or luck? | 68% | 22% | 69% | 69% |
| orchard | other causes remain | 34% | 31% | 34% | 35% |
| academy | the decision does nothing | 0% | 68% | 2% | 0% |
| ferry | none, a control | 72% | 72% | 72% | 73% |
| crops | the same drought in both lives | 37% | 78% | 37% | 37% |
| inn | a study of survivors | 69% | 52% | 69% | 69% |
| harp | character shows in past choices | 12% | 35% | 12% | 11% |
| knee | the total points the wrong way | 43% | 65% | 45% | 45% |
| fleet | ten years of growth | 55% | 55% | 59% | 58% |
| hound | far too little evidence | 45% | 45% | 48% | 44% |
| kiln | a strong cause, so hedging is wrong | 95% | 97% | 95% | 95% |

"Raw rate" is how often the claim holds among people who chose the alternative.

| | Average distance from the truth | Truth inside the range | Cost per run | Time |
|---|---|---|---|---|
| Always 50% | 23 points | | | |
| Raw rate | 24 points | | | |
| `direct`, 12 worlds | 1.0 | gives no range | $0.02 | 11 s |
| `synth`, 12 worlds | 0.8 | 10 of 12 | $0.05 | 21 s |
| `agent`, 3 worlds (tea, harp, hound) | 1.4 | 3 of 3 | $0.80 | 65 s |

On those same 3 worlds `direct` was 1.1 points off and `synth` 0.9. One run per cell, 27 runs, $3.26 in all.

What this suggests:
1. **With good evidence in hand, Opus does not need our engine to get the number right.** It did the Bayes by hand, correctly.
   We wrote before the runs that this result would mean programs give transparency, not accuracy. For problems this
   size, that is what we see. What the program adds is a range, sensitivity, the picture, and a calculation you can repeat.
2. **So arithmetic is probably not the weak spot on real claims.** Finding evidence, and choosing a mechanism nobody states,
   are the likelier ones. These worlds test neither, because their documents name the mechanism.
3. **These worlds are too easy to rank architectures.** Everything scores near the ceiling. More runs on them would teach
   little.
4. **Two ranges missed the truth, both by less than 2 points** (knee and fleet). In the knee world `synth` took the study's
   percentages as exact, so its range had zero width. The gap is small, but that is overconfident.
5. **Knowing the truth caught a real bug on the first day.** The engine added yes + yes to 1, not 2 (`DECISIONS.md` 21). None
   of the 75 saved runs was affected.

Limits: one author, itself a Claude model, wrote the worlds, the truths and the prompts. The hidden programs use the same
language as the agents' programs. Search, questions and the team were not tested. The hound's true 45% could not be known
from its document, so being close there is partly luck: what counts is the wide range.

## The team: who does what
| Step | Who | Decided when? |
|---|---|---|
| What to model, ask and look up, and when to stop | the lead (Opus 5.6) | while it works |
| Which pages to search and open, which numbers to keep | researchers in parallel (Haiku 5.5) | while they work |
| Whether a number is really on the page; storing it | code | fixed |
| The simulation | written by the lead for each claim, run by a fixed engine | both |
| P(claim), range, label, picture | code | fixed |

Nothing in `whatif/` knows a topic. `test_no_topic_is_built_in` fails if words such as "mortgage" or "salary" appear in it.

### Experiment: who should do the research, and do questions help?
Four new decisions (move country, choose a university, open a business, live near parents), each with a made-up person to
ask. One run per cell, 16 runs. None has a known answer, so **this measures cost and behaviour, not accuracy**.
`runs/whatif/roles/`, and `uv run python -m whatif.experiment roles` prints the table without running saved ones again.

P(claim) and range:

| Decision | Lead alone | Haiku researchers | Sonnet researchers | Haiku, no questions |
|---|---|---|---|---|
| More savings in Portugal | 28% (1-68) | 20% (0-42) | 39% (2-67) | 48% (4-86) |
| Debt-free after the state university | 37% (2-67) | 23% (0-52) | 30% (0-74) | 40% (0-69) |
| Coffee truck still open | 21% (6-40) | 25% (2-52) | 15% (0-36) | 26% (7-48) |
| 500 more days with parents | 37% (6-88) | 44% (21-85) | 32% (18-58) | 40% (0-85) |

| Average per run | Lead alone | Haiku researchers | Sonnet researchers | Haiku, no questions |
|---|---|---|---|---|
| Cost at API prices | $1.30 | $1.72 | $5.33 | $1.61 |
| Time | 120 s | 262 s | 353 s | 251 s |
| Width of the range, in points | 62 | 52 | 54 | 69 |
| Pieces of evidence, all 4 runs | 19 | 73 | 145 | 84 |
| Cost per research task | - | $0.09 | $0.74 | $0.10 |
| Citations judged stretched (none was judged wrong) | 3 of 28 | 11 of 76 | 24 of 117 | 8 of 82 |

What this suggests, from one run each:
1. **Haiku is enough for research.** Sonnet cost 8 times as much per task and brought twice the evidence, but the ranges were
   no narrower. Code rejected 28 of Haiku's 101 attempts to store a number, which is what makes a small model safe here.
2. **Delegation did not save money.** The lead costs about $1 either way. The team buys about four times the evidence for 30%
   more money and twice the time. We can't say the answers are better.
3. **Questions may help more than a bigger model.** With the same researchers, asking narrowed the range in 3 of 4
   decisions. A narrower range is not proof of a better answer.
4. **Everything came out UNDECIDED.** That looks honest: what decides these cases was usually listed as "not known", such as
   how many foreign nurses get registered. But a label that never changes tells you little; read P and the picture.
5. **P moves by 11 to 28 points between settings.** Repeats of the same agent differed by up to 19 points before, so with one
   run per cell these differences prove little.
6. **A bug in our test harness was survivable.** The stand-in once returned the wrong number of answers. The lead saw the error
   and asked again, one question at a time. Now each question is answered separately.

## Technologies: what fits and what doesn't
| Technology | Verdict | Why |
|---|---|---|
| Data servers over MCP: [World Bank Data360](https://worldbank.github.io/ai4data/docs/mcp/mcp-for-official-statistics), [Data Commons](https://docs.datacommons.org/mcp/) | **Add first** | about 1 in 5 page fetches fails, and official series are what programs need. Topic-neutral. The number check must also accept their replies |
| [Langfuse](https://langfuse.com/integrations/frameworks/claude-agent-sdk) | **Add when comparing runs gets tiring** | shows traces and cost per step. The core is MIT and [runs in Docker](https://langfuse.com/self-hosting), so claims can stay on this machine |
| [PyMC](https://molab.marimo.io/github/pymc-devs/pymc-examples/blob/main/examples/causal_inference/interventional_distribution.ipynb) or NumPyro | Try as a rival engine | better inference when many precise facts are known; harder to read and slower for small programs |
| [DSPy GEPA](https://dspy.ai/api/optimizers/GEPA/overview/) | After made-up worlds exist | rewrites prompts from scored feedback, and today we have no score for open claims |
| [Inspect](https://inspect.aisi.org.uk) | Maybe | a ready evaluation framework with a log viewer; ours is one small file |
| [LangGraph](https://docs.langchain.com/oss/python/langgraph/durable-execution) | Not now | strong at graphs drawn in advance and at pausing for days. Our agent draws its own path |
| CrewAI, LangChain | No | roles and tool loops are what the Claude Agent SDK and our `loop()` already do, in code you can read |
| numba | No | the engine is 0.2% of the time, see `DECISIONS.md` 18 |

These are judgements from documentation. None of them has been tried here.

# The first comparison: four architectures

2026-12-25. Numbers come from saved runs in `runs/whatif/`; `uv run python -m whatif.experiment summary`
recomputes the tables without an LLM.

## Why we started over
Version 1 (`v1/`, not published) had the world built in: Russian wages, flats, mortgages. The LLM only filled in a form.
That is ordinary software with a language parser. In version 2 (`whatif/`) nothing about any topic is in the code.
The agent writes a small probabilistic program for each claim, and a generic engine runs it.

## Which part is what

| Kind | Where | What it does |
|---|---|---|
| **Conventional software** | `Session` in `whatif/agent.py`, `calculate` in `whatif/engine.py`, saving, recomputing | stores pages, checks quotes, runs only safe arithmetic, refuses to finish without a rival model |
| **LLM, not agentic** | `direct`, `synth`, the reviewer, the citation audit | one answer in a fixed format; code decides what happens next |
| **Agentic** | the loop in `agent()` | the model picks the mechanism, what to search, which page to trust, when to revise, and when to stop |
| **Statistics** | `run`, `influence`, `verdict` in `whatif/engine.py` | Bayesian weighting by known facts, a counterfactual replay with shared luck, sensitivity |

A test for "agentic": could you draw the flowchart before the run? For `synth` yes, for `agent` no.

## Results
82 runs on 10 claims. The six "known" claims have an answer in primary data, written down before the runs.
P(claim), one number per run:

| Claim | Truth | `direct` | `synth` | `agent` | `critic` |
|---|---|---|---|---|---|
| Stocks grew 5 times as much as gold | false | 2 2 2 | 0 0 0 | 0 | |
| Treasuries beat gold | true | 94 95 95 | 100 100 100 | 97 | |
| Manchester home beat London by 40 points | true | 75 81 73 | 80 84 74 | 92 | |
| Edinburgh dry on 10 July 2022 | true | 95 94 95 | 94 89 93 | 98 | |
| Edinburgh dry on 24 July 2022 | false | 45 46 47 | 52 54 60 | 1 | |
| Cycling saved 5 t of CO2 | false | 8 8 10 | 3 6 8 | 3 | |
| Moscow mortgage half repaid | none | 46 42 45 | 13 20 26 | 27 41 22 | 38 |
| Left the PhD, saved $300k more | none | 70 68 75 | 15 13 14 | 13 11 17 | 23 |
| Conversational Spanish | none | 83 84 83 | 40 50 38 | 42 44 41 | 50 |
| No knee osteoarthritis without running | none | 10 13 10 | 16 17 7 | 19 16 15 | 26 |

| | `direct` | `synth` | `agent` |
|---|---|---|---|
| Brier score, known claims (0 best; always saying 50% gives 0.25) | 0.047 | 0.061 | 0.001 |
| Average time | 9 s | 29 s | 107 s |
| Average cost at API prices | $0.01 | $0.06 | $1.14 |

## What we observed
1. **Writing a model without looking anything up did not help** on known claims (0.061 against 0.047). Looking
   things up did. But one claim, the wet picnic, accounts for most of that gap, and there the agent simply found the
   answer. This shows it uses evidence. It does not show that it reasons well about counterfactuals.
2. **Consistent is not the same as right.** `direct` barely varies between repeats, yet on the PhD claim it says about
   70% and every program says 11 to 23%. Its reasoning adds up typical gaps; the programs subtract taxes, living costs
   and a slow start. We cannot tell which is right, because the claim has no known answer.
3. **Known facts can reverse an answer.** For a random person who does not run, the programs give about 94% for having
   no knee osteoarthritis at 50. For someone who *has* it, the answer drops to between 7 and 38%, because
   whatever else caused it stays in the replay. `whatif.experiment ablate` shows this for every program.
4. **The agent followed "model first".** In 20 of 22 runs it ran a program before its first search, as AuditForecast
   suggests. We did not test the opposite order.
5. **Rivals show real disagreement.** For the mortgage, three reasonable mechanisms gave 17%, 32% and 66%. The reviewer
   prompted the 17% one, by asking whether the loan was taken before the move. A single model would have hidden this.
6. **The reviewer's effect is unproven.** It raised P by about 10 points in 3 of 4 runs, but repeats of the plain agent
   differ by up to 19 points, and each reviewed claim ran once. Its points were specific and sensible to read.
7. **Checked quotes can still be cited for the wrong thing.** One run swapped two evidence ids, so stock returns
   cited a wage table. A second model found 4 wrong citations out of 199, all in that run, and 26 stretched ones. Now
   the agent names its evidence. In 4 new runs none of 42 were wrong, too few runs to prove the fix.
8. **Failed calls did not stop it.** 55 of 198 page fetches failed (blocked sites, PDFs, dead links) and it
   moved on to other sources.

## Design decisions
| Decision | Alternative | Why | Price |
|---|---|---|---|
| A small language of our own for programs | let the agent write Python, or use PyMC | readable, safe without a sandbox, repeatable | less expressive; simple inference that fails on many precise facts |
| Weight simulated worlds by the facts | MCMC | a few lines you can read | needs at least 200 effective worlds |
| Same luck in both lives | simulate each life separately | the claim is about *this* person | assumes the decision does not change the luck itself |
| Separate luck from ignorance | one probability | research can only reduce ignorance | the agent does the labelling, and can get it wrong |
| At least two rival programs, plain average | weight models by fit | personal claims have too few facts to score models | rivals come from one LLM and may share its blind spots |
| Quotes checked by code | trust the agent | stops invented numbers | does not check meaning; the audit does, with another LLM |

## Limits
- **Six known claims is a small test**, and I wrote all ten. Treat the Brier scores as an illustration.
- **Most unknowns are still judgement:** 184 of 246 uncertain inputs in the plain agent runs. The report marks each one.
- Fixed since: rare doubts no longer force "UNDECIDED" (`DECISIONS.md` 19), and PDFs can be read.
- Causal claims still rest on the agent's chosen mechanism; nothing tests it.

## Still unanswered
- Are the probabilities on open claims any good? Still unknown. With the evidence handed over they are (invented worlds, above).
- Does the reviewer help, or only change things? Do more rival models help?
- Is the agent's choice of what to look up better than a simple rule?
- (Partly tried since.) When is "ask the person" better than "search the web"? In every open claim, something only the person knows was
  listed as missing, such as when the mortgage was taken.

## Next experiment
**Update:** A and C are built, see the top of this page. "Ask first, then one program" is built too. Next: **worlds with a library.** Put
the studies among many irrelevant and misleading pages behind a search tool, so agents must find them. Then compare the team, the lone agent
and a fixed "ask, search once, one program" workflow. That tests the one thing the agents are still needed for.
The table below was written before A.

| Direction | What we would learn | How to judge it | Cost |
|---|---|---|---|
| **A. Made-up worlds with known counterfactuals** | whether any architecture reasons well, not only looks up well | distance from the true P; how often the truth lies within the reported range | medium |
| B. Many programs instead of two, averaged equally or by fit (ModelSMC, Large Language Bayes) | whether model choice averages out | spread between repeats; error in A's worlds | low |
| C. Questions to the person (built since; not yet scored) | whether it knows what it does not know | how much the range shrinks per question; error in A's worlds | low |
| D. Compute the value of each search instead of letting the agent judge | agent judgement against decision theory | error per dollar | medium |
| E. Reviewer on and off, 5 repeats each | whether a second mind helps | error in A's worlds; share of points that change the answer | medium |

**Recommendation at the time: A.** Every other row needs it, because without a right answer we can only measure how much
architectures *differ*. Write 10 to 15 small hidden simulators, such as a career, a health or a business story. Each
gives a person's facts and a few "studies" with noisy data. The simulator knows the true counterfactual probability,
the agent sees only the story. Then compare `direct`, `synth` and `agent`, and add B as the first new idea,
since it is cheap.
**What would change our minds:** if `direct` comes as close to the truth as `agent`, the programs give
transparency but not accuracy.
