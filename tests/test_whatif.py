import asyncio
import math
import re
from pathlib import Path

import numpy as np
import pytest

from whatif import __main__ as cli
from whatif import agent, worlds
from whatif.agent import Session, call, report
from whatif.engine import Program, calculate, picture, run, verdict
from whatif.library import Library
from whatif.picture import page


def inp(name, kind, *params, per_step=False, uncertainty="ignorance", basis="judgement"):
    return {"name": name, "kind": kind, "params": list(params), "per_step": per_step,
            "uncertainty": uncertainty, "basis": basis, "why": "test"}


def program(**changes):
    """x is unknown, the decision adds `moved`, and the claim is that the total is positive."""
    return Program.model_validate({
        "name": "m", "idea": "i", "decisions": [{"name": "moved", "actual": 0, "alternative": 1}],
        "inputs": [inp("x", "normal", 0, 1)], "series": [], "before": [], "steps": 0, "states": [],
        "after": [{"name": "y", "expr": "x + moved"}], "facts": [], "claim": "y > 0", "outcome": "y"} | changes)


def test_probability_matches_the_formula():
    assert run(program())["p_claim"] == pytest.approx(0.841, abs=0.01)  # P(Z > -1)


def test_facts_update_beliefs_like_bayes():
    # x ~ N(0,1), observed as 2 with sd 1 in real life: posterior N(1, 0.5), so P(x + 1 > 2) = P(x > 1) = 50%
    fact = {"expr": "y", "value": 2, "sd": 1, "basis": "stated"}
    r = run(program(facts=[fact], claim="y > 2"))
    assert r["p_claim"] == pytest.approx(0.5, abs=0.02) and r["p_claim_before_using_facts"] == pytest.approx(0.159, abs=0.01)
    # log N(2; 0, sqrt 2): how well the model predicted the fact
    assert r["log_evidence"] == pytest.approx(-0.5 * 2 - 0.5 * np.log(2 * np.pi * 2), abs=0.03)


def test_both_lives_share_their_luck():
    r = run(program(claim="y - actual_y == 1"))
    assert r["p_claim"] > 0.99 or r["outcome"]["difference"] == [1, 1, 1]


def test_steps_compound():
    p = program(inputs=[inp("r", "fixed", 0.1)], steps=3, after=[],
                states=[{"name": "money", "initial": "100", "update": "money * (1 + r * moved)"}],
                claim="abs(money - 133.1) < 0.001", outcome="money")
    r = run(p)
    assert r["p_claim"] == 1 and r["outcome"]["actual"] == [100, 100, 100]


def test_facts_the_model_cannot_explain_are_reported():
    with pytest.raises(ValueError, match="fit the facts"):
        run(program(facts=[{"expr": "y", "value": 9, "sd": 0.1, "basis": "stated"}]))


def test_influence_finds_what_matters():
    r = run(program(inputs=[inp("x", "normal", 0, 1), inp("idle", "normal", 0, 1)]))
    first, last = r["influence"]
    assert first["input"] == "x" and first["p_if_high"] - first["p_if_low"] > 0.4
    assert abs(last["p_if_high"] - last["p_if_low"]) < 0.03


@pytest.mark.parametrize("expr", ["__import__('os')", "x.real", "open('f')", "[1][0]", "(lambda: 1)()", "exp(x, out=x)"])
def test_programs_can_only_do_arithmetic(expr):
    with pytest.raises(ValueError):
        calculate(expr, {"x": np.ones(2)})


def fake(p, low=None, high=None, uncertainty="ignorance"):
    spread = [] if low is None else [{"input": "a", "p_if_low": low, "p_if_high": high, "uncertainty": uncertainty}]
    return {"p_claim": p, "influence": spread}


def test_verdict_separates_luck_from_ignorance():
    assert verdict({"a": fake(0.9, 0.85, 0.95)})["label"] == "SUPPORTED"
    assert verdict({"a": fake(0.5, 0.1, 0.9, "luck")})["label"] == "PINNED DOWN, NOT DECIDED"
    assert verdict({"a": fake(0.5, 0.1, 0.9)})["label"] == "UNDECIDED"
    split = verdict({"a": fake(0.95), "b": fake(0.1)})
    assert split["p_claim"] == 0.95 and (split["low"], split["high"]) == (0.1, 0.95)  # the rival only widens the range
    assert split["label"] == "UNDECIDED" and split["depends_most_on"] == "the choice of model"


