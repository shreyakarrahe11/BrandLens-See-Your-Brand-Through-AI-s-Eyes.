"""Meaningful defect/counterexample checks through real artifact composition."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_specialists import engine, evaluate_case, load_cases, make_snapshot
from shared.artifacts import capture_snapshot
from shared.reporting import validate_report


CASES = [(split, case) for split in ("development", "heldout") for case in load_cases(split)]


@pytest.mark.parametrize("split,case", CASES, ids=[split + ":" + case["id"] for split, case in CASES])
def test_labeled_cases_through_real_composition(split, case):
    observed = evaluate_case(case)
    assert not observed["errors"], observed["errors"]
    assert all(item["expected"] == item["observed"] for item in observed["check_decisions"]), observed["check_decisions"]
    assert all(item["expected"] == item["observed"] for item in observed["intent_results"]), observed["intent_results"]
    validate_report(observed["report"])


def test_quote_tampering_and_unsupported_answer_are_rejected():
    report = evaluate_case(load_cases("development")[0])["report"]
    poisoned = copy.deepcopy(report)
    poisoned["intents"][0]["evidence"][0]["quote"] = "This statement never appeared on the page."
    with pytest.raises(ValueError, match="Quoted evidence"):
        validate_report(poisoned)
    unsupported = copy.deepcopy(report)
    unsupported["intents"][0]["evidence"][0]["supports"] = ["fictional guaranteed ROI"]
    with pytest.raises(ValueError, match="declared fact"):
        validate_report(unsupported)


def test_local_equivalent_preserves_original_capture_and_has_no_network(monkeypatch):
    import socket
    def forbid_network(*args, **kwargs):
        raise AssertionError("Local simulation attempted network access")
    monkeypatch.setattr(socket, "create_connection", forbid_network)
    monkeypatch.setattr(socket, "getaddrinfo", forbid_network)
    case = next(item for item in load_cases("development") if item["id"] == "js-essential-price")
    snapshot = make_snapshot(case)
    capture_snapshot(snapshot)
    originals = [page.raw_html for page in snapshot["pages"]]
    composition = engine()
    report = composition.analyze_snapshot(snapshot, composition.validate_request(snapshot["base_url"], site_type="saas", render=False)).to_dict()
    assert [page.raw_html for page in snapshot["pages"]] == originals
    fixes = report["local_simulations"]
    assert {fix["kind"] for fix in fixes} == {"known_text_equivalent", "link_accessible_name"}
    for fix in fixes:
        assert fix["label"] == "Local simulation"
        assert fix["test"]["outcome"] == "improved"
        assert not fix["test"]["regressions"]
        assert fix["fixtures"]["before_sha256"] != fix["fixtures"]["after_sha256"]
