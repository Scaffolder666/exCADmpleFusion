const test=require('node:test');
const assert=require('node:assert/strict');
const html=require('node:fs').readFileSync(__dirname+'/../index.html','utf8');
const src=html.slice(html.indexOf('function readableChapterWhy('),html.indexOf('function graphModel()'));
const readable=new Function(src+';return readableChapterWhy')();
test('legacy chapter instructions become named references',()=>{
  const chapters=[{title:'Engine block'},{title:'Crank Drive'},{title:'Cooling'}];
  assert.equal(readable('Do chapter 1 first: the Bearing cuts with the OilHoles.',1,chapters),'References Chapter 1 · Engine block.');
  assert.equal(readable('Do chapters 1 and 3 first: old text.',1,chapters),'References Chapter 1 · Engine block, Chapter 3 · Cooling.');
  assert.equal(readable('Build the crank drive.',1,chapters),'Build the crank drive.');
});
test('CAD caption cannot shrink in the flex pane',()=>{
  assert.match(html,/#videoP \.cap\{flex:0 0 auto;max-height:none;overflow:visible/);
});
