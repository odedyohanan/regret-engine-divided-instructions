"""Six architectures for the same job, from no agency to most. All LLM calls go through the Claude Agent SDK.

direct   the model states a probability. No computation
synth    the model writes one program from memory; the engine runs it. No search, no feedback on results
quick    one step decides what to ask the person, then synth. No search, and no second look
agent    a loop: the model decides what to model, look up, revise, and when to stop
critic   agent, plus a second model with fresh eyes that must be answered before finishing
team     a lead that models and decides what is worth knowing, small-model researchers that search in parallel, and
         questions to the person. The lead never sees a web page
"""
import asyncio
import json
import re
import time
from datetime import date

import httpx2
from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, ClaudeSDKClient, ResultMessage, TextBlock,
                              ToolUseBlock, create_sdk_mcp_server, query, tool)
from pydantic import BaseModel, Field, ValidationError

from .engine import FUNCTIONS, Program, run, verdict
from .library import Library
from .web import fetch_page, numbers_on

# Who does what. Modelling needs judgement; finding and copying a number does not, and code checks the copy.
SMALL, MIDDLE, LARGE = "claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6"
MODELS = {"lead": LARGE, "reviewer": LARGE, "researcher": SMALL, "stand-in": SMALL, "asker": LARGE, "small asker": SMALL}
COMMON = {"effort": "medium", "setting_sources": [], "permission_mode": "dontAsk"}
MAX_TASKS, MAX_QUESTIONS = 12, 6
MAX_TURNS = 50
PASSAGE = 1200  # characters shown around each match

LANGUAGE = f"""You answer "what if I had decided differently" claims about the past, on any topic, by writing small
probabilistic programs. An engine runs each program: it draws 20,000 worlds, keeps those that fit the known facts
about the real life, changes only the decision, and replays the same worlds with the same luck.

Writing a program:
- Expressions allow + - * / ** %, comparisons, and/or/not, `a if c else b`, and {', '.join(FUNCTIONS)} (min and max take two
  arguments).
- Order: `before` once, then `states` at every step, then `after` once. Choose what a step means (year, month).
- Decisions are the only thing that differs between the two lives. A timing choice can be a number compared with t.
- Put known facts about the real life in `facts`, including those the claim implies ("before my second
  shop closed" means there were two).
- Mark each input as luck or ignorance honestly. Ranges must cover what you really do not know.
- Prefer the simplest mechanism that could change the answer. Think about what makes the two lives differ, about
  selection (people who chose differently also differ in other ways), and about what would have stayed the same.
- "Now" and "already" mean today, {date.today():%d %B %Y}, unless the claim gives a date.
- Turn vague words into a measurable threshold, and say so in `idea`.
- If life unfolds over time, use steps and set `plot`, `x_start`, `x_step` and the units: the person will see hundreds of
  possible lives drawn as lines. Let yearly luck be per_step inputs, so the lines look like lives and not like rays."""

LOOP = LANGUAGE + """

How to work. You decide the order, how much to look up, and when to stop:
- Sketch a first program EARLY, from your own judgement, and run it. Its `influence` list shows which inputs move the answer.
- Look up only what matters: inputs marked ignorance that have a large gap between p_if_low and p_if_high. Do not
  research inputs that hardly matter. If the answer cannot flip, stop looking.
- WebSearch finds pages; fetch_page stores a page and shows passages; record_evidence stores one number with its exact quote. Only
  recorded evidence may be cited as a basis. Search summaries are not evidence.
- Never put personal details from the claim into a search.
- Check the results against common sense: units, sizes, and whether the model reproduces known facts.
- Before finishing, run at least one RIVAL program that makes a different structural choice where you are least sure (not
  just other numbers). Disagreement between them is a finding.
- If evidence is missing, keep the range wide and say so. Never narrow a range without a reason.
- End with finish. The engine, not you, computes the final probability and label."""

