'use strict';
const $=id=>document.getElementById(id);
const here='http://localhost:17865';
const local=location.origin===here;
const config={"apiKey":"AIzaSyD9J3vzhXQAwEfFH7lqfS4UKFYYrdKbxIM","projectId":"nila-desktop","authDomain":"nila-desktop.firebaseapp.com","appId":"1:438627551335:web:b8e8c3547b4fc4dc592cc2","databaseURL":"https://nila-desktop-default-rtdb.asia-southeast1.firebasedatabase.app"};
const sdkRoot='https://www.gstatic.com/firebasejs/12.6.0/';
const modes={General:'Ask Nila anything…',Code:'Describe your code or paste a snippet…',Study:'What would you like to learn?',Write:'What are we writing today?',Plan:'Tell me your goal…',image:'Describe an image for ComfyUI…'};
const small='qwen3:1.7b',vision='qwen3-vl:2b';
let authSDK,app,auth,account,store,state,revision,user,chat,id,project='',temp=false,web=false,files=[],reading=0;
let status={online:false,models:[],bridge:false}, running=null, dirty=0, saving=null, syncError='', timer;
let voice=null,activeTimer,sourceFiles=new Map(), images=new Map(), generation=0;
const uid=(len=12)=>Array.from(crypto.getRandomValues(new Uint8Array(len)),v=>v.toString(16).padStart(2,'0')).join('');
const now=()=>Date.now()/1000;
const el=(tag,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;return x};
function icon(name){
  const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg'),u=document.createElementNS(ns,'use');
  u.setAttribute('href','#'+name);s.setAttribute('aria-hidden','true');s.append(u);return s;
}
function act(title,fn,style='',graphic=''){
  const b=el('button',null,style);b.type='button';
  if(graphic)b.append(icon(graphic));
  if(!style.includes('icon'))b.append(el('span',title));
  b.title=title;b.setAttribute('aria-label',title);b.onclick=fn;return b;
}
function message(x){return x?.message||'Check your connection and try again.'}
function toast(t,ms=5000){
  clearTimeout(timer);$('toast').textContent=t;$('toast').hidden=false;
  timer=setTimeout(()=>$('toast').hidden=true,ms);
}
function dialog(title,...items){
  $('heading').textContent=title;$('body').replaceChildren(...items);
  if(!$('dialog').open)$('dialog').showModal();
}
const closeDialog=()=>$('dialog').close();
$('dismiss').onclick=closeDialog;
function formLabel(text,field){const l=el('label',text);l.append(field);return l}
function option(value,text){return new Option(text,value)}
function choice(values,current){
  const x=el('select');for(const [key,name] of values)x.add(option(key,name));x.value=current;return x;
}
function resource(text,url){
  const a=el('a',text);a.target='_blank';a.rel='noopener noreferrer';a.href=url;return a;
}
function download(text,filename,type='text/plain;charset=utf-8'){
  const a=el('a');a.download=filename;a.href=URL.createObjectURL(new Blob([text],{type}));a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
function exportChat(convo){
  const parts=['# '+convo.title];
  for(const t of convo.turns){
    parts.push('## '+(t.role==='user'?'You':'Nila'),t.text);
    if(t.refs)for(const ref of t.refs)parts.push(ref.title+' '+ref.url);
  }
  if(convo.note)parts.push('## Canvas',convo.note);
  download(parts.join('\n\n'),'Nila-chat.md');
}
function copy(text){
  navigator.clipboard.writeText(text).then(()=>toast('Copied',1600)).catch(()=>toast('Select the text to copy it.'));
}
async function post(path,data={},signal){
  if(!user)throw Error('Please sign in first.');
  const token=await user.getIdToken();
  let r;
  try{
    r=await fetch(here+'/api/'+path,{method:'POST',cache:'no-store',referrerPolicy:'strict-origin-when-cross-origin',
      credentials:'omit',redirect:'error',signal,
      headers:{'Authorization':'Bearer '+token,'Content-Type':'application/json','X-Nila-Web':'1'},body:JSON.stringify(data)});
  }catch(e){
    if(e.name==='AbortError')throw e;
    throw Error('Nila Web cannot reach the laptop. Start the local helper, or open localhost:17865 on your laptop.');
  }
  if(!r.ok){
    const obj=await r.json().catch(()=>({}));
    throw Error(obj.error||'Request failed. Sign in again.');
  }
  return r;
}
const api=async(...args)=>(await post(...args)).json();

async function prepare(){
  $('signin').disabled=true;$('help').hidden=true;$('authNote').textContent='Preparing Google sign-in…';
  try{
    if(!window.isSecureContext)throw Error('Use the secure website or open http://localhost:17865.');
    const [core,lib]=await Promise.all([import(sdkRoot+'firebase-app.js'),import(sdkRoot+'firebase-auth.js')]);
    authSDK=lib;
    app=core.getApps().length?core.getApp():core.initializeApp(config);
    auth=authSDK.getAuth(app);
    await authSDK.setPersistence(auth,authSDK.inMemoryPersistence);
    $('signin').disabled=false;$('authNote').textContent='';
  }catch(e){
    $('authNote').textContent='Google sign-in needs internet. Check your connection and try again.';
    $('help').hidden=false;
  }
}
$('retry').onclick=prepare;
$('signin').onclick=async()=>{
  $('signin').disabled=true;$('authNote').textContent='Choose your Google account…';
  try{
    const provider=new authSDK.GoogleAuthProvider();
    provider.setCustomParameters({prompt:'select_account'});
    account=await authSDK.signInWithPopup(auth,provider);
    user=account.user;
    $('authNote').textContent='Opening your private workspace…';
    if(local){
      store={
        async load(){const r=await api('load');revision=r.revision;return r.data},
        async save(data){const r=await api('save',{data,revision});revision=r.revision},
        close(){}
      };
    }else{
      const db=await import(sdkRoot+'firebase-database.js');
      store=await NilaVault.connect(db,app,user.uid);
    }
    state=await store.load();
    const nick=(user.displayName||'friend').trim().split(/\s+/)[0].slice(0,22);
    $('profileName').textContent=nick;document.querySelector('.avatar').textContent=nick.slice(0,2).toUpperCase();
    $('welcome').hidden=true;$('app').hidden=false;paintNila();
    reset();$('language').value=state.settings.language||'Auto';
    if(local)refresh();
    else{ $('model').querySelector('span').textContent='Connect laptop'; }
    $('prompt').focus();
  }catch(e){
    const reason=e.code||message(e);
    $('authNote').textContent=/popup-blocked/.test(reason)?'Allow Google pop-ups in this browser and retry.':
       /popup-closed|cancelled-popup/.test(reason)?'Sign-in cancelled.':
       /denied|permission|verified Google|owner/i.test(reason)?'Access denied. Only the verified Google owner can open Nila.':
       /unauthorized-domain/.test(reason)?'This website is not yet approved for Google login. Use the laptop URL.':
       'Could not open Nila. '+String(reason).slice(0,185);
    if(user)await authSDK.signOut(auth).catch(()=>{});
    store?.close();user=null;account=null;store=null;
    $('signin').disabled=false;
  }
};

function changed(){
  dirty++;syncError='';$('sync').textContent='Saving…';
  if(!saving)saving=Promise.resolve().then(flush);
  return saving;
}
async function flush(){
  try{
    while(dirty){
      const v=dirty;
      await store.save(structuredClone(state));
      if(v===dirty)dirty=0;
    }
    $('sync').textContent='Synced';
  }catch(e){
    syncError=message(e);$('sync').textContent='Unsynced · retry';
    toast(syncError+' Use Sync before closing this tab.',11000);
  }finally{saving=null}
}
function syncPanel(){
  const problem=el('p',syncError||'Your saved chats share the same encrypted Firebase backup as Nila Desktop.');
  const exportBtn=act('Export unsaved chats as JSON',()=>{
    if(confirm('Export an unencrypted copy of your chats and preferences to this device?'))download(JSON.stringify(state,null,2),'Nila-backup.json','application/json');
  });
  const syncNow=act(dirty?'Retry backup':'Reload synced history',async()=>{
    if(running||saving)return;
    if(dirty){await changed();if(dirty){problem.textContent=syncError;return}}
    try{state=await store.load();project='';reset();closeDialog();toast('History synced.')}
    catch(e){problem.textContent=message(e)}
  },'primary');
  const discard=act('Reload Firebase copy',async()=>{
    if(saving||running||!confirm('Discard unsynced browser changes and reload the saved Firebase copy?'))return;
    try{state=await store.load();dirty=0;syncError='';$('sync').textContent='Synced';project='';reset();closeDialog()}
    catch(e){problem.textContent=message(e)}
  },'danger');
  dialog('Chat backup',problem,syncNow,exportBtn,...(dirty?[discard]:[]));
}
$('sync').onclick=syncPanel;
window.addEventListener('beforeunload',e=>{if(dirty||running){e.preventDefault();e.returnValue=''}});
$('logout').onclick=async()=>{
  if(saving)await saving;
  if(dirty&&!confirm('You have unsaved changes. Sign out and discard them?'))return;
  if(running)cancel();
  if(voice)endRecording(true);
  speechStop();dirty=0;
  if(local||status.bridge)api('logout').catch(()=>{});
  store?.close();await authSDK.signOut(auth).catch(()=>{});
  location.replace(location.pathname);
};

function ready(){
  if(running||reading||voice){toast('Finish the current action first.');return false}
  return true;
}
function hideSidebar(){if(matchMedia('(max-width:900px)').matches)$('app').classList.remove('drawer')}
function toggleSide(){
  const smallScreen=matchMedia('(max-width:900px)').matches;
  $('app').classList.toggle(smallScreen?'drawer':'narrow');
}
$('collapse').onclick=$('expand').onclick=toggleSide;$('shade').onclick=hideSidebar;
function chatTitle(t){return t.trim().replace(/\s+/g,' ').slice(0,62)||'New chat'}
function reset(isTemp=false){
  if(!ready())return;
  generation++;
  if(temp){for(const t of chat.turns){sourceFiles.delete(t.id);if(t.picture)images.delete(t.picture)}}
  id=null;temp=isTemp;web=false;files=[];
  chat={title:'New chat',project:project||null,turns:[],note:'',time:now()};
  $('prompt').value='';resize();setMode('General');setWeb(false);speechStop();
  $('temp').setAttribute('aria-pressed',String(temp));
  hideSidebar();render();$('prompt').focus();
}
function retain(){
  chat.time=now();
  if(temp)return;
  if(!id){
    id=uid();if(chat.title==='New chat')chat.title=chatTitle(chat.turns[0]?.text||chat.note);
    state.chats[id]=chat;
  }
  recent();changed();
}
function openChat(key){
  if(!ready()||!state.chats[key])return;
  reset();id=key;chat=state.chats[key];render();hideSidebar();
}
function recent(){
  const q=$('query').value.trim().toLowerCase();
  $('projects').replaceChildren(option('','All chats'),...state.projects.map(v=>option(v,v)));
  $('projects').value=project;
  const nav=$('recent');nav.replaceChildren();let group='';
  const pairs=Object.entries(state.chats).sort((a,b)=>(+!!b[1].pin)-(+!!a[1].pin)||b[1].time-a[1].time);
  for(const [key,c] of pairs){
    if(project&&c.project!==project)continue;
    if(q&&![c.title,c.note,...c.turns.map(t=>t.text)].some(t=>(t||'').toLowerCase().includes(q)))continue;
    const category=c.pin?'Pinned':'Recent';
    if(group!==category){nav.append(el('h3',category));group=category}
    const row=el('div',null,'thread'+(key===id?' current':''));
    row.append(act(c.title,()=>openChat(key),'title','bubble'),act('Chat actions',()=>options(key),'icon','more'));nav.append(row);
  }
  if(!group)nav.append(el('h3','Recent'),el('p',q?'No matches':'No saved chats yet','quiet'));
}
$('query').oninput=recent;
$('projects').onchange=()=>{if(ready()){project=$('projects').value;reset()}else $('projects').value=project};
$('projectAdd').onclick=()=>{
  if(!ready())return;
  const name=el('input');name.placeholder='Project name';name.maxLength=45;
  dialog('New project',name,act('Create project',()=>{
    const v=name.value.trim();
    if(!v||state.projects.includes(v)||v==='All chats'){name.setCustomValidity('Choose a new project name.');name.reportValidity();return}
    state.projects.push(v);project=v;changed();closeDialog();reset();
  },'primary'));
  name.oninput=()=>name.setCustomValidity('');name.focus();
};
$('new').onclick=()=>reset();
$('temp').onclick=()=>reset(!temp);

function options(key=id){
  if(!ready())return;
  const c=state.chats[key]||chat,actions=[];
  if(key){
    const title=el('input');title.value=c.title;title.maxLength=90;
    const pr=choice([['','No project'],...state.projects.map(p=>[p,p])],c.project||'');
    actions.push(formLabel('Title',title),formLabel('Project',pr),act('Save changes',()=>{
      c.title=title.value.trim()||c.title;c.project=pr.value||null;recent();changed();closeDialog();
    },'primary'),act(c.pin?'Unpin chat':'Pin chat',()=>{c.pin=!c.pin;recent();changed();closeDialog()}));
  }
  actions.push(act('Export Markdown',()=>exportChat(c)));
  if(c===chat)actions.push(act('Print or save PDF',()=>{closeDialog();window.print()}));
  if(key)actions.push(act('Delete chat',()=>{
    if(!confirm('Delete this chat from your synced history?'))return;
    delete state.chats[key];if(key===id)reset();recent();changed();closeDialog();
  },'danger'));
  dialog('Chat options',...actions);
}
$('options').onclick=()=>options();

function settings(){
  const memory=el('textarea');memory.rows=4;memory.maxLength=1200;
  memory.value=state.settings.memory||'';memory.placeholder='Explain networking in simple Tanglish with CCNA examples.';
  const think=el('input');think.type='checkbox';think.checked=!!state.settings.think;
  const fast=el('input');fast.type='checkbox';fast.checked=state.settings.fast!==false&&!think.checked;
  fast.onchange=()=>{if(fast.checked)think.checked=false};
  think.onchange=()=>{if(think.checked)fast.checked=false};
  const speed=el('label',null,'row');speed.append(fast,el('span','Fast chat · short replies with recent messages, model in RAM for up to 10 minutes'));
  const label=el('div',null,'row');label.append(think,el('span','Allow extra thinking on supported models'));
  const save=act('Save preferences',()=>{
    Object.assign(state.settings,{memory:memory.value.trim(),think:think.checked,fast:fast.checked});changed();closeDialog();
  },'primary');
  dialog('Settings & memory',el('p',user.email,'quiet'),formLabel('What should Nila remember?',memory),speed,label,
    el('p','Your preferences and chat text sync to Firebase. Temporary chats skip memory and history. Files stay on this laptop.','quiet'),save,act('Chat backup',syncPanel));
}
$('settingsBtn').onclick=settings;
function canvasNote(text){
  const note=el('textarea');note.rows=10;note.value=text??chat.note??'';note.placeholder='Write or edit a note for this chat…';
  dialog('Writing canvas',note,act('Save to this chat',()=>{chat.note=note.value;retain();closeDialog()},'primary'),
    act('Use as prompt',()=>{if(note.value.length>8000){note.setCustomValidity('Shorten the note to 8,000 characters.');note.reportValidity();return}
      $('prompt').value=note.value;resize();closeDialog();$('prompt').focus()}),act('Download .txt',()=>download(note.value,'Nila-note.txt')));
}
$('canvasBtn').onclick=()=>canvasNote();

function resize(){
  const prompt=$('prompt');prompt.style.height='auto';prompt.style.height=Math.min(160,prompt.scrollHeight+1)+'px';
}
$('prompt').oninput=resize;
function setMode(mode){
  $('mode').value=mode;$('prompt').placeholder=modes[mode];
  $('webBtn').disabled=$('attach').disabled=mode==='image';
  if(mode==='image'){setWeb(false);toast('Image creation needs a local ComfyUI server and an SD 1.5 checkpoint.',6500)}
  $('prompt').focus();
}
function setWeb(value){web=value;$('webBtn').setAttribute('aria-pressed',String(value))}
$('webBtn').onclick=()=>{setWeb(!web);if(web)toast('Your next question will go to external search providers. File contents stay local.',7800)};
$('mode').onchange=()=>setMode($('mode').value);
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>setMode(b.dataset.mode));
$('language').onchange=()=>{state.settings.language=$('language').value;changed()};
$('summary').onclick=()=>{setMode('General');$('prompt').value='Summarize this document and list the key points.';resize();$('picker').click()};

