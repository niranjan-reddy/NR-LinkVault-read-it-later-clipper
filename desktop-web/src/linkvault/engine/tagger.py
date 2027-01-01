"""Deterministic offline classification and TF-IDF keyword suggestions."""

import math
import re
from collections import Counter
from collections.abc import Iterable
from urllib.parse import urlparse

_TOKEN = re.compile(r"[a-z][a-z0-9+#._-]*", re.IGNORECASE)
_STOPWORDS = set(
    "a an and are as at be by for from has have in into is it its of on or that the "
    "their this to was were will with you your how what when where why using use "
    "article page content about more read source code example examples also can".split()
)
_LANGUAGE_RULES = {
    "python": (r"\bpython\b", r"\bdef\s+\w+\s*\(", r"\bimport\s+(?:numpy|pandas|httpx)\b"),
    "kotlin": (r"\bkotlin\b", r"\bfun\s+\w+\s*\(", r"\bval\s+\w+\s*[:=]"),
    "rust": (r"\brust\b", r"\bfn\s+\w+\s*\(", r"\b(?:cargo|rustc)\b"),
    "typescript": (r"\btypescript\b", r"\binterface\s+\w+", r"\b(?:const|let)\s+\w+\s*:\s*(?:string|number|boolean)"),
    "linux": (r"\blinux\b", r"\b(?:systemd|bash|kernel|apt-get)\b"),
    "docker": (r"\bdocker\b", r"\bFROM\s+[\w./:-]+", r"\bdocker-compose\b"),
}


class AutoTagger:
    """Generate rule-based tags and corpus-aware keyword suggestions offline."""

    def suggest_tags(
        self, text: str, corpus: Iterable[str] | None = None, limit: int = 5
    ) -> list[str]:
        terms = [term.lower() for term in _TOKEN.findall(text)]
        terms = [term for term in terms if term not in _STOPWORDS and len(term) > 2]
        frequencies = Counter(terms)
        if not frequencies or limit <= 0:
            return []

        corpus_terms = [set(term.lower() for term in _TOKEN.findall(doc)) for doc in (corpus or [])]
        document_count = max(1, len(corpus_terms))
        document_frequency = Counter(term for doc in corpus_terms for term in doc)
        scores: dict[str, float] = {}
        length = max(1, len(terms))
        for term, frequency in frequencies.items():
            df = document_frequency.get(term, 0)
            idf = math.log((1 + document_count) / (1 + df)) + 1
            scores[term] = (frequency / length) * idf
        ranked = sorted(scores, key=lambda term: (-scores[term], term))
        return ranked[:limit]

    def tag(
        self,
        text: str,
        url: str | None = None,
        corpus: Iterable[str] | None = None,
        keyword_limit: int = 5,
    ) -> list[str]:
        haystack = f"{url or ''}\n{text}".lower()
        tags: list[str] = []
        for tag, patterns in _LANGUAGE_RULES.items():
            if any(re.search(pattern, haystack, re.IGNORECASE) for pattern in patterns):
                tags.append(tag)

        host = urlparse(url or "").netloc.lower().split(":", maxsplit=1)[0]
        if host == "github.com" or host.endswith(".github.com") or "github.com/" in haystack:
            tags.append("github")
        if host == "arxiv.org" or host.endswith(".arxiv.org") or "arxiv" in haystack:
            tags.append("arxiv")
        if re.search(r"\b(documentation|docs|reference manual|api reference)\b", haystack):
            tags.append("documentation")
        if re.search(r"\b(tutorial|step[- ]by[- ]step|how[- ]to guide)\b", haystack):
            tags.append("tutorial")

        tags.extend(self.suggest_tags(text, corpus=corpus, limit=keyword_limit))
        return list(dict.fromkeys(tags))