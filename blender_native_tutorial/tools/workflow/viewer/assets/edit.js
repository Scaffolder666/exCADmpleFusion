/* ----- Editing screen of a recorded Blender lesson (user decision 2026-12-25): one player, one timeline, and an
   outline whose open section shows its parts as cards. A card says what to do, which tools it takes and in which mode;
   the author marks what the learner should notice. The first round of marks comes from the AI. ----- */
const recorded=()=>!!M?.provenance?.history_limit;
// Blender's own icon on the dark ground it has there. Where Blender has none, the key stands in for it, or the name.
const iconName=t=>t.name==='Join'?'Merge':t.modifier?(BLENDER_ICONS[t.name+'*']?t.name+'*':'Modifier*'):t.name;
function toolIcon(k,z=20,key=''){const c=BLENDER_ICONS[k];
  return c?`<svg class="bi" viewBox="${c.box}" width="${z}" height="${z}" aria-hidden="true">${c.svg}</svg>`:`<span class="bi nk" style="min-width:${z}px;height:${z}px;font-size:${Math.round(z*.55)}px">${esc(key)}</span>`}
const clipIcon=(kind,o,z)=>{if(kind==='callout')return calloutIcon(z);const t=Emphasis.tool(o);return kind==='tool'?toolIcon(iconName(t),z,t.key||t.name):toolIcon(Emphasis.mode(o),z)};
const keyCaps=k=>k.split(' ').map(x=>`<kbd>${x}</kbd>`).join(' ');
let cueShown='',rowMenu=null;

/* What is emphasized in step i: {tool, view, mode}. The author's choice, over the AI's, over the plain rule. */
function firstRound(){return M._firstRound instanceof Map?M._firstRound:(M._firstRound=Emphasis.firstRound(M.operations))}
// The AI chooses among the steps that have a reason to be marked (Emphasis.reason).
function aiRound(i){const a=wordOf(M.operations[i])?.emphasize;return Array.isArray(a)?Object.fromEntries(a.filter(k=>firstRound().get(i)?.[k]).map(k=>[k,true])):null}
function whyMarked(i,kind){const r=Emphasis.reason(M.operations,i,kind,firstRound());return aiRound(i)?.[kind]?'AI: '+r+'.':r&&!wordOf(M.operations[i])?r[0].toUpperCase()+r.slice(1)+'.':'Added by you.'}
// What the teacher says in a clip: the author's words; what a known tool does is always said the same way; else the AI's words.
function clipSay(i,kind){const o=M.operations[i];if(shownPart(i)&&kind==='callout'&&!emphasisOf(i).callout?.say)return 'I would start with a simple shape here.';const ai=kind==='tool'&&Emphasis.known(o)?'':wordOf(o)?.say?.[kind];return emphasisOf(i)[kind]?.say??(ai?plain(ai):Emphasis.clipText(kind,o))}
function emphasisOf(i){const o=M.operations[i];return Emphasis.merge(aiRound(i)||firstRound().get(i),st().steps[o.id])}
function setEmphasis(i,kind,value){const id=M.operations[i].id,x=st().steps[id]||(st().steps[id]={});(x.emphasis||(x.emphasis={}))[kind]=value;persist()}
// An emphasis is a clip of its own: first the mode, then the tool, before the step; a callout once the step is done.
const CLIP_ORDER=['mode','tool','callout'];
const clipNow=()=>T[cur].clips.find(c=>time>=c.start&&time<c.end);
function clipsOf(i){const e=emphasisOf(i);return CLIP_ORDER.filter(k=>e[k]).map(k=>{const say=clipSay(i,k);return {kind:k,say,sec:e[k].sec??Emphasis.clipSeconds(say)}})}
function setClip(i,kind,v){setEmphasis(i,kind,{...(emphasisOf(i)[kind]||{}),...v});retime(i,kind)}
function retime(i,kind){buildTimeline();const c=kind&&T[i].clips.find(c=>c.kind===kind);playing=false;stopAt=null;setPlay();seek((c?c.start:T[i].start)+.01);renderEdit();renderHier()}
function playClip(i,kind){const c=T[i].clips.find(c=>c.kind===kind);if(!c)return;endIntro();seek(c.start+.01,true);playing=true;stopAt=c.end-.02;setPlay()}
function emphasisExport(){const out={};M.operations.forEach((o,i)=>{const key=shownPart(i)?'part:'+calledPart(objName(o)):Emphasis.exportKey(stepKey(o),M.blender_lesson?.steps),e=emphasisOf(i),clips=clipsOf(i);if(key&&clips.length)out[key]={...out[key],...Object.fromEntries(clips.map(c=>[c.kind,{...(e[c.kind]===true?{}:e[c.kind]),say:c.say,sec:c.sec}]))}});return out}
// New wording can bring clips, so later steps start later. The playhead stays on the same moment of the same step.
function retimeAll(){const r=T[cur],inAct=time>=r.act,at=time-(inAct?r.act:r.start),stop=stopAt===null?null:stopAt-r.end;buildTimeline();const n=T[cur];if(stop!==null)stopAt=n.end+stop;
  time=inAct?n.act+at:n.clips.length?n.start+Math.min(at,n.act-n.start-.01):n.act}