async function refresh(){
  try{status={...(await api('models',{},AbortSignal.timeout(7000))),bridge:true}}
  catch{status={online:false,models:[],bridge:false}}
  if(status.models.length&&!status.models.includes(state.settings.model)){
    state.settings.model=status.models.includes(small)?small:status.models[0];
  }
  $('model').querySelector('span').textContent=!status.bridge?'Connect laptop':!status.online?'Set up Ollama':status.models.length?state.settings.model:'Get a model';
  return status;
}
function tools(){
  const desc=el('p',!status.bridge?'Start Nila Web on your Kali laptop to run models and open files. Your synced chats are still available.':
    !status.online?'Ollama is offline. Start it on this laptop, then refresh.':status.models.length?'Ollama is connected to this laptop.':'Download a local model to start chatting.');
  const parts=[desc];
  if(!status.bridge){
    parts.push(el('p','Run this command in your Kali terminal from the folder containing the launcher.','quiet'),el('code','python3 Nila-Web.pyz'),
      resource('Open the laptop version',here),el('p','If prompted, allow this website to connect to your local network. The helper only listens on this laptop.','quiet'));
  }else if(!status.online){
    if(status.installed)parts.push(el('code','ollama serve'));
    else parts.push(resource('Install Ollama for Linux','https://ollama.com/download/linux'));
  }
  if(status.models.length){
    const pick=choice(status.models.map(v=>[v,v]),state.settings.model);
    pick.onchange=()=>{state.settings.model=pick.value;$('model').querySelector('span').textContent=pick.value;changed()};
    parts.push(formLabel('Active model',pick));
  }
  const refreshBtn=act(status.bridge?'Refresh models':'Connect to laptop',async()=>{refreshBtn.disabled=true;await refresh();if($('dialog').open)tools()},'primary');
  parts.push(refreshBtn);
  if(status.online){
    for(const [model,label] of [[small,'Chat · qwen3:1.7b · 1.4 GB'],[vision,'Photos · qwen3-vl:2b']]){
      if(!status.models.includes(model))parts.push(act('Download '+label,()=>pull(model)));
    }
  }
  parts.push(el('p','Images use local ComfyUI. Dictation needs local Whisper and FFmpeg. Web search uses the optional ddgs package.','quiet'),
    resource('Setup instructions','https://github.com/Sharu-Sk-HexSec/nila-desktop/blob/main/WEB.md'));
  dialog('Models & tools',...parts);
}
$('tools').onclick=$('model').onclick=async()=>{if(!running){await refresh();tools()}else toast('Finish or stop the current request first.')};

