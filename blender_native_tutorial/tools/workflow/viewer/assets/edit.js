/* ----- Editing screen of a recorded Blender lesson (user decision 2026-12-25): one player, one timeline, and an
   outline whose open section shows its parts as cards. A card says what to do, which tools it takes and in which mode;
   the author marks what the learner should notice. The first round of marks comes from the AI. ----- */
const recorded=()=>!!M?.provenance?.history_limit;
const TOOL_ICON={Cylinder:'<ellipse cx="12" cy="6" rx="6.5" ry="2.8"/><path d="M5.5 6v12c0 1.5 2.9 2.8 6.5 2.8s6.5-1.3 6.5-2.8V6"/>',Cube:'<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.500l8 4.5 8-4.500M12 12v9"/>',
  Cone:'<path d="M12 3L5 18M12 3l7 15"/><ellipse cx="12" cy="18" rx="7" ry="2.8"/>',Sphere:'<circle cx="12" cy="12" r="8.5"/><ellipse cx="12" cy="12" rx="8.5" ry="3"/>',Circle:'<circle cx="12" cy="12" r="8"/>',Plane:'<path d="M7 7h14l-4 10H3z"/>',Torus:'<ellipse cx="12" cy="12" rx="9" ry="6"/><ellipse cx="12" cy="11.5" rx="3.5" ry="1.8"/>',
  Scale:'<rect x="4" y="12" width="8" height="8"/><path d="M11 13l8-8M13 5h6v6"/>',Rotate:'<path d="M19 12a7 7 0 1 1-2.5-5.400M17 2.500v4.600h-4.6"/>',
  Move:'<path d="M12 3v18M3 12h18M9.5 5.500L12 3l2.5 2.500M9.5 18.500L12 21l2.5-2.500M5.5 9.500L3 12l2.5 2.500M18.5 9.500L21 12l-2.5 2.5"/>',
  Inset:'<rect x="3.5" y="3.5" width="17" height="17"/><rect x="8" y="8" width="8" height="8"/>',Extrude:'<path d="M4 20h16v-6H4zM12 14V3M8.5 6.500L12 3l3.5 3.5"/>',
  Boolean:'<path d="M14.5 9.500V4H4v10.500h5.5"/><rect x="9.5" y="9.5" width="10.5" height="10.5" stroke-dasharray="2.5 2"/>',Bevel:'<path d="M4 20V11l7-7h9v16z"/>',
  Mirror:'<path d="M12 3v18" stroke-dasharray="2.5 2"/><path d="M9 7v10H3zM15 7v10h6z"/>',Array:'<rect x="3" y="9" width="5" height="6"/><rect x="9.5" y="9" width="5" height="6"/><rect x="16" y="9" width="5" height="6"/>',
  Duplicate:'<rect x="4" y="4" width="11" height="11"/><path d="M9 18v2h11V9h-2"/>',Join:'<circle cx="9" cy="12" r="5.5"/><circle cx="15" cy="12" r="5.5"/>',Delete:'<path d="M6 6l12 12M18 6L6 18"/>',
  'Loop Cut':'<rect x="4" y="5" width="16" height="14"/><path d="M12 5v14"/>',view:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  mode:'<path d="M6 6h12v12H6z"/><g fill="currentColor"><circle cx="6" cy="6" r="2"/><circle cx="18" cy="6" r="2"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/></g>'};
const toolIcon=(k,z=20)=>`<svg viewBox="0 0 24 24" width="${z}" height="${z}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">${TOOL_ICON[k]||'<circle cx="12" cy="12" r="5.5"/>'}</svg>`;
const keyCaps=k=>k.split(' ').map(x=>`<kbd>${x}</kbd>`).join(' ');
let preview=false,exactOpen=false,cueWish=null,cueShown='',rowMenu=null;

/* What is emphasized in step i: {tool, view, mode}. The author's choice, over the AI's, over the plain rule. */
function firstRound(){return M._firstRound instanceof Map?M._firstRound:(M._firstRound=Emphasis.firstRound(M.operations))}
function aiRound(o){const a=wordOf(o)?.emphasize;return Array.isArray(a)?Object.fromEntries(a.map(k=>[k,true])):null}
function emphasisOf(i){const o=M.operations[i];return Emphasis.merge(aiRound(o)||firstRound().get(i),st().steps[o.id])}
function setEmphasis(i,kind,value){const id=M.operations[i].id,x=st().steps[id]||(st().steps[id]={});(x.emphasis||(x.emphasis={}))[kind]=value;persist()}
function emphasisExport(){const out={};M.operations.forEach((o,i)=>{const key=stepKey(o),e=emphasisOf(i);if(key&&Object.keys(e).length)out[key]={...out[key],...e}});return out}
// For the AI: is this tool new here, and does the step change mode?
function stepNews(m,o){const i=m.operations.indexOf(o),mode=Emphasis.mode(o);if(!(m._newTools instanceof Map))m._newTools=Emphasis.firstRound(m.operations);
  return {...(m._newTools.get(i)?.tool?{newTool:true}:{}),...(i&&Emphasis.mode(m.operations[i-1])!==mode?{enters:mode}:{})}}

