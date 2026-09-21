import csv
import json
import pytest
from scripts.field_evaluate import FIELDS, load_sites, review_rows, summarize


def test_site_manifest_rejects_duplicates_and_local_hosts(tmp_path):
    p=tmp_path/'sites.json'
    for rows in [[{'url':'https://localhost/'}],[{'url':'https://example.com'},{'url':'https://example.com/'}]]:
        p.write_text(json.dumps(rows))
        with pytest.raises(ValueError):load_sites(p)


def prepare(tmp_path, verdict='', status='partial', pages=0):
    (tmp_path/'runs.json').write_text(json.dumps({'runs':[dict(status=status,pages_captured=pages,wall_seconds=1)]}))
    (tmp_path/'review-items.json').write_text(json.dumps([['site-01','finding','f1']]))
    with (tmp_path/'review.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerow(dict(run_id='site-01',kind='finding',item_id='f1',verdict=verdict,reviewer='Tester'))


def test_partial_fast_run_and_unreviewed_findings_are_not_successes(tmp_path):
    prepare(tmp_path)
    result=summarize(tmp_path)
    assert result['completed_under_300_seconds']==0
    assert result['finding_precision'] is None
    assert result['manual_review']['unreviewed']==1


def test_reviewed_false_positive_is_counted(tmp_path):
    prepare(tmp_path,'false_positive','completed',3)
    result=summarize(tmp_path)
    assert result['finding_precision']==0
    assert result['completed_under_300_seconds']==1
    assert result['recall'] is None


def test_invalid_manual_label_rejected(tmp_path):
    prepare(tmp_path,'looks good')
    with pytest.raises(ValueError):summarize(tmp_path)


def test_website_text_is_not_a_spreadsheet_formula():
    row=review_rows('site-01',{'findings':[dict(id='f',severity='low',title='=1+1')],'checks':[]})[0]
    assert row['description']=="'=1+1"