// For the AI: is this tool new here, and does the step change mode?
// How many edges a Bevel rounds, from the lesson; 0 where that is not one fixed number.
function edgesRounded(m,o){const r=o.args?.recorded;if(r?.op!=='mesh.bevel')return 0;
  const s=m.blender_lesson?.steps.findLast(s=>String(s.rec)===String(r.seq)&&s.operator==='mesh.bevel')?.select;
  return s?.edges_on?.length||(s?.mode==='EDGE'?s.indices?.length:0)||0}
function stepNews(m,o){const i=m.operations.indexOf(o),mode=Emphasis.mode(o);if(!(m._newTools instanceof Map))m._newTools=Emphasis.firstRound(m.operations);
  const op=o.args?.recorded?.op,edges=edgesRounded(m,o);
  return {...(op?{op}:{}),...(o.skill?{skill:o.skill}:{}),...(edges?{edges}:{}),...(m._newTools.get(i)?.tool?{newTool:true}:{}),...(i&&Emphasis.mode(m.operations[i-1])!==mode?{enters:mode}:{})}}

/* Choosing a step shows it once: it plays to its end and stops there, on the finished shape. */
let stopAt=null;
function playStep(i){seek(T[i].start+.01,true);if(matchMedia('(prefers-reduced-motion: reduce)').matches){playing=false;stopAt=null;seek(T[i].end-.02,true)}else{playing=true;stopAt=T[i].end-.02}setPlay()}

/* Voice: a section's name as it opens, the words of a clip, the sentence of a step. False: hold the playhead, she is still speaking. */
// What the card says is what she says, also before the AI has put it in better words.
const lineOf=i=>/transform_apply/.test(M.operations[i].args?.recorded?.op||'')?'':sayOf(i);
let soon='';
function narrate(dt){const c=clipNow(),end=c?c.end:T[cur].done;
  if(soon!==M.id+cur){soon=M.id+cur;for(let i=cur;i<Math.min(cur+3,T.length);i++)Voice.ready([...T[i].clips.map(c=>c.say),lineOf(i)])}
  if(!Voice.say(M.id+'|'+cur+(c?c.kind:''),c?c.say:lineOf(cur)))return false;
  return !(Voice.busy()&&time+dt>=end-.03)}
function wireVoice(){const b=$('voiceB'),show=()=>{const on=Voice.isOn();b.title=on?'Voice on':'Voice off';b.setAttribute('aria-pressed',String(on));
    b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.500v5h3.500L12 18.500v-13L7.500 9.500z" fill="currentColor"/>'+(on?'<path d="M15.500 9a4.200 4.200 0 0 1 0 6M18 6.500a7.800 7.800 0 0 1 0 11"/>':'<path d="M16 9.500l5 5M21 9.500l-5 5"/>')+'</svg>'};
  b.onclick=()=>{Voice.toggle();show()};show()}
/* The floor of Blender's 3D view: its grid, the red X line and the green Y line through the origin. */
let floor=null;
function blenderFloor(){if(floor)S.remove(floor);floor=null;if(!recorded())return;const {r,c}=bounds(M),step=10**Math.floor(Math.log10(r)),n=Math.ceil((r*6+Math.hypot(c.x,c.y))/step),L=n*step,line=(a,color,opacity)=>new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(a.map(v=>new THREE.Vector3(...v))),new THREE.LineBasicMaterial({color,transparent:true,opacity,depthWrite:false}));
  const g=[];for(let k=-n;k<=n;k++)if(k)g.push([k*step,-L,0],[k*step,L,0],[-L,k*step,0],[L,k*step,0]);
  floor=new THREE.Group();floor.add(line(g,0x5c5c5c,.55),line([[-L,0,0],[L,0,0]],0x9c3b48,.9),line([[0,-L,0],[0,L,0]],0x64862f,.9));S.add(floor)}

