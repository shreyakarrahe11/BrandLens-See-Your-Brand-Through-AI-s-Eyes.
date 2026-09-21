/* Captured target content is text, never executable markup. */
(() => {
  'use strict';
  const B=window.BrandLens,esc=B.escape;
  const overlay=document.createElement('div');
  overlay.className='brandlens-dialog-overlay';
  overlay.hidden=true;
  overlay.setAttribute('aria-hidden','true');
  overlay.innerHTML='<section class="brandlens-dialog" role="dialog" aria-modal="true" aria-labelledby="lens-dialog-title"><div class="lens-dialog-head"><h2 id="lens-dialog-title"></h2><button type="button" class="dashboard-button" data-close-dialog aria-label="Close details">Close ×</button></div><div id="lens-dialog-body"></div></section>';
  document.body.append(overlay);
  const panel=overlay.querySelector('.brandlens-dialog');
  let previousFocus=null;
  const body=()=>document.getElementById('lens-dialog-body');
  const close=()=>{
    overlay.hidden=true;
    overlay.setAttribute('aria-hidden','true');
    document.body.classList.remove('dialog-open');
    if(previousFocus?.isConnected) previousFocus.focus({preventScroll:true});
  };
  B.open=(title,content)=>{
    if(overlay.hidden) previousFocus=document.activeElement;
    document.getElementById('lens-dialog-title').textContent=title||'Details';
    body().innerHTML=content || '<p>No additional details were recorded.</p>';
    overlay.hidden=false;
    overlay.setAttribute('aria-hidden','false');
    document.body.classList.add('dialog-open');
    requestAnimationFrame(()=>overlay.querySelector('[data-close-dialog]')?.focus({preventScroll:true}));
  };
  B.close=close;
  overlay.addEventListener('click',e=>{
    if(e.target===overlay || e.target.closest('[data-close-dialog]')) close();
  });
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!overlay.hidden)close();});
  B.detail=(label,value)=>`<div class="lens-detail"><strong>${esc(label)}</strong><p>${esc(typeof value==='object'?JSON.stringify(value,null,2):value||'Not assessed')}</p></div>`;
  B.list=(values,empty='None recorded')=>Array.isArray(values)&&values.length?`<ul>${values.map(v=>`<li>${esc(typeof v==='string'?v:JSON.stringify(v))}</li>`).join('')}</ul>`:`<p>${esc(empty)}</p>`;
  B.history=async()=>{
    B.open('Saved audit history','<p role="status">Reading saved runs…</p>');
    try{const response=await B.request('/api/audits'),runs=Array.isArray(response)?response:response.runs||response.audits||[];
      body().innerHTML='<p>Stored local runs. Opening a report replays its captured evidence without fetching the target again.</p>'+(!runs.length?'<p>No saved runs. Start an audit to create one.</p>':runs.map(r=>`<article class="lens-section"><h3>${esc(r.site||r.url||r.configuration?.url||r.config?.url||r.id)}</h3><p>${esc(r.status)} · ${esc(r.created_at||r.started_at||'')}</p><button class="dashboard-button" data-history-run="${esc(r.id)}">${['running','queued'].includes(r.status)?'Reconnect to run':'Open saved report'}</button></article>`).join(''));
    }catch(e){body().textContent=e.message;}
  };
  overlay.addEventListener('click',async e=>{
    const button=e.target.closest('[data-history-run]');
    if(!button)return;
    button.disabled=true;
    try{const id=button.dataset.historyRun,run=await B.request('/api/audits/'+encodeURIComponent(id));B.store.remember(id);if(['running','queued'].includes(run.status)){location.assign('audit.html');return;}const report=run.report||await B.request('/api/audits/'+encodeURIComponent(id)+'/report');try{B.store.save(report);}catch{}location.assign('results.html?run='+encodeURIComponent(id));}
    catch(error){button.disabled=false;const p=document.createElement('p');p.setAttribute('role','alert');p.textContent=error.message;button.after(p);}
  });
})();
