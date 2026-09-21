"""Evidence-preserving explanations shared by JSON, the dashboard and HTML export.

Rules describe detected patterns, never invent measurements or promise outcomes.
Finding IDs are deliberately not used: their numbering varies between audits.
"""
from copy import deepcopy


DIMENSIONS = {
    'discoverability': ('Easy for AI to read', 'Can automated readers find and understand your website?'),
    'freshness': ('Consistent information', 'Do different pages tell the same story?'),
    'answerability': ('Clear answers', 'Can the checked text answer common customer questions?'),
    'engagement': ('Easy to navigate', 'Can visitors reach important information through your links?'),
    'trust_integrity': ('Trustworthy content', 'Do automated readers and people receive consistent, visible information?'),
}
URGENCY = {'critical': 'Review immediately', 'high': 'Fix first', 'medium': 'Fix next', 'low': 'Improvement', 'info': 'Worth knowing'}

# Match, plain title, meaning, why it matters, recommended owner, steps, verification.
RULES = [
    ('blocks general crawlers', 'Your homepage asks automated readers to stay out',
     'The website access rules block general crawlers from the homepage.',
     'A reader that follows these rules may be unable to collect information about your business.', 'Website developer',
     ['Confirm which public pages you want automated readers to access.', 'Ask your developer to review the robots.txt access rules for those pages. Keep private areas restricted.'],
     'Run the audit again and check whether access to the intended public pages is allowed.'),
    ('specifically blocked', 'Some AI readers are asked to stay out',
     'The access rules treat some AI crawlers differently from general crawlers.',
     'This can limit access for the named readers. It does not prove that every AI assistant will miss your site.', 'Website owner and developer',
     ['Review the named readers in the technical evidence.', 'Decide whether each restriction is intentional. Ask your developer to adjust only the restrictions you want to change.'],
     'Run the audit again and compare the rules for the readers you chose to allow.'),
    ('client-side rendering', 'Some content appears only after the page runs code',
     'The initial page text contains less content than the page after its JavaScript runs.',
     'Readers that use only the initial page may miss important information.', 'Website developer',
     ['Identify the missing text in the technical evidence.', 'Ask your developer to include important product, pricing, and contact information in the initial page HTML.'],
     'Repeat the rendering check and confirm that the important text is present before JavaScript runs.'),
    ('structured-data', 'Your pages need clearer labels for automated readers',
     'Few checked pages include structured data: extra labels in the page code that identify things such as your business, products, and prices.',
     'These labels can make facts easier to interpret. Their absence alone does not mean your website is invisible.', 'Website developer',
     ['Make sure the visible business and product information is accurate.', 'Ask your developer to add suitable Organization or Product labels (JSON-LD) to the relevant pages, matching the visible text.'],
     'Check the labels with a structured-data validator, then rerun the audit to compare coverage.'),
    ('entity identity', 'Make it clearer who your business is',
     'Several checks found weak or inconsistent clues about the business identity.',
     'Ambiguous descriptions can make it harder to distinguish your business from another with a similar name.', 'Content owner and developer',
     ['Use a consistent business name and a specific description of what you offer.', 'Add clear About and Contact information and ask your developer to align the business labels in the page code.'],
     'Review the identity signals listed in the evidence and repeat the audit after updating them.'),
    ('segment boundaries', 'Important facts are split across pieces of text',
     'The audit divided the text into smaller pieces and found some facts difficult to keep together.',
     'Automated readers often work with short passages. A fact separated from its context may be harder to use.', 'Content editor',
     ['Find the affected statements in the technical evidence.', 'Rewrite each as a short, complete paragraph that includes the subject, fact, and any important conditions together.'],
     'Repeat the audit and check whether those statements survive the text-splitting checks.'),
    ('conflicting values', 'Different pages give different answers',
     'The audit found different stated values for the same topic on your pages. It has not decided which version is correct.',
     'Conflicting information can confuse customers and make it harder for an AI reader to give a reliable answer.', 'Business owner and content editor',
     ['Use the affected pages and evidence below to find each version.', 'Confirm the correct information with the person responsible for that policy, price, or service.', 'Update all affected pages and make any differences in conditions explicit.'],
     'Rerun the audit and check that the same contradiction is no longer reported.'),
    ('copyright year', 'Check whether this content needs a review',
     'An older copyright year was detected. This is a review prompt, not proof that the information is wrong.',
     'Customers benefit from clear, current information about your services and policies.', 'Content owner',
     ['Review the page facts against your current business information.', 'Correct anything outdated. Add a review date only after the content has actually been checked.'],
     'Confirm the business facts are current; changing the footer year alone does not verify them.'),
    ('could not be answered', 'Some customer questions could not be answered',
     'The audit could not find enough text to answer some of its sample customer questions.',
     'Customers may need to search elsewhere or contact you for information that could be explained on the website.', 'Content editor',
     ['Open Customer questions to see exactly which questions were not answered.', 'Add a direct answer to each relevant question on an appropriate product, pricing, contact, or FAQ page.', 'Link those answers from the pages where customers need them.'],
     'Repeat the questions after updating the pages. Check that the answers are correct as well as detectable.'),
    ('lack a concrete', 'Some answers need more specific detail',
     'Related text was found, but the check could not identify a complete, specific answer.',
     'Broad claims may not tell a customer the actual price, hours, conditions, or next step they need.', 'Content editor',
     ['Open Customer questions and review the partially answered questions.', 'Replace vague wording with the relevant facts and conditions. Include a number, date, or contact method where the question calls for one.'],
     'Rerun the audit and verify that the affected questions have complete, accurate answers.'),
    ('clicks from the homepage', 'Important information takes extra clicks to reach',
     'The shortest route through the checked page links takes several clicks from the homepage.',
     'A long route adds effort for visitors looking for essential information.', 'Website designer or developer',
     ['Identify the destination page in the evidence below.', 'Add a clear link to it from the main navigation or a relevant page closer to the homepage.'],
     'Follow the route yourself, then rerun the audit and compare the measured click count.'),
    ('no dedicated page', 'Check whether key information is easy to find',
     'The audit did not recognize a separate page for some important topics. The information may already exist elsewhere.',
     'Clear page names and links can help people find answers, but a new page is not always necessary.', 'Content owner',
     ['Check whether the missing topics in the evidence are already covered on another page.', 'If they are, make the headings and links clearer. If they are relevant but absent, add the information.'],
     'Ask someone unfamiliar with the site to find each topic, and rerun the link analysis.'),
    ('no internal outbound links', 'Some pages leave visitors without a next step',
     'Some checked pages contain no recognized links to other pages on the website.',
     'A visitor may need to use the browser Back button to continue exploring.', 'Website designer or developer',
     ['Open the affected pages and check their navigation.', 'Add useful links such as a main menu, a link back to the relevant product, or a clear next step.'],
     'Rerun the audit and confirm the affected pages have usable internal links.'),
    ('hidden, machine-readable', 'Hidden text asks automated readers to follow instructions',
     'The page contains instruction-like text that automated readers may see while ordinary visitors do not.',
     'This difference deserves review because it could influence how the page is interpreted. The check does not establish malicious intent.', 'Website developer',
     ['Ask your developer to inspect the exact hidden text and its location in the evidence.', 'Remove inappropriate instructions. If the text is legitimate page content, present it clearly to visitors.'],
     'Repeat the hidden-content scan and confirm the reported instructions are no longer hidden in the page.'),
    ('browser-like user-agent', 'Automated readers and browsers receive different content',
     'Two requests identifying themselves differently received substantially different page content.',
     'This can lead to different descriptions of your site. Personalization or delivery systems can also cause differences, so investigate first.', 'Website developer',
     ['Compare the two responses identified in the technical evidence.', 'Check whether personalization, access rules, or delivery settings explain the difference. Keep essential public facts consistent.'],
     'Repeat the comparison and confirm any remaining differences are intentional and understood.'),
]


