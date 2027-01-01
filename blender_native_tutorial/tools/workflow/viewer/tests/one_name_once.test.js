// The page's own script and its assets share one scope: a name declared twice stops the whole page.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
test('the page and its scripts can be read together',()=>{
  const dir=path.join(__dirname,'..'),html=fs.readFileSync(path.join(dir,'index.html'),'utf8');
  const code=[...html.matchAll(/<script(?![^>]*(?:importmap|module|json))([^>]*)>([\s\S]*?)<\/script>/g)].map(([,tag,own])=>{const src=/src="\/?([^"?]+)/.exec(tag)?.[1];
    return src?(fs.existsSync(path.join(dir,src))?fs.readFileSync(path.join(dir,src),'utf8'):''):own}).join('\n;');
  assert.ok(code.includes('function edgesRounded')&&code.includes('function stepKey'));
  assert.doesNotThrow(()=>new vm.Script('async()=>{'+code+'\n}'));
});
