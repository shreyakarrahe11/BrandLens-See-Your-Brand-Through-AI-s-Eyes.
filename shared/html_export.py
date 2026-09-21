"""Standalone, inert human-readable export of the exact stored report."""
import html
import json


def esc(value):
    return html.escape(str(value if value is not None else "Unavailable"), quote=True)


def render(report):
    parts = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:\">",
        "<title>BrandLens audit report</title><style>body{max-width:960px;margin:40px auto;padding:0 24px;font:16px/1.6 system-ui;color:#24352f;background:#f7f8f3}article,details{border:1px solid #bac6bd;padding:20px;border-radius:12px;margin:16px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}td,th{padding:8px;text-align:left;border-bottom:1px solid #cad3cc}h1{line-height:1.2}small{color:#466052}summary{cursor:pointer}a{color:#205b48}code{overflow-wrap:anywhere}@media print{details{display:block}article{break-inside:avoid}}</style></head><body>",
        "<h1>BrandLens</h1><p>See Your Brand Through AI’s Eyes.</p>",
        f"<p>{esc(report['site'])}<br>{esc(report['audited_at'])} · {esc(report['audit_status'])} · {esc(report['provenance']['mode'])}</p>",
        "<h2>Overview</h2><p>" + esc(report["reader_summary"]["meaning"]) + "</p>",
        "<p>" + esc(report["reader_summary"]["score_explanation"]) + "</p><table><tr><th>Dimension</th><th>Score</th><th>Coverage</th><th>Status</th></tr>"]
    for name, score in report["scores"].items():
        value = "Not assessed" if score["value"] is None else score["value"]
        parts.append(f"<tr><td>{esc(name)}</td><td>{esc(value)}</td><td>{score['completed_weight']:g}/{score['applicable_weight']:g} check weight</td><td>{esc(score['status'])}</td></tr>")
    parts.append("</table><h2>Findings and recommendations</h2>")
    for f in report["findings"]:
        refs = " ".join(f'<a href="#{esc(ref)}">{esc(ref)}</a>' for ref in f["evidence_refs"])
        parts.append(f"<article><h3>{esc(f['title'])}</h3><p>{esc(f['severity'])} · {esc(f['confidence'])} confidence</p><p>{esc(f['evidence'])}</p><p>{esc(f['confidence_rationale'])}</p><h4>What to do</h4><p>{esc(f['suggested_action']['summary'])}</p><h4>How to know it worked</h4><p>{esc(f['verification'])}</p><p>{refs}</p></article>")
    if not report["findings"]:
        parts.append("<p>No defects were established by the completed checks. Review coverage before interpreting this result.</p>")
    for key, title in (("intents","Intent Lab"),("journeys","Visitor task replay"),("local_simulations","Local simulation"),("recommendations","Owner recommendations")):
        parts.append("<h2>" + title + "</h2>")
        for item in report[key]:
            label = item.get("question", item.get("summary", item.get("task", item.get("id", title))))
            parts.append("<details><summary>" + esc(label) + "</summary>")
            if key == "intents":
                parts.append(f"<p><b>Verdict:</b> {esc(item.get('status','unknown'))}</p>")
                parts.append(f"<p><b>Grounded answer:</b> {esc(item.get('answer') or item.get('grounded_answer') or 'Abstained: insufficient supported evidence.')}</p>")
                parts.append(f"<p><b>Missing facts:</b> {esc(', '.join(item.get('missing_facts', [])) or 'No missing facts recorded')}</p>")
                sens = item.get('sensitivity') or {}
                if sens:
                    parts.append(f"<p><b>Retrieval robustness:</b> {esc(str(sens.get('numerator','?')) + '/' + str(sens.get('denominator','?')))} tested configurations supported the required facts.</p>")
                for ev in item.get('evidence', []):
                    parts.append(f"<article><b>Evidence quote</b><p>{esc(ev.get('quote',''))}</p><small>Supports: {esc(', '.join(ev.get('supports',[])) or 'not specified')}</small></article>")
            elif key == "journeys":
                parts.append(f"<p><b>Verdict:</b> {esc(item.get('status','unknown'))} · <b>Outcome:</b> {esc(item.get('outcome','not recorded'))}</p>")
                parts.append(f"<p><b>Entry:</b> {esc(item.get('entry_page',''))} · <b>Destination:</b> {esc(item.get('destination') or 'not reached')}</p>")
                if item.get('steps'):
                    parts.append('<ol>' + ''.join('<li>'+esc(step.get('url', step.get('label', step)))+'</li>' for step in item['steps']) + '</ol>')
                parts.append(f"<p><b>Friction observed:</b> {esc(item.get('friction') or 'No missing facts recorded')}</p>")
            elif key == "local_simulations":
                parts.append(f"<p><b>Status:</b> {esc(item.get('status','not simulated'))}</p><p><b>Mechanism:</b> {esc(item.get('mechanism') or item.get('expected_mechanism') or 'Not recorded')}</p>")
            parts.append("<details><summary>Full structured record</summary><pre>" + esc(json.dumps(item, indent=2, ensure_ascii=False)) + "</pre></details></details>")
        if not report[key]:
            parts.append("<p>No completed observations of this type.</p>")
    parts.append("<h2>Captured evidence</h2><p>Opening this file does not re-fetch the website. Hashes identify stored bytes, not claim truth.</p>")
    for aid, artifact in report["artifacts"].items():
        parts.append(f"<details id='{esc(aid)}'><summary>{esc(artifact['kind'])} · {esc(artifact['source_url'])}</summary><p>Captured {esc(artifact['captured_at'])}</p><p>SHA-256 <code>{esc(artifact['sha256'])}</code></p>")
        content = artifact["content"]
        if artifact["kind"] == "screenshot" and content.startswith(("data:image/png;base64,", "data:image/jpeg;base64,")):
            parts.append(f"<img alt='Captured page paired with the extracted text artifacts' style='max-width:100%' src='{esc(content)}'>")
        else:
            parts.append("<pre>" + esc(content) + "</pre>")
        parts.append("</details>")
    parts.append("<h2>Coverage and limitations</h2><ul>" + "".join("<li>"+esc(limit)+"</li>" for limit in report["limitations"]) + "</ul>")
    parts.append("<details><summary>Configuration, timings and provenance</summary><pre>" + esc(json.dumps(report["provenance"],indent=2)) + "</pre></details></body></html>")
    return "".join(parts)
