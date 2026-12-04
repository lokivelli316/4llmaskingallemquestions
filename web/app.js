'use strict';
const $=id=>document.getElementById(id);
let token='',offset=0,lastCount=0,activePage='search',lastConv=0;
const rowsPerPage=60;
const escaped=s=>String(s??'');
function toast(s){$('toast').textContent=s;$('toast').style.display='block';setTimeout(()=>$('toast').style.display='none',4500)}
function activate(page){activePage=page;for(const name of ['Search','Import','Ask','Settings']){$(name.toLowerCase()+'Panel').classList.toggle('hidden',name.toLowerCase()!==page);$('tab'+name).classList.toggle('selected',name.toLowerCase()===page)}}
async function api(path,options={}){
 if(!token)throw Error('Unlock with the Termux token first.');
 const r=await fetch(path,{...options,headers:{'X-History-Token':token,...(options.headers||{})}});
 if(!r.ok){let msg=`HTTP ${r.status}`;try{msg=(await r.json()).error||msg}catch{}throw Error(msg)}
 return r;
}
async function json(path,opt){return await(await api(path,opt)).json()}
function queryArgs(extra={}){const a={q:$('query').value,provider:$('provider').value,role:$('role').value,start:$('start').value,end:$('end').value,limit:rowsPerPage,offset,...extra};return new URLSearchParams(a).toString()}
function element(tag,cls,text){const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x}
async function refresh(){try{
 const stats=await json('/api/stats');$('state').textContent='CONNECTED';$('state').style.color='#89fd59';$('stats').textContent=`${stats.messages.toLocaleString()} MESSAGES`;
 const provider=$('provider').value;$('provider').replaceChildren(new Option('ALL SOURCES',''));
 for(const p of stats.providers)$('provider').add(new Option(`${p.provider.toUpperCase()} (${p.conversations})`,p.provider));$('provider').value=provider;
 const log=await json('/api/imports');$('details').textContent=JSON.stringify({stats,latest_imports:log.imports},null,2);
 $('security').classList.add('hidden');
 }catch(e){$('state').textContent='DISCONNECTED';$('state').style.color='#ff9c38';$('security').classList.remove('hidden');throw e}}
async function runSearch(){try{let data=await json('/api/search?'+queryArgs());lastCount=data.count;$('resultCount').textContent=`${data.count} ON THIS PAGE  ·  OFFSET ${offset}`;$('pageInfo').textContent=`PAGE ${Math.floor(offset/rowsPerPage)+1}`;let list=$('results');list.replaceChildren();
 for(const hit of data.results){const b=element('button','result');b.type='button';const h=element('strong','',hit.title);const m=element('span','meta',`${hit.provider.toUpperCase()} / ${hit.role.toUpperCase()} / ${hit.created||'NO DATE'} ${hit.branch?' / '+hit.branch:''}`);const preview=element('span','preview',hit.snippet);b.append(h,m,preview);b.addEventListener('click',()=>openConversation(hit.conversation_id,hit.id));list.append(b)}
 if(!data.results.length)list.append(element('p','', 'No indexed messages matched. Check the filters or import more archives.'));
 }catch(e){toast(e.message)}}
async function openConversation(id,messageId){try{let result=await json('/api/conversation?id='+encodeURIComponent(id));lastConv=id;const pane=$('messages');pane.replaceChildren();const top=element('h3','',result.conversation.title);pane.append(top,element('p','',`${result.conversation.provider} · ${result.messages.length} indexed messages`));
 for(const msg of result.messages){const b=element('article','bubble '+msg.role);if(msg.id===messageId){b.style.borderWidth='6px';b.id='selectedMessage'}let meta=element('small','',`${msg.role.toUpperCase()} ${msg.created} ${msg.branch?`[${msg.branch} branch]`:''}`);let pre=element('pre','',msg.body);b.append(meta,pre);pane.append(b)}$('conversation').classList.add('open');if(messageId){const chosen=$('selectedMessage');if(chosen)chosen.scrollIntoView({block:'center'})}
 }catch(e){toast(e.message)}}
function grabToken(){const h=new URLSearchParams(location.hash.replace(/^#/,''));const fromHash=h.get('token');if(fromHash){sessionStorage.setItem('llmh-token',fromHash);history.replaceState(null,'',location.pathname+location.search)}return fromHash||sessionStorage.getItem('llmh-token')||''}
async function unlock(){token=$('token').value.trim();sessionStorage.setItem('llmh-token',token);try{await refresh();await runSearch();toast('Local archive unlocked')}catch(e){toast(e.message)}}
async function loadImports(){const files=Array.from($('imports').files||[]);if(!files.length)return toast('Choose one or more files.');const log=$('importLog');log.textContent='';for(const f of files){log.textContent+=`IMPORTING ${f.name} (${Math.round(f.size/1024/1024)} MB)…\n`;try{
 const r=await api('/api/import',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Filename':encodeURIComponent(f.name)},body:f});const result=await r.json();log.textContent+=JSON.stringify(result,null,2)+'\n';
 }catch(e){log.textContent+=`FAILED: ${e.message}\n`}}await refresh();toast('Import operation ended; inspect log for skipped or failed files.')}
async function exportSearch(){try{const format=$('exportType').value;const blob=await(await api('/api/export?'+queryArgs({format,limit:20000,offset:0}))).blob();const a=document.createElement('a');const url=URL.createObjectURL(blob);a.href=url;a.download='llm-history-search.'+format;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),5000)}catch(e){toast(e.message)}}
async function ask(){const q=$('question').value.trim();if(!q)return toast('Enter a question.');$('answer').textContent='Retrieving local evidence and contacting configured model…';try{const response=await json('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q})});$('answer').replaceChildren(element('h3','',`MODEL: ${response.model}`),element('p','',response.answer));const src=element('div');src.append(element('h3','', 'RETRIEVAL RECEIPTS'));for(const s of response.sources){const b=element('button','',`[${s.number}] ${s.provider}: ${s.title}`);b.style.display='block';b.style.width='100%';b.style.margin='5px 0';b.addEventListener('click',()=>{activate('search');openConversation(s.conversation_id,s.message_id)});src.append(b)}$('answer').append(src)}catch(e){$('answer').textContent='MODEL NOT AVAILABLE: '+e.message+'. Search still works without an LLM.'}}
$('tabSearch').onclick=()=>activate('search');$('tabImport').onclick=()=>activate('import');$('tabAsk').onclick=()=>activate('ask');$('tabSettings').onclick=()=>activate('settings');
$('searchForm').onsubmit=e=>{e.preventDefault();offset=0;runSearch()};$('previous').onclick=()=>{offset=Math.max(0,offset-rowsPerPage);runSearch()};$('next').onclick=()=>{if(lastCount===rowsPerPage){offset+=rowsPerPage;runSearch()}};
$('unlock').onclick=unlock;$('importFiles').onclick=loadImports;$('export').onclick=exportSearch;$('ask').onclick=ask;$('closeConversation').onclick=()=>$('conversation').classList.remove('open');$('refresh').onclick=async()=>{try{await refresh();toast('Status refreshed')}catch(e){toast(e.message)}};$('lock').onclick=()=>{token='';sessionStorage.removeItem('llmh-token');$('token').value='';$('security').classList.remove('hidden');$('state').textContent='LOCKED'};
token=grabToken();if(token){$('token').value=token;refresh().then(runSearch).catch(e=>toast(e.message))}