CLOSED = LANGUAGE + """

How to work. Everything that can be known is in the message, and nothing can be looked up:
- Sketch a program early and run it. Its `influence` list shows which inputs move the answer.
- What the documents or the story say has basis 'stated'. Your own guesses are 'judgement'.
- A study has a finite sample. If its error could matter, give the quantity a range.
- Check the results against common sense, and check that the model reproduces the numbers in the documents.
- Before finishing, run at least one RIVAL program that makes a different structural choice where you are least sure (not
  just other numbers).
- If something is not known, keep the range wide and say so. Never narrow a range without a reason.
- End with finish. The engine, not you, computes the final probability and label."""

ASKER = """Someone wants to know whether a "what if I had decided differently" claim about their own past is true. A colleague will
write a simulation to answer it. Before that, you may ask the person once, and nobody can ask again.
- Ask only for facts about themselves or their circumstances that would move the answer, that they may well know, and that are not
  given already. If the claim is vague, you may ask what would count as success.
- Do not ask for what a document or a website could tell, or for their opinion on what would have happened.
- Short, concrete questions, the most important first, at most 4. No questions is a fine answer."""

MAY_ASK = f"""
- ask_person: the person may know something about themselves that the documents do not say. Ask what would move the answer, at
  most {MAX_QUESTIONS} questions in all. They may not know. Their answers are basis 'stated', and may be facts to condition on."""

SEARCHER = """Someone wants to know whether a "what if I had decided differently" claim about their own past is true. A colleague will
write a simulation to answer it. There is a library with a search box that matches words, not meanings. You may use it once: write up
to 6 queries now, before seeing any result. The first 3 pages for each query go to your colleague, who cannot search.
Think about what the simulation will need, not only about the words of the claim. Leave out personal details."""

SEARCH_AGAIN = """Someone wants to know whether a "what if I had decided differently" claim about their own past is true. A colleague will
write a simulation to answer it. You searched a library for them, with a search box that matches words, not meanings, and you now see the pages found.
Do they name something the answer depends on, which no page explains well enough yet? If so, write up to 6 queries for it, using the
words the pages use. If more pages would not change the simulation, give no queries. Leave out personal details."""

IN_LIBRARY = """

There is no web here. search_library searches a small library, the only source there is. It matches words, not meanings, and
shows the first pages only, so try other words if something should exist. Not every page deserves the same trust."""

TEAM = LANGUAGE + """

You lead a small team. You decide what to model and what is worth knowing; others find it.
- First sketch a program from your own judgement and run it. Its `influence` list shows which unknowns move the answer.
- ask_person: only the person knows their own life. Ask about unknowns that move the answer and that no website could
  tell you, or about what success means if the claim is vague. Short, concrete questions, at
  most 4 at a time and """ + str(MAX_QUESTIONS) + """ in all, so keep two for later. They may not know. Their answers are basis 'stated'; if they concern the real life they may be facts to condition on.
- research: hand out self-contained questions about the world. Several at once run in parallel. Say exactly which quantity,
  place, period and group you need. Never include personal details. Ask only for what can move the answer.
- Researchers use a smaller model. Read what each piece of evidence says it measures, and widen the range if it is not
  quite what you need. Do not trust their interpretation blindly.
- Revise the program with what you learned, run it again, and repeat while something findable still matters. Then stop.
- Before finishing, run at least one RIVAL program with a different mechanism where you are least sure.
- If evidence is missing, keep the range wide and say so. Never narrow a range without a reason.
- End with finish. The engine, not you, computes the final probability and label."""