def test_an_investigation_offline():
    s = Session("claim")
    s.pages["https://p.example"] = "Rents rose\nby | 12.5 | percent in 2020."

    async def go():
        quote = {"name": "rents_2020", "url": "https://p.example", "quote": "rose by 12.5 percent", "values": {"2020": 12.5}, "meaning": "rents"}
        assert (await call(s, "record_evidence", quote | {"values": {"2020": 12.5, "2021": 13}}))[1]  # not in the quote
        assert (await call(s, "record_evidence", quote | {"quote": "fell by 12.5 percent"}))[1]  # not on the page
        cited = program(inputs=[inp("x", "normal", 0, 1, basis="rents_2020")]).model_dump()
        assert (await call(s, "run_program", cited))[1]  # not recorded yet
        assert not (await call(s, "record_evidence", quote))[1]
        assert (await call(s, "record_evidence", quote))[1]  # the name is taken
        assert not (await call(s, "run_program", cited))[1]
        done = {"models": ["m"], "explanation": "", "not_known": []}
        assert (await call(s, "finish", done))[1]  # needs a rival
        await call(s, "run_program", program(name="rival", after=[{"name": "y", "expr": "x * 2 + moved"}]).model_dump())
        assert not (await call(s, "finish", done | {"models": ["m", "rival"]}))[1]

    asyncio.run(go())
    o = report(s, s.final.models)
    assert len(o["p_by_model"]) == 2 and cli.recompute(o)
    cli.show(o | {"claim": "c", "architecture": "agent"})
    cli.story(o)


def test_a_stranger_does_not_inherit_what_we_know_about_me():
    # In real life y was 2, which says x is high. I keep that x in the other life; a stranger draws a new one.
    p = program(facts=[{"expr": "y", "value": 2, "sd": 0.5, "basis": "stated"}])
    assert run(p)["p_claim"] > 0.99
    assert run(p, same_person=False)["p_claim"] == pytest.approx(0.841, abs=0.03)


def growing(**changes):
    return program(**{"inputs": [inp("luck", "normal", 0, 1, per_step=True, uncertainty="luck"), inp("x", "normal", 1, 1)], "steps": 4, "after": [],
                      "states": [{"name": "wealth", "initial": "0", "update": "wealth + luck + x * moved"}], "claim": "wealth > actual_wealth",
                      "outcome": "wealth", "plot": "wealth", "x_start": 2020} | changes)


def test_the_picture_shows_the_same_worlds_as_the_numbers():
    p = growing()
    d, r = picture(p, lives=400), run(p)
    assert d["x"] == [2020, 2021, 2022, 2023, 2024] and d["band_other"][-1] == r["outcome"]["alternative"]
    assert np.mean([l["holds"] for l in d["lives"]]) == pytest.approx(r["p_claim"], abs=0.06)  # lives are drawn in proportion
    for l in d["lives"][:20]:  # one world, same luck: the lives differ only by the decision's effect
        assert l["other"][-1] - l["actual"][-1] == pytest.approx(4 * l["luck"]["x"], abs=0.02)
        assert l["end"] == [l["actual"][-1], l["other"][-1]]


def test_web_text_cannot_break_out_of_the_page():
    r = {"m": run(growing())}
    o = {"claim": "</script><b>", "programs": {"m": growing().model_dump()}, "results": r, "evidence": {}, "explanation": ""} | verdict(r)
    assert page(o).count("</script>") == 1


def test_a_rare_doubt_does_not_make_the_answer_undecided():
    p = lambda chance: program(inputs=[inp("odd", "bernoulli", chance)], after=[{"name": "y", "expr": "moved - 2 * odd"}])
    assert verdict({"m": run(p(0.03))})["label"] == "SUPPORTED"
    assert verdict({"m": run(p(0.3))})["label"] == "UNDECIDED"


