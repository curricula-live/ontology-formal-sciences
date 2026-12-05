import pytest

from pipeline.curate.finite_evidence import exhaust, expression, finite_articles, symbol


def test_boolean_rule_checks_every_assignment_and_rejects_counterexample():
    articles = list(finite_articles())
    assert len(articles) == 3
    assert all(len(entry["derivation"]["premises"]) == 4 for _, entry in articles)
    p, q = map(symbol, ("p", "q"))
    with pytest.raises(ValueError, match="Counterexample"):
        exhaust(expression("eq", expression("and", p, q), expression("or", p, q)))
