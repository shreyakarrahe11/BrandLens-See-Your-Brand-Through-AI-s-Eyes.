"""Self-contained, plain-language HTML export of the canonical audit report."""
from html import escape
from shared.readable_report import enrich_report


def _esc(value):
    return escape(str(value), quote=True)


def render_html_report(audit_data):
    if audit_data.get('schema_version') == '1.0.0':
        from shared.html_export import render
        return render(audit_data)
    data = enrich_report(audit_data)
    summary = data['reader_summary']
    lookup = {f['id']: f for f in data['findings']}
    ordered = [lookup[i] for i in data.get('priority_order', []) if i in lookup]
    ordered += [f for f in data['findings'] if f['id'] not in data.get('priority_order', [])]
    cards = []
    for i, f in enumerate(ordered, 1):
        g = f['explanation']
        steps = ''.join(f'<li>{_esc(s)}</li>' for s in g['steps'])
        pages = ''.join(f'<li>{_esc(p)}</li>' for p in f.get('affected_pages', []))
        cards.append(f'''<article class="finding"><span class="priority">{i:02d} / {_esc(g['urgency'])}</span>
          <h3>{_esc(g['title'])}</h3><p>{_esc(g['meaning'])}</p>
          <h4>Why this matters</h4><p>{_esc(g['why_it_matters'])}</p>
          <h4>Who can help</h4><p>{_esc(g['owner'])}</p>
          <h4>What to do</h4><ol>{steps}</ol>
          <div class="verify"><h4>How to know it worked</h4><p>{_esc(g['verification'])}</p></div>
          <details><summary>See the technical evidence</summary><p><b>Original finding:</b> {_esc(f['title'])}</p>
          <p>{_esc(f['evidence'])}</p><p>Finding ID: {_esc(f['id'])} · Confidence: {_esc(f.get('confidence', 'not supplied'))} (automated estimate)</p>
          <p>{_esc((f.get('suggested_action') or {}).get('implementation_guidance', ''))}</p><ul>{pages}</ul></details></article>''')
    dimensions = ''.join(f'<div class="dimension"><strong>{_esc(data["dimension_explanations"].get(k, {}).get("label", k))}</strong><b>{round(v) if summary["assessed"] else "—"}/100</b><p>{_esc(data["dimension_explanations"].get(k, {}).get("meaning", ""))}</p></div>' for k, v in data.get('dimension_scores', {}).items())
    simulations = []
    labels = {'success':'Answered', 'partial':'Needs detail', 'failure':'Not answered', 'completed':'Reachable', 'failed':'Not found'}
    for kind, results in data.get('simulations', {}).items():
        simulations.append(f'<h2>{"Customer questions" if kind == "answerability" else "Visitor journeys"}</h2>')
        for s in results:
            detail = s.get('detail') or {}
            if kind == 'answerability':
                note = 'Text found: ' + detail['answer'] if detail.get('answer') else 'The check could not locate enough relevant text to answer this question.'
            else:
                note = f"The shortest route through the checked links takes {detail['click_depth']} clicks from the homepage." if detail.get('click_depth') is not None else 'No route to a recognized page for this topic was found. The information may exist elsewhere.'
            simulations.append(f'<article><strong>{_esc(labels.get(s["result"], s["result"]))}: {_esc(s["prompt"])}</strong><p>{_esc(note)}</p></article>')
        if not results:
            simulations.append('<p>No checks of this type were completed.</p>')
    proactive = ''.join(f'<article><h3>{_esc(r.get("explanation", {}).get("title", r["summary"]))}</h3><p>{_esc(r.get("explanation", {}).get("meaning", r.get("why", "")))}</p><details><summary>Implementation details</summary><p>{_esc(r.get("implementation_guidance", ""))}</p><p>{_esc(r.get("verification", ""))}</p></details></article>' for r in data.get('proactive_recommendations', []))
    score = data.get('overall_score', '—') if summary['assessed'] else 'Not assessed'
    styles = '''*{box-sizing:border-box}body{margin:0;background:#171c1e;color:#f0f4ee;font:15px/1.75 system-ui,sans-serif}main{max-width:1000px;margin:auto;padding:50px 24px}h1{font-size:40px;line-height:1.15;letter-spacing:-1.5px}h2{margin-top:40px;font-size:24px}h3{font-size:20px;margin:12px 0}h4{font-size:13px;color:#dae9d7;margin:18px 0 5px}p,li{color:#c1cdc7}p{margin:8px 0;overflow-wrap:anywhere}.eyebrow,.priority{color:#eab48c;font-size:12px}article,.dimension,.intro{border:1px solid #3e4a46;border-radius:12px;padding:24px;margin-bottom:16px;background:#222a2a}.score{font-size:35px;color:#9cddba}.dimensions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.dimension{margin:0}.dimension b{display:block;font-size:25px;color:#a9cabb}.dimension p{font-size:12px}.verify{background:#303e34;border-left:3px solid #94bc95;padding:12px 18px;margin-top:20px}.verify h4{margin-top:0}details{border-top:1px solid #46514b;padding-top:15px;margin-top:20px;overflow-wrap:anywhere}summary{cursor:pointer;color:#b5d3be}li{margin-bottom:10px}footer{margin-top:35px;font-size:12px;color:#adbcb1}@media(max-width:600px){.dimensions{grid-template-columns:1fr}h1{font-size:32px}main{padding:25px 16px}article{padding:18px}}@media print{body{background:white;color:black}article,.dimension,.intro{background:white;color:black;break-inside:avoid}p,li,h4{color:#222}.verify{background:#eee}details{display:block}}'''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Signal — {_esc(data['site'])}</title><style>{styles}</style></head><body><main>
      <span class="eyebrow">SIGNAL / YOUR WEBSITE HEALTH</span><h1>Your website, explained.</h1><p>{_esc(data['site'])} · {_esc(data['audited_at'])}</p>
      <div class="intro"><h2>{_esc(summary['headline'])}</h2><p>{_esc(summary['meaning'])}</p><strong class="score">{score}</strong><p>Readiness score (out of 100 when assessed)</p><p>{_esc(summary['score_explanation'])}</p></div>
      <h2>Where your website stands</h2><div class="dimensions">{dimensions}</div>
      <h2>Your action plan</h2><p>{_esc(summary['priority_explanation'])} These are recommendations; no changes have been made.</p>{''.join(cards) or '<p>No issues were flagged by the completed checks.</p>'}
      {''.join(simulations)}<h2>Keep improving</h2><p>Optional ideas beyond the detected issues. Review their fit for your business.</p>{proactive or '<p>Keep your information current and repeat the audit after meaningful changes.</p>'}
      <h2>What was checked</h2><p>{_esc(summary['scope'])}</p><p>{_esc(summary['rendering_note'])}</p><p>{_esc(summary['limitations'])}</p>
      <footer>Signal · Brand AI-Readiness Marketplace · Original evidence and machine-readable fields remain available in the JSON report.</footer></main></body></html>'''
