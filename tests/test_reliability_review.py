"""Counterexamples for false findings and score disclosure boundaries."""
import json
import pytest
from evaluate_specialists import engine, make_snapshot
from shared.reporting import score_checks


@pytest.mark.parametrize('kind', [None, 42, {}, ['Organization', {}]])
def test_valid_json_with_unusual_type_is_not_a_syntax_failure(kind):
    markup = json.dumps({'@type': kind, 'name': 'Example'})
    snapshot = make_snapshot({'id': 'json-shape', 'pages': [{'path':'/', 'html': '<script type="application/ld+json">'+markup+'</script><p>Example organization contact information.</p>'}]})
    result = engine().load_skill('ai-discoverability-audit').run(snapshot)
    assert not any(f['check_id'] == 'discoverability.structured-data-parse' for f in result['findings'])
    assert next(c for c in result['checks'] if c['id'] == 'discoverability.structured-data-parse')['status'] == 'pass'


def test_broken_json_still_produces_a_syntax_finding():
    snapshot = make_snapshot({'id':'broken-json', 'pages':[{'path':'/', 'html':'<script type="application/ld+json">{"name":</script>'}]})
    result = engine().load_skill('ai-discoverability-audit').run(snapshot)
    assert any(f['check_id'] == 'discoverability.structured-data-parse' for f in result['findings'])


def test_score_ledger_reconciles_and_preserves_unknowns():
    checks = [dict(id='a', category='answerability', status='pass', weight=2),
              dict(id='b', category='answerability', status='fail', weight=1),
              dict(id='c', category='answerability', status='unknown', weight=1),
              dict(id='d', category='answerability', status='not_applicable', weight=10)]
    score = score_checks(checks)['answerability']
    assert score['value'] == 50 and score['coverage'] == .75
    for field in ['passed_weight','completed_weight','applicable_weight']:
        assert sum(c[field] for c in score['contributions']) == score[field]


def test_partial_coverage_still_produces_a_provisional_score():
    checks = [dict(id='a',category='answerability',status='pass',weight=49999),
              dict(id='b',category='answerability',status='unknown',weight=50001)]
    score = score_checks(checks)['answerability']
    assert score['value'] == 50
    assert score['status'] == 'provisional'


def test_retrieval_miss_is_not_a_website_finding(monkeypatch):
    specialist = engine().load_skill('answerability-simulation')
    snapshot = make_snapshot({'id':'retrieval-miss','pages':[{'path':'/pricing', 'role':'pricing', 'html':'<p>Our pricing is $20 per month.</p>'}]})
    def miss(*args, **kwargs):
        return dict(status='insufficient_evidence', supported_facts=[], missing_facts=['price'], evidence=[], answer='',candidate_count=1,retrieved_count=0)
    monkeypatch.setattr(specialist, '_retrieve', miss)
    result = specialist.run(snapshot, {'site_type':'saas'})
    intent = next(i for i in result['intents'] if i['key']=='pricing')
    assert intent['failure_reason']=='retrieval_failure'
    assert next(c for c in result['checks'] if c['id']=='answerability.pricing')['status']=='unknown'
    assert not any(f['check_id']=='answerability.pricing' for f in result['findings'])
    assert not any(r['id']=='recommendation-intent-pricing' for r in result['recommendations'])
