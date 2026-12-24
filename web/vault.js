/* Interoperability with desktop cryptography.fernet + zlib. The only keys are
   generated or retrieved after the owner's Firebase rule permits the request. */
'use strict';
(() => {
  function base64(bytes){
    let s='';
    for(let i=0;i<bytes.length;i+=8192) s+=String.fromCharCode(...bytes.subarray(i,i+8192));
    return btoa(s).replaceAll('+','-').replaceAll('/','_');
  }
  function decode(s){
    return Uint8Array.from(atob(s.replaceAll('-','+').replaceAll('_','/')),x=>x.charCodeAt(0));
  }
  async function transform(bytes,compress){
    const stream=compress?new CompressionStream('deflate'):new DecompressionStream('deflate');
    const reader=new Blob([bytes]).stream().pipeThrough(stream).getReader();
    const chunks=[];let length=0;
    try{
      while(true){
        const {value,done}=await reader.read();
        if(done)break;
        length+=value.length;
        if(length>32*1024*1024)throw Error('History is too large to open safely in the browser.');
        chunks.push(value);
      }
    }finally{await reader.cancel().catch(()=>{})}
    return new Uint8Array(await new Blob(chunks).arrayBuffer());
  }
  async function codec(text){
    const key=decode(text);
    if(key.length!==32)throw Error('Invalid vault key. Your original history is unchanged.');
    const sign=await crypto.subtle.importKey('raw',key.slice(0,16),{name:'HMAC',hash:'SHA-256'},false,['sign','verify']);
    const encrypt=await crypto.subtle.importKey('raw',key.slice(16),'AES-CBC',false,['encrypt','decrypt']);
    key.fill(0);
    return {
      async encode(state){
        const data=new TextEncoder().encode(JSON.stringify(state));
        if(data.length>32*1024*1024)throw Error('Export and shorten older chats before syncing.');
        const bytes=await transform(data,true),iv=crypto.getRandomValues(new Uint8Array(16));
        const cipher=new Uint8Array(await crypto.subtle.encrypt({name:'AES-CBC',iv},encrypt,bytes));
        const token=new Uint8Array(25+cipher.length+32);
        token[0]=128;
        new DataView(token.buffer).setBigUint64(1,BigInt(Math.floor(Date.now()/1000)),false);
        token.set(iv,9);token.set(cipher,25);
        token.set(new Uint8Array(await crypto.subtle.sign('HMAC',sign,token.subarray(0,-32))),token.length-32);
        return base64(token);
      },
      async decode(text){
        const t=decode(text);
        if(t.length<73||t[0]!==128||(t.length-57)%16||
           !await crypto.subtle.verify('HMAC',sign,t.subarray(-32),t.subarray(0,-32))){
          throw Error('Could not verify your saved history. No changes were made.');
        }
        const plain=await crypto.subtle.decrypt({name:'AES-CBC',iv:t.subarray(9,25)},encrypt,t.subarray(25,-32));
        const state=JSON.parse(new TextDecoder().decode(await transform(new Uint8Array(plain),false)));
        if(!state||state.version!==1||!state.chats||!state.settings||!Array.isArray(state.projects)){
          throw Error('Unsupported history format. Open your current desktop app.');
        }
        return state;
      }
    };
  }
  const fresh=()=>({version:1,projects:[],chats:{},settings:{language:'Auto',style:'General',model:'',memory:'',think:false}});
  async function connect(sdk,app,uid){
    const db=sdk.getDatabase(app);
    const root='vault/'+uid;
    const keyRef=sdk.ref(db,root+'/key'), history=sdk.ref(db,root+'/history');
    // The private parent read is checked by Firebase on the server. Never
    // infer ownership from an email supplied by this page or from the first visitor.
    const data=(await sdk.get(sdk.ref(db,root))).val()||{};
    let key=data.key;
    if(!key){
      if(data.history)throw Error('This profile is missing its original key. No data was changed.');
      const proposed=base64(crypto.getRandomValues(new Uint8Array(32)));
      const result=await sdk.runTransaction(keyRef,old=>old===null?proposed:undefined,{applyLocally:false});
      key=result.snapshot.val();
    }
    const box=await codec(key);
    let revision=null, latest=null, unsubscribe;
    await new Promise((resolve,reject)=>{
      unsubscribe=sdk.onValue(history,snap=>{latest=snap.val();resolve()},reject);
    });
    async function load(){
      const snapshot=await sdk.get(history);
      const value=snapshot.val();
      const decoded=value?await box.decode(value):fresh();
      revision=value;
      return decoded;
    }
    return {
      load, close(){unsubscribe?.()},
      async save(state){
        const blob=await box.encode(state);
        if(blob.length>7000000)throw Error('Backup too large. Export some chats and remove them before syncing.');
        const conflict=()=>Error('History changed elsewhere. Export your changes before reloading.');
        if(latest!==revision)throw conflict();
        const result=await sdk.runTransaction(history,old=>old===revision?blob:undefined,{applyLocally:false});
        if(!result.committed)throw conflict();
        revision=blob;
      }
    };
  }
  globalThis.NilaVault=Object.freeze({codec,connect});
})();
