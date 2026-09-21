(() => {
  'use strict';
  document.title = document.title.replace(/Signal/g, 'BrandLens');
  if (document.body.dataset.page === 'home') document.title = 'BrandLens — Make your website easier to understand';
  document.querySelectorAll('meta[name="description"]').forEach(meta => { meta.content = meta.content.replace(/Signal/g, 'BrandLens'); });
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
    acceptNode: node => node.parentElement?.closest('script,style,pre,code') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach(node => { node.nodeValue = node.nodeValue.replace(/\bsignal\b|\bbrandlens\b/gi, 'BrandLens'); });

  const heading = document.querySelector('.home-hero h1');
  if (heading) heading.innerHTML = 'Make your website<br><em>easier to understand.</em>';
  const copy = document.querySelector('.home-hero > p');
  if (copy) copy.textContent = 'Find the answers people and AI miss. Get the evidence, the fix, and a clear place to start.';
  const heroActions = document.querySelector('.home-hero .hero-actions');
  if (heroActions && !document.querySelector('.brand-showcase')) {
    const demoLink = heroActions.querySelector('.light-button');
    if (demoLink) demoLink.innerHTML = 'Explore a report <span aria-hidden="true">↗</span>';
    const showcase = document.createElement('section');
    showcase.className = 'brand-showcase';
    showcase.setAttribute('aria-label', 'Sample website report');
    showcase.innerHTML = `
      <div class="showcase-lines" aria-hidden="true"><i></i><i></i><i></i></div>
      <article class="lens-panel lens-panel-main">
        <div class="panel-top"><span class="panel-dots" aria-hidden="true">● ● ●</span><span>brandlens / report</span><b>SAMPLE REPORT</b></div>
        <div class="panel-body"><span class="panel-kicker">WEBSITE READINESS</span><strong class="panel-score">—<span>/100</span></strong>
          <p>Loading the saved website evidence.</p><div class="score-track" aria-hidden="true"><i style="width:0%"></i></div>
          <div class="panel-foot"><span>Checking coverage</span><span>Sample website</span></div>
        </div>
      </article>
      <article class="lens-panel lens-panel-float lens-panel-answer"><span class="panel-icon" aria-hidden="true">↳</span><small>FROM THE EVIDENCE</small><strong>Every finding has a source.</strong><p>Loading the first recorded observation.</p></article>
      <article class="lens-panel lens-panel-float lens-panel-action"><span class="panel-icon" aria-hidden="true">↗</span><small>WHERE TO START</small><strong>Your next useful change.</strong><p>Recommendations from the saved report.</p></article>
      <div class="showcase-caption"><span class="live-dot" aria-hidden="true"></span> A sample audit. Real recorded findings.</div>`;
    heroActions.insertAdjacentElement('afterend', showcase);
  }

  const menu = document.querySelector('.menu-toggle');
  const links = document.querySelector('.site-links');
  if (menu && links) {
    const closeMenu = () => {
      links.classList.remove('open');
      menu.setAttribute('aria-expanded', 'false');
      menu.setAttribute('aria-label', 'Open navigation');
    };
    menu.addEventListener('click', () => {
      const open = links.classList.toggle('open');
      menu.setAttribute('aria-expanded', String(open));
      menu.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && links.classList.contains('open')) { closeMenu(); menu.focus(); }
    });
    document.addEventListener('click', event => { if (!event.target.closest('.site-header')) closeMenu(); });
    links.addEventListener('click', event => { if (event.target.closest('a')) closeMenu(); });
    matchMedia('(min-width: 901px)').addEventListener('change', closeMenu);
    const page = location.pathname.split('/').pop() || 'index.html';
    links.querySelectorAll('a').forEach(link => { if (link.getAttribute('href') === page) link.setAttribute('aria-current', 'page'); });
  }

  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let paused = false;
  try { paused = localStorage.getItem('brandlens-motion') === 'paused'; } catch { /* Storage is optional. */ }
  const activeCounters = new Map();
  const canAnimate = () => !paused && !reduced.matches && !document.hidden;
  const nav = document.querySelector('.nav-shell');
  if (nav && !nav.querySelector('.site-motion-toggle')) {
    const toggle = document.createElement('button');
    toggle.className = 'motion-toggle site-motion-toggle';
    toggle.type = 'button';
    nav.insertBefore(toggle, menu || null);
  }
  // Preserve every control; move motion into the existing menu only when the header cannot fit.
  const motionButton = nav?.querySelector('.site-motion-toggle');
  function fitNavigation() {
    if (!motionButton || !menu || !links) return;
    nav.insertBefore(motionButton, menu);
    if (innerWidth <= 390 && nav.scrollWidth > nav.clientWidth) links.append(motionButton);
  }
  addEventListener('resize', fitNavigation);
  fitNavigation();
  function syncMotion() {
    const stopped = !canAnimate();
    document.body.classList.toggle('is-paused', stopped);
    document.body.classList.toggle('motion-reduced', reduced.matches);
    document.querySelectorAll('.motion-toggle').forEach(button => {
      button.disabled = reduced.matches;
      button.setAttribute('aria-pressed', String(paused || reduced.matches));
      button.setAttribute('aria-label', reduced.matches ? 'Reduced motion is enabled in your device settings' : paused ? 'Resume animation' : 'Pause animation');
      button.title = button.getAttribute('aria-label');
      button.innerHTML = `<span aria-hidden="true">${paused || reduced.matches ? '▷' : 'Ⅱ'}</span>${button.classList.contains('site-motion-toggle') ? `<span class="motion-label">${reduced.matches ? 'Reduced motion' : paused ? 'Play motion' : 'Pause motion'}</span>` : ''}`;
    });
    document.querySelectorAll('.network-lines').forEach(svg => { if (stopped) svg.pauseAnimations?.(); else svg.unpauseAnimations?.(); });
    if (stopped) {
      activeCounters.forEach(finish => finish());
      document.querySelectorAll('.reveal').forEach(element => element.classList.add('visible'));
    }
    document.dispatchEvent(new CustomEvent('brandlens:motionchange', { detail: { enabled: !stopped, paused } }));
  }
  document.querySelectorAll('.motion-toggle').forEach(button => button.addEventListener('click', () => {
    paused = !paused;
    try { localStorage.setItem('brandlens-motion', paused ? 'paused' : 'playing'); } catch { /* Storage is optional. */ }
    syncMotion();
  }));
  reduced.addEventListener('change', syncMotion);
  document.addEventListener('visibilitychange', syncMotion);

  function animateNumber(element, value, { duration = 700 } = {}) {
    if (!element) return;
    activeCounters.get(element)?.();
    const first = element.firstChild;
    const textNode = first?.nodeType === Node.TEXT_NODE ? first : element.insertBefore(document.createTextNode(''), first);
    const numeric = typeof value === 'number' && Number.isFinite(value);
    const target = numeric ? Math.round(value) : null;
    const suffix = Array.from(element.childNodes).filter(node => node !== textNode).map(node => node.textContent).join('');
    element.setAttribute('aria-label', target === null ? 'Not available' : `${target}${suffix}`);
    let frame = 0;
    const finish = () => {
      cancelAnimationFrame(frame);
      textNode.nodeValue = target === null ? '—' : String(target);
      element.dataset.counterValue = target === null ? '' : String(target);
      activeCounters.delete(element);
    };
    if (!numeric || !canAnimate()) { finish(); return; }
    const start = Number(element.dataset.counterValue || 0);
    const started = performance.now();
    activeCounters.set(element, finish);
    const tick = now => {
      const progress = Math.min(1, (now - started) / duration);
      textNode.nodeValue = String(Math.round(start + (target - start) * (1 - (1 - progress) ** 3)));
      if (progress < 1) frame = requestAnimationFrame(tick); else finish();
    };
    frame = requestAnimationFrame(tick);
  }
  const observer = 'IntersectionObserver' in window ? new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add('visible');
      observer.unobserve(entry.target);
    });
  }, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' }) : null;
  const revealSelector = '.section-copy,.story-cards,.section-heading,.three-benefits article,.feature-card,.process-list article,.about-grid>div,.closing-cta,.product-window,.page-intro,.audit-form-card';
  function reveal(root = document) {
    root.querySelectorAll(revealSelector).forEach((element, index) => {
      if (element.classList.contains('reveal')) return;
      element.classList.add('reveal');
      element.style.setProperty('--reveal-delay', `${Math.min(index % 3, 2) * 70}ms`);
      if (observer && canAnimate()) observer.observe(element); else element.classList.add('visible');
    });
  }
  window.BrandLensMotion = { get enabled() { return canAnimate(); }, animateNumber, reveal };
  syncMotion();
  reveal();

  const header = document.querySelector('.site-header');
  let scrollFrame = 0;
  const updateHeader = () => { header?.classList.toggle('is-scrolled', scrollY > 20); scrollFrame = 0; };
  addEventListener('scroll', () => { if (!scrollFrame) scrollFrame = requestAnimationFrame(updateHeader); }, { passive: true });
  updateHeader();
  const showcase = document.querySelector('.brand-showcase');
  if (showcase && matchMedia('(hover: hover) and (pointer: fine)').matches) {
    let pointerFrame = 0;
    const reset = () => {
      cancelAnimationFrame(pointerFrame);
      showcase.style.setProperty('--pointer-x', '0px');
      showcase.style.setProperty('--pointer-y', '0px');
      showcase.style.setProperty('--pointer-depth', '0px 0px');
    };
    showcase.addEventListener('pointermove', event => {
      if (!canAnimate()) return;
      cancelAnimationFrame(pointerFrame);
      pointerFrame = requestAnimationFrame(() => {
        const box = showcase.getBoundingClientRect();
        const x = ((event.clientX - box.left) / box.width - 0.5) * 8;
        const y = ((event.clientY - box.top) / box.height - 0.5) * 6;
        showcase.style.setProperty('--pointer-x', `${x}px`);
        showcase.style.setProperty('--pointer-y', `${y}px`);
        showcase.style.setProperty('--pointer-depth', `${x}px ${y}px`);
      });
    }, { passive: true });
    showcase.addEventListener('pointerleave', reset);
    document.addEventListener('brandlens:motionchange', event => { if (!event.detail.enabled) reset(); });
  }
})();