/* Outline and cards */
// Written text with a part's file name ("CylHole2") says it in words ("cylinder hole 2").
function plain(s){calledPart('');if(!(M._words instanceof Array))M._words=[...new Set(M.operations.map(objName))].filter(n=>/^[A-Z][a-z]+$/.test(n)).map(n=>[new RegExp('(?<!Add )\\b'+n+'\\b','g'),n.toLowerCase()]);
  if(!(M._names instanceof Map))M._names=new Map([...new Set(M.operations.map(objName))].filter(n=>n&&(/[a-z][A-Z]|\d|[._]/.test(n)||calledPart(n)!==n)).sort((a,b)=>b.length-a.length).map(n=>[n,Emphasis.partTitle(n.replace(/\.\d{3}$/,'')).toLowerCase()]));
  if(!(M._plain instanceof Map)||M._plain.of!==M._names){M._plain=new Map((M.groups||[]).filter(g=>calledPart(g.title)!==g.title).map(g=>['the '+g.title.toLowerCase(),'the '+calledPart(g.title).toLowerCase()]));M._plain.of=M._names}
  let t=String(s||'');for(const [n,w] of M._names)t=t.split(n).join(w);for(const [n,w] of M._plain)if(!w.startsWith(n))t=t.split(n).join(w);for(const [n,w] of M._words)t=t.replace(n,w);t=t.replace(/\b([a-z]+) \1\b/gi,'$1');return t.replace(/(^|[.!?] )([a-z])/g,(_,a,c)=>a+c.toUpperCase())}
Emphasis.callParts(calledPart);
// A part that is only shown has no steps. Its line is the chapter's: what it is for. How the author would build it is a callout on it (user request 2026-12-30).
const shownPart=i=>!!M.frames[M.operations[i].id]?.shown;
const chapterOf=i=>chapters().findIndex(c=>i>=c.start&&i<=c.end);
const titleOf=i=>shownPart(i)?chapters()[chapterOf(i)].title:plain(text(M.operations[i]).title||Emphasis.tool(M.operations[i]).name);
const runsIn=s=>Emphasis.runs(M.operations,s.start,s.end,objName);
function sayOf(i){if(shownPart(i))return whyOf(chapterOf(i));const o=M.operations[i],t=text(o);return plain(t.do||t.why||Emphasis.tool(o).say)}
const partImg=n=>{const have=thumbs[partKey(n)];return `<img alt="" data-part-pic="${esc(n)}"${have?` src="${have}"`:''}>`};
// A card has two halves (user decision 2026-12-28). The upper one shows: what to do and what for, and the steps of the
// part with the current one lit. The lower one is where the author adds an explanation: its words and its time.
function cardHtml(run){const o=M.operations[cur],t=text(o),e=emphasisOf(cur),title=titleOf(cur),part=Emphasis.runTitle(M.operations,run),shown=shownPart(cur),why=!shown&&t.do&&t.why&&(t._e.why||!/\d/.test(t.why))?plain(t.why):'';
  const add=(k,label)=>e[k]?'':`<button type="button" data-emph="${k}"><b>+</b>${clipIcon(k,o,22)}${label}</button>`;
  return `<div class="card" data-part="${esc(run.name)}"><div class="top">${partImg(run.name)}<div>${title.toLowerCase().includes(Emphasis.partTitle(run.name).toLowerCase())?'':`<p class="pn">${esc(part)}</p>`}
    <p class="doit" contenteditable="${!shown}" data-f="title" data-id="${o.id}">${esc(title)}</p><p class="say" contenteditable="true" data-f="do" data-id="${o.id}">${esc(sayOf(cur))}</p>${why?`<p class="for" contenteditable="true" data-f="why" data-id="${o.id}">${esc(why)}</p>`:''}</div>${moreButton('part',run.steps[0],part)}</div>
    ${shown?'':`<div class="made"><span>Steps</span>${Emphasis.rows(M.operations,run.steps,i=>!!emphasisOf(i).callout).map(r=>`<div class="md"><div>${r.tiles.map(x=>{if(x.callout)return `<button type="button" class="tb" data-callout="${x.steps[0]}">${calloutIcon(28)}Callout</button>`;
      const n=x.steps.filter(i=>Emphasis.tool(M.operations[i]).name===x.name).length,on=x.steps.includes(cur);
      return `<button type="button" class="tb" data-steps="${x.steps}" data-seek="${x.steps.find(i=>i>cur&&on)??x.steps[0]}">${BLENDER_ICONS[iconName(x)]?toolIcon(iconName(x),28):''}${esc(x.name)}${n>1?' ×'+n:''}${x.key||x.modifier?`<em>${x.key||'Modifier'}</em>`:''}</button>`}).join('')}</div><small>${r.mode}</small></div>`).join('')}</div>`}
    <div class="act">${T[cur].clips.map(c=>`<div class="clip" data-clip="${c.kind}"><button type="button" class="cp" title="Play this explanation" aria-label="Play this explanation"><svg viewBox="0 0 24 24" width="16" height="16"><path d="M7 4v16l13-8z" fill="currentColor"/></svg></button>
      <div><p contenteditable="true">${esc(c.say)}</p><small>${esc(whyMarked(cur,c.kind))}</small></div><span class="sec" title="As long as it takes to say this. Change it to stay longer or shorter."><button type="button" data-d="-1" aria-label="Shorter">−</button>${c.sec} s<button type="button" data-d="1" aria-label="Longer">+</button></span><button type="button" class="rm" data-emph="${c.kind}" title="Take it out" aria-label="Take it out">×</button></div>`).join('')}<div class="emr">${shown?'':add('tool','Explain the tool')+add('mode','Explain the mode')}${add('callout',shown?'Your idea':'Callout')}</div></div></div>`}
