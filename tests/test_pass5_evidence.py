import pytest

from pipeline.curate.profiles_pass5 import encoding_words, range_entries
from pipeline.discover_pass5 import normalized, phrases


def test_encoding_examples_reject_unbounded_or_ambiguous_domains():
    assert encoding_words(2, True) == {-2, -1, 0, 1}
    assert encoding_words(2, False) == {0, 1, 2, 3}
    assert len(list(range_entries())) == 6
    for width in (0, 13, True):
        with pytest.raises(ValueError):
            encoding_words(width, True)


def test_discovery_uses_headings_and_notation_without_a_lexicon():
    raw = b"<h2>Asymptotic lower bound</h2><dl><dt>Balanced search tree</dt></dl>"
    values = list(phrases("The expression x \N{LESS-THAN OR EQUAL TO} y", ".html", raw))
    assert ("heading", "Asymptotic lower bound") in values
    assert ("glossary", "Balanced search tree") in values
    assert ("mathematical-notation", "inequality") in values
    assert normalized("More details at https://publisher.example/page") is None
