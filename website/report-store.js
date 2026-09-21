(() => {
  const key='signal.latest-report.v1',runKey='brandlens.active-run.v1';
  function valid(d){return !!(d&&typeof d.site==='string'&&Array.isArray(d.findings)&&d.summary&&typeof d.audited_at==='string');}
  const store={
    valid,
    read(){try{const d=JSON.parse(sessionStorage.getItem(key)||'null');return valid(d)?d:null;}catch{return null;}},
    save(d){if(!valid(d))throw Error('The server returned an incomplete report. Review the run status and try again.');sessionStorage.setItem(key,JSON.stringify(d));},
    active(){try{return JSON.parse(localStorage.getItem(runKey)||'null');}catch{return null;}},
    remember(id){try{localStorage.setItem(runKey,JSON.stringify({id,started_at:new Date().toISOString()}));}catch{}},
    clear(){try{localStorage.removeItem(runKey);}catch{}}
  };
  window.SignalReportStore=store;
  window.BrandLens=window.BrandLens||{};
  Object.assign(window.BrandLens,{
    store,
    escape:value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
    async request(url,options={}){
      if(location.protocol==='file:')throw Error('Start the website server and open http://127.0.0.1:8765 to use this feature.');
      const response=await fetch(url,{signal:AbortSignal.timeout(15000),...options,headers:{'Content-Type':'application/json',...options.headers}});
      let payload;try{payload=await response.json();}catch{throw Error('The server did not return JSON. Check that the BrandLens server is running.');}
      if(!response.ok)throw Error(payload.error||`Request failed (${response.status}).`);
      return payload;
    },
    download(contents,type,name){const url=URL.createObjectURL(new Blob([contents],{type})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  });
})();
