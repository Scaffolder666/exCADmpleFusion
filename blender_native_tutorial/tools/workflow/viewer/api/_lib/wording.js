// Keep the model's wording only where it kept the draft's facts: every number, key and part name.
// A reason ("why") or a part's goal may use only numbers that the part's drafts already contain.
const NUM=/-?\d+(?:\.\d+)?/g, KEYS=/\b(?:Ctrl|Shift|Alt|Tab|Enter|F\d{1,2}|Numpad \d)\b/g;
const facts=(how,part)=>[...(how.match(NUM)||[]),...(how.match(KEYS)||[]),...(part?[part]:[])];
const flat=s=>String(s||'').replace(/\s+/g,' ').trim();

function keepsFacts(draft,text,part){
  const left=String(text);
  return facts(String(draft||''),part).every(f=>left.includes(f));
}
function onlyKnownNumbers(text,known){return (String(text).match(NUM)||[]).every(n=>known.has(n.replace(/^-/,'')))}
function numbersOf(drafts){return new Set(drafts.flatMap(d=>(String(d||'').match(NUM)||[]).map(n=>n.replace(/^-/,''))))}

function checkWording(reply,steps){
  const got=new Map((Array.isArray(reply?.steps)?reply.steps:[]).map(x=>[String(x?.key),x]));
  const byPart={};for(const s of steps)(byPart[s.part]=byPart[s.part]||[]).push(s.how);
  return steps.map(s=>{
    const x=got.get(String(s.key)),title=flat(x?.title),how=flat(x?.how),why=flat(x?.why);
    const ok=title&&how&&title.split(' ').length<=8&&how.length<=400&&keepsFacts(s.how,title+' '+how,s.part);
    const w=why&&why.split(' ').length<=16&&onlyKnownNumbers(why,numbersOf(byPart[s.part]))?{why}:{};
    return ok?{key:s.key,title,how,...w}:{key:s.key,kept:true,...w};
  });
}
function checkGoals(reply,steps){
  const byPart={};for(const s of steps)(byPart[s.part]=byPart[s.part]||[]).push(s.how);
  const out={};
  for(const p of Array.isArray(reply?.parts)?reply.parts:[]){
    const name=String(p?.name||''),goal=flat(p?.goal);
    if(byPart[name]&&goal&&goal.split(' ').length<=18&&onlyKnownNumbers(goal,numbersOf(byPart[name])))out[name]=goal;
  }
  return out;
}
module.exports={checkWording,checkGoals,keepsFacts};
