(() => {
  'use strict';
  const B = window.BrandLens, $ = id => document.getElementById(id);
  const form = $('audit-form'), button = $('audit-submit'), status = $('audit-status'), progress = $('audit-progress');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const config = {site_type: 'auto', max_seconds: 180};
  const terminal = new Set(['completed', 'partial', 'failed', 'cancelled']);
  const phases = {
    queued: [0, 'Your place is saved', 'Waiting for the audit to start.'],
    crawl: [1, 'Getting to know your website', 'Reading public pages and collecting source material.'],
    render: [1, 'Looking beyond the page source', 'Checking content from captured pages with JavaScript enabled.'],
    'ai-discoverability-audit': [2, 'Checking how easily you can be found', 'Reading crawl signals, page structure, and metadata.'],
    'freshness-corroboration': [2, 'Looking for current, supported claims', 'Checking dates and the evidence behind your content.'],
    'answerability-simulation': [2, 'Finding the answers in your content', 'Testing whether common questions have clear, supported answers.'],
    'engagement-audit': [2, 'Following the customer journey', 'Checking the clarity of your next steps and calls to action.'],
    'ai-trust-integrity': [2, 'Checking the trust signals', 'Reviewing claims, consistency, and supporting evidence.'],
    report: [3, 'Putting your next moves in order', 'Saving the findings and preparing your action plan.']
  };
  const specialistNodes = {crawl: 1, render: 1, 'ai-discoverability-audit': 2, 'freshness-corroboration': 3, 'answerability-simulation': 4, 'engagement-audit': 5, 'ai-trust-integrity': 6};
  let runId = null, pollTimer, elapsedTimer, started = 0, caps = null, auditing = false, polling = false, generation = 0, lastPhase = '', cancelRequested = false;
  function announce(message, error = false) {
    if (status.textContent !== message) status.textContent = message;
    status.classList.toggle('is-error', error);
  }
  function busy(value) {
    auditing = value;
    form.setAttribute('aria-busy', String(value));
    form.closest('.audit-form-card').classList.toggle('is-auditing', value);
    button.disabled = value;
    button.innerHTML = value ? '<span class="audit-button-spinner" aria-hidden="true"></span> Audit running' : 'Find my next move <span aria-hidden="true">↗</span>';
    progress.hidden = !value;
    ['audit-url', 'page-budget', 'render-pages', 'audit-advanced'].forEach(id => $(id).disabled = value);
    if (!value) {
      clearInterval(elapsedTimer);
      clearTimeout(pollTimer);
      document.querySelectorAll('.network-node').forEach(node => node.classList.remove('is-checking'));
    }
  }
  function normalizeURL(value) {
    const input = value.trim();
    if (!input) throw new Error('Enter the website you would like to audit.');
    if (/^(?:javascript|data|file|mailto|ftp):/i.test(input)) throw new Error('Enter a public website address beginning with https:// or http://.');
    let url;
    try { url = new URL(input.startsWith('//') ? 'https:' + input : /^[a-z][a-z\d+.-]*:\/\//i.test(input) ? input : 'https://' + input); }
    catch { throw new Error('That address does not look complete. Try a website address such as example.com.'); }
    if (!['http:', 'https:'].includes(url.protocol) || !url.hostname || url.username || url.password) throw new Error('Enter a public website address without sign-in details.');
    url.hash = '';
    return url.href;
  }
  function elapsed() {
    const seconds = Math.max(0, Math.floor((Date.now() - started) / 1000));
    $('elapsed-time').textContent = seconds < 60 ? seconds + 's' : Math.floor(seconds / 60) + 'm ' + String(seconds % 60).padStart(2, '0') + 's';
  }
  function updateScope() {
    $('audit-advanced').title = 'Up to ' + $('page-budget').value + ' pages · ' + ($('render-pages').checked ? 'JavaScript check included' : 'Page source only');
  }
  function setPhase(key) {
    const phase = phases[key] || [1, 'Collecting your website evidence', 'The audit is running. Your results will open automatically.'];
    if (lastPhase !== key) {
      lastPhase = key;
      $('audit-phase-title').textContent = phase[1];
      $('audit-phase-detail').textContent = phase[2];
      if (!reduced.matches && !document.body.classList.contains('is-paused')) $('audit-phase-title').animate([{opacity: 0, transform: 'translateY(7px)'}, {opacity: 1, transform: 'translateY(0)'}], {duration: 200, easing: 'ease-out'});
    }
    document.querySelectorAll('[data-audit-stage]').forEach((node, index) => {
      const current = index === phase[0], passed = index < phase[0];
      node.classList.toggle('is-current', current);
      node.classList.toggle('is-passed', passed);
      if (current) node.setAttribute('aria-current', 'step'); else node.removeAttribute('aria-current');
      node.querySelector('.stage-state').textContent = current ? 'In progress' : passed ? 'Completed' : 'Up next';
    });
    document.querySelectorAll('.network-node').forEach((node, index) => node.classList.toggle('is-checking', index + 1 === specialistNodes[key]));
  }
  function updateCount(id, value) {
    const node = $(id), next = Number(value) || 0;
    if (node.textContent === String(next)) return;
    node.textContent = String(next);
    if (!reduced.matches && !document.body.classList.contains('is-paused')) node.animate([{transform: 'translateY(4px)', opacity: .4}, {transform: 'translateY(0)', opacity: 1}], {duration: 180});
  }
  function begin(id, time) {
    runId = id;
    B.store.remember(id);
    started = Date.parse(time) || Date.now();
    clearInterval(elapsedTimer);
    clearTimeout(pollTimer);
    busy(true);
    elapsed();
    $('audit-cancel').disabled = cancelRequested;
    elapsedTimer = setInterval(elapsed, 1000);
    poll();
  }
  async function finish(run) {
    const report = run.report || (run.status !== 'failed' ? await B.request('/api/audits/' + encodeURIComponent(runId) + '/report') : null);
    if (report) {
      setPhase('report');
      try { B.store.save(report); } catch {}
      announce(run.status === 'completed' ? 'Your report is ready. Opening your next moves.' : 'Your available findings are ready. Opening the report with its coverage notes.');
      clearInterval(elapsedTimer);
      clearTimeout(pollTimer);
      auditing = false;
      location.assign('results.html?run=' + encodeURIComponent(runId));
    } else {
      busy(false);
      B.store.clear();
      announce(run.error || 'The audit ended before it could save any findings. Try the website again.', true);
    }
  }
  async function poll() {
    if (!auditing || polling || !runId) return;
    polling = true;
    let retry = 1100;
    try {
      const run = await B.request('/api/audits/' + encodeURIComponent(runId));
      if (terminal.has(run.status)) { await finish(run); return; }
      const p = run.progress || {};
      setPhase(run.status === 'queued' ? 'queued' : p.phase || 'crawl');
      updateCount('audit-pages-count', p.pages_captured);
      updateCount('audit-checks-count', p.checks_completed);
      $('audit-live-counts').setAttribute('aria-label', `${p.pages_captured ?? 0} pages captured, ${p.checks_completed ?? 0} checks completed`);
      $('audit-connection').textContent = cancelRequested ? 'Finishing saved work' : 'Live updates';
      progress.classList.remove('is-reconnecting');
      announce(cancelRequested ? 'Stopping collection and keeping your available findings.' : 'You can leave this page. This browser will reconnect to your saved run.');
    } catch {
      retry = 3000;
      $('audit-connection').textContent = navigator.onLine === false ? 'Waiting for connection' : 'Reconnecting';
      progress.classList.add('is-reconnecting');
      announce('Your run is saved. Reconnecting automatically in a moment.');
    } finally {
      polling = false;
      if (auditing) pollTimer = setTimeout(poll, retry);
    }
  }
  $('audit-url').addEventListener('input', () => $('audit-url').setCustomValidity(''));
  $('audit-url').addEventListener('blur', () => {
    if (!$('audit-url').value.trim()) return;
    try { $('audit-url').value = normalizeURL($('audit-url').value); } catch {}
  });
  ['page-budget', 'render-pages'].forEach(id => $(id).addEventListener('change', updateScope));
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (button.disabled) return;
    let url;
    try { url = normalizeURL($('audit-url').value); }
    catch (error) {
      $('audit-url').setCustomValidity(error.message);
      $('audit-url').reportValidity();
      announce(error.message, true);
      return;
    }
    generation++;
    $('audit-url').value = url;
    runId = null;
    cancelRequested = false;
    lastPhase = '';
    started = Date.now();
    elapsed();
    updateCount('audit-pages-count', 0);
    updateCount('audit-checks-count', 0);
    setPhase('queued');
    $('audit-cancel').disabled = true;
    $('audit-connection').textContent = 'Connecting';
    progress.classList.remove('is-reconnecting');
    busy(true);
    announce('Checking the address and starting your audit.');
    try {
      const run = await B.request('/api/audits', {method: 'POST', body: JSON.stringify({url, max_pages: Number($('page-budget').value), render: $('render-pages').checked, ...config})});
      begin(run.id, run.created_at);
    } catch (error) { busy(false); announce(error.message, true); }
  });
  $('audit-cancel').addEventListener('click', async () => {
    if (!runId) return;
    $('audit-cancel').disabled = true;
    try {
      await B.request('/api/audits/' + encodeURIComponent(runId) + '/cancel', {method: 'POST', body: '{}'});
      cancelRequested = true;
      announce('Stopping collection and keeping your available findings.');
    } catch (error) { $('audit-cancel').disabled = false; announce(error.message, true); }
  });
  $('audit-history').addEventListener('click', () => B.history());
  // Named bundled fixture only: never allows a local network URL or file path.
  if (new URLSearchParams(location.search).get('demo') === 'run') {
    B.open('Run the demonstration', '<p>Run all specialists against the bundled example using an in-memory transport. This is a fixture demonstration, not a live brand measurement.</p><button class="dashboard-button" id="run-fixture">Run example audit</button>');
    $('run-fixture').addEventListener('click', async () => {
      $('run-fixture').disabled = true;
      try {
        generation++; cancelRequested = false; lastPhase = ''; started = Date.now();
        const run = await B.request('/api/demo/run', {method: 'POST', body: JSON.stringify({sample: 'demo', render: $('render-pages').checked})});
        B.close(); $('audit-url').value = run.configuration.url;
        announce('Running the bundled example. No target website is contacted.');
        setPhase('queued'); begin(run.id, run.created_at);
      } catch (error) { B.close(); busy(false); announce(error.message, true); }
    });
  }
  function capabilityList() {
    const items = [
      ['deterministic_audit', 'Website checks', 'Checks grounded in the pages we can read.'],
      ['rendering', 'JavaScript content', 'Captured pages are replayed to inspect additional content. Coverage appears in your report.'],
      ['external_corroboration', 'Independent source checks', 'Public search is not connected for this installation.'],
      ['model_answers', 'Live AI answers', 'Answer previews use your website content. Live model answers are not connected.'],
      ['observed_ai_citations', 'AI citation tracking', 'Real AI citations are not collected in this installation.']
    ];
    return '<div class="audit-capabilities">' + items.map(([key, label, description]) => {
      const available = caps?.[key]?.status === 'available';
      const state = !caps ? 'Checking availability' : available ? 'Available' : caps[key]?.status === 'optional' ? 'Depends on setup' : 'Not connected';
      return `<article><div><strong>${label}</strong><span class="capability-state ${available ? 'is-available' : ''}">${state}</span></div><p>${description}</p></article>`;
    }).join('') + '</div>';
  }
  $('audit-advanced').addEventListener('click', () => {
    const types = {auto: 'Detect automatically', saas: 'Software / SaaS', ecommerce: 'Online store', university: 'Education', services: 'Professional services', publishing: 'Publishing', nonprofit: 'Nonprofit', generic: 'General website'};
    B.open('Make the audit yours', `<p>Choose the context and time available for this run. BrandLens reads public pages without submitting forms or making changes.</p><div class="audit-setting-grid"><div><label for="scope-type">Website type</label><select id="scope-type">${Object.entries(types).map(([value, label]) => `<option value="${value}" ${config.site_type === value ? 'selected' : ''}>${label}</option>`).join('')}</select></div><div><label for="scope-deadline">Maximum run time</label><select id="scope-deadline">${[60, 120, 180, 240].map(n => `<option value="${n}" ${config.max_seconds === n ? 'selected' : ''}>${n / 60} ${n === 60 ? 'minute' : 'minutes'}</option>`).join('')}</select></div></div><p class="lens-caption">Saved findings are kept if the audit reaches its time limit. The report explains which checks ran.</p><h3>What this installation can check</h3>${capabilityList()}<button type="button" class="dashboard-button" id="scope-save">Save settings <span aria-hidden="true">↗</span></button>`);
    $('scope-save').addEventListener('click', () => {
      config.site_type = $('scope-type').value;
      config.max_seconds = Number($('scope-deadline').value);
      B.close();
      announce('Settings saved. Ready when you are.');
    });
  });
  window.addEventListener('online', () => { if (auditing) { clearTimeout(pollTimer); poll(); } });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && auditing) { elapsed(); clearTimeout(pollTimer); poll(); } });
  B.request('/api/capabilities').then(value => { caps = value; }).catch(() => {});
  updateScope();
  const active = B.store.active(), initialGeneration = generation;
  if (active?.id) B.request('/api/audits/' + encodeURIComponent(active.id)).then(run => {
    if (generation !== initialGeneration || auditing || terminal.has(run.status)) return;
    const saved = run.configuration || run.config || {};
    $('audit-url').value = run.url || saved.url || '';
    if ([10, 25, 50].includes(saved.max_pages)) $('page-budget').value = String(saved.max_pages);
    if (typeof saved.render === 'boolean') $('render-pages').checked = saved.render;
    if (saved.site_type) config.site_type = saved.site_type;
    if (saved.max_seconds) config.max_seconds = saved.max_seconds;
    cancelRequested = Boolean(run.cancel_requested);
    updateScope();
    announce('Reconnected to your audit. Picking up where you left off.');
    begin(active.id, run.created_at || active.started_at);
  }).catch(() => {});
})();
