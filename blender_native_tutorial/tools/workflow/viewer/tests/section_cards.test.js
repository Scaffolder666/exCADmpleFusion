const test=require('node:test');
const assert=require('node:assert/strict');
const html=require('node:fs').readFileSync(__dirname+'/../index.html','utf8');
const source=html.slice(html.indexOf('function section(s,printable,'),html.indexOf('let gifTimer='));
const section=new Function('d',`
  const {editing,secSel,secLabel,esc,sectionStrip,stepBlock,objName,M,words}=d;
  ${source}
  return section;
`)({editing:false,secSel:1,secLabel:s=>'Section '+s.j,esc:String,
  sectionStrip:()=>'<div>Overview</div>',stepBlock:i=>'<li>Step '+i+'</li>',
  objName:()=>'',M:{operations:Array.from({length:8},()=>({})),provenance:{}},words:{}});
test('section cards contain their own full sequence of steps',()=>{
  const a=section({j:1,start:0,end:2,title:'Frame'},false,0);
  const b=section({j:2,start:3,end:7,title:'Gears'},false,1);
  assert.match(a,/data-note-section="0"/);
  assert.match(b,/note-section-card on" data-note-section="1"/);
  assert.equal((a.match(/<li>Step /g)||[]).length,3);
  assert.equal((b.match(/<li>Step /g)||[]).length,5);
  assert.match(b,/data-note-select="1"/);
});
