# Design decisions

Each entry gives the choice, the alternatives, and what would change my mind. "Untested" means
the choice was a judgement and no experiment here supports it yet.

## 1. Simulate both lives, with the same luck
**Alternatives:** one calculation with the most likely values (built: `point_estimate`);
finding real people who moved and people who stayed, and comparing them; asking an LLM (built: `guess`).

**Tested (with the first range for `wage_gap_captured`, before entry 12):** for the Moscow claim (is the repaid share at least 50%?), by relative wage:

| Relative wage | Single calculation: share repaid | Simulation: P(claim) |
|---|---|---|
| 1.5 | 0% | 6% |
| 2 | 28% | 31% |
| 2.5 | 53% | 63% |
| 3 | 71% | 85% |
| 4 | 100% | 99% |

At 2.5 the single calculation just says "yes", while the simulation shows more than a one in
three chance of "no". For the yacht (5.9M against 10M) the single calculation is enough. So
simulation earns its place near the threshold, and is unnecessary far from it.

**Would change my mind:** person-level data on movers. Comparing real people would replace the
weakest guess, `wage_gap_captured`, and no amount of simulation can do that.

## 2. Keep only worlds that match known facts
**Why:** "my mortgage" says the person has one. Ignoring that gave 50% for the Moscow claim, not 63% (numbers from before entry 12).
**Limit:** only one fact is supported, owning a flat today. Today's salary would be more
informative, and is the next one to add if a real claim needs it.

## 3. The LLM never produces a result number
**Why:** results must be reproducible. The code prints the numbers from the chosen run, and
labels the model's text "not computed".
**Limit:** the model does choose inputs, such as the price of a yacht. These are listed as
filled in by the model. A rule tells it to use only tool numbers in its explanation, but
nothing checks that.

## 4. `workflow` and `agent` both exist
The agent was first added to learn how a tool loop works, not because the workflow had failed.
**One live run each (2026-12-24), so treat this as a first look:**

- *Missing data:* the workflow can only refuse the Novosibirsk claim. The agent found the data
  and answered it, in about 3 minutes and 25 turns.
- *Data already there:* for the yacht the agent tried three prices, which the workflow cannot do,
  but its main price was its own choice. Its 5M gives "insufficient evidence"; 10M gives "not supported".

So use the workflow when the data exists and the claim is precise, and the agent otherwise.

## 5. A hand-written loop, no framework
**Alternatives:** the SDK's tool runner, a hosted agent, an agent framework. All mean less code
and a hidden loop, and seeing the loop is the point here.

## 6. Yearly steps, triangular guesses, 20,000 worlds
Yearly because the sourced data is yearly. Triangular because low, likely and high are easy to
argue about. With 20,000 worlds, five different seeds gave 62.3% to 63.1% (before entry 12), so random error is
about one point, far smaller than the effect of the guesses.

## 7. Retrieval: the model finds, code checks
Added because claims about other cities had no evidence at all.
**Alternatives:** trusting the numbers the model reports; writing a scraper for each site.
**Limit:** see "The number check is partial" in the README. At least 2018, 2025 and one year
between are required. Years between known points assume steady growth; nothing is extended past them.

## 8. A conclusion must survive the guesses
The 80% and 20% cut-offs are arbitrary. The rule is not: if moving one guess flips the answer,
the evidence has not decided it. Guesses are moved one at a time, so two moving together could
still flip a "supported" result.

## 9. Two ways to run the same tools
`--via claude` lets the Agent SDK own the loop; `--via api` uses the hand-written one. Both call
the same `execute()`, simulator and number check, so only the loop differs.
**Our own `fetch_page`:** the number check needs the page's text, and Claude Code's built-in page
reader returns an answer about the page. It refuses addresses on this machine or local network.

## 10. Say whether the decision mattered
A claim can be likely and still be wrong about the cause. In the Novosibirsk run, 5M in the bank
was 70% likely after moving and 79% likely without moving. The conclusion now prints both.

## 11. Fix the experiment format, not the agent
**Tested (2026-12-25)** on 12 harder claims. `workflow` got 9. The agent, tried on six of them, made
the same three mistakes. Both turned "less than a million" into "at least a million", which gives the
opposite answer. The agent noticed and warned in its text, but the printed conclusion was still wrong.

The format had no way to say what the claims said. Adding `direction`, `compared_with_actual` and the
`owns_flat` metric fixed all three, and made "richer than I am now" testable instead of refused.
**Lesson:** when two very different setups fail in the same way, look at what they share.

**Limit:** the prompt's examples resemble some of the 12, so 12 of 12 afterwards proves little. The
better sign is 6 of 6 on claims kept aside. They were written by the same author, so it is a mild one.
**Still refused, on purpose:** other dates, two moves, career changes, multiples of unknown amounts.

