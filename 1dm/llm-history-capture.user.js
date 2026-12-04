// ==UserScript==
// @name         Lokivelli LLM History Forge - Save Open Conversation
// @namespace    lokivelli.history.forge
// @version      1.0.0
// @description  Manually capture the open AI conversation to private Termux archive; JSON fallback.
// @match        https://chatgpt.com/*
// @match        https://chat.openai.com/*
// @match        https://claude.ai/*
// @match        https://gemini.google.com/*
// @match        https://grok.com/*
// @match        https://x.com/i/grok*
// @match        https://chat.deepseek.com/*
// @match        https://www.perplexity.ai/*
// @match        https://copilot.microsoft.com/*
// @match        https://chat.mistral.ai/*
// @match        https://poe.com/*
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @connect      127.0.0.1
// @connect      localhost
// @run-at       document-idle
// ==/UserScript==
(function(){'use strict';
 if(window.top!==window.self)return;
 const HOST=location.hostname;
 function provider(){if(HOST.includes('chatgpt')||HOST.includes('openai.com'))return'chatgpt';if(HOST.includes('claude'))return'claude';if(HOST.includes('gemini'))return'gemini';if(HOST.includes('grok')||HOST==='x.com')return'grok';if(HOST.includes('deepseek'))return'deepseek';if(HOST.includes('perplexity'))return'perplexity';if(HOST.includes('copilot'))return'copilot';if(HOST.includes('mistral'))return'mistral';if(HOST.includes('poe'))return'poe';return'other'}
 function clean(t){return String(t||'').replace(/\u200b/g,'').trim()}
 function collect(){
  let selectors=[
   {sel:'[data-message-author-role]',attr:'data-message-author-role'},
   {sel:'[data-testid="user-message"], [data-testid="assistant-message"]',attr:'data-testid'},
   {sel:'[data-role="user"],[data-role="assistant"]',attr:'data-role'},
   {sel:'[data-testid*="conversation-turn"]',attr:'data-testid'},
   {sel:'[data-message-id]',attr:'data-role'},
   {sel:'.human-turn,.model-response',attr:'class'},
   {sel:'main article',attr:'class'}
  ];
  let nodes=[];
  for(const s of selectors){let list=[...document.querySelectorAll(s.sel)].filter(el=>!el.closest('#lhf-controls'));
   // choose the best selector but don't double count outer containers and nested children
   list=list.filter(el=>!list.some(other=>other!==el&&other.contains(el)));
   if(list.length>=2){nodes=list;break}
  }
  let messages=[];
  if(nodes.length){for(let i=0;i<nodes.length;i++){let n=nodes[i];let body=clean(n.innerText||n.textContent);if(!body)continue;let raw=((n.getAttribute('data-message-author-role')||n.getAttribute('data-role')||n.getAttribute('data-testid')||n.className||'')+'').toLowerCase();let role=/human|user|prompt/.test(raw)?'user':/assistant|model|bot|response|claude|gpt/.test(raw)?'assistant':'unknown';messages.push({role,content:body,id:n.getAttribute('data-message-id')||String(i)})}}
  if(!messages.length){let content=clean((document.querySelector('main')||document.body).innerText);if(content.length>2500000)content=content.slice(0,2500000)+'\n[DOM text truncated by capture script]';messages=[{role:'document',content,id:'page'}]}
  let id=(location.origin+location.pathname+location.search).slice(0,1000);
  return {provider:provider(),id,url:location.href,title:document.title,messages,capture_method:nodes.length?'message-elements':'page-text-fallback',captured:new Date().toISOString()};
 }
 const btn=document.createElement('button');btn.textContent='SAVE CHAT';btn.id='lhf-controls';Object.assign(btn.style,{position:'fixed',bottom:'14px',right:'12px',zIndex:'2147483647',padding:'13px 17px',background:'#00688b',color:'#fff',font:'bold 16px Arial',border:'3px solid #80ff65',borderRadius:'12px',boxShadow:'0 0 15px #000'});document.body.appendChild(btn);
 let lastCapture=null;
 function note(msg){btn.textContent=msg;setTimeout(()=>btn.textContent='SAVE CHAT',4200)}
 function saveFile(data){try{const json=JSON.stringify(data,null,2);const blob=new Blob([json],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='history-'+data.provider+'-'+Date.now()+'.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),6000);note('JSON DOWNLOAD SENT')}catch(err){note('FILE DOWNLOAD FAILED');alert('Could not save JSON: '+err.message)}}
 function send(data,token){let url='http://127.0.0.1:8894/api/capture',body=JSON.stringify(data);
  function successful(txt){try{let x=JSON.parse(txt);if(x.error)throw Error(x.error);note('SAVED '+x.messages_seen+' MSGS')}catch(e){note('SAVE FAILED');saveFile(data);alert('Import the JSON fallback via the local GUI. '+e.message)}}
  function failed(e){note('LOCAL CONNECT FAILED');saveFile(data);alert('1DM could not reach Termux. A JSON fallback download was attempted. You can import it in the GUI. '+String(e?.status||e?.error||''))}
  if(typeof GM_xmlhttpRequest==='function'){
   try{GM_xmlhttpRequest({method:'POST',url,headers:{'Content-Type':'application/json','X-History-Token':token},data:body,timeout:20000,onload:r=>r.status>=200&&r.status<300?successful(r.responseText):failed(r),onerror:failed,ontimeout:failed});return}catch(e){}
  }
  fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-History-Token':token},body}).then(async r=>{if(!r.ok)throw Error('HTTP '+r.status);successful(await r.text())}).catch(failed);
 }
 btn.addEventListener('click',()=>{
  const data=collect();lastCapture=data;
  const ok=confirm('Found '+data.messages.length+' message block(s) on '+data.provider+'\nMethod: '+data.capture_method+'\n\nOK = send to local Termux (requires token); Cancel = download capture JSON only.');
  if(!ok)return saveFile(data);
  let stored='';try{stored=typeof GM_getValue==='function'?GM_getValue('historyToken',''):''}catch{}
  let token=stored||prompt('Paste the History Forge token printed by Termux. It is never sent to the website.','');
  if(!token){note('TOKEN REQUIRED');return saveFile(data)}
  if(!stored&&typeof GM_setValue==='function'){try{GM_setValue('historyToken',token)}catch{}}
  send(data,String(token).trim());
 });
})();
