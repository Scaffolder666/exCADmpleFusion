/* A callout (user decision 2026-12-28): the author clicks a spot on the model and writes a sentence about it. When the
   step is done, the sentence stands beside the model with a line to that spot, and is spoken. */
let picking=null;   // the step whose spot is being chosen
const calloutIcon=z=>`<svg class="bi" viewBox="0 0 20 20" width="${z}" height="${z}" aria-hidden="true"><path d="M2.500 3h9v6h-9zM11.500 6H15v7" fill="none" stroke="#fff" stroke-width="1.600"/><circle cx="15" cy="15" r="2.200" fill="#f59e0b"/></svg>`;
function startPick(i){if(picking===i){endPick();return}endIntro();playing=false;stopAt=null;setPlay();seek(T[i].done-.02,true);picking=i;$('stage').classList.add('pick');cueShown='';showCue()}
function endPick(){picking=null;$('stage').classList.remove('pick');cueShown='';showCue()}
// The spot under the pointer: on the part being made if it is there, even behind another one, else on the nearest part.
function spotAt(x,y){const b=R.domElement.getBoundingClientRect(),ray=new THREE.Raycaster();ray.setFromCamera(new THREE.Vector2((x-b.left)/b.width*2-1,1-(y-b.top)/b.height*2),C);
  for(const g of [obj,ctxObj]){if(!g)continue;g.updateMatrixWorld(true);const m=[];g.traverse(o=>{if(o.isMesh)m.push(o)});const hit=ray.intersectObjects(m,false)[0];if(hit)return hit.point.toArray().map(v=>+v.toPrecision(6))}
  return null}
function wireCallout(){const el=R.domElement;let from=null;
  el.addEventListener('pointerdown',e=>{from=[e.clientX,e.clientY]});
  el.addEventListener('pointerup',e=>{if(picking===null||!from||Math.hypot(e.clientX-from[0],e.clientY-from[1])>5)return;   // a drag turns the view
    const i=picking,at=spotAt(e.clientX,e.clientY);if(!at)return;endPick();setEmphasis(i,'callout',{at});retime(i,'callout');
    const p=$('notes').querySelector('.clip[data-clip=callout] p');if(p){p.focus();getSelection().selectAllChildren(p)}});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&picking!==null)endPick()})}
$('stage').insertAdjacentHTML('beforeend','<div id="callout" hidden><svg aria-hidden="true"><path/><circle r="6"/></svg><p></p></div>');
function showCallout(c){const box=$('callout');box.hidden=!c;if(!c){box._at=null;return}
  box.querySelector('p').textContent=c.say;box._at=new THREE.Vector3(...emphasisOf(cur).callout.at);box._left=null;
  if(!inPicture(box._at)){const b=stepBox(cur),v=C.position.clone().sub(CT.target),c=b?b.c.clone().lerp(box._at,.5):box._at.clone();camGoal={t:c,pos:c.clone().add(v.setLength(Math.max(v.length(),(b?b.c.distanceTo(box._at):0)*2.6))),k:0}}
  moveCallout()}
function inPicture(at){const q=at.clone().project(C);return Math.abs(q.x)<.92&&q.y<.92&&q.y>-.8}
// The sentence stays on the side with more room; only its line follows the spot while the view turns.
function moveCallout(){const box=$('callout');if(box.hidden||!box._at)return;const w=$('stage').clientWidth,h=$('stage').clientHeight,q=box._at.clone().project(C),x=(q.x+1)/2*w,y=(1-q.y)/2*h,p=box.querySelector('p');
  if(box._left===null||(box._left?x<w*.38:x>w*.62))box._left=x>w/2;
  const pw=p.offsetWidth,ph=p.offsetHeight,px=box._left?w*.05:w*.95-pw,py=y>ph+h*.06+40?h*.06:Math.min(h-ph-64,y+60),my=py+ph/2,side=box._left?px+pw:px;
  p.style.transform=`translate(${Math.round(px)}px,${Math.round(py)}px)`;
  box.querySelector('path').setAttribute('d',(box._left?x>side+10:x<side-10)?`M${side} ${my}H${x}V${y}`:`M${Math.max(px+14,Math.min(px+pw-14,x))} ${y>my?py+ph:py}L${x} ${y}`);
  const c=box.querySelector('circle');c.setAttribute('cx',x);c.setAttribute('cy',y)}