function partRow(run){const {steps}=run,part=Emphasis.runTitle(M.operations,run),tools=[...new Map(steps.map(i=>Emphasis.tool(M.operations[i])).filter(t=>t.name!=='Apply').map(t=>[iconName(t),t])).values()];
  return `<div class="pc" data-part="${esc(run.name)}" data-seek="${steps[0]}">${partImg(run.name)}<div><button type="button" class="pick">${esc(part)}</button><div class="ti" title="${esc(tools.map(t=>t.name).join(', '))}">${tools.map(t=>toolIcon(iconName(t),22,t.key||t.name)).join('')}${steps.some(i=>emphasisOf(i).callout)?calloutIcon(22):''}</div></div>${moreButton('part',steps[0],part)}</div>`}
// Nothing to choose (a section's first part): no button.
const moreButton=(kind,start,name)=>!rowActions(kind,start).length?'':`<button type="button" class="more" data-more="${kind}" data-start="${start}" aria-label="Change ${esc(name)}">⋯</button>`;
function renderEdit(){const box=$('notes'),scroll=box.scrollTop,secs=sections(),chs=chapters();secSel=Math.max(0,Math.min(secSel,secs.length-1));notesLocation='section:'+secSel;clearInterval(gifTimer);
  if(M.content.assemblies&&!M.byRule)wordSections(secSel);
  $('outB').hidden=!(M.blender_lesson||M.content.assemblies);$('undoB').hidden=treeModel!==M.id||!treeUndo.length;
  const open=secs[secSel];
  const row=(cls,on,num,title,seek,kind,start)=>`<div class="r ${cls}${on?' on':''}"><button type="button" class="go" data-open="${seek}" aria-expanded="${on}"><span>${on?'▾':'▸'}</span><b>${num}</b><span class="name" data-name="${kind}:${start}">${esc(title)}</span></button>${moreButton(kind,start,title)}</div>`;
  box.innerHTML='<div class="ol">'+chs.map((c,k)=>row('c',k===open.ch,k+1,c.title,secs.findIndex(s=>s.ch===k),'chapter',c.start)+(k!==open.ch?'':secs.map((s,g)=>s.ch!==k?'':
    row('s',g===secSel,secLabel(s).replace('Section ',''),s.title,g,'section',s.start)+(g!==secSel?'':`<div class="kids">${s.why?`<p class="goal">${esc(s.why)}</p>`:''}${runsIn(s).map(r=>r.steps.includes(cur)?cardHtml(r):partRow(r)).join('')}</div>`)).join(''))).join('')+'</div>';
  box.scrollTop=scroll;wireEdit(box);
  renderLine();cueShown='';showCue(stepPhase(cur))}   // new words and marks show everywhere at once