def explain_finding(finding):
    title = finding.get('title', '')
    action = finding.get('suggested_action') or {}
    match = next((r for r in RULES if r[0] in title.lower()), None)
    if match:
        _, label, meaning, why, owner, steps, verification = match
    else:
        label, meaning = title, 'The audit flagged this item for review. Read the observation before deciding whether a change is needed.'
        why = finding.get('impact') or 'Review the possible effect on customers and automated readers.'
        owner = 'Website owner and developer'
        steps = [action.get('summary') or 'Review the observation with the person responsible for the page.']
        verification = action.get('verification') or 'Repeat the relevant check after reviewing the page.'
    return dict(title=label, meaning=meaning, why_it_matters=why, owner=owner,
                steps=list(steps), verification=verification,
                urgency=URGENCY.get(finding.get('severity'), 'Review'),
                certainty='Automated observation; confirm the context before making changes.')


def enrich_report(data):
    """Add reader-facing fields without mutating inputs or replacing audit evidence."""
    report = deepcopy(data)
    findings = report.get('findings', [])
    for finding in findings:
        finding['explanation'] = explain_finding(finding)
    for recommendation in report.get('proactive_recommendations', []):
        text = recommendation.get('summary', '').lower()
        if 'sameas' in text:
            title = 'Connect your business identity to its official profiles'
            meaning = 'Ask your developer to connect the business labels in your page code to verified official profiles. This gives automated readers clearer clues about which business the page represents.'
        elif 'comparison' in text:
            title = 'Help customers compare their options'
            meaning = 'Consider a page explaining factual differences between your offering and alternatives. Use accurate, specific comparisons that help customers decide.'
        elif 'question' in text:
            title = 'Give each common question a short, clear answer'
            meaning = 'Build on the answers your website already provides. Use a question as a heading followed by a complete, accurate answer in one paragraph, so people and automated readers can find it easily.'
        else:
            title = recommendation.get('summary', 'Review this improvement idea')
            meaning = recommendation.get('why', '')
        recommendation['explanation'] = dict(title=title, meaning=meaning)
    pages = report.get('audit_metadata', {}).get('pages_analyzed', report.get('audit_metadata', {}).get('pages_crawled', 0))
    urgent = sum(f.get('severity') in ('critical', 'high') for f in findings)
    if not pages:
        headline = 'We could not assess your page content yet'
        meaning = 'No pages were analyzed. A high score here would not mean the website is ready. Review access rules and fetch errors, then try again.'
    elif urgent:
        headline = f'{urgent} important {"issue needs" if urgent == 1 else "issues need"} your attention'
        meaning = f'We reviewed {pages} pages and found {len(findings)} items to review. Start with the highest-priority items below, then work through the remaining improvements.'
    elif findings:
        headline = 'A few improvements can make your website clearer'
        meaning = f'We reviewed {pages} pages and found {len(findings)} items to review, with none marked high or critical. The plan below explains what to check and improve.'
    else:
        headline = 'No issues were flagged in the pages checked'
        meaning = f'We reviewed {pages} pages. These automated checks did not flag an issue, but they cannot prove the whole site is problem-free.'
    partial = any(v.get('status') == 'provisional' or v.get('value') is None for v in report.get('scores', {}).values())
    if partial and pages:
        headline = headline + ' · PROVISIONAL' if 'PROVISIONAL' not in headline else headline
    report['reader_summary'] = dict(headline=headline, meaning=meaning, assessed=bool(pages),
        score_explanation='This is a diagnostic score out of 100. It is provisional whenever a dimension has incomplete or unavailable coverage. Higher means fewer detected issues in the checks that completed; it is not a traffic forecast or a guarantee that AI will recommend your brand.',
        priority_explanation='Issues with a larger potential impact and stronger supporting evidence appear first. Start at the top; confirm each observation before making changes.',
        scope=f'{pages} pages analyzed. Results apply to the pages and checks completed, not necessarily the entire website.',
        limitations='Customer questions use a text-retrieval check, not a live AI assistant. Visitor journeys use page links, not observed customer behavior. Missing checks do not count as proof that everything works.',
        rendering_note=f"{report.get('audit_metadata', {}).get('pages_rendered', 0)} pages checked after running JavaScript. If this is zero, content added by JavaScript was not assessed.")
    report['dimension_explanations'] = {key: dict(label=label, meaning=meaning) for key, (label, meaning) in DIMENSIONS.items()}
    return report
