"""A small library with a search box, used instead of the web in the invented worlds. No LLM.

Search ranks pages by BM25, the classic word-matching formula: a page scores for every query word on it, more if few pages have that word,
and less if the page is long. It knows no synonyms, so the words of the query matter. Results show only the title and the first words:
to use a page, an agent must open it, as on the web.
"""
import math
import re
from collections import Counter

SHOWN, SNIPPET = 5, 90


def words(text: str) -> list[str]:
    return [w.removesuffix("s") for w in re.findall(r"[a-z0-9]+", text.lower())]


class Library:
    def __init__(self, pages: dict[str, str]):
        """pages: address -> text, with the title on the first line."""
        self.pages = pages
        self.counts = {a: Counter(words(t)) for a, t in pages.items()}
        self.length = sum(sum(c.values()) for c in self.counts.values()) / len(pages)
        self.found_on = Counter(w for c in self.counts.values() for w in c)

    def score(self, query: str, address: str, k: float = 1.5, b: float = 0.75) -> float:
        c, n = self.counts[address], len(self.pages)
        size = k * (1 - b + b * sum(c.values()) / self.length)
        rare = lambda w: math.log(1 + (n - self.found_on[w] + 0.5) / (self.found_on[w] + 0.5))
        return sum(rare(w) * c[w] * (k + 1) / (c[w] + size) for w in set(words(query)) if c[w])

    def search(self, query: str, shown: int = SHOWN) -> list[str]:
        scores = {a: self.score(query, a) for a in self.pages}
        return [a for a in sorted(scores, key=lambda a: -scores[a]) if scores[a] > 0][:shown]

    def results(self, query: str) -> list[dict]:
        out = []
        for a in self.search(query):
            title, _, body = self.pages[a].partition("\n")
            out.append({"url": a, "title": title, "starts": body[:SNIPPET] + "..."})
        return out

    def open(self, address: str) -> str:
        if address not in self.pages:
            raise ValueError(f"no page {address!r}; search the library first")
        return self.pages[address]