function wireEdit(box){loadNoteThumbs(box);
  box.querySelectorAll('[data-open]').forEach(b=>b.onclick=e=>{if(e.target.isContentEditable)return;const g=+b.dataset.open;endIntro();playStep(sections()[g].start);startIntro(g)});
  box.querySelectorAll('[data-seek]').forEach(b=>b.onclick=e=>{if(e.target.closest('.more'))return;endIntro();playStep(+b.dataset.seek)});
  box.querySelectorAll('.tb[data-callout]').forEach(b=>b.onclick=()=>playClip(+b.dataset.callout,'callout'));
  box.querySelectorAll('[data-emph]').forEach(b=>b.onclick=()=>{const k=b.dataset.emph,on=!emphasisOf(cur)[k];if(k==='callout'&&on){startPick(cur);return}setEmphasis(cur,k,on);retime(cur,on?k:null);if(on)playClip(cur,k);box.querySelector(`[data-emph="${k}"]`)?.focus()});
  box.querySelectorAll('.card [data-f]').forEach(el=>{el.onfocus=()=>{playing=false;setPlay()};el.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();el.blur()}};
    el.onblur=()=>{const {id,f}=el.dataset,v=el.textContent.trim(),x=st().steps[id]||{},i=M.operations.findIndex(o=>o.id===id),shown=f==='do'?sayOf(i):f==='title'?titleOf(i):f==='why'?plain(text(M.operations[i]).why):text(M.operations[i])[f];
      if(v===shown)return;if(f==='do'&&shownPart(i)){st().chapters.find(c=>c.start===chapters()[chapterOf(i)].start).why=v.slice(0,300);persist();if(!v)renderEdit();return}
      if(v)st().steps[id]={...x,[f]:v};else{delete x[f];if(!Object.keys(x).length)delete st().steps[id]}persist();cueShown='';if(!v)renderEdit()}});
  box.querySelectorAll('.clip').forEach(el=>{const k=el.dataset.clip,c=T[cur].clips.find(c=>c.kind===k),i=cur,p=el.querySelector('p');
    el.querySelector('.cp').onclick=()=>playClip(i,k);
    el.querySelectorAll('[data-d]').forEach(b=>b.onclick=()=>setClip(i,k,{sec:Math.max(2,Math.min(20,c.sec+ +b.dataset.d))}));
    p.onfocus=()=>{playing=false;setPlay()};p.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();p.blur()}};
    p.onblur=()=>{const v=p.textContent.replace(/\s+/g,' ').trim();if(v&&v!==c.say)setClip(i,k,{say:v,sec:Emphasis.clipSeconds(v)});else p.textContent=c.say}});
  box.querySelectorAll('.more').forEach(b=>b.onclick=e=>{e.stopPropagation();openRowMenu(b)})}
function syncEdit(fromUser){const g=secOf(cur),moved=g!==secSel;secSel=g;
  if(moved)renderHier();
  // typing in the card is never thrown away by playback; typing pauses it
  renderNotes();revealCard();
  if(moved&&playing&&!fromUser&&(!M.blender_lesson?.modules||sections()[g].start===chapters()[sections()[g].ch].start))startIntro(g)}      // with modules, only a chapter opens like this
function revealCard(){const box=$('notes'),card=box.querySelector('.card');if(!card)return;const a=card.getBoundingClientRect(),b=box.getBoundingClientRect();
  if(a.top<b.top||a.bottom>b.bottom)box.scrollTop+=a.top-b.top-Math.max(8,Math.min(96,b.height-a.height-8))}

/* Chapters and sections: rename, split, join, undo */
function changeOutline(change){const oldS=sections(),oldC=chapters(),notes={...authorSide().notes};if(treeModel!==M.id){treeModel=M.id;treeUndo=[]}
  treeSnapshot();change(st());treeRemap(oldS,oldC,notes);persist();secSel=secOf(cur);renderHier();renderNotes()}
function undoOutline(){if(treeModel!==M.id||!treeUndo.length)return;const was=JSON.parse(treeUndo.pop()),s=st();s.units=was.units;s.chapters=was.chapters;authorSide().notes=was.notes;persist();secSel=secOf(cur);renderHier();renderNotes()}
function rowActions(kind,start){const secs=sections(),chs=chapters(),s=secs[secOf(start)],c=chs[s.ch],firstInChapter=s.start===c.start;
  if(kind==='chapter')return [['Rename',()=>renameRow(kind,start)],...(start>0?[['Join with the chapter above',()=>changeOutline(d=>{d.chapters=d.chapters.filter(x=>x.start!==start)})]]:[])];
  if(kind==='section')return [['Rename',()=>renameRow(kind,start)],...(!firstInChapter?[['Join with the section above',()=>changeOutline(d=>{d.units=d.units.filter(x=>x.start!==start)})],
    ['Start a new chapter here',()=>changeOutline(d=>{d.chapters.push({start,title:s.title})})]]:[])];
  return start>s.start?[['Start a new section here',()=>changeOutline(d=>{d.units.push({start,title:Emphasis.partTitle(objName(M.operations[start]))})})]]:[]}
