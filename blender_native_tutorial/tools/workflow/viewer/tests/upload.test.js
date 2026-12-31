// A lost connection never loses the model: the page gets the answer of the same job.
const assert=require('assert'),http=require('http'),{work,ask}=require('../assets/upload.js');
(async()=>{
  const log=[];let plan=[];
  const srv=http.createServer((q,s)=>{q.resume();q.on('end',()=>{
    const id=new URL(q.url,'http://x').searchParams.get('job');log.push(q.method+' '+id);
    const what=plan.shift()||'ok';
    if(what==='cut'){s.write(' ');setTimeout(()=>s.destroy(),20)}       // breaks off in the middle
    else if(what==='short'){s.end('   {"models"')}                       // ends without an error, but is not whole
    else if(what==='unknown'){s.statusCode=404;s.end('{"error":"not found"}')}
    else if(what==='busy'){s.statusCode=503;s.end('no')}
    else if(what==='bad'){s.statusCode=422;s.end('{"error":"not readable"}')}
    else s.end('  {"models":[]}')})});
  await new Promise(r=>srv.listen(0,r));const url='http://127.0.0.1:'+srv.address().port;
  const run=async(...p)=>{log.length=0;plan=p;const seen=[];const r=await work(url,'a.step','x',{pause:5,lost:v=>seen.push(v)});return{r,seen,how:log.map(l=>l.split(' ')[0]).join(' '),ids:new Set(log.map(l=>l.split(' ')[1])).size}};
  let t=await run();assert.deepEqual([t.how,t.r.out],['POST',{models:[]}]);assert.deepEqual(t.seen,[false]);
  t=await run('cut','busy','short');assert.deepEqual([t.how,t.ids,t.r.out],['POST GET GET GET',1,{models:[]}]);assert.equal(t.seen.at(-1),false);
  t=await run('cut','unknown','unknown');assert.equal(t.how,'POST GET GET GET');           // the other server answered twice
  t=await run('cut',...Array(6).fill('unknown'));assert.equal(t.how,'POST GET GET GET GET GET GET POST');
  t=await run('bad');assert.deepEqual([t.how,t.r.ok,t.r.out.error],['POST',false,'not readable']);
  const asked=async(...p)=>{log.length=0;plan=p;const r=await ask(url,{a:1},3,5);return[log.length,r&&r.out]};
  assert.deepEqual(await asked('busy','ok'),[2,{models:[]}]);                                // the server was just starting
  assert.deepEqual(await asked('bad'),[1,{error:'not readable'}]);assert.deepEqual(await asked('busy','busy','busy'),[3,null]);
  srv.close();srv.closeAllConnections?.();console.log('ok');
})().catch(e=>{console.error(e);process.exit(1)});
