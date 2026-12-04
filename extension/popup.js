'use strict';
const $=id=>document.getElementById(id);
const base='http://127.0.0.1:8894';
chrome.storage.local.get(['historyToken'],d=>{$('token').value=d.historyToken||''});
function status(s){$('feedback').textContent=s}
function provider(host){if(/chatgpt|openai/.test(host))return'chatgpt';if(/claude/.test(host))return'claude';if(/gemini/.test(host))return'gemini';if(/grok|x\.com/.test(host))return'grok';if(/deepseek/.test(host))return'deepseek';if(/perplexity/.test(host))return'perplexity';if(/copilot/.test(host))return'copilot';if(/mistral/.test(host))return'mistral';if(/poe/.test(host))return'poe';return'browser'}
// Serialized to the page by chrome.scripting.executeScript. Reads only on user action.
function captureActive(){
 const clean=t=>String(t||'').replace(/\u200b/g,'').trim();
 let selectors=['[data-message-author-role]','[data-testid="user-message"], [data-testid="assistant-message"]','[data-role="user"], [data-role="assistant"]','[data-message-id]','.human-turn,.model-response','main article'];
 let nodes=[];
 for(const sel of selectors){let found=[...document.querySelectorAll(sel)];found=found.filter(n=>!found.some(x=>x!==n&&x.contains(n)));if(found.length>=2){nodes=found;break}}
 let messages=[];nodes.forEach((n,i)=>{let raw=String(n.getAttribute('data-message-author-role')||n.getAttribute('data-role')||n.getAttribute('data-testid')||n.className||'').toLowerCase();let role=/user|human|prompt/.test(raw)?'user':/assistant|model|response|claude|bot/.test(raw)?'assistant':'unknown';let content=clean(n.innerText||n.textContent);if(content)messages.push({id:n.getAttribute('data-message-id')||String(i),role,content})});
 if(!messages.length){let t=clean((document.querySelector('main')||document.body).innerText);messages=[{id:'page',role:'document',content:t.slice(0,2500000)}]}
 return {url:location.href,id:location.origin+location.pathname+location.search,title:document.title,messages,capture_method:nodes.length?'message-elements':'page-text-fallback'};
}
async function capture(){const tabs=await chrome.tabs.query({active:true,currentWindow:true});const tab=tabs[0];if(!tab||!/^https:\/\//.test(tab.url||''))throw Error('Open a supported HTTPS AI conversation tab first.');
 const host=new URL(tab.url).hostname;
 if(!/(chatgpt\.com|chat\.openai\.com|claude\.ai|gemini\.google\.com|grok\.com|x\.com|chat\.deepseek\.com|perplexity\.ai|copilot\.microsoft\.com|chat\.mistral\.ai|poe\.com)$/.test(host))throw Error('This tab is not an enabled AI chat provider.');
 const response=await chrome.scripting.executeScript({target:{tabId:tab.id},func:captureActive});return {...response[0].result,provider:provider(host)};
}
function download(data){const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const a=document.createElement('a');const url=URL.createObjectURL(blob);a.href=url;a.download='llm-history-'+Date.now()+'.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),10000)}
$('save').onclick=async()=>{status('Capturing the open tab…');try{const t=$('token').value.trim();if(!t)throw Error('Paste the token first.');const data=await capture();if(!data.messages.length)throw Error('No readable text was found');chrome.storage.local.set({historyToken:t});const r=await fetch(base+'/api/capture',{method:'POST',headers:{'Content-Type':'application/json','X-History-Token':t},body:JSON.stringify(data)});if(!r.ok)throw Error('Termux replied '+r.status+' '+await r.text());const res=await r.json();status('SAVED: '+res.messages_seen+' message blocks. Method: '+data.capture_method)}catch(e){status('FAILED: '+e.message+'\nUse DOWNLOAD JSON FALLBACK, then import it in the GUI.')}};
$('download').onclick=async()=>{try{const data=await capture();download(data);status('JSON export sent to browser downloads: '+data.messages.length+' blocks.')}catch(e){status(e.message)}};
$('open').onclick=()=>{chrome.tabs.create({url:base+'/#token='+encodeURIComponent($('token').value.trim())})};