def test_a_team_offline(monkeypatch):
    """The lead gets evidence from the checked store, and one failing researcher does not stop the others."""
    async def person(questions):
        return ["ten"]

    async def fake_loop(s, who, system, prompt, tools, max_turns, until=None):
        if "second" in prompt:
            raise RuntimeError("lost")
        s.pages["https://p.example"] = "In 2020: 5; in 2021: 7."
        await call(s, "record_evidence", {"name": "visits", "url": "https://p.example", "quote": "In 2020: 5; in 2021: 7.",
                                          "values": {"2020": 5, "2021": 7}, "meaning": "visits"}, who)
        return "I found 99"

    monkeypatch.setattr(agent, "loop", fake_loop)

    async def go(s):
        ask = {"questions": [{"question": "How many?", "options": [], "why": ""}]}
        answered = await call(s, "ask_person", ask)
        found = await s.research(agent.Research(tasks=[{"question": "first", "why": ""}, {"question": "second", "why": ""}]))
        return answered, found

    s = Session("claim", person=person)
    (text, failed), (one, two) = asyncio.run(go(s))
    assert not failed and s.dialogue == [{"question": "How many?", "answer": "ten"}]
    assert one["evidence"]["visits"]["values"] == {"2020": 5, "2021": 7} and two["evidence"] == {} and "failed" in two["researcher_says"]
    assert asyncio.run(go(Session("claim")))[0][1]  # with nobody to ask, the tool says so


def test_no_topic_is_built_in():
    """The code and prompts must not know any subject. Topics belong in claims and in what the agents find."""
    text = " ".join(f.read_text().lower() for f in Path(agent.__file__).parent.glob("*.*") if f.suffix in (".py", ".html") and f.name != "experiment.py")
    for word in ("russia", "moscow", "mortgage", "ruble", "rouble", "apartment", "salary", "wage", "university", "career", "house", "inflation", "stock"):
        assert word not in text, word


