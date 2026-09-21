#!/usr/bin/env python3
"""Sequential public-site evaluation through the existing CLI; manual labels stay manual."""
import argparse
import csv
import json
import platform
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from jsonschema.exceptions import ValidationError
from shared.network_policy import normalize_url
from shared.reporting import validate_report

TYPES = {'auto','saas','ecommerce','university','services','publishing','nonprofit','generic'}
FIELDS = ['run_id','kind','item_id','observed_status','severity','description','evidence_refs','verdict','reviewer','notes']
VERDICTS = {'finding': {'', 'confirmed','false_positive','uncertain'},
            'check': {'', 'correct_pass','miss','uncertain'}}


def load_sites(path):
    rows = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(rows, list) or not 1 <= len(rows) <= 15:
        raise ValueError('Provide a JSON array with 1–15 sites.')
    sites = []
    for row in rows:
        url = normalize_url(row['url'])
        kind = row.get('site_type', 'auto')
        if kind not in TYPES:
            raise ValueError('Unsupported site_type: '+str(kind))
        sites.append({'url':url, 'site_type':kind})
    if len({r['url'] for r in sites}) != len(sites):
        raise ValueError('Duplicate normalized URLs; use a separate run for another configuration.')
    return sites


def review_rows(run_id, report):
    rows = []
    for f in report['findings']:
        rows.append(dict(run_id=run_id, kind='finding', item_id=f['id'], observed_status='fail',
            severity=f['severity'], description=f['title'], evidence_refs='; '.join(f.get('evidence_refs',[])), verdict='', reviewer='', notes=''))
    for c in report.get('checks',[]):
        if c['status'] == 'pass':
            rows.append(dict(run_id=run_id, kind='check', item_id=c['id'], observed_status='pass',
                severity='', description=c.get('rationale',''), evidence_refs='; '.join(c.get('evidence_refs',[])), verdict='', reviewer='', notes=''))
    # Escape spreadsheet formulas from untrusted website-derived content.
    return [{k: "'"+str(v) if str(v).startswith(('=','+','-','@','\t','\r')) else v for k,v in r.items()} for r in rows]


def summarize(folder):
    runs = json.loads((folder/'runs.json').read_text())['runs']
    with (folder/'review.csv').open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    expected = json.loads((folder/'review-items.json').read_text())
    keys = [(r['run_id'],r['kind'],r['item_id']) for r in rows]
    if len(set(keys)) != len(keys) or set(keys) != {tuple(k) for k in expected}:
        raise ValueError('Review identifiers changed; retain every generated row and edit only verdict/reviewer/notes.')
    for row in rows:
        if row['verdict'] not in VERDICTS.get(row['kind'],set()):
            raise ValueError('Invalid verdict for '+row['item_id'])
        if row['verdict'] and not row['reviewer'].strip():
            raise ValueError('Every reviewed row needs a reviewer.')
    counts = Counter(r['verdict'] or 'unreviewed' for r in rows)
    adjudicated = counts['confirmed'] + counts['false_positive']
    completed = [r for r in runs if r['status']=='completed' and r['pages_captured']>0]
    result = {'attempted':len(runs),'completed_with_capture':len(completed),
        'completed_under_300_seconds':sum(r['wall_seconds']<300 for r in completed),
        'zero_page_runs':sum(r['pages_captured']==0 for r in runs),
        'manual_review':dict(counts), 'finding_precision':counts['confirmed']/adjudicated if adjudicated else None,
        'reviewed_pass_checks':counts['correct_pass']+counts['miss'], 'misses_in_reviewed_pass_checks':counts['miss'],
        'recall':None, 'limitations':['Manual verdicts are human assertions, not independently verified labels.',
            'Unreviewed and uncertain observations are not successes. Precision excludes uncertain findings.',
            'Sampled pass misses do not establish recall; use an independent known-problem inventory.',
            'Runtime success requires completed status and captured pages. It does not imply full website coverage.',
            'Selected sites do not establish population accuracy or actual AI citation/conversion outcomes.']}
    (folder/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result


def run(sites, folder, max_pages, max_seconds, render):
    folder.mkdir(parents=True, exist_ok=False)
    runs, reviews = [], []
    metadata = {'created_at':datetime.now(timezone.utc).isoformat(), 'python':platform.python_version(),
        'platform':platform.platform(), 'configuration':{'max_pages':max_pages,'max_seconds':max_seconds,'render_requested':render}, 'runs':runs}
    for index, site in enumerate(sites,1):
        run_id = f'site-{index:02d}'
        report_path = folder/(run_id+'.json')
        command = [sys.executable,str(ROOT/'audit.py'),site['url'],'--site-type',site['site_type'],
            '--max-pages',str(max_pages),'--max-seconds',str(max_seconds),'--output',str(report_path),'--html']
        if not render:
            command.append('--no-render')
        print(f'[{index}/{len(sites)}] {site["url"]}',flush=True)
        started = time.monotonic()
        timeout = False
        with (folder/(run_id+'.log')).open('w',encoding='utf-8') as log:
            try:
                process = subprocess.run(command,cwd=ROOT,stdout=log,stderr=log,timeout=max_seconds+20)
                exit_code = process.returncode
            except subprocess.TimeoutExpired:
                timeout, exit_code = True, None
        row = dict(run_id=run_id, **site, wall_seconds=round(time.monotonic()-started,3),
            exit_code=exit_code,status='timeout' if timeout else 'failed',pages_captured=0,pages_rendered=0,
            findings=0,check_status_counts={},limitations=[],report_valid=False)
        try:
            report = json.loads(report_path.read_text())
            validate_report(report)
            row.update(report_valid=True,pages_captured=report.get('coverage',{}).get('pages_captured',0),
                pages_rendered=report.get('coverage',{}).get('pages_rendered',0),findings=len(report['findings']),
                check_status_counts=dict(Counter(c['status'] for c in report.get('checks',[]))),
                limitations=report.get('limitations',[]), robots_policy=report.get('coverage',{}).get('robots_policy',{}))
            if not timeout and exit_code == 0:
                row['status'] = report['audit_status']
            reviews.extend(review_rows(run_id,report))
        except (OSError,ValueError,KeyError,TypeError,ValidationError) as exc:
            row['limitations'].append('No usable validated report: '+type(exc).__name__)
        runs.append(row)
        (folder/'runs.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
        with (folder/'review.csv').open('w',newline='',encoding='utf-8') as stream:
            writer=csv.DictWriter(stream,fieldnames=FIELDS);writer.writeheader();writer.writerows(reviews)
        (folder/'review-items.json').write_text(json.dumps([[r['run_id'],r['kind'],r['item_id']] for r in reviews]),encoding='utf-8')
        summarize(folder)
        print(f'  {row["status"]}: {row["pages_captured"]} pages, {row["wall_seconds"]}s; manual review pending.',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    execute=sub.add_parser('run');execute.add_argument('--sites',type=Path,required=True);execute.add_argument('--output',type=Path,required=True)
    execute.add_argument('--max-pages',type=int,default=10);execute.add_argument('--max-seconds',type=int,default=120);execute.add_argument('--render',action='store_true')
    summary=sub.add_parser('summarize');summary.add_argument('folder',type=Path)
    args=parser.parse_args()
    if args.action=='summarize':
        print(json.dumps(summarize(args.folder.resolve()),indent=2));return
    if not 1 <= args.max_pages <= 50 or not 15 <= args.max_seconds <= 240:
        parser.error('Use 1–50 pages and a 15–240 second budget.')
    run(load_sites(args.sites),args.output.resolve(),args.max_pages,args.max_seconds,args.render)

if __name__=='__main__':
    main()
