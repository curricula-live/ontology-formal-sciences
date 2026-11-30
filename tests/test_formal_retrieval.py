from pipeline.formal_discovery import tokens
from pipeline.formal_retrieval import HybridRetrieval


def candidate(label, role, *, name, module, signature, documentation="", group="formal-definition"):
    retriever = HybridRetrieval({"concept": {"roles": [role]}}, {"concept": [(tokens(label), ())]})
    return retriever.rank(name=tokens(name), leaf=tokens(name.rsplit(".", 1)[-1]), module=tokens(module),
                          documentation=tokens(documentation), signature=tokens(signature), group=group)


def test_retrieves_execution_from_name_module_and_fuel_parameter():
    hits = candidate("Fuel-bounded execution for counter machines", "Model", name="CounterMachine.exec",
                     module="Programs.CounterMachine", signature="Model → (fuel : Nat) → State")
    assert hits["concept"][1]["fields"]["signature"] == ["fuel"]
    assert "execute" in hits["concept"][1]["fields"]["name"]


def test_normalizes_automaton_abbreviations_as_specialized_candidate_evidence():
    hits = candidate("Deterministic finite automaton", "Model", name="DFA", module="Automata.Basic",
                     signature="Type → Type", group="structure")
    assert hits["concept"][0] == 14


def test_incidental_signature_words_alone_are_insufficient():
    assert not candidate("Graph path length", "Property", name="count",
                         module="Nat.Basic", signature="Graph → Path → Length", group="theorem")