## 12. Base the pay assumption on studies
**Changed (2026-12-25):** `wage_gap_captured` from a guess of 0.2 to 1.0 (most likely 0.6) to
0.2 to 0.8 (most likely 0.5). Sources and reasoning are in `v1/EVIDENCE.md`.
**Effect:** the Moscow mortgage claim goes from 63% to 48%; its range from 7-97% to 7-86%. No
conclusion changed: it is still "insufficient evidence".
**Lesson:** averages from studies cannot settle a claim about one person. Someone who really moved
knows their own pay before and after, which answers this directly.
Saved runs now store the ranges they used, so `replay` still works after a change like this.

## 13. The person's own facts replace assumptions
**Partly replaced by entry 14:** pay is now combined with the studies, and the 7% was wrong.

**Chosen:** the profile can state pay before and after the real move, and the flat's price.
`use_own_facts` turns them into `relative_wage`, a range for `wage_gap_captured`, and a fixed
`price_factor`.
**Pay stays a range.** One raise mixes the move with luck: in the simulator pay drifts about 7% a
year. For Sverdlovsk to Moscow, pay in 2020 and 2022 gives the measured share plus or minus 0.3, as
wide as the studies' range. Years closer together give a narrower range. The 7% is itself a guess.
**Used only where they fit.** A raise in Moscow says little about pay in Kazan, so other moves fall
back to the general ranges, and the report says so.
**Replaced, not averaged with the studies:** those describe averages, not how much people differ.
Combining them would give a narrower range that we could not justify.
**Not solved:** a raise may have come from a promotion, not the move. The other path is also assumed
to give the same share of the gap in an earlier year.
**Tested:** facts built from known answers are recovered. With random luck added to 1,000 made-up
payslips, the range contained the true share 98.5% of the time, given that the 7% is right.

## 14. Pay drifts more than guessed, so payslips are combined with the studies
**Changed (2026-12-25):** the fixed 7% yearly drift became the varied assumption `pay_drift`, 0.10 to
0.24, most likely 0.17. Sources are in `v1/EVIDENCE.md`.

| Claim (example person) | P before | P after | Range over the pay gap, before | after |
|---|---|---|---|---|
| Half the mortgage repaid | 48% | 58% | 7-86% | 33-79% |
| Own a flat by now | 88% | 84% | 42-100% | 58-98% |
| Richer, Kazan to Moscow 2019 | 79% | 72% | 21-100% | 36-94% |
| 10M yacht | 0% | 9% | 0-0% | 9-10% |

No conclusion changed, but the yacht is now close: with drift at 0.24 it reaches 19%, and "not
supported" needs 20% or less. More luck pulls results away from 0% and 100%, and makes each other
assumption matter less.
**Consequence for payslips:** one raise is now a weak measurement. Pay from 2020 and 2022 gives the
share give or take 0.30, wider than the studies. Used alone, adding facts would have made the answer
vaguer. So `combine` averages both, trusting each by its precision.
**Cost:** the studies describe averages, so this assumes people differ from them only through the
drift. Treating both as bell curves is also an approximation.
**Tested:** a perfect measurement gives the measured share, a useless one gives the studies' range.

## 15. Start over: the agent writes the model
**Changed (2026-12-25):** version 1 had Russia and mortgages built in, and the LLM only filled in a form. The user
pointed out that this could be ordinary software. In `whatif/` the agent writes the model for each claim.
**Alternatives:** add more topics to version 1 (still a pipeline); let the agent write free Python (more
expressive, but needs a sandbox and is harder to audit).
**Also decided:** evidence is named by the agent, not numbered, after one run swapped two ids. Other choices and
their price are in the table in `LEARNINGS.md`.

## 16. A team, questions, and small models for the research
**Changed (2026-12-25):** the user asked for sub-agents that find and store data, detail questions, small models where they
fit, and the picture of many possible lives. New architecture `team`:

| Role | Model | Why this size |
|---|---|---|
| Lead: writes the model, decides what to ask and look up | Opus 5.6 | nothing checks its judgement except rival programs |
| Researcher: one question, finds and records numbers | Haiku 5.5 | code rejects a number that is not on the page |
| Reviewer (optional) | Opus 5.6 | judgement again |
| Stand-in for the person, in experiments only | Haiku 5.5 | reads a short card |

**The rule:** delegate to a small model where code can check the work. The lead receives evidence from the store, not from
the researcher's words.
**The lead never sees a web page.** That keeps its context short, and page text reaches it only as short quotes. A
researcher's remarks still can.
**Alternatives:** researchers without a lead (nobody decides what matters); a fixed "gather, then model" order (a pipeline again).

## 17. No orchestration framework for now
**Considered (2026-12-25):** LangGraph, CrewAI, LangChain, Langfuse. The Claude Agent SDK already gives the loop, tools and
search on the user's login, and our own part is one short function, `loop()`. A framework would hide the part this project
is meant to teach.
**Reconsider LangGraph** when an investigation must pause for days and survive a restart. **Langfuse** solves a different
problem, reading and comparing many runs, and is the first one worth adding.

## 18. Keep numpy, no numba
**Asked by the user (2026-12-25).** Measured on 75 saved programs: 52 ms for a typical run, 0.35 s for the slowest, about 0.2% of an
investigation. Sorting takes the most time, and numpy already does that in compiled code. Every program is new text, so
numba would compile each one again. **Reconsider** if we run thousands of programs per claim.