function closeRowMenu(){rowMenu?.remove();rowMenu=null}
function openRowMenu(button){closeRowMenu();const acts=rowActions(button.dataset.more,+button.dataset.start),r=button.getBoundingClientRect();
  rowMenu=document.createElement('div');rowMenu.id='rowMenu';rowMenu.setAttribute('role','menu');
  rowMenu.innerHTML=acts.map(([t],k)=>`<button type="button" role="menuitem" data-k="${k}">${t}</button>`).join('');document.body.append(rowMenu);
  rowMenu.style.left=Math.max(8,Math.min(r.right-rowMenu.offsetWidth,innerWidth-rowMenu.offsetWidth-8))+'px';rowMenu.style.top=Math.min(r.bottom+4,innerHeight-rowMenu.offsetHeight-8)+'px';
  rowMenu.querySelectorAll('button').forEach(b=>b.onclick=()=>{closeRowMenu();acts[+b.dataset.k][1]()});rowMenu.querySelector('button')?.focus();
  rowMenu.onkeydown=e=>{if(e.key==='Escape'){closeRowMenu();button.focus()}}}
function renameRow(kind,start){const el=$('notes').querySelector(`[data-name="${kind}:${start}"]`);if(!el)return;const was=el.textContent;playing=false;setPlay();
  el.contentEditable='true';el.focus();getSelection().selectAllChildren(el);
  el.onkeydown=e=>{e.stopPropagation();if(e.key==='Enter'){e.preventDefault();el.blur()}if(e.key==='Escape'){el.textContent=was;el.blur()}};
  el.onkeyup=e=>{if(e.key===' ')e.preventDefault()};   // a space inside a button must not press it
  el.onblur=()=>{const v=el.textContent.replace(/ \(cont\.\)$/,'').replace(/\s+/g,' ').trim().slice(0,40);el.onblur=null;el.contentEditable='false';
    if(v&&v!==was)changeOutline(d=>{const at=kind==='chapter'?start:sections()[secOf(start)].ustart,x=(kind==='chapter'?d.chapters:d.units).find(q=>q.start===at);if(x)x.title=v});else el.textContent=was}}

/* Timeline */
function renderLine(){const chs=chapters(),on=sections()[secSel]?.ch;
  $('line').innerHTML=chs.map((c,k)=>{const a=T[c.start].start,len=T[c.end].end-a,dots=[];
    for(let i=c.start;i<=c.end;i++)if(Object.keys(emphasisOf(i)).length){const x=Math.max(3,Math.min(97,(T[i].start-a)/len*100));if(!dots.length||x-dots.at(-1)>1.5*TOTAL/len)dots.push(x)}
    return `<div class="b${k===on?' on':''}${len/TOTAL<.025?' thin':''}" style="width:${len/TOTAL*100}%" title="${k+1}. ${esc(c.title)}, ${mmss(len)}">${len/TOTAL<.025?'':k+1}${len/TOTAL>.09?' '+esc(c.title):''}${dots.map(x=>`<i style="left:${x}%"></i>`).join('')}${len/TOTAL>.05?`<small>${mmss(len)}</small>`:''}</div>`}).join('')+'<u></u>';
  $('line').setAttribute('aria-valuemax',Math.round(TOTAL));placeHead()}
function placeHead(){const u=$('line').querySelector('u');if(!u)return;u.style.left=time/TOTAL*100+'%';$('line').setAttribute('aria-valuenow',Math.round(time));$('line').setAttribute('aria-valuetext',mmss(time))}

