// Offline browser logic check. The real HTML IDs back a minimal in-memory DOM.
// No live Google account, outbound service, or running model is needed.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
class Elem{
  constructor(t){this.tag=t;this.hidden=false;this.value='';this.textContent='';this.attributes={};this.children=[];this.style={};this.classList={add(){},toggle(){},remove(){}};this.dataset={};this.nodes={}}
  append(...n){this.children.push(...n)}
  replaceChildren(...n){this.children=n}
  setAttribute(k,v){this.attributes[k]=v}
  addEventListener(){}
  add(opt){this.append(opt)}
  querySelector(k){return this.nodes[k]??=new Elem(k)}
  showModal(){this.open=true}
  close(){this.open=false}
  focus(){}
}
const nodes={};
for(const m of fs.readFileSync('web/index.html','utf8').matchAll(/ id="([^"]+)"/g))nodes[m[1]]=new Elem(m[1]);
const document={getElementById:id=>nodes[id],createElement:t=>new Elem(t),createElementNS:(n,t)=>new Elem(t),createTextNode:x=>x,
  addEventListener(){},querySelector:t=>new Elem(t),querySelectorAll:()=>[]};
const sandbox={document,location:{origin:'http://localhost:17865'},window:{addEventListener(){}},crypto,console,structuredClone,
  TextDecoderStream,AbortSignal,AbortController,URL,Option:class{constructor(name,value){this.name=name;this.value=value}},
  requestAnimationFrame:f=>f(),setTimeout:()=>0,clearTimeout(){},matchMedia:()=>({matches:false}),assert};
const source=fs.readFileSync('web/app.js','utf8').replace(/prepare\(\);\s*$/,'');
const checks=`
(async()=>{
  state={settings:{memory:"Remember",language:"Auto",model:small},chats:{},projects:[],version:1};
  status={online:true,models:[small],bridge:true};
  user={displayName:'Owner'};
  let saves=0;store={save:async()=>saves++};
  post=async(path,data)=>{assert.equal(path,'chat');return new Response('{"text":"Hi!"}\\n{"done":true,"result":{}}\\n')};
  reset();$('prompt').value='Test message';await send();await saving;
  assert.equal(chat.turns[1].text,'Hi!');assert.equal(Object.keys(state.chats).length,1);assert.equal(saves,1);
  reset(true);$('prompt').value='Temporary prompt';await send();
  assert.equal(chat.turns.length,2);assert.equal(saves,1);
  assert.ok(!JSON.stringify(state).includes('Temporary prompt'));
  post=async()=>{throw Error('Test offline')};$('prompt').value='Restore draft';await send();assert.equal($('prompt').value,'Restore draft');
  assert.equal(running,null);
  console.log('UI logic OK: chat, stream completion, sync, temporary chat, failed request and draft restoration');
})()`;
Object.assign(sandbox,{Response,DOMException});
vm.runInNewContext(source+'\n'+checks,sandbox).catch(e=>{console.error(e);process.exitCode=1});