function inlineText(target,text){
  let at=0;
  for(const m of text.matchAll(/(\*\*[^*]+\*\*|\x60[^\x60]+\x60)/g)){
    target.append(document.createTextNode(text.slice(at,m.index)));
    const bold=m[0].startsWith('**');target.append(el(bold?'strong':'code',m[0].slice(bold?2:1,bold?-2:-1)));at=m.index+m[0].length;
  }
  target.append(document.createTextNode(text.slice(at)));
}
function markdown(t){
  const root=el('div',null,'text');
  const fence=String.fromCharCode(96).repeat(3);
  t.split(fence).forEach((chunk,j)=>{
    if(j%2){
      const code=chunk.replace(/^[a-zA-Z0-9_+#.-]*\n/,'');
      const pre=el('pre');pre.append(act('Copy code',()=>copy(code)),el('code',code));root.append(pre);
      return;
    }
    for(const ln of chunk.trim().split('\n')){
      const header=/^#{1,6} /.test(ln);
      const line=el(header?'h3':'div');
      inlineText(line,ln.replace(/^#{1,6} /,'').replace(/^[-*] /,'• ')||' ');
      root.append(line);
    }
  });return root;
}
function speechStop(){window.speechSynthesis?.cancel()}
function speak(t){
  const service=window.speechSynthesis;
  if(!service)return toast('Speech is unavailable in this browser.');
  if(service.speaking){speechStop();return}
  const lang=/[\u0b80-\u0bff]/.test(t)?'ta':'en';
  const voice=service.getVoices().find(v=>v.localService&&v.lang.startsWith(lang));
  if(!voice)return toast('Install a local speech voice for this language to read aloud.');
  const text=new SpeechSynthesisUtterance(t);text.voice=voice;service.speak(text);
}
async function showImage(target,key){
  target.textContent='Opening the image on this laptop…';
  try{
    let encoded=images.get(key);
    if(!encoded)encoded=(await api('picture',{id:key})).image;
    if(!encoded)throw Error();
    const img=el('img');img.alt='Image created in ComfyUI';img.src='data:image/png;base64,'+encoded;
    const link=el('a','Save PNG');link.href=img.src;link.download='Nila.png';target.replaceChildren(img,link);
  }catch{target.textContent='This image is available on the laptop that created it.'}
}
function editBranch(n,retry=false){
  if(!ready())return;
  const prev=chat, turn=chat.turns[n];
  chat={...structuredClone(prev),title:prev.title.slice(0,48)+' · branch',turns:structuredClone(prev.turns.slice(0,n)),time:now(),pin:false};
  id=null;files=sourceFiles.get(turn?.id)?.slice()||[];generation++;setWeb(false);
  $('prompt').value=turn?.role==='user'?turn.text:'';
  setMode(turn?.mode||'General');render();resize();
  if(turn?.names?.length&&!files.length)return toast('Reattach the original files before sending.');
  if(retry)send();
}
function turnNode(t,i){
  const item=el('article',null,'turn '+t.role),mine=t.role==='user',actions=el('div',null,'actions');
  if(t.names?.length)item.append(el('p',t.names.join(' · '),'quiet'));
  if(t.picture){
    const picture=el('div',null,'text');item.append(picture);showImage(picture,t.picture);
  }
  if(t.text)item.append(mine?el('div',t.text,'text'):markdown(t.text));
  for(const [i,ref] of (t.refs||[]).entries()){
    if(typeof ref.url==='string'&&ref.url.startsWith('https://')){
      const block=el('div',null,'quiet');block.append(resource((i+1)+'. '+ref.title,ref.url));item.append(block);
    }
  }
  if(!mine)actions.append(icon('logo'),el('span',t.model||'Nila'));
  if(t.text)actions.append(act('Copy',()=>copy(t.text),'icon','copy'));
  if(mine)actions.append(act('Edit in a new branch',()=>editBranch(i),'icon','edit'));
  if(!mine&&t.text){
    actions.append(act('Read aloud or stop',()=>speak(t.text),'icon','speech'));
    actions.append(act('Open in canvas',()=>canvasNote(t.text),'icon','note'));
  }
  if(!mine&&i===chat.turns.length-1&&chat.turns[i-1]?.role==='user')actions.append(act('Regenerate in a new branch',()=>editBranch(i-1,true),'icon','again'));
  item.append(actions);return item;
}
function bottom(){const feed=$('feed');feed.scrollTop=feed.scrollHeight}
function render(){
  $('desk').classList.toggle('empty',!chat.turns.length);
  $('greeting').querySelector('h1').textContent=temp?'Temporary chat':'Vanakkam, '+$('profileName').textContent;
  $('greeting').querySelector('p').textContent=temp?'No saved history or memory in this chat.':project||'What would you like to work on?';
  $('feed').replaceChildren(...chat.turns.map(turnNode));
  $('language').value=state.settings.language||'Auto';
  recent();chips();requestAnimationFrame(bottom);
}
function chips(){
  $('attachments').replaceChildren(...files.map((file,n)=>act(file.name+' ×',()=>{files.splice(n,1);chips()})));
}
function fileString(f){
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=()=>reject(Error('Could not open this file.'));
    reader.readAsDataURL(f);
  });
}
async function attach(list){
  if(!ready()||!list.length)return;
  if($('mode').value==='image')return toast('Use Chat with a vision model to attach photos.');
  if(files.length+list.length>4)return toast('Attach up to four files per message.');
  if(!status.bridge){await refresh();if(!status.bridge)return tools()}
  reading++;
  try{
    for(const f of list){
      if(f.size>12*1024*1024)throw Error('Choose files up to 12 MB each.');
      toast('Opening '+f.name+'…');
      files.push(await api('file',{name:f.name,data:await fileString(f)}));chips();
    }
    toast('Nila uses excerpts from documents. Reattach files after signing out.');$('prompt').focus();
  }catch(e){toast(message(e))}
  finally{reading--}
}
$('attach').onclick=()=>$('picker').click();
$('picker').onchange=()=>{attach([...$('picker').files]);$('picker').value=''};
$('prompt').addEventListener('paste',e=>{if(e.clipboardData.files.length){e.preventDefault();attach([...e.clipboardData.files])}});
window.addEventListener('dragover',e=>e.preventDefault());
window.addEventListener('drop',e=>{e.preventDefault();if(state)attach([...e.dataTransfer.files])});
function endRecording(skip=false){
  if(voice){
    const v=voice;v.skip=skip;clearTimeout(activeTimer);
    if(v.rec.state!=='inactive')v.rec.stop();
    v.stream.getTracks().forEach(t=>t.stop());voice=null;
    $('micBtn').setAttribute('aria-pressed','false');
  }
}
$('micBtn').onclick=async()=>{
  if(voice)return endRecording();
  if(!ready())return;
  if(!status.bridge)await refresh();
  if(!status.dictation||!navigator.mediaDevices||!window.MediaRecorder)return tools();
  let stream;
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true});
    const rec=new MediaRecorder(stream),parts=[],holder={rec,stream,skip:false};
    voice=holder;
    rec.ondataavailable=e=>parts.push(e.data);
    rec.onstop=async()=>{
      if(holder.skip)return;
      reading++;toast('Transcribing locally…',30000);
      try{
        const audio=new Blob(parts,{type:rec.mimeType});
        const response=await api('dictate',{data:await fileString(audio),lang:$('language').value});
        $('prompt').value+=response.text;resize();$('prompt').focus();toast('Review the transcript before sending.');
      }catch(e){toast(message(e))}finally{reading--}
    };
    rec.start();$('micBtn').setAttribute('aria-pressed','true');toast('Recording locally. Click the mic again to finish.',90000);
    activeTimer=setTimeout(()=>endRecording(),90000);
  }catch{stream?.getTracks().forEach(t=>t.stop());voice=null;toast('Check your microphone permission.')}
};