RESEARCHER = """You find published numbers for a colleague who is building a model. You get one question.
- WebSearch, then fetch_page the most promising results, primary sources first (statistics offices, studies, official
  tables). Search summaries are not evidence. Fetch the same page again with other words to see other parts of it.
- record_evidence stores numbers with an exact quote that contains them. Code rejects quotes that are not on the page. For
  a table or a series over time, store all the values in one call.
- In `meaning`, state exactly what the numbers measure, even where that differs from what was asked. Do not adjust or convert.
- Two good sources are enough. If you find nothing suitable after a fair try, say so. A clear "not found" is useful.
- End with at most 120 words: what you found, how well it fits the question, and what is missing."""

SURPRISES = """
- Then add at most 60 words under "Not asked, but": anything on the pages you read that your colleague did not ask about and may not
  know, but that the quantity seems to depend on. Name it in the words of the page. Leave it out if there is nothing."""

CRITIC = """You review probabilistic programs that answer a "what if I had decided differently" claim. You did not write them.
Look for flaws that could CHANGE THE ANSWER: a misread claim, a missing mechanism, confounding or selection, a known fact not
used, evidence that does not say what the input assumes, wrong units, ranges too narrow, ignorance labelled as luck, rivals
that are not really different. Do not list style points or tiny effects. For each flaw say in which direction it would move
P(claim) and what would test it. An empty list is a fine answer."""


# ---------------------------------------------------------------- structured answers

class Opinion(BaseModel):
    reasoning: str
    probability: float = Field(ge=0, le=1)


class Flaw(BaseModel):
    flaw: str
    direction: str = Field(description="raises, lowers, or unknown effect on P(claim), and roughly how much")
    test: str = Field(description="the change to the program, or the evidence, that would settle it")


class Review(BaseModel):
    flaws: list[Flaw] = Field(description="most important first, at most 4")


async def ask(system: str, prompt: str, schema: type[BaseModel], trace: list, who: str = "lead") -> BaseModel:
    options = ClaudeAgentOptions(**COMMON, model=MODELS[who], system_prompt=system, tools=[], max_turns=6,
                                 output_format={"type": "json_schema", "schema": schema.model_json_schema()})
    result = None
    async for m in query(prompt=prompt, options=options):  # read to the end so it closes cleanly
        if isinstance(m, ResultMessage):
            result = m
    if result is None or result.is_error or result.structured_output is None:
        raise RuntimeError(f"no usable answer: {result and result.subtype}")
    trace.append({"step": "cost", "who": who, "model": MODELS[who], "usd": result.total_cost_usd or 0})
    return schema.model_validate(result.structured_output)


# ---------------------------------------------------------------- the tools' state and rules

class Evidence(BaseModel):
    name: str = Field(pattern="^[a-z][a-z0-9_]{2,40}$", description="your own short name to cite it by, such as visitors_2020")
    url: str
    quote: str = Field(description="copied exactly from the page, 10 to 1500 characters, containing every value")
    values: dict[str, float] = Field(description="label -> number as printed in the quote, such as {'2020': 12.5, '2021': 13.1}")
    meaning: str = Field(description="what it measures: unit, place, period, and who it covers")


class Fetch(BaseModel):
    url: str
    find: list[str] = Field(description="words or numbers to look for; passages around them are returned. [] = the start")


class Task(BaseModel):
    question: str = Field(description="self-contained: the quantity, place, period and group. No personal details")
    why: str = Field(description="what it is for, so the researcher can judge what fits")


class Research(BaseModel):
    tasks: list[Task] = Field(min_length=1, max_length=5)


class Question(BaseModel):
    question: str
    options: list[str] = Field(description="likely answers to choose from, or [] if it is open")
    why: str = Field(description="how the answer matters, in plain words")


class Questions(BaseModel):
    questions: list[Question] = Field(min_length=1, max_length=4)


class Search(BaseModel):
    query: str


class FirstSearch(BaseModel):
    queries: list[str] = Field(max_length=6)


class FirstQuestions(BaseModel):
    questions: list[Question] = Field(max_length=4)


class Answer(BaseModel):
    answer: str


