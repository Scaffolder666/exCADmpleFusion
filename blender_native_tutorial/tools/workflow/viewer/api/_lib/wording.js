// Keep the model's wording only where it kept the draft's facts: every number, key and part name.
// A reason ("why") or a part's goal may use only numbers that the part's drafts already contain.
const NUM=/-?\d+(?:\.\d+)?/g;
const flat=s=>String(s||'').replace(/\s+/g,' ').trim();
const once=s=>s.replace(/\b([a-z]{3,}) \1\b/gi,'$1');       // "the mounting plate plate"
// Preserve the ordered command tokens, including signs, units and axis keys.
// Menu paths must also remain verbatim. The draft remains the fallback.
function commandTokens(s){
  const token=/(?:Ctrl|Shift|Alt|Cmd|Command)(?:\s*\+\s*(?:[A-Z0-9]|Tab|Enter))?\b|\b(?:Tab|Enter|Esc|Escape|Space|Numpad \d|F\d{1,2})\b|(?<![\w.])-?\d+(?:\.\d+)?(?:\s*(?:mm|cm|m|inches|inch|degrees?|°|px|mdeg)\b|\s*°)?|\b[A-Z]\b/g;
  return [...String(s).matchAll(token)].map(m=>m[0].replace(/\s+/g,' '));
}
function menuPaths(s){
  return [...String(s).matchAll(/[\w]+(?: [\w]+)*?(?:\s*▸\s*[\w]+(?: [\w]+)*)+/g)].map(m=>m[0].trim());
}
function keepsFacts(draft,text,part){
  const d=String(draft||''),t=String(text||'');
  return (!part||t.includes(part))&&
    JSON.stringify(commandTokens(d))===JSON.stringify(commandTokens(t))&&
    menuPaths(d).every(p=>t.includes(p));
}
function onlyKnownNumbers(text,known){return (String(text).match(NUM)||[]).every(n=>known.has(n.replace(/^-/,'')))}
function numbersOf(drafts){return new Set(drafts.flatMap(d=>(String(d||'').match(NUM)||[]).map(n=>n.replace(/^-/,''))))}

const COUNT=['no','one','two','three','four','five','six','seven','eight','nine','ten'];
// What Blender calls Spin makes a shape out of an outline; a step that only turns something is never called that.
// Nor is a Boolean called Bevel: that is another tool, also where the cut looks like one.
const turning=(s,text)=>s.op==='transform.rotate'?text.replace(/\b(s)pin(s|ning)?\b/gi,(_,a,end)=>(a==='S'?'T':'t')+'urn'+(end==='ning'?'ing':end||'')):
  /▸ Boolean\b/.test(s.how)?text.replace(/\b(b)evel(s|ing)?\b/gi,(_,b,end)=>(b==='B'?'C':'c')+'ut'+(end==='ing'?'ting':end||'')):text;
const fileless=text=>text.replace(/(?<=\w)\.\d{3}\b/g,'');      // "Servo horns.005" is a name for the computer
const itself=s=>s.replace(/\b(\w.{2,}?) (?:into|as|for|to(?: make)?)(?: the)? \1$/i,'$1');      // "Copy Slat into Slat": only the number told them apart
// A Bevel of a few edges: the sentence speaks of exactly those, not of all of them, one of them or another number.
function rounding(s,text){
  const n=s.edges;if(s.op!=='mesh.bevel'||!n)return text;
  const words=text.toLowerCase().match(/[a-z]+/g)||[],said=words.map(w=>COUNT.indexOf(w)).filter(k=>k>0);
  const whole=words.some(w=>/^(all|every|each|whole|entire|everything|everywhere)$/.test(w)),thing=n===1?/^(edges|corners|borders|ends|sides|tips)$/:/^(edge|corner|border|end|tip)$/;
  if(!whole&&said.every(k=>k===n)&&!words.some(w=>thing.test(w)))return text;
  return n===1?'Round this edge.':`Round these ${COUNT[n]?COUNT[n]+' ':''}edges.`;
}

function checkWording(reply,steps){
  const got=new Map((Array.isArray(reply?.steps)?reply.steps:[]).map(x=>[String(x?.key),x]));
  const byPart={};for(const s of steps)(byPart[s.part]=byPart[s.part]||[]).push(s.how);
  return steps.map(s=>{
    const x=got.get(String(s.key)),title=turning(s,itself(once(fileless(flat(x?.title))))),how=flat(x?.how),why=turning(s,fileless(flat(x?.why)));
    const ok=title&&how&&title.split(' ').length<=8&&how.length<=400&&keepsFacts(s.how,how,s.part&&!title.includes(fileless(s.part))?s.part:'');
    const w=why&&why.split(' ').length<=16&&onlyKnownNumbers(why,numbersOf(byPart[s.part]))?{why}:{};
    // one plain sentence, without numbers or keys; what to point out, only where it applies
    const say=rounding(s,turning(s,fileless(flat(x?.do))));if(say&&say.split(' ').length<=14&&!/\d/.test(say))w.do=say;
    if(Array.isArray(x?.emphasize))w.emphasize=x.emphasize.filter((k,i,a)=>a.indexOf(k)===i&&(k==='tool'&&s.newTool||k==='mode'&&s.enters));
    // the teacher's words for each mark; without usable ones the page has a fixed sentence
    const spoken=Object.fromEntries((w.emphasize||[]).map(k=>[k,turning(s,flat(x.say?.[k]))]).filter(([,t])=>t&&t.split(' ').length<=14&&!/\d/.test(t)));
    if(Object.keys(spoken).length)w.say=spoken;
    return ok?{key:s.key,title,how,...w}:{key:s.key,kept:true,...w};
  });
}
function checkGoals(reply,steps){
  const byPart={};for(const s of steps)(byPart[s.part]=byPart[s.part]||[]).push(s.how);
  const out={};
  for(const p of Array.isArray(reply?.parts)?reply.parts:[]){
    const name=String(p?.name||''),goal=flat(p?.goal);
    if(byPart[name]&&goal&&goal.split(' ').length<=20&&onlyKnownNumbers(goal,numbersOf(byPart[name])))out[name]=goal;
  }
  return out;
}
// The AI only names a module. A name that is too long, has a number or stands twice is not used: the rule's stays.
function checkModules(reply,modules){
  const got=new Map((Array.isArray(reply?.modules)?reply.modules:[]).map(x=>[String(x?.key),x])),taken=new Set(),out={};
  for(const m of modules){const x=got.get(m.key),name=flat(x?.name),goal=flat(x?.goal);
    if(!name||name.split(' ').length>7||/\d/.test(name)||taken.has(name.toLowerCase()))continue;
    taken.add(name.toLowerCase());out[m.key]={name,goal:goal.split(' ').length<=14&&!/\d/.test(goal)?goal:''}}
  return out;
}
module.exports={checkModules,checkWording,checkGoals,keepsFacts,commandTokens};
