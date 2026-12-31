// A model is worked out on the server for up to 20 minutes, and the network may drop in that time (Wi-Fi, a laptop
// that sleeps). The server goes on; the page asks for the same job again until it has the answer.
(root=>{
const SILENT=70000;             // the server sends a sign of life every 20 s
const LOST=Symbol('connection lost');
const nap=ms=>new Promise(r=>setTimeout(r,ms));

async function answer(url,init){
  const c=new AbortController();let t=null;
  const listen=()=>{clearTimeout(t);t=setTimeout(()=>c.abort(),SILENT)};
  try{
    if(!init)listen();          // a big file may take long to send
    const r=await fetch(url,{...init,signal:c.signal});
    if(r.status===404&&!init)return{unknown:true};
    if([429,500,502,503].includes(r.status))return LOST;
    listen();
    const reader=r.body.getReader(),words=new TextDecoder();let text='';
    for(;;){const{done,value}=await reader.read();if(done)break;listen();text+=words.decode(value,{stream:true})}
    let out;try{out=JSON.parse(text+words.decode())}catch{return LOST}
    return{ok:r.ok,status:r.status,out};
  }catch{return LOST}finally{clearTimeout(t)}
}

// {ok,status,out}, or null when the server cannot be reached. lost(true) while the page tries to get back.
async function work(url,name,body,{lost=()=>{},pause=5000}={}){
  const job=url+'/blend?job='+crypto.randomUUID();
  const send=()=>answer(job+'&name='+encodeURIComponent(name),{method:'POST',headers:{'Content-Type':'application/octet-stream'},body});
  let r=await send(),misses=0,unknown=0,sent=1;
  while(r===LOST||r.unknown){
    if(r===LOST){if(++misses>120)return null;unknown=0}          // about ten minutes
    lost(true);await nap(pause);
    // More than one server may run: only when it is unknown several times is it gone, and the file is sent again.
    if(r.unknown&&++unknown>5){if(++sent>3)return null;unknown=0;lost(false);r=await send();continue}
    r=await answer(job);
  }
  lost(false);return r;
}
// A short question, asked again when the server was just starting; null when it cannot be reached.
async function ask(url,body,tries=5,pause=4000){
  for(let n=0;n<tries;n++){if(n)await nap(pause);const r=await answer(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(r!==LOST)return r}
  return null;
}
root.EXCUpload={work,ask};
})(typeof window==='undefined'?globalThis:window);
if(typeof module!=='undefined')module.exports=globalThis.EXCUpload;