class Finish(BaseModel):
    models: list[str] = Field(description="names of programs: your best one FIRST, which gives the probability, then its rival(s), which can only widen the range")
    explanation: str = Field(description="plain language: what drives the answer. No numbers the engine did not compute")
    not_known: list[str] = Field(description="missing evidence that could change the answer")


def squash(text: str) -> str:
    return re.sub(r"[\s|]+", " ", text).strip().lower()


class Session:
    """Everything one investigation knows. Pages stay here; the model only sees passages it asks for."""

    def __init__(self, claim: str, with_critic: bool = False, person=None, library: Library | None = None):
        self.claim, self.with_critic = claim, with_critic
        self.library = library  # None = the web
        self.surprises = False  # may researchers report what they were not asked about?
        self.person = person  # async function: list of Question -> list of answers. None = nobody to ask
        self.dialogue: list[dict] = []
        self.tasks: list[dict] = []
        self.pages: dict[str, str] = {}
        self.evidence: dict[str, Evidence] = {}
        self.programs: dict[str, Program] = {}
        self.results: dict[str, dict] = {}
        self.review: Review | None = None
        self.final: Finish | None = None
        self.trace: list[dict] = []

    async def open(self, url: str) -> str:
        if url in self.pages:
            return self.pages[url]
        return self.library.open(url) if self.library else await asyncio.to_thread(fetch_page, url)

    def store_page(self, a: Fetch, text: str) -> str:
        self.pages[a.url] = text
        if not a.find:
            return f"{len(text)} characters stored. Start:\n{text[:3 * PASSAGE]}"
        low, out, end = text.lower(), [], -1
        spots = sorted(m.start() for word in a.find if word for m in re.finditer(re.escape(word.lower()), low))
        for at in spots:
            if at > end and len(out) < 6:
                out.append(text[max(at - PASSAGE // 2, 0):at + PASSAGE // 2])
                end = at + PASSAGE // 2
        return "\n[...]\n".join(out) or f"none of {a.find} found in {len(text)} characters. Start:\n{text[:PASSAGE]}"

    def record_evidence(self, e: Evidence) -> str:
        if e.url not in self.pages:
            raise ValueError(f"fetch the page first; fetched: {list(self.pages)}")
        if not 10 <= len(e.quote) <= 1500:
            raise ValueError("the quote must be 10 to 1500 characters")
        if squash(e.quote) not in squash(self.pages[e.url]):
            raise ValueError("that quote is not on the page. Copy it exactly")
        missing = {k: v for k, v in e.values.items() if abs(v) not in numbers_on(e.quote)}
        if missing or not e.values:
            raise ValueError(f"not in the quote: {missing or 'no values given'}")
        if e.name in self.evidence or e.name in ("stated", "judgement"):
            raise ValueError(f"the name {e.name!r} is taken")
        self.evidence[e.name] = e  # named by the agent: numbered ids got mixed up when it recorded several at once
        return f"stored as {e.name}"

    def run_program(self, p: Program) -> dict:
        for x in [*p.inputs, *p.series, *p.facts]:
            for basis in (b.strip() for b in x.basis.split(",")):
                if basis not in self.evidence and basis not in ("stated", "judgement"):
                    raise ValueError(f"unknown basis {basis!r}; use 'stated', 'judgement' or one of {list(self.evidence)}")
        out = run(p)
        self.programs[p.name], self.results[p.name] = p, out
        return out

    async def finish(self, f: Finish) -> str:
        unknown = set(f.models) - set(self.results)
        if unknown:
            raise ValueError(f"no successful run named {sorted(unknown)}; have {list(self.results)}")
        if len(set(f.models)) < 2:
            raise ValueError("give your best program and at least one structurally different rival")
        if self.with_critic and self.review is None:
            self.review = await ask(CRITIC, self.dossier(f), Review, self.trace, "reviewer")
            self.trace.append({"step": "critic", "result": self.review.model_dump()})
            if self.review.flaws:
                raise ValueError("Not finished: an independent reviewer raised these points. Test the ones that could "
                                 "matter by changing a program or finding evidence, then finish again and say what "
                                 f"you did about each: {self.review.model_dump_json()}")
        self.final = f
        return "done"

    async def ask_person(self, q: Questions) -> list[dict]:
        if self.person is None:
            raise ValueError("nobody is there to answer. Keep those ranges wide and list them in not_known")
        if len(self.dialogue) + len(q.questions) > MAX_QUESTIONS:
            raise ValueError(f"at most {MAX_QUESTIONS} questions in all; {len(self.dialogue)} already asked")
        answers = await self.person(q.questions)
        new = [{"question": x.question, "answer": a} for x, a in zip(q.questions, answers, strict=True)]
        self.dialogue += new
        return new

    async def research(self, r: Research) -> list[dict]:
        if len(self.tasks) + len(r.tasks) > MAX_TASKS:
            raise ValueError(f"at most {MAX_TASKS} research tasks in all; {len(self.tasks)} already given")
        first = len(self.tasks) + 1
        self.tasks += [t.model_dump() for t in r.tasks]
        return await asyncio.gather(*(self.one_task(t, f"researcher {first + k}") for k, t in enumerate(r.tasks)))

    async def one_task(self, t: Task, who: str) -> dict:
        before = len(self.trace)
        try:
            said = await loop(self, who, RESEARCHER + SURPRISES * self.surprises, f"{t.question}\n\nWhat it is for: {t.why}", ["fetch_page", "record_evidence"], 25)
        except Exception as err:  # one failed researcher must not end the investigation
            said = f"this researcher failed: {err}"
        mine = [x["args"]["name"] for x in self.trace[before:] if x.get("who") == who and x.get("tool") == "record_evidence" and not x["failed"]]
        # The evidence comes from the store, not from the researcher's words.
        return {"question": t.question, "researcher_says": said,
                "evidence": {n: self.evidence[n].model_dump(exclude={"name"}) for n in mine}}

    def dossier(self, f: Finish) -> str:
        return json.dumps({"claim": self.claim, "today": str(date.today()), "person_said": self.dialogue,
                           "programs": [self.programs[m].model_dump() for m in f.models],
                           "results": {m: self.results[m] for m in f.models},
                           "evidence": {k: e.model_dump() for k, e in self.evidence.items()},
                           "author_explanation": f.explanation}, ensure_ascii=False)


TOOLS = {
    "search_library": (Search, "Search the library. Returns the addresses, titles and first words of the best pages. Open them with fetch_page."),
    "fetch_page": (Fetch, "Store a web page and show passages around the words you ask for. Fetch again with other words to see more."),
    "record_evidence": (Evidence, "Store one number with an exact quote from a fetched page. Code checks that it is really there."),
    "run_program": (Program, "Run a program. Returns P(claim), both lives' outcomes, how surprising the facts were, and each input's influence. "
                    "Reuse a name to revise a program; use a new name for a rival."),
    "ask_person": (Questions, "Ask the person about their own life. Returns their answers."),
    "research": (Research, "Give questions about the world to researchers, who work in parallel. Returns checked evidence and their remarks."),
    "finish": (Finish, "End the investigation."),
}


async def call(s: Session, name: str, args: dict, who: str = "lead") -> tuple[str, bool]:
    """Run one tool. Every call and result goes into the trace. Errors go back to the model so it can recover."""
    started = time.time()
    try:
        a = TOOLS[name][0].model_validate(args)
        if name == "fetch_page":
            out = s.store_page(a, await s.open(a.url))
        elif name == "search_library":
            out = s.library.results(a.query)
        elif name == "record_evidence":
            out = s.record_evidence(a)
        elif name == "run_program":
            out = await asyncio.to_thread(s.run_program, a)
        elif name == "ask_person":
            out = await s.ask_person(a)
        elif name == "research":
            out = await s.research(a)
        else:
            out = await s.finish(a)
        failed = False
    except (ValidationError, ValueError, OSError, httpx2.HTTPError) as err:
        out, failed = f"error: {err}", True
    s.trace.append({"step": "tool", "who": who, "tool": name, "args": args, "failed": failed, "result": out,
                    "seconds": round(time.time() - started, 1)})
    return (out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)), failed


# ---------------------------------------------------------------- the architectures

async def direct(claim: str) -> dict:
    trace: list = []
    o = await ask(f"State the probability that this claim about the past is true. Today is {date.today():%d %B %Y}.", claim, Opinion, trace)
    return {"p_claim": o.probability, "label": "OPINION", "explanation": o.reasoning, "trace": trace}


async def synth(claim: str, s: Session | None = None) -> dict:
    s = s or Session(claim)
    if s.dialogue:
        claim += "\n\nI was also asked:\n" + "\n".join(f"- {d['question']} {d['answer']}" for d in s.dialogue)
    prompt = claim
    for _ in range(4):
        p = await ask(LANGUAGE + "\nYou have no sources here, so every basis is 'stated' or 'judgement'.", prompt, Program, s.trace)
        text, failed = await call(s, "run_program", p.model_dump())
        if not failed:
            return report(s, [p.name])
        prompt = f"{claim}\n\nYour last program:\n{p.model_dump_json()}\n\nIt failed: {text}\nFix it."
    raise RuntimeError(f"no program ran: {text}")


async def quick(claim: str, person=None, asker: str = "asker", library: Library | None = None, read_all: bool = False,
                rounds: int = 1) -> dict:
    """You could draw this flowchart in advance, so it is a workflow and not an agent. The only open choice is what to ask.
    With a library it first searches, or puts every page in the prompt (read_all). After the first round of searches the model sees the
    pages and may search again, until it has no more queries or `rounds` is reached: a loop with one narrow choice in it."""
    s = Session(claim, person=person, library=library)
    if library:
        with_pages = lambda: claim + "\n\nPages from the library. Not every page deserves the same trust.\n\n" + "\n\n".join(s.pages.values())
        if read_all:
            s.pages = dict(library.pages)
        for k in range(0 if read_all else rounds):
            tried = [t["query"] for t in s.trace if t["step"] == "search"]
            so_far = f"{with_pages()}\n\nAlready searched: {tried}" if k else claim
            queries = (await ask(SEARCH_AGAIN if k else SEARCHER, so_far, FirstSearch, s.trace)).queries
            s.trace += [{"step": "search", "who": "lead", "query": q, "round": k + 1} for q in queries]
            s.pages |= {a: library.pages[a] for q in queries for a in library.search(q, 3)}
            if not queries:
                break
        claim = with_pages()
    if person:
        q = await ask(ASKER, claim, FirstQuestions, s.trace, asker)
        if q.questions:
            await call(s, "ask_person", q.model_dump(), asker)
    return await synth(claim, s)


async def loop(s: Session, who: str, system: str, prompt: str, tools: list[str], max_turns: int, until=None) -> str:
    """One agent working until it stops by itself. Used for the lead and for every researcher."""
    model = MODELS[who.split()[0]]

    def wrap(name):
        schema, description = TOOLS[name]

        @tool(name, description, schema.model_json_schema())
        async def handler(args):
            text, failed = await call(s, name, args, who)
            return {"content": [{"type": "text", "text": text}], "is_error": failed}

        return handler

    web = ["WebSearch"] if "fetch_page" in tools and not s.library else []
    if s.library:  # the same agents and the same rules, with another search box
        system = system.replace("WebSearch", "search_library") + IN_LIBRARY * ("fetch_page" in tools)
        tools = tools + ["search_library"] * ("fetch_page" in tools)
    options = ClaudeAgentOptions(
        **COMMON, model=model, system_prompt=system, max_turns=max_turns, tools=web,
        mcp_servers={"lab": create_sdk_mcp_server("lab", tools=[wrap(n) for n in tools])}, allowed_tools=[*web, "mcp__lab__*"])
    said = ""
    async with ClaudeSDKClient(options) as client:
        await client.query(prompt)
        for attempt in range(2):
            async for m in client.receive_response():
                if isinstance(m, AssistantMessage):
                    for b in m.content:
                        if isinstance(b, TextBlock):
                            said = b.text
                            s.trace.append({"step": "says", "who": who, "text": b.text})
                        elif isinstance(b, ToolUseBlock) and b.name == "WebSearch":
                            s.trace.append({"step": "search", "who": who, "query": b.input.get("query")})
                elif isinstance(m, ResultMessage):
                    cost = {"step": "cost", "who": who, "model": model, "usd": m.total_cost_usd or 0, "turns": m.num_turns}
            if attempt or until is None or until():
                break
            await client.query("Please end by calling finish.")
    s.trace.append(cost)
    if until and not until():
        raise RuntimeError(f"{who} stopped without finishing")
    return said


async def agent(claim: str, with_critic: bool = False, closed: bool = False, person=None, library: Library | None = None) -> dict:
    """closed = the claim comes with all the evidence there is, so there is nothing to search."""
    s = Session(claim, with_critic, person, library)
    tools = ["run_program", "finish"] if closed else ["fetch_page", "record_evidence", "run_program", "finish"]
    rules = CLOSED if closed else LOOP
    if person:
        tools, rules = [*tools, "ask_person"], rules + MAY_ASK
    await loop(s, "lead", rules, claim, tools, MAX_TURNS, lambda: s.final)
    return report(s, s.final.models)


async def team(claim: str, person=None, with_critic: bool = False, library: Library | None = None, surprises: bool = False) -> dict:
    s = Session(claim, with_critic, person, library)
    s.surprises = surprises
    await loop(s, "lead", TEAM, claim, ["run_program", "ask_person", "research", "finish"], MAX_TURNS, lambda: s.final)
    return report(s, s.final.models)


def stand_in(card: str):
    """For experiments: a small model plays the person, and knows only what is on the card."""
    async def one(q: Question) -> str:
        a = await ask("You play the person described on this card. Answer in one short sentence, only from the card. If the card does "
                      f"not say, answer only: I don't know. Never mention the card.\n\n{card}", q.model_dump_json(), Answer, [], "stand-in")
        return a.answer

    async def answer(questions: list[Question]) -> list[str]:
        return await asyncio.gather(*map(one, questions))
    return answer


def report(s: Session, models: list[str]) -> dict:
    models = list(dict.fromkeys(models))
    return verdict({m: s.results[m] for m in models}) | {
        "programs": {m: s.programs[m].model_dump() for m in models},
        "results": {m: s.results[m] for m in models},
        "evidence": {k: e.model_dump() for k, e in s.evidence.items()},
        "explanation": s.final.explanation if s.final else "", "not_known": s.final.not_known if s.final else [],
        "review": s.review.model_dump() if s.review else None, "dialogue": s.dialogue, "pages": list(s.pages), "tasks": s.tasks, "trace": s.trace}


ARCHITECTURES = {"direct": direct, "synth": synth, "quick": quick, "agent": agent, "critic": lambda claim: agent(claim, True), "team": team}


async def investigate(claim: str, architecture: str, minutes: float = 20, **options) -> dict:
    started = time.time()
    async with asyncio.timeout(minutes * 60):
        out = await ARCHITECTURES[architecture](claim, **options)
    costs = [t["usd"] for t in out["trace"] if t["step"] == "cost"]
    return {"claim": claim, "architecture": architecture, "seconds": round(time.time() - started),
            "usd_at_api_prices": round(sum(costs), 3), "models": dict(MODELS)} | out