function busy(job){
  running=job;
  $('sendBtn').replaceChildren(icon(job?'stop':'send'));
  $('sendBtn').setAttribute('aria-label',job?'Stop':'Send');$('sendBtn').title=job?'Stop':'Send';
  $('prompt').readOnly=!!job;
  for(const key of ['mode','language','micBtn','temp','picker','summary','projectAdd','projects','canvasBtn','new','options'])$(key).disabled=!!job;
  for(const k of ['webBtn','attach'])$(k).disabled=!!job||$('mode').value==='image';
}
async function stream(path,data,piece){
  const job={id:uid(),abort:new AbortController()};busy(job);
  try{
    const r=await post(path,{...data,id:job.id},job.abort.signal);
    const reader=r.body.pipeThrough(new TextDecoderStream()).getReader();
    let tail='';
    for(;;){
      const {done,value}=await reader.read();if(done)break;
      const lines=(tail+value).split('\n');tail=lines.pop();
      for(const line of lines){
        if(!line.trim())continue;
        const obj=JSON.parse(line);
        if(obj.error)throw Error(obj.error);
        if(obj.text)piece(obj.text);
        if(obj.done){
          if(obj.stopped)throw new DOMException('Stopped','AbortError');
          return obj.result;
        }
      }
    }
    throw Error('Connection interrupted. Try again.');
  }finally{if(running===job)busy(null)}
}
function cancel(){
  if(!running)return;
  const job=running;
  job.abort.abort();api('stop',{id:job.id}).catch(()=>{});
}
async function pull(model){
  if(!ready())return;
  const msg=el('p','Connecting to Ollama…');dialog('Download model',msg,act('Stop download',cancel));
  try{
    await stream('pull',{model},t=>msg.textContent=t);
    await refresh();
    if(status.models.includes(model)){state.settings.model=model;changed();$('model').querySelector('span').textContent=model}
    if($('dialog').open)tools();else toast('Model ready.');
  }catch(e){closeDialog();toast(e.name==='AbortError'?'Download stopped.':message(e))}
}