/* The camera of an emphasized view, relative to the part, so it also fits another window size. */
function cameraNow(){const b=stepBox(cur)||bounds(M),t=camGoal?.t||CT.target,p=camGoal?.pos||C.position,v=p.clone().sub(t),round=a=>a.map(x=>+x.toFixed(3));
  return {d:round(v.clone().normalize().toArray()),k:+(v.length()/b.r).toFixed(3),o:round(t.clone().sub(b.c).divideScalar(b.r).toArray())}}
function keepView(){if(recorded()&&!playing&&!preview&&emphasisOf(cur).view)setEmphasis(cur,'view',cameraNow())}

/* Choosing a step shows it once: it plays to its end and stops there, on the finished shape. */
let stopAt=null;
function playStep(i){seek(T[i].start+.01,true);if(matchMedia('(prefers-reduced-motion: reduce)').matches){playing=false;stopAt=null;seek(T[i].end-.02,true)}else{playing=true;stopAt=T[i].end-.02}setPlay()}

/* Outline and cards */
// Written text with a part's file name ("CylHole2") says it in words ("cylinder hole 2").
function plain(s){if(!(M._names instanceof Map))M._names=new Map([...new Set(M.operations.map(objName))].filter(n=>n&&/[a-z][A-Z]|\d|[._]/.test(n)).sort((a,b)=>b.length-a.length).map(n=>[n,Emphasis.partTitle(n).toLowerCase()]));
  let t=String(s||'');for(const [n,w] of M._names)t=t.split(n).join(w);return t.replace(/^./,c=>c.toUpperCase())}
const titleOf=i=>plain(text(M.operations[i]).title||Emphasis.tool(M.operations[i]).name);
function partsIn(s){const by=new Map();for(let i=s.start;i<=s.end;i++){const n=objName(M.operations[i]);if(!by.has(n))by.set(n,[]);by.get(n).push(i)}return by}
function sayOf(i){const o=M.operations[i],t=text(o);return plain(t.do||t.why||Emphasis.tool(o).say)}
const partImg=n=>{const have=thumbs[partKey(n)];return `<img alt="" data-part-pic="${esc(n)}"${have?` src="${have}"`:''}>`};
function cardHtml(name,steps){const o=M.operations[cur],t=text(o),e=emphasisOf(cur),ai=aiRound(o),mine=st().steps[o.id]?.emphasis||{},ed=!preview,exact=t.how||'';
  const button=(k,label,icon,tip)=>`<button type="button" data-emph="${k}" aria-pressed="${!!e[k]}" title="${tip}">${toolIcon(icon,17)}${label}${e[k]&&ai?.[k]&&mine[k]===undefined?'<em title="Chosen by the AI. Click to remove.">AI</em>':''}</button>`;
  return `<div class="card" data-part="${esc(name)}"><div class="top">${partImg(name)}<div><p class="pn">${esc(Emphasis.partTitle(name))}</p>
    <p class="doit" contenteditable="${ed}" data-f="title" data-id="${o.id}">${esc(titleOf(cur))}</p><p class="say" contenteditable="${ed}" data-f="do" data-id="${o.id}">${esc(sayOf(cur))}</p></div>${moreButton('part',steps[0],Emphasis.partTitle(name))}</div>
    <div class="emr"><span>Emphasize</span>${button('tool','Tool',Emphasis.tool(o).name,'Show the tool and its key large')}${button('view','View','view','Turn the model to the angle you want, then click')}${button('mode','Mode','mode','Remind the learner which mode this is in')}</div>
    ${Emphasis.rows(M.operations,steps).map(r=>`<div class="md"><small>${r.mode}</small><div>${r.tiles.map(x=>{const n=x.steps.filter(i=>Emphasis.tool(M.operations[i]).name===x.name).length;
      return `<button type="button" class="tb${x.steps.includes(cur)?' on':''}${x.steps.some(i=>emphasisOf(i).tool)?' hot':''}" data-seek="${x.steps[0]}">${toolIcon(x.name,22)}${esc(x.name)}${n>1?' ×'+n:''}${x.key||x.modifier?`<small>${x.key||'Modifier'}</small>`:''}</button>`}).join('')}</div></div>`).join('')}
    ${exact?`<details${exactOpen?' open':''}><summary>Exact sizes and shortcuts</summary><p contenteditable="${ed}" data-f="how" data-id="${o.id}">${esc(exact)}</p></details>`:''}</div>`}
