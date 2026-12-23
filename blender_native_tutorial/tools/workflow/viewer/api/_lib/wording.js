// Keep the model's wording only where it kept the draft's facts: every number, key and part name.
const NUM=/-?\d+(?:\.\d+)?/g, KEYS=/\b(?:Ctrl|Shift|Alt|Tab|Enter|F\d{1,2}|Numpad \d)\b/g;
const facts=(how,part)=>[...(how.match(NUM)||[]),...(how.match(KEYS)||[]),...(part?[part]:[])];

function keepsFacts(draft,text,part){
  const left=String(text);
  return facts(String(draft||''),part).every(f=>left.includes(f));
}

function checkWording(reply,steps){
  const got=new Map((Array.isArray(reply?.steps)?reply.steps:[]).map(x=>[String(x?.key),x]));
  return steps.map(s=>{
    const x=got.get(String(s.key)),title=String(x?.title||'').replace(/\s+/g,' ').trim(),how=String(x?.how||'').replace(/\s+/g,' ').trim();
    const ok=title&&how&&title.split(' ').length<=8&&how.length<=400&&keepsFacts(s.how,title+' '+how,s.part);
    return ok?{key:s.key,title,how}:{key:s.key,kept:true};
  });
}
module.exports={checkWording,keepsFacts};
