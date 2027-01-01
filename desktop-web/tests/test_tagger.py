from linkvault.engine.tagger import AutoTagger


def test_detects_languages_and_domain_types() -> None:
    tagger = AutoTagger()
    text = "Python tutorial for Docker and Linux documentation using def build()."
    tags = tagger.tag(text, url="https://github.com/example/project")

    assert {"python", "docker", "linux", "github", "documentation", "tutorial"} <= set(tags)


def test_detects_other_supported_languages() -> None:
    tagger = AutoTagger()
    assert "kotlin" in tagger.tag("Kotlin Android fun main() { val answer = 42 }")
    assert "rust" in tagger.tag("Rust fn main() with cargo")
    assert "typescript" in tagger.tag("TypeScript interface User { name: string }")
    assert "arxiv" in tagger.tag("A research paper", url="https://arxiv.org/abs/1234")


def test_tfidf_keywords_prefer_document_specific_terms() -> None:
    tagger = AutoTagger()
    keywords = tagger.suggest_tags(
        "python python concurrency async database database",
        corpus=["python database storage basics"] * 8,
        limit=4,
    )

    assert set(keywords[:2]) == {"async", "concurrency"}
    assert "async" in keywords
    assert "database" in keywords


def test_empty_or_nonpositive_keyword_requests_are_safe() -> None:
    tagger = AutoTagger()
    assert tagger.suggest_tags("the and is", limit=5) == []
    assert tagger.suggest_tags("useful keyword", limit=0) == []