function partRow(name,steps){const tools=[...new Set(steps.map(i=>Emphasis.tool(M.operations[i]).name).filter(n=>n!=='Apply'))],em=steps.some(i=>Object.keys(emphasisOf(i)).length);
  return `<div class="pc${em?' em':''}" data-part="${esc(name)}" data-seek="${steps[0]}">${partImg(name)}<div><button type="button" class="pick">${esc(Emphasis.partTitle(name))}</button><div class="ti" title="${esc(tools.join(', '))}">${tools.map(k=>toolIcon(k)).join('')}</div></div><span class="mk"${em?' title="Something here is emphasized"':''}>${em?'★':''}</span>${moreButton('part',steps[0],Emphasis.partTitle(name))}</div>`}
const moreButton=(kind,start,name)=>`<button type="button" class="more" data-more="${kind}" data-start="${start}" aria-label="Change ${esc(name)}">⋯</button>`;
function renderEdit(){const box=$('notes'),scroll=box.scrollTop,secs=sections(),chs=chapters();secSel=Math.max(0,Math.min(secSel,secs.length-1));notesLocation='section:'+secSel;clearInterval(gifTimer);
  if(M.content.assemblies&&!M.byRule)wordSections(secSel);
  $('outB').hidden=!(M.blender_lesson||M.content.assemblies);$('undoB').hidden=treeModel!==M.id||!treeUndo.length;$('cols').classList.toggle('preview',preview);
  const open=secs[secSel],part=objName(M.operations[cur]);
  const row=(cls,on,num,title,seek,kind,start)=>`<div class="r ${cls}${on?' on':''}"><button type="button" class="go" data-open="${seek}" aria-expanded="${on}"><span>${on?'▾':'▸'}</span><b>${num}</b><span class="name" data-name="${kind}:${start}">${esc(title)}</span></button>${moreButton(kind,start,title)}</div>`;
  box.innerHTML='<div class="ol">'+chs.map((c,k)=>row('c',k===open.ch,k+1,c.title,secs.findIndex(s=>s.ch===k),'chapter',c.start)+(k!==open.ch?'':secs.map((s,g)=>s.ch!==k?'':
    row('s',g===secSel,secLabel(s).replace('Section ',''),s.title,g,'section',s.start)+(g!==secSel?'':`<div class="kids">${[...partsIn(s)].map(([n,steps])=>n===part?cardHtml(n,steps):partRow(n,steps)).join('')}</div>`)).join(''))).join('')+'</div>';
  box.scrollTop=scroll;wireEdit(box);
  renderLine();cueShown='';showCue(Math.min(.999,(time-T[cur].start)/(T[cur].end-T[cur].start)))}   // new words and marks show everywhere at once
function wireEdit(box){loadNoteThumbs(box);
  box.querySelectorAll('[data-open]').forEach(b=>b.onclick=e=>{if(e.target.isContentEditable)return;const g=+b.dataset.open;endIntro();playStep(sections()[g].start);startIntro(g)});
  box.querySelectorAll('[data-seek]').forEach(b=>b.onclick=e=>{if(e.target.closest('.more'))return;endIntro();playStep(+b.dataset.seek)});
  box.querySelectorAll('[data-emph]').forEach(b=>b.onclick=()=>{const k=b.dataset.emph,on=!emphasisOf(cur)[k];setEmphasis(cur,k,on&&k==='view'?cameraNow():on);cueWish=on?k:null;camStep=k==='view'&&!on?-1:camStep;
    renderLine();renderEdit();showCue(0);box.querySelector(`[data-emph="${k}"]`)?.focus()});
  box.querySelectorAll('.card [data-f]').forEach(el=>{el.onfocus=()=>{playing=false;setPlay()};el.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();el.blur()}};
    el.onblur=()=>{const {id,f}=el.dataset,v=el.textContent.trim(),x=st().steps[id]||{},i=M.operations.findIndex(o=>o.id===id),shown=f==='do'?sayOf(i):f==='title'?titleOf(i):text(M.operations[i])[f];
      if(v===shown)return;if(v)st().steps[id]={...x,[f]:v};else{delete x[f];if(!Object.keys(x).length)delete st().steps[id]}persist();cueShown='';if(!v)renderEdit()}});
  box.querySelectorAll('.card details').forEach(d=>d.ontoggle=()=>{exactOpen=d.open});
  box.querySelectorAll('.more').forEach(b=>b.onclick=e=>{e.stopPropagation();openRowMenu(b)})}
