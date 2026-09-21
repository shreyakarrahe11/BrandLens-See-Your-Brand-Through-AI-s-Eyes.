(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));
  const labels = { discoverability: 'Easy for AI to read', freshness: 'Consistent information', answerability: 'Clear answers', engagement: 'Easy to navigate', trust_integrity: 'Trustworthy content' };
  const preview = document.querySelector('.preview-content');
  if (!preview) return;
  const status = document.createElement('p');
  status.className = 'preview-status';
  status.setAttribute('role', 'status');
  status.setAttribute('aria-live', 'polite');
  document.querySelector('.preview-sites')?.insertAdjacentElement('afterend', status);
  const cache = new Map();
  const chartAnimations = new Set();
  let current = 'good';
  let request = null;
  const number = (element, value) => {
    if (window.BrandLensMotion) window.BrandLensMotion.animateNumber(element, value);
    else if (element) element.firstChild.nodeValue = value == null ? '—' : String(value);
  };
  function fill(element, value) {
    if (!element) return;
    const width = typeof value === 'number' ? `${Math.max(0, Math.min(100, value))}%` : '0%';
    element.style.width = width;
    if (window.BrandLensMotion?.enabled && element.animate) {
      const animation = element.animate([{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }], { duration: 850, easing: 'cubic-bezier(.22,.7,.25,1)' });
      element.style.transformOrigin = 'left';
      chartAnimations.add(animation);
      animation.finished.then(() => chartAnimations.delete(animation), () => chartAnimations.delete(animation));
    }
  }
  document.addEventListener('brandlens:motionchange', event => {
    if (!event.detail.enabled) chartAnimations.forEach(animation => animation.finish());
  });
  function setBusy(busy) {
    preview.setAttribute('aria-busy', String(busy));
    preview.classList.toggle('is-loading', busy);
    document.querySelector('.brand-showcase')?.setAttribute('aria-busy', String(busy));
  }
  function unavailable() {
    ['preview-score', 'preview-count', 'preview-pages'].forEach(id => number($(id), null));
    number(document.querySelector('.panel-score'), null);
    $('preview-bars').replaceChildren();
    $('preview-finding').textContent = 'The sample report is unavailable.';
    $('preview-meaning').textContent = 'Start the local server to load the saved website evidence.';
    status.textContent = 'Could not load this sample. Select a sample to try again.';
    const panelCopy = document.querySelector('.panel-body p');
    if (panelCopy) panelCopy.textContent = 'Start the local server to load the saved website evidence.';
    document.querySelectorAll('.lens-panel-answer p,.lens-panel-action p').forEach(element => { element.textContent = 'Select a sample to try loading the report again.'; });
    const facts = document.querySelector('.panel-foot');
    if (facts) facts.innerHTML = '<span>Report unavailable</span><span>Sample website</span>';
    fill(document.querySelector('.score-track i'), null);
  }
  async function show(key) {
    current = key;
    request?.abort();
    request = new AbortController();
    const controller = request;
    document.querySelectorAll('[data-demo]').forEach(button => {
      button.classList.toggle('selected', button.dataset.demo === key);
      button.setAttribute('aria-pressed', String(button.dataset.demo === key));
    });
    setBusy(true);
    status.textContent = 'Loading the saved report…';
    let report = cache.get(key);
    let timeout;
    try {
      if (!report) {
        timeout = setTimeout(() => controller.abort(), 8000);
        const response = await fetch('/api/demo?sample=' + encodeURIComponent(key), { signal: controller.signal });
        if (!response.ok) throw Error('Sample report unavailable');
        const payload = await response.json();
        report = payload.reports?.[key] || payload.report || payload;
        if (!report.schema_version || !Array.isArray(report.findings)) throw Error('Sample is not a validated report');
      }
    } catch {
      if (controller !== request) return;
      report = window.SIGNAL_DEMO?.[key];
    } finally { clearTimeout(timeout); }
    if (current !== key || controller !== request) return;
    if (!report?.schema_version || !Array.isArray(report.findings)) { unavailable(); setBusy(false); return; }
    cache.set(key, report);
    chartAnimations.forEach(animation => animation.cancel());
    const findings = report.findings;
    const pages = report.coverage?.pages_captured ?? 0;
    number($('preview-score'), report.overall_score);
    number($('preview-count'), findings.length);
    number($('preview-pages'), pages);
    $('preview-bars').innerHTML = Object.entries(report.scores || {}).map(([key, metric]) => `<div class="preview-bar"><span>${esc(labels[key] || key)}</span><i aria-hidden="true"><b style="width:0%"></b></i><strong>${metric.value == null ? '—' : Math.round(metric.value)}</strong></div>`).join('');
    Object.values(report.scores || {}).forEach((metric, index) => { fill($('preview-bars').children[index]?.querySelector('b'), metric.value); });
    const first = findings.find(finding => finding.id === report.priority_order?.[0]) || findings[0];
    const representationGap = first?.check_id?.includes('representation-gap');
    const title = representationGap ? 'Important facts arrive after JavaScript' : first?.title || 'No defects in the completed checks';
    const action = representationGap ? 'Include the important facts in the initial HTML so automated readers can find them.' : first?.suggested_action?.summary || 'Review the coverage, then check the remaining pages.';
    $('preview-finding').textContent = title;
    $('preview-meaning').textContent = action;
    $('preview-plan').href = 'action-plan.html?sample=' + encodeURIComponent(key);
    const fullDemo = document.querySelector('.preview-heading > a');
    if (fullDemo) fullDemo.href = 'demo.html?sample=' + encodeURIComponent(key);
    number(document.querySelector('.panel-score'), report.overall_score);
    fill(document.querySelector('.score-track i'), report.overall_score);
    const panelCopy = document.querySelector('.panel-body p');
    if (panelCopy) panelCopy.textContent = report.overall_score == null ? 'Some checks need more evidence. Explore the findings that are ready to act on.' : 'A measured view of this sample website, backed by the checks we completed.';
    const panelFacts = document.querySelector('.panel-foot');
    if (panelFacts) panelFacts.innerHTML = `<span>${esc(report.coverage?.checks_completed ?? 0)} checks completed</span><span>${esc(pages)} pages captured</span>`;
    const observation = document.querySelector('.lens-panel-answer strong');
    if (observation) observation.textContent = title;
    const source = document.querySelector('.lens-panel-answer p');
    if (source) source.textContent = first ? 'Recorded in this sample audit. Open the report to inspect its source.' : 'See the coverage before drawing a wider conclusion.';
    const nextTitle = document.querySelector('.lens-panel-action strong');
    if (nextTitle) nextTitle.textContent = first ? 'A clear place to start.' : 'Keep the evidence current.';
    const nextAction = document.querySelector('.lens-panel-action p');
    if (nextAction) nextAction.textContent = action;
    status.textContent = `${key === 'weak' ? 'Task friction' : 'Readable site'} sample · ${pages} pages · ${findings.length} findings`;
    setBusy(false);
    window.BrandLensMotion?.reveal(preview);
  }
  document.querySelectorAll('[data-demo]').forEach(button => button.addEventListener('click', () => show(button.dataset.demo)));
  show('good');
})();