def test_asking_from_the_command_line(monkeypatch, tmp_path, capsys):
    """Answers can be typed, picked by number, or skipped, and the picture is written next to the run."""
    typed = iter(["2", "about ten", ""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(typed))
    monkeypatch.setattr(cli, "RUNS", tmp_path)

    async def investigate(claim, how, person=None):
        q = {"question": "q", "options": ["a", "b"], "why": "w"}
        said = await person([agent.Question(**q)] * 3)
        r = {"m": run(growing())}
        return {"claim": claim, "architecture": how, "seconds": 1, "usd_at_api_prices": 0, "programs": {"m": growing().model_dump()}, "results": r,
                "evidence": {}, "review": None, "explanation": "", "not_known": [], "trace": [],
                "dialogue": [{"question": "q", "answer": a} for a in said]} | verdict(r)

    monkeypatch.setattr(cli, "investigate", investigate)
    monkeypatch.setattr("sys.argv", ["whatif", "ask", "claim"])
    cli.main()
    out = capsys.readouterr().out
    assert all(x in out for x in ("      b\n", "about ten", "I don't know")) and len(list(tmp_path.glob("*.html"))) == 1


# ---------------------------------------------------------------- invented worlds

def test_yes_plus_yes_is_two():
    env = {"a": np.array([0.0, 1.0]), "b": np.array([1.0, 1.0])}
    assert calculate("(a > 0) + (b > 0)", env).tolist() == [1, 2]
    assert calculate("(a > 0) - (b > 0)", env).tolist() == [-1, 0]
    assert calculate("(not a) + (a or b)", env).tolist() == [2, 1]


def normal_tail(x):
    return 0.5 * math.erfc(x / math.sqrt(2))


def test_hidden_truths_match_hand_calculation():
    """Worked out on paper, without the engine. Otherwise an engine bug would be graded as the truth."""
    stuck = lambda p0, p1: (p1 - p0) / (1 - p0)
    steady = 0.35 * 0.5 * 2 * 0.15 * 0.85
    restless = 0.65 * 0.8 * 2 * 0.7 * 0.3
    expected = {
        "tea": 0.05 / 0.6,                        # helped / everyone still ill among those who did not drink
        "glass": normal_tail((65 - 58 - 12 * 64 / 80) / math.sqrt(64 * 16 / 80 + 16)),
        "orchard": 0.9 * 0.92**10 * (1 - 0.15 * 0.1) ** 9,
        "academy": 0.0,
        "ferry": 0.72,
        "crops": normal_tail((57 - 62 + 4 * 28 * 15 / 250) / math.sqrt(16 * 25 / 250 + 25)),
        "inn": 0.93**3 * 0.97**5,
        "harp": (steady * 0.9**5 + restless * 0.45**5) / (steady + restless),
        "knee": stuck(0.3, 0.6),
        "hound": 0.45,
        "kiln": 1 - 0.03 / (1 - 0.45 * 0.97)}
    for w in worlds.SETS["easy"]:
        if w["id"] in expected:  # fleet has no simple formula
            assert worlds.truth(w)["truth"] == pytest.approx(expected[w["id"]], abs=0.01), w["id"]


def test_documents_report_the_hidden_world():
    """With a huge sample, a study must show the hidden numbers, and nothing hidden may be shown to the agent."""
    harp = next(w for w in worlds.SETS["easy"] if w["id"] == "harp")
    big = {**harp, "documents": [{**d, "people": 300_000} for d in harp["documents"]]}
    text = worlds.document(big, 1)
    assert "35% were steady" in text and "15% of the steady and 70% of the restless" in text and "59% of the steady" in text
    for w in worlds.SETS["easy"]:
        assert w["tests"] not in worlds.prompt(w) and worlds.prompt(w) == worlds.prompt(w)


def test_closed_agent_has_nothing_to_search_with(monkeypatch):
    seen = {}

    async def loop(s, who, system, prompt, tools, max_turns, until=None):
        seen.update(tools=tools, system=system)
        s.programs = {"a": Program.model_validate(program())}
        s.results = {"a": run(s.programs["a"])}
        s.final = agent.Finish(models=["a"], explanation="", not_known=[])

    monkeypatch.setattr(agent, "loop", loop)
    asyncio.run(agent.agent("claim", closed=True))
    assert seen["tools"] == ["run_program", "finish"] and "WebSearch" not in seen["system"]


def test_hard_truths_match_separate_simulations():
    """The hard worlds again in plain numpy, without the engine. Known facts are applied by throwing worlds away."""
    n, rng = 400_000, np.random.default_rng(5)
    expected = {}

    # salve: amber blood, gain is normal(8, 2). baths: over sixty. lock: each of two burglaries is stopped or not
    expected["salve"], expected["baths"], expected["lock"] = normal_tail((6 - 8) / 2), 0.3, (1 - 0.25 / 0.7) ** 2

    money, ok, place = np.full(n, 24.0), np.full(n, True), np.exp(rng.normal(0, 0.15, n))
    for month in range(1, 37):
        money += 10 * (1 - math.exp(-month / 8)) * place * np.exp(rng.normal(0, 0.35, n)) - 7
        ok &= money >= 0
    expected["stall"] = ok.mean()

    small, big = np.full(n, 10.0), np.full(n, 14.0)
    dry_small, dry_big = np.zeros(n), np.zeros(n)  # month it first ran dry, 0 = never
    for month in range(1, 37):
        rain = 3 * np.exp(rng.normal(0, 0.5, n)) * (1.5 if (month - 1) % 12 < 6 else 0.5)
        for level, dry, size in ((small, dry_small, 10), (big, dry_big, 14)):
            level[:] = np.minimum(level + rain, size) - 3
            dry[(level < 0) & (dry == 0)] = month
            level[level < 0] = 0
    expected["cistern"] = (dry_big == 0)[dry_small == 22].mean()

    ability = rng.normal(0, 1, n)
    keep = (rng.binomial(10, np.minimum(0.15 * np.exp(0.6 * ability), 1)) == 1) & (rng.random(n) >= 0.4 + 0.15 * ability)
    weight = np.exp(-0.5 * ((50 + 10 * ability - 64) / 3) ** 2) * keep
    expected["guild"] = np.average(rng.binomial(10, np.minimum(0.25 * np.exp(0.6 * ability), 1)) >= 3, weights=weight)

    prices, stock = [10, 11, 10, 13, 12, 15, 16, 15, 19, 21, 24, 28], np.zeros(n)
    for _ in prices:
        stock = stock * 0.97 * np.where(rng.random(n) < 0.1, 0.5, 1) + 1
    expected["wool"] = (stock * 28 > sum(prices)).mean()

    response = np.exp(rng.normal(0, 0.4, n))
    weight = np.exp(-0.5 * ((245 - 230 - 60 * response * math.exp(-10 / 8)) / 12) ** 2)  # how likely such a person runs 245
    expected["race"] = 0.955**6 * np.average(60 * response * (math.exp(-10 / 8) - math.exp(-2)) >= 7, weights=weight)

    for w in worlds.SETS["hard"]:
        assert worlds.truth(w)["truth"] == pytest.approx(expected.pop(w["id"]), abs=0.012), w["id"]
    assert not expected


def test_hard_worlds_hide_what_only_the_person_knows():
    for w in worlds.SETS["hard"]:
        assert w["person"] not in worlds.prompt(w) and w["person"] in worlds.prompt(w, told=True)
        t = worlds.truth(w, 100_000)
        assert (abs(t["truth"] - t["unasked"]) > 0.05) == ("private" in w["hidden"]), w["id"]


def test_agent_may_ask_only_if_someone_is_there(monkeypatch):
    seen = []

    async def loop(s, who, system, prompt, tools, max_turns, until=None):
        seen.append(("ask_person" in tools, "ask_person" in system))
        s.programs = {"a": Program.model_validate(program())}
        s.results = {"a": run(s.programs["a"])}
        s.final = agent.Finish(models=["a"], explanation="", not_known=[])

    monkeypatch.setattr(agent, "loop", loop)
    asyncio.run(agent.agent("claim", closed=True))
    asyncio.run(agent.agent("claim", closed=True, person=agent.stand_in("card")))
    assert seen == [(False, False), (True, True)]


def test_quick_asks_once_then_writes_a_program(monkeypatch):
    prompts = []

    async def ask(system, prompt, schema, trace, who="lead"):
        prompts.append((who, prompt))
        if schema is agent.FirstQuestions:
            return schema(questions=[{"question": "How old?", "options": [], "why": "w"}])
        return Program.model_validate(program())

    async def person(questions):
        return ["67"]

    monkeypatch.setattr(agent, "ask", ask)
    o = asyncio.run(agent.quick("claim", person, "small asker"))
    assert [w for w, _ in prompts] == ["small asker", "lead"] and "- How old? 67" in prompts[1][1]
    assert o["dialogue"] == [{"question": "How old?", "answer": "67"}] and "p_claim" in o
    prompts.clear()
    assert asyncio.run(agent.quick("claim"))["dialogue"] == [] and prompts == [("lead", "claim")]


def test_search_matches_the_formula():
    """BM25 by hand: two pages of 4 words each; `owl` is on one of them, twice."""
    lib = Library({"a": "owl owl hat box", "b": "cat hat box pen"})
    assert lib.score("owl", "a") == pytest.approx(math.log(1 + 1.5 / 1.5) * 2 * 2.5 / (2 + 1.5))
    assert lib.search("owls") == ["a"] and lib.search("nothing") == []
    assert set(lib.search("hat")) == {"a", "b"}


def test_the_library_holds_every_study_and_gives_nothing_away():
    library, kinds = worlds.shelves()
    for w in worlds.SETS["hard"]:
        mine = [k for i, k in kinds.values() if i == w["id"]]
        assert mine.count("trap") == 2 and len(mine) == len(w["documents"]) + 2 and mine.count("needed") >= 2
        for k in range(len(w["documents"])):  # the numbers are the ones the truth was checked with
            assert any(worlds.document(w, k).split("] ", 1)[1] in text for text in library.pages.values())
        for setup in worlds.SEARCHING:
            q = worlds.question(w, setup)
            assert w["person"] not in q and w["tests"] not in q
    assert not any(word in a + text.lower() for a, text in library.pages.items() for word in ("trap", "needed"))


def test_agents_search_the_library_and_not_the_web(monkeypatch):
    def web(url):
        raise AssertionError("went to the web")

    monkeypatch.setattr(agent, "fetch_page", web)
    s = Session("claim", library=Library({"library/1": "Owls\nThere were 12 owls in the wood."}))

    async def go():
        found = await call(s, "search_library", {"query": "owl"})
        assert "library/1" in found[0] and (await call(s, "fetch_page", {"url": "https://example.org", "find": []}))[1]
        assert not (await call(s, "fetch_page", {"url": "library/1", "find": ["owls"]}))[1]
        assert not (await call(s, "record_evidence", {"name": "owls", "url": "library/1", "quote": "There were 12 owls", "values": {"n": 12}, "meaning": "owls"}))[1]

    asyncio.run(go())


def test_quick_searches_once(monkeypatch):
    prompts = []

    async def ask(system, prompt, schema, trace, who="lead"):
        prompts.append(prompt)
        return schema(queries=["owl"]) if schema is agent.FirstSearch else Program.model_validate(program())

    monkeypatch.setattr(agent, "ask", ask)
    lib = Library({"1": "Owls\n12", "2": "Cats\n9"})
    once = asyncio.run(agent.quick("claim", library=lib))
    assert once["pages"] == ["1"] and "Owls" in prompts[-1] and "Cats" not in prompts[-1]
    assert asyncio.run(agent.quick("claim", library=lib, read_all=True))["pages"] == ["1", "2"] and "Cats" in prompts[-1]


def test_trail_truths_match_the_formulas():
    known = {"hives": (0.4 - 0.1) / 0.4, "well": (1 - 0.16) ** 10, "loom": normal_tail((100 - 115) / (12 * math.sqrt(5))),
             "splint": normal_tail((4 - 5.7) / math.hypot(1.5, 0.9 * 0.2, 0.15))}
    for w in worlds.SETS["trail"]:
        t = worlds.truth(w)
        assert t["truth"] == pytest.approx(known.pop(w["id"]), abs=0.015), w["id"]
        assert (abs(t["truth"] - t["unasked"]) > 0.05) == ("private" in w["hidden"]), w["id"]
    assert not known


def test_the_deciding_page_can_only_be_found_by_following_the_trail():
    library, kinds = worlds.shelves("trail")
    for w, trail in zip(worlds.SETS["trail"], [["sorrel moss queen"], ["brannoch", "ister"], ["varrin came ashore"], ["talmer grade"]], strict=True):
        page = next(a for a, k in kinds.items() if k == (w["id"], "deciding"))
        for q in (w["claim"], w["story"], f"{worlds.SHELVES['town']} {w['claim']}"):
            assert page not in library.search(q, 6), (w["id"], q)
        assert page in library.search(trail[-1], 3), w["id"]
        clue = [a for a, k in kinds.items() if k == (w["id"], "needed")]
        assert set(library.search(w["claim"], 3)) & set(clue)  # the first step is easy
        for q in trail:
            assert any(set(q.split()) & set(library.pages[a].lower().replace(".", "").replace(",", "").split()) for a in clue)


def test_searching_again_follows_the_trail_and_stops(monkeypatch):
    lib = Library({"1": "Owls\nOwls need mice", "2": "Mice\nMice need corn", "3": "Corn\n7 sacks"})
    plan = [["owls"], ["mice"], ["corn"], []]
    prompts = []

    async def ask(system, prompt, schema, trace, who="lead"):
        prompts.append(prompt)
        return schema(queries=plan[len(prompts) - 1]) if schema is agent.FirstSearch else Program.model_validate(program())

    monkeypatch.setattr(agent, "ask", ask)
    assert "3" in asyncio.run(agent.quick("claim", library=lib, rounds=6))["pages"] and len(prompts) == 5  # 4 rounds and the program
    assert "7 sacks" in prompts[-1] and "Already searched: ['owls', 'mice']" in prompts[2]
    prompts.clear()
    plan = [["owls"], ["zebra"]]
    asyncio.run(agent.quick("claim", library=lib, rounds=2))
    assert len(prompts) == 3  # it stops at the limit


def test_researchers_report_surprises_only_when_told(monkeypatch):
    seen = []

    async def loop(s, who, system, prompt, tools, max_turns, until=None):
        seen.append("Not asked, but" in system)
        return ""

    monkeypatch.setattr(agent, "loop", loop)
    for surprises in (False, True):
        s = Session("claim")
        s.surprises = surprises
        asyncio.run(s.research(agent.Research(tasks=[{"question": "q", "why": ""}])))
    assert seen == [False, True]


def test_nothing_to_publish_names_this_machine_or_its_user():
    """The user's name is read from the machine, so that this test does not reveal it either."""
    root = Path(__file__).resolve().parent.parent
    skipped = {".git", ".venv", "runs", "__pycache__", ".pytest_cache"}  # as in .gitignore
    private = [re.escape(Path.home().name), r"/(Users|home)/\w"]
    for f in root.rglob("*"):
        parts = f.relative_to(root).parts
        if f.is_file() and not skipped & set(parts) and f.name not in ("profile.json", ".DS_Store"):
            text = str(f.relative_to(root)) + f.read_text(errors="ignore")
            assert not re.search("|".join(private), text, re.IGNORECASE), f