let starting=false;
async function send(){
  if(running)return cancel();
  if(starting||!ready())return;
  let text=$('prompt').value.trim();
  if(!text&&!files.length)return;
  if(!text)text='Explain these attachments.';
  if(text.length>8000)return toast('Limit your message to 8,000 characters.');
  const mode=$('mode').value,picture=mode==='image';
  if(picture&&files.length)return toast('Image creation accepts text only. Switch to Chat to analyze photos.');
  if(!status.bridge||(!picture&&!status.models.length)){
    starting=true;const v=generation;
    try{await refresh()}finally{starting=false}
    if(v!==generation)return;
    if(!status.bridge||(!picture&&!status.models.length))return tools();
  }
  const model=state.settings.model;
  const wasWeb=web;const source=files.slice();
  let attached=source.slice();
  if(!attached.length&&!picture){
    const earlier=chat.turns.slice().reverse().find(t=>t.names?.length);
    if(earlier)attached=sourceFiles.get(earlier.id)?.slice()||[];
  }
  const question={id:uid(9),text,mode,role:'user',names:source.map(f=>f.name)};
  const history=[...chat.turns.slice(-20),question].map(({role,text,picture})=>({role,text,picture}));
  const prefs={language:$('language').value,style:mode,memory:temp?'':state.settings.memory,think:!!state.settings.think,fast:state.settings.fast!==false,web:wasWeb};
  setWeb(false);files=[];chips();$('prompt').value='';resize();
  $('desk').classList.remove('empty');
  const partial=el('article',null,'turn'),live=el('div',picture?'Drawing with ComfyUI…':wasWeb?'Searching the web…':'Nila is working…','text');
  partial.append(live);$('feed').append(turnNode(question,-1),partial);bottom();
  let answer='',reply={},failure=null;
  try{
    reply=await stream(picture?'image':'chat',{model,turns:history,files:attached,prefs,temporary:temp},bit=>{
      const feed=$('feed'),follow=feed.scrollHeight-feed.scrollTop-feed.clientHeight<100;
      answer+=bit;live.textContent=answer;if(follow)bottom();
    });
  }catch(e){failure=e}
  if(answer.trim()||reply.picture||reply.image){
    if(source.length)sourceFiles.set(question.id,source);
    const response={role:'assistant',text:answer.trim(),model:picture?'ComfyUI · SD 1.5':reply.source||model};
    if(reply.refs)response.refs=reply.refs;
    if(reply.image){response.picture=uid(32);images.set(response.picture,reply.image)}
    if(reply.picture)response.picture=reply.picture;
    chat.turns.push(question,response);retain();
  }else{
    $('prompt').value=text;files=source;resize();
    if(!failure)failure=Error('The model returned no answer. Choose another model and retry.');
  }
  render();$('prompt').focus();
  if(failure)toast(failure.name==='AbortError'?'Stopped. A queued image may still finish in ComfyUI.':message(failure),9000);
}
$('composer').onsubmit=e=>{e.preventDefault();send()};
$('prompt').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();send()}};
document.addEventListener('keydown',e=>{
  if($('app').hidden||$('dialog').open)return;
  if(e.key==='Escape'){if(running)cancel();else if(voice)endRecording();else{hideSidebar();speechStop()}}
  if(!e.ctrlKey&&!e.metaKey)return;
  if(e.key.toLowerCase()==='k'){e.preventDefault();if(!document.querySelector('aside').offsetWidth)toggleSide();$('query').focus()}
  if(e.key.toLowerCase()==='b'){e.preventDefault();toggleSide()}
});
window.addEventListener('pagehide',()=>{if(voice)endRecording(true);speechStop()});
prepare();