## 19. Rare doubts no longer decide the verdict
**Changed (2026-12-25):** an unknown that is true in fewer than 10% of worlds is left out of the reported range. It
still counts in P. Before, a 3% doubt could turn a 1% answer into "UNDECIDED".
**Checked:** no saved probability changed. Three labels did, all picnic claims, all now agreeing with the known truth.
The rule was written after seeing those claims, so that is not independent evidence for it.

## 20. Invented worlds are data, written in the engine's own language
**Chosen (2026-12-25):** `data/worlds.json` holds a hidden program, a story, and studies sampled from that program.
`whatif/worlds.py` knows no topic. The person's own choice counts as a known fact, because it says something about them.
**Alternative:** a separate Python simulator per world. More independent, but 12 pieces of code that could each be wrong.
**Price:** an engine bug could be graded as the truth, so 11 of 12 truths are also checked by hand formula in the tests.
**All documents go in the prompt,** also for `direct`. Otherwise we would measure who has a search tool.

## 21. Yes and no are numbers
**Bug found (2026-12-25):** comparisons returned numpy booleans, and yes + yes gave 1, not 2. A study in one
world reported 45% where the hidden value was 70%, which is how it showed up. Now they return 1.0 and 0.0.
**Checked:** all 75 saved runs with programs give the same P(claim) as before.

## 22. Hard worlds have two right answers
**Chosen (2026-12-25):** each has facts only the person knows. We score against the truth with those facts, and also show the
best answer possible without them. Otherwise a setup that cannot ask would look like it reasons badly.
`told` and `synth-told` get the person's card, which separates reasoning from knowing what to ask.
**Checked:** all 8 truths against separate plain-numpy or hand calculations, because most have no formula.

## 23. `quick` exists, but `team` stays the default
**Chosen (2026-12-25):** `quick` asks once and writes one program. It matches the agent on worlds where the evidence is given, for about a ninth
of the price. Real claims come without evidence, and there it mostly guesses, so `ask` keeps using `team`.
**Who asks:** Opus by default. Haiku did as well on 8 worlds and saves 2 cents, but there the documents hint at what to ask.

## 24. The library reuses the hard worlds
**Chosen (2026-12-25):** same hidden programs, same truths, same studies; only their place changes. So what a setup loses against `quick` it loses by
searching or by trusting the wrong page. All pages stand in one library, and the easy worlds' documents fill the shelves.
**Same agents:** they keep their prompts and the evidence check. Only the search box is swapped, plus three sentences saying so.
**Search is BM25,** 10 lines and testable by hand. It matches words only. **Alternative:** embeddings, which would find pages by meaning and probably make
the trail of clues easier. Worth a comparison later.
**Traps are resolvable:** each says in its text that it is old, withdrawn, elsewhere or an advert. Otherwise there would be no right answer.
**`all-pages` is a control:** it separates finding a page from judging it.
**The order is search, ask, program,** not ask first as we had planned: good questions depend on what the pages say.
**Not changed yet:** `team` stays the default for real questions. Its failure here is one world, and one of its three runs was our test's fault.

## 25. Searching again is a parameter, not a new architecture
**Chosen (2026-12-25):** `quick` got `rounds`. The first search prompt is unchanged, so `search-once` stays comparable; a second prompt sees the pages
and may write more queries or none. The code owns the loop, the model only decides whether something is missing.
**Alternative:** the lone agent, which can also revise programs and add a rival, for about $0.90.
**The trail worlds have their own library,** which contains the first one. Adding pages to the first would have made its 34 runs count as old.
**Beware:** the person's card is not part of the check for old runs. After changing a card, move that world's runs away by hand.
**Researchers' surprises** are a separate setup until they are measured; `team` itself has not changed.

## 26. P comes from the best program, the range from all
**Changed (2026-12-25), approved by the user:** before, P was the average of the agent's programs. On runs with a known truth the first program was closer: 4.9 points
against 6.6 (23 invented-world runs) and 0.9 against 2.7 (6 real claims). The range held the truth in all 23, so rivals keep that job.
**Against it:** where nobody knows the mechanism, an average may be more honest, and now a wrong favourite is not softened. Hence always read P with its range.
**Old runs:** the files are untouched. `load` in `whatif/__main__.py` applies today's rule when reading, so all runs are judged alike.

## 27. What may be published
**Chosen (2026-12-25):** saved runs, the profile and compiled files stay out of git. Compiled Python files contain absolute paths. The privacy test reads the
user name from the machine instead of spelling it out. **Price:** someone who clones the project cannot repeat our tables without paying for new runs.

## 28. What the public repository holds
**Chosen by the user (2026-12-27):** the current system, its notes and experiment data, and one demo run. Version 1 stays on their machine only,
so the entries above that point into `v1/` cannot be followed from the public copy. The history was rewritten to one commit.
**The demo** is the Kraków run with a made-up person. Fetched page text was taken out; quotes and links stayed.
