const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('fs');
// One syntax error blanks the whole Studio: every inline script of index.html must parse.
test('every inline script in the Studio page parses',()=>{
  const html=fs.readFileSync(__dirname+'/../index.html','utf8');
  const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
  assert.ok(scripts.length>0);
  for(const s of scripts)assert.doesNotThrow(()=>new Function(s));
});