function syncEdit(fromUser){const g=secOf(cur),moved=g!==secSel;secSel=g;cueWish=null;
  if(moved)renderHier();
  // typing in the card is never thrown away by playback; typing pauses it
  renderNotes();revealCard();
  if(moved&&playing&&!fromUser)startIntro(g)}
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
function showCue(p){const box=$('cue'),pill=$('modePill');if(intro){box.hidden=pill.hidden=true;cueShown='';return}
  const e=emphasisOf(cur),o=M.operations[cur],t=Emphasis.tool(o),mode=Emphasis.mode(o);
  const kind=cueWish&&e[cueWish]?cueWish:e.mode&&(p<.4||!e.tool&&!e.view)?'mode':e.tool?'tool':e.view?'view':'',key=cur+kind+!!e.mode;
  if(key===cueShown)return;cueShown=key;
  pill.hidden=!e.mode;pill.textContent=mode+' ▾';pill.classList.toggle('edit',mode==='Edit Mode');box.hidden=!kind;if(!kind)return;
  const say={tool:()=>`${esc(titleOf(cur))}<small>${esc(t.name)}${t.key?' ▸ press '+keyCaps(t.key):t.modifier?' ▸ Modifiers tab':''}</small>`,
    view:()=>'Look at this side<small>hold the mouse wheel and drag</small>',mode:()=>`${mode}<small>press <kbd>Tab</kbd></small>`}[kind]();
  box.dataset.at=kind==='mode'?'pill':'part';
  box.innerHTML='<svg width="36" height="42" viewBox="0 0 40 46"><path d="M3 2v34l9-8 7 15 7-3-7-15h13z" fill="#7047cc" stroke="#fff" stroke-width="2.5"/></svg><div class="bb">'+say+'</div>';
  const b=box.lastElementChild;box._w=b.offsetWidth+30;box._h=b.offsetHeight+34;box._part=stepBox(cur)||bounds(M)}
function moveCue(){const box=$('cue');if(box.hidden||!box._part)return;const w=$('stage').clientWidth,h=$('stage').clientHeight;let x=96,y=40;
  if(box.dataset.at==='part'){const c=box._part.c.clone().project(C),r=box._part.r/(C.position.distanceTo(box._part.c)*Math.tan(THREE.MathUtils.degToRad(C.fov/2)))*h/2;
    x=(c.x+1)/2*w-r*.1;y=(1-c.y)/2*h+r*.6}
  box.style.transform=`translate(${Math.round(Math.max(8,Math.min(w-box._w-8,x)))}px,${Math.round(Math.max(8,Math.min(h-box._h-52,y)))}px)`}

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
function startIntro(g){endIntro();if(!S||!CT||matchMedia('(prefers-reduced-motion: reduce)').matches)return;const s=sections()[g],shapes=shapesOf(partsIn(s).keys());if(!s||!shapes.length)return;
  const whole=bounds(M),near=ballOf(shapes),dir=new THREE.Vector3(.52,-.72,.46).normalize(),far=r=>r/Math.sin(Math.min(THREE.MathUtils.degToRad(C.fov/2),Math.atan(Math.tan(THREE.MathUtils.degToRad(C.fov/2))*C.aspect)));
  intro={t:0,parts:lit(shapes),ghost:goalGhost().clone(),from:[CT.target.clone(),C.position.clone()],whole:[whole.c,whole.c.clone().addScaledVector(dir,far(whole.r))],
    near:[near.c,near.c.clone().addScaledVector(dir,far(Math.max(near.r*1.15,whole.r*.12)))]};
  S.add(intro.parts,intro.ghost);camGoal=null;$('secTitle').innerHTML=`<b>${esc(secLabel(s).replace('Section ',''))}</b>${esc(s.title)}`;$('secTitle').hidden=false;showCue(0);stepIntro(0)}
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
  const line=$('line'),at=e=>{const r=line.getBoundingClientRect();endIntro();seek(Math.max(0,Math.min(.9999,(e.clientX-r.left)/r.width))*TOTAL,true)};let drag=false;
  line.onpointerdown=e=>{drag=true;line.setPointerCapture(e.pointerId);at(e)};line.onpointermove=e=>{if(drag)at(e)};line.onpointerup=line.onpointercancel=()=>{drag=false};
  const [ed,pv]=$('modeSwitch').children,set=v=>{preview=v;ed.setAttribute('aria-pressed',String(!v));pv.setAttribute('aria-pressed',String(v));closeRowMenu();renderNotes()};
  ed.onclick=()=>set(false);pv.onclick=()=>set(true);$('undoB').onclick=undoOutline;
  document.addEventListener('pointerdown',e=>{if(rowMenu&&!rowMenu.contains(e.target)&&!e.target.closest('.more'))closeRowMenu()});
  for(const id of ['cue','modePill','secTitle']){const el=document.createElement('div');el.id=id;el.hidden=true;$('stage').append(el)}
}
