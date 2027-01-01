/* The teacher's voice: each sentence is an MP3 from our own service (free, no AI service), so it sounds on every computer.
   The browser's own speech was silent on some, without an error (user report 2026-12-31).
   The playhead waits for the sentence, so a sentence is never cut (Blender does the same). */
(function(root,factory){
  const api=factory(root);
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Voice=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(root){
  const LOAD=8000;                               // the service may just be starting
  const files=new Map();                         // sentence -> address of its sound
  let on=true,base='',player=null,now=null,said=null,limit=0;
  try{on=root.localStorage?.getItem('cadpipe-voice')!=='off'}catch(e){}
  const AGAIN=[1000,3000];                       // the service is busy with a model: ask again after so long
  const load=(text,waits)=>root.fetch(base+'/say?text='+encodeURIComponent(text)).then(r=>{if(!r.ok)throw new Error(r.status);return r.blob()})
    .catch(e=>{if(!waits.length)throw e;return new Promise(r=>setTimeout(r,waits[0])).then(()=>load(text,waits.slice(1)))});
  function file(text){
    if(!files.has(text)){const f=load(text,AGAIN).then(b=>root.URL.createObjectURL(b));
      files.set(text,f);f.catch(()=>files.delete(text))}
    return files.get(text)}
  const busy=()=>!!now&&Date.now()<limit;
  function stop(){said=null;if(now){now=null;player?.pause()}}
  // Says one sentence once; the same key again does nothing. False: the last sentence is still being said.
  function say(key,text){
    if(key===said)return true;
    if(busy())return false;
    said=key;if(!on||!text||!base)return true;
    const me=now={};limit=Date.now()+LOAD;
    file(text).then(src=>{if(now!==me)return;
      player=player||new root.Audio();player.onended=player.onerror=()=>{if(now===me)now=null};
      player.src=src;limit=Date.now()+(text.split(/\s+/).length/1.4+4)*1000;return player.play()})
      .catch(e=>{if(now!==me)return;now=null;
        // a browser plays no sound before the first click on the page: the sentence is said then
        if(e?.name==='NotAllowedError')root.document?.addEventListener('pointerdown',()=>{if(said===key)said=null},{once:true})});
    return true}
  // Gets the next sentences early, so that they begin at once.
  function ready(texts){if(on&&base)for(const t of texts)if(t)file(t).catch(()=>{})}
  function toggle(){on=!on;said=null;if(!on)stop();try{root.localStorage?.setItem('cadpipe-voice',on?'on':'off')}catch(e){}return on}
  return {again:AGAIN,from:url=>{base=url},say,ready,stop,busy,toggle,isOn:()=>on}
});