/* On the model: the teacher's cursor and bubble, only where the author emphasizes something */
// The tile of what plays now is lit: the tool, or the callout after it.
function lightTile(c){const now=c?.kind==='callout';document.querySelectorAll('.card .tb').forEach(b=>b.classList.toggle('on',b.dataset.callout?now&&+b.dataset.callout===cur:!now&&b.dataset.steps.split(',').includes(String(cur))))}
function showCue(){const box=$('cue'),pill=$('modePill'),sub=$('say'),c=intro?null:clipNow();lightTile(c);
  if(picking!==null&&(playing||picking!==cur))endPick();
  if(picking!==null){box.hidden=pill.hidden=true;showCallout(null);sub.hidden=false;sub.textContent='Click the spot on the model';return}
  if(c?.kind!=='callout')showCallout(null);
  if(!c){box.hidden=pill.hidden=sub.hidden=true;$('stage').classList.remove('clipon');cueShown='';return}
  if(c.kind==='callout'){const key=cur+'callout'+c.say;if(key===cueShown)return;cueShown=key;box.hidden=pill.hidden=sub.hidden=true;showCallout(c);return}
  const o=M.operations[cur],t=Emphasis.tool(o),q=(time-c.start)/(c.end-c.start),switched=c.kind!=='mode'||q>.3,mode=Emphasis.mode(o),other=mode==='Edit Mode'?'Object Mode':'Edit Mode',key=cur+c.kind+switched+c.say;
  if(key===cueShown)return;cueShown=key;$('stage').classList.add('clipon');sub.hidden=false;sub.textContent=c.say;
  pill.hidden=c.kind!=='mode';pill.textContent=(switched?mode:other)+' ▾';pill.classList.toggle('edit',(switched?mode:other)==='Edit Mode');
  box.hidden=false;box.dataset.at=c.kind==='mode'?'pill':'part';
  box.innerHTML='<svg width="36" height="42" viewBox="0 0 40 46"><path d="M3 2v34l9-8 7 15 7-3-7-15h13z" fill="#7047cc" stroke="#fff" stroke-width="2.5"/></svg><div class="bb">'+
    (c.kind==='mode'?`${mode}<small>press <kbd>Tab</kbd></small>`:`<span class="big">${toolIcon(iconName(t),40,t.key||t.name)}</span>${esc(t.name)}<small>${t.key?'press '+keyCaps(t.key):t.modifier?'Modifiers tab':''}</small>`)+'</div>';
  const b=box.lastElementChild;box._w=b.offsetWidth+30;box._h=b.offsetHeight+34;box._part=stepBox(cur)||bounds(M)}
function moveCue(){moveCallout();const box=$('cue');if(box.hidden||!box._part)return;const w=$('stage').clientWidth,h=$('stage').clientHeight;let x=96,y=40;
  if(box.dataset.at==='part'){const c=box._part.c.clone().project(C),r=box._part.r/(C.position.distanceTo(box._part.c)*Math.tan(THREE.MathUtils.degToRad(C.fov/2)))*h/2;
    x=(c.x+1)/2*w+r*.35;y=(1-c.y)/2*h+r*.1}
  box.style.transform=`translate(${Math.round(Math.max(8,Math.min(w-box._w-8,x)))}px,${Math.round(Math.max(8,Math.min(h-box._h-($('say').hidden?52:74+$('say').offsetHeight),y)))}px)`}

/* A new section opens as in a film (user decision 2026-12-25): the whole model, its parts light up, the camera goes in. */
let intro=null;
function lastShapes(){if(!(M._lastShapes instanceof Map)){M._lastShapes=new Map();M.operations.forEach(o=>{const f=M.frames[o.id];if(f?.t?.length)M._lastShapes.set(objName(o),f)});if(!(M._hidden instanceof Set))blendBuilt(0)}return M._lastShapes}
// The parts a step range works on, as they end up. Shapes that only cut are left out, unless there is nothing else.
function shapesOf(names){const all=[...names].filter(n=>lastShapes().has(n)),seen=all.filter(n=>!M._hidden.has(n));return (seen.length?seen:all).map(n=>lastShapes().get(n))}
function ballOf(shapes){const b=new THREE.Box3(),v=new THREE.Vector3();for(const m of shapes)for(let k=0;k<m.v.length;k+=3)b.expandByPoint(v.set(m.v[k],m.v[k+1],m.v[k+2]));
  return {c:b.getCenter(new THREE.Vector3()),r:b.getSize(new THREE.Vector3()).length()/2||bounds(M).r}}
// Purple parts drawn over the rest, so a part inside a casing is seen too.
function lit(shapes){const g=new THREE.Group();for(const m of shapes)g.add(group({...m,s:[],e:[]},false,PURPLE));
  g.traverse(o=>{if(o.material){o.material.transparent=true;o.material.polygonOffset=false;o.renderOrder=o.isMesh?20:21}});return g}
