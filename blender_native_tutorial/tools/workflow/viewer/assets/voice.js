/* The teacher's voice: the computer's own English voice, as in the Blender player (macOS `say`). No AI, no cost.
   The playhead waits for the sentence, so a sentence is never cut (Blender does the same). */
(function(root,factory){
  const api=factory(root);
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Voice=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(root){
  // The most natural English voice on this computer: Premium, then Enhanced, Ava first; then a local US voice.
  function pick(voices){
    const rank=v=>!/^en/i.test(v.lang)?-1:(/premium/i.test(v.name)?40:/enhanced|natural/i.test(v.name)?30:0)+(/^Ava/.test(v.name)?6:/^Samantha/.test(v.name)?5:0)+(/en[-_]US/i.test(v.lang)?3:0)+(v.localService?2:0)+(v.default?1:0);
    return [...voices].sort((a,b)=>rank(b)-rank(a)).find(v=>rank(v)>=0)||null}
  let on=true,now=null,said=null,limit=0,silent=false;
  try{on=root.localStorage?.getItem('cadpipe-voice')!=='off'}catch(e){}
  const synth=()=>root.speechSynthesis;
  const busy=()=>!!now&&Date.now()<limit;
  function stop(){said=null;if(now){now=null;synth()?.cancel()}}
  // Says one sentence once; the same key again does nothing. False: the last sentence is still being said.
  function say(key,text){
    if(key===said)return true;
    if(busy())return false;
    said=key;if(!on||!text||!synth()||silent&&!synth().getVoices().length)return true;
    const u=new root.SpeechSynthesisUtterance(text);let tries=0;
    u.rate=.88;                                  // the calm pace of the Blender player
    u.onend=u.onerror=()=>{if(now===u)now=null};
    now=u;limit=Date.now()+(text.split(/\s+/).length/1.4+4)*1000;   // some browsers never say that they are done
    // Chrome hands out its voices a moment after the first request, so the first sentence waits for them.
    (function start(){if(now!==u)return;const voices=synth().getVoices();silent=!voices.length&&tries++>=20;
      if(silent){now=null;return}                // no voice here: the subtitles do it
      if(!voices.length){setTimeout(start,100);return}
      const v=pick(voices);if(v){u.voice=v;u.lang=v.lang}else u.lang='en-US';
      synth().speak(u)})();
    return true}
  function toggle(){on=!on;said=null;if(!on)stop();try{root.localStorage?.setItem('cadpipe-voice',on?'on':'off')}catch(e){}return on}
  try{synth()?.getVoices()}catch(e){}            // ask early, so they are here when Play is pressed
  return {pick,say,stop,busy,toggle,isOn:()=>on}
});