const INTRO={whole:.8,light:1.1,hold:2.2,end:3.6};
function startIntro(g){endIntro();if(!S||!CT||matchMedia('(prefers-reduced-motion: reduce)').matches)return;const s=sections()[g],shapes=shapesOf(new Set(runsIn(s).map(r=>r.name)));if(!s||!shapes.length)return;
  const whole=bounds(M),near=ballOf(shapes),dir=new THREE.Vector3(.52,-.72,.46).normalize(),far=r=>r/Math.sin(Math.min(THREE.MathUtils.degToRad(C.fov/2),Math.atan(Math.tan(THREE.MathUtils.degToRad(C.fov/2))*C.aspect)));
  intro={t:0,parts:lit(shapes),ghost:goalGhost().clone(),from:[CT.target.clone(),C.position.clone()],whole:[whole.c,whole.c.clone().addScaledVector(dir,far(whole.r))],
    near:[near.c,near.c.clone().addScaledVector(dir,far(Math.max(near.r*1.15,whole.r*.12)))]};
  S.add(intro.parts,intro.ghost);camGoal=null;$('secTitle').innerHTML=`<b>${esc(secLabel(s).replace('Section ',''))}</b>${esc(s.title)}`;$('secTitle').hidden=false;showCue(0);Voice.say(M.id+'|s'+g,s.title+'.');stepIntro(0)}
function stepIntro(dt){const n=intro;n.t+=dt;const ease=x=>{x=Math.max(0,Math.min(1,x));return x<.5?2*x*x:1-2*(1-x)**2},t=n.t;
  const [a,b,k]=t<INTRO.hold?[n.from,n.whole,ease(t/INTRO.whole)]:[n.whole,n.near,ease((t-INTRO.hold)/(INTRO.end-INTRO.hold-.2))];
  CT.target.lerpVectors(a[0],b[0],k);C.position.lerpVectors(a[1],b[1],k);
  const on=t<INTRO.whole?0:t<INTRO.light?(t-INTRO.whole)/(INTRO.light-INTRO.whole):t<INTRO.hold?.78+.22*Math.cos((t-INTRO.light)*Math.PI*2/.55):1;
  n.parts.traverse(o=>{if(o.material)o.material.opacity=on});
  if(t>=INTRO.end)endIntro()}
function endIntro(){if(!intro)return;S.remove(intro.parts,intro.ghost);intro=null;camStep=-1;$('secTitle').hidden=true;cueShown=''}

/* Where a part is: the whole model see-through, the chapter a little darker, the part in purple */
const partKey=name=>M.id+'|where|'+chapters()[sections()[secSel].ch].start+'|'+name;
function partPicture(name){const s=sections()[secSel],key=partKey(name);if(thumbs[key])return thumbs[key];if(!window.THREE||!lastShapes().has(name))return '';
  const c=chapters()[s.ch],names=new Set();for(let i=c.start;i<=c.end;i++)names.add(objName(M.operations[i]));
  const sc=new THREE.Scene();lights(sc);sc.add(goalGhost().clone());
  for(const n of names)if(n!==name&&lastShapes().has(n)&&!M._hidden.has(n)){const g=group({...lastShapes().get(n),s:[],e:[]},false);g.traverse(o=>{if(o.material){o.material.transparent=true;o.material.opacity=o.isMesh?.14:.3;o.material.depthWrite=false}});sc.add(g)}
  const me=lit([lastShapes().get(name)]);sc.add(me);
  const {c:at,r}=ballOf(shapesOf(names)),w=240,h=180,cam=new THREE.PerspectiveCamera(30,w/h,r/50,r*60);cam.up.set(0,0,1);cam.position.copy(at).addScaledVector(new THREE.Vector3(.52,-.72,.46).normalize(),r/Math.sin(Math.PI/12)*.93);cam.lookAt(at);
  if(!thumbR)thumbR=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});thumbR.setSize(w,h);thumbR.setClearColor(0xf1eff8);thumbR.render(sc,cam);return thumbs[key]=thumbR.domElement.toDataURL('image/jpeg',.85)}

{ // controls of the editing screen
  const line=$('line'),at=e=>{const r=line.getBoundingClientRect();endIntro();stopAt=null;seek(Math.max(0,Math.min(.9999,(e.clientX-r.left)/r.width))*TOTAL,true)};let drag=false;
  line.onpointerdown=e=>{drag=true;line.setPointerCapture(e.pointerId);at(e)};line.onpointermove=e=>{if(drag)at(e)};line.onpointerup=line.onpointercancel=()=>{drag=false};
  wireVoice();
  $('undoB').onclick=undoOutline;
  document.addEventListener('pointerdown',e=>{if(rowMenu&&!rowMenu.contains(e.target)&&!e.target.closest('.more'))closeRowMenu()});
  for(const id of ['cue','modePill','secTitle','say']){const el=document.createElement('div');el.id=id;el.hidden=true;$('stage').append(el)}
}
