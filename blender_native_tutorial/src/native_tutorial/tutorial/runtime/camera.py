"""Pure camera-guidance policy (F14). No Blender API.

The teacher may smoothly re-frame the learner's view only at the start of a
design chapter or at a first-visit Next stop, and never while the learner is
navigating or modeling. This module only computes targets and easing.
"""
import math

DEFAULT_EYE=(0.45,-0.72,0.53)   # 3/4 view: front-right, above
LEARNER_GRACE=1.5               # seconds of learner silence before refocusing
FOCUS_SECONDS=0.9
IN_SIGHT=.12                    # a face seen flatter than this (about 7 degrees) is as good as hidden


def _add(a,b):return tuple(x+y for x,y in zip(a,b))
def _sub(a,b):return tuple(x-y for x,y in zip(a,b))
def _cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def _mul(a,s):return tuple(x*s for x in a)
def _dot(a,b):return sum(x*y for x,y in zip(a,b))
def _len(a):return math.sqrt(_dot(a,a))


def normalize(v):
    n=_len(v)
    return tuple(x/n for x in v) if n>1e-9 else None


def bounds(points):
    points=list(points)
    if not points:return None
    lo=tuple(min(p[i] for p in points) for i in range(3))
    hi=tuple(max(p[i] for p in points) for i in range(3))
    return lo,hi


def sphere(points):
    b=bounds(points)
    if b is None:return None
    lo,hi=b
    center=_mul(_add(lo,hi),.5)
    return center,max(.05,_len(_sub(hi,lo))/2)


def selection_points(frame):
    """Actual selected native geometry: face corners or selected edge ends."""
    verts=frame.get('vertices',[]);ids=set()
    for f in frame.get('selected_faces',[]):
        if isinstance(f,int) and 0<=f<len(frame.get('faces',[])):ids.update(frame['faces'][f])
    for e in frame.get('selected_edges',[]):ids.update(e)
    return [verts[i] for i in ids if isinstance(i,int) and 0<=i<len(verts)]


def selection_normal(frame):
    """Area-weighted (Newell) normal of the selected faces, or None."""
    verts=frame.get('vertices',[]);total=(0.,0.,0.)
    for f in frame.get('selected_faces',[]):
        if not (isinstance(f,int) and 0<=f<len(frame.get('faces',[]))):continue
        face=[verts[i] for i in frame['faces'][f] if 0<=i<len(verts)]
        n=[0.,0.,0.]
        for a,b in zip(face,face[1:]+face[:1]):
            n[0]+=(a[1]-b[1])*(a[2]+b[2]);n[1]+=(a[2]-b[2])*(a[0]+b[0]);n[2]+=(a[0]-b[0])*(a[1]+b[1])
        total=_add(total,n)
    return normalize(total)


def is_line(frame):
    """Nothing but points and lines yet: an outline that is being drawn."""
    return bool(frame.get('vertices')) and not frame.get('faces')


def draws_side(step):
    """One point is pulled out, and leaves a line behind."""
    return step.get('operator')=='mesh.extrude_region_move' and bool(step.get('frames')) and is_line(step['frames'][0])


def outline_view(steps,index):
    """(which way the outline drawn at this step will face, all its corners) once it is filled, or None when nothing is drawn."""
    step=steps[index];after=steps[index+1] if index+1<len(steps) else {}
    if step.get('operator')=='object.primitive_add' and after.get('operator')=='mesh.draw_outline' and after.get('object')==step.get('object') and after['args']['start']:
        return outline_view(steps,index+1)          # the small shape the outline starts from
    if step.get('mode')=='OBJECT' or not step.get('frames') or not (step.get('operator')=='mesh.draw_outline' or is_line(step['frames'][0]) or is_line(step['frames'][-1])):return None
    drawn=step['frames'][-1]['vertices']
    for s in steps[index:]:
        if s.get('object')!=step.get('object'):return None
        last=s['frames'][-1]
        if s.get('mode')=='OBJECT':break          # half an outline: Screw turns it as it is
        if not is_line(last):
            n=selection_normal({**last,'selected_faces':list(range(len(last.get('faces',[]))))})
            return (n,last['vertices']) if n else None
        drawn=last['vertices']
    if not turned_shape(steps,steps.index(s)):return None
    a=drawn[0];b=max(drawn,key=lambda v:_len(_sub(v,a)));n=max((_cross(_sub(b,a),_sub(v,a)) for v in drawn),key=_len)
    n=normalize(n)
    return (n if _dot(n,(.9,-1.,.8))>0 else _mul(n,-1),drawn) if n else None         # seen from the front, the right or above


def turned_shape(steps,index):
    """What half an outline becomes once Screw turned it round and its settings are right, at the steps that do this; None at all others."""
    def about(i,op):return 0<=i<len(steps) and steps[i].get('operator')==op and steps[i].get('object')==steps[index].get('object')
    first=index
    while about(first,'object.modifier_set'):first-=1
    if not about(first,'object.modifier_add') or (steps[first].get('args') or {}).get('type')!='SCREW':return None
    last=first
    while about(last+1,'object.modifier_set'):last+=1
    return steps[last]['frames'][-1].get('shown')


def edges_normal(frame):
    """Which way Blender's handle stands on selected edges: the middle of the directions of their corners; None
    where these cancel out (the four upright edges of a box): then it stands on any side."""
    verts,faces=frame.get('vertices',[]),frame.get('faces',[]);total=(0.,0.,0.)
    normals=[selection_normal({**frame,'selected_faces':[i]}) for i in range(len(faces))]
    corners=sorted({v for e in frame.get('selected_edges',[]) for v in e})
    for i in corners:
        corner=(0.,0.,0.)
        for f,n in zip(faces,normals):
            if n is None or i not in f:continue
            at=f.index(i);a,b=(normalize(_sub(verts[f[k%len(f)]],verts[i])) for k in (at-1,at+1))
            if a and b:corner=_add(corner,_mul(n,math.acos(max(-1.,min(1.,_dot(a,b))))))
        total=_add(total,normalize(corner) or (0.,0.,0.))
    return normalize(total) if _len(total)>.05*len(corners) else None


def turning_drag(normal,eye):
    """(right, up) on screen, length 1: which way to drag the view so that a face looking along `normal`
    comes to the front. eye: the direction toward the learner's eye."""
    n,e=normalize(normal),normalize(eye)
    yaw=math.atan2(n[1],n[0])-math.atan2(e[1],e[0]) if abs(n[2])<.98 else 0.      # straight up or down: only tilt
    yaw=(yaw+math.pi)%math.tau-math.pi
    x,y=-yaw,math.asin(max(-1.,min(1.,e[2])))-math.asin(max(-1.,min(1.,n[2])))
    size=math.hypot(x,y)
    return (x/size,y/size) if size>1e-6 else (1.,0.)


PULL_ANGLE=math.radians(50)


def pulling_eye(normal,eye,steep=.87,angle=PULL_ANGLE):
    """From where to look when something is pulled along `normal`, or None when `eye` will do. Pulled toward the
    eye, nothing moves on the screen: then the view leans to the side it already leans to."""
    n,e=normalize(normal),normalize(eye)
    if n is None or e is None or abs(_dot(n,e))<steep:return None
    if _dot(n,e)<0:e=_mul(e,-1)
    side=_sub(e,_mul(n,_dot(n,e)))
    if _len(side)<.05:side=_sub((0,0,1),_mul(n,n[2])) if abs(n[2])<.9 else (0.,-1.,0.)
    return _add(_mul(n,math.cos(angle)),_mul(normalize(side),math.sin(angle)))


def edges_eye(frame,eye):
    """From where to look when several edges are clicked, or None when `eye` shows them all (or nothing does): each edge
    needs a face beside it that looks this way. The nearest such side, rather from above than from below."""
    faces=frame.get('faces',[]);normals=[selection_normal({**frame,'selected_faces':[i]}) for i in range(len(faces))];beside=[]
    for edge in frame.get('selected_edges',[]):
        beside.append([n for f,n in zip(faces,normals) if n and any({a,b}==set(edge) for a,b in zip(f,list(f[1:])+[f[0]]))])
    e=normalize(eye)
    if not beside or not all(beside) or e is None:return None
    clear=lambda v:min(max(_dot(n,v) for n in ns) for ns in beside)
    if clear(e)>=.12:return None
    ways=[(math.cos(h)*math.cos(a),math.cos(h)*math.sin(a),math.sin(h)) for h in (math.radians(d) for d in range(-40,71,10)) for a in (math.radians(15*k) for k in range(24))]
    ways=[v for v in ways if clear(v)>=.2]
    return max(ways,key=lambda v:_dot(v,e)+.5*min(0.,v[2])) if ways else None


def drawing_eye(normal,eye,free=None,seen=None):
    """From where to look when a shape is drawn on a face that looks along `normal`, or None when `eye` will do: the face
    has to be seen well enough to draw on it, and not from straight above, or the height has no way to go on the screen. free: from there no other part
    is in front of it; the learner's own view stays only when it is much like it, and shows as much of the drag (`seen`: corners_eye)."""
    n,e=normalize(normal),normalize(eye)
    if n is None or e is None or .5<=_dot(n,e)<=.8 and (free is None or _dot(e,normalize(free))>.85 and (seen is None or seen(e)>=min(6,seen(normalize(free))))):return None
    if free is not None:return normalize(free)
    side=_sub(e,_mul(n,_dot(n,e)))
    if _len(side)<.05:side=_sub((0,0,1),_mul(n,n[2])) if abs(n[2])<.9 else (0.,-1.,0.)
    return _add(_mul(n,.68),_mul(normalize(side),.73))


def corners_eye(normal,eye,seen):
    """`eye`, the way the lesson looks at a face to draw on, or the nearest one from which more of the drag is in sight. seen(v): how much
    of it is, from there: 4 for a corner to start at, 2 more for the one across, 1 more for the top above it."""
    n,e=normalize(normal),normalize(eye);now=seen(e)
    if now>=6:return e
    ways=[(math.cos(h)*math.cos(a),math.cos(h)*math.sin(a),math.sin(h)) for h in map(math.radians,(0,12,25,40,55)) for a in (math.radians(10*k) for k in range(36))]
    ways=sorted((v for v in ways if .25<=_dot(n,v)<=.85),key=lambda v:-_dot(v,e));best=None
    for v in ways:
        much=seen(v)
        if much>max(now,best[0] if best else 0):best=(much,v)
        if much>=6:break
    return best[1] if best else e


def handle_eye(axis,eye):
    """The same for Blender's arrows and boxes, or None when this one can be taken from here. Else the nearest view,
    from above or below as now, in which all three can: the next directions of the same part need no other view."""
    a,e=normalize(axis),normalize(eye)
    if a is None or e is None or _can_take(a,e):return None
    side=-1 if e[2]<-.05 else 1
    views=[(math.cos(z)*math.cos(h),math.sin(z)*math.cos(h),side*math.sin(h)) for z in map(math.radians,range(0,360,5)) for h in map(math.radians,range(10,66,5))]
    return max((v for v in views if all(_can_take(w,v,.46) for w in AXES)),key=lambda v:_dot(v,e))


AXES=((1.,0.,0.),(0.,1.,0.),(0.,0.,1.))
SQUARE=.48      # Blender's small squares are this far out along two arrows; each has the colour of the third


def _can_take(axis,eye,clear=.43):
    """Can the mouse take the end of this arrow and nothing else? Not when it points at the eye, when it lies on the small
    square of the same colour (nearer than `clear`, in arrow lengths), or over another arrow: the part goes another way then."""
    if abs(_dot(axis,eye))>.7:return False
    flat=lambda v:_sub(v,_mul(eye,_dot(v,eye)))
    tip=flat(axis);others=[w for w in AXES if abs(_dot(w,axis))<.9]
    if len(others)==2 and _len(_sub(tip,flat(_mul(_add(*others),SQUARE))))<clear:return False
    for other in map(flat,others):
        on=max(0.,min(1.,_dot(tip,other)/max(1e-9,_dot(other,other))))
        if _len(_sub(tip,_mul(other,on)))<.3:return False
    return True


def aside(eye,beside,distance):
    """Which way to look for a part to be seen from `eye` though it lies aside: `beside` goes from the part to the
    middle of the view, `distance` from there to the camera."""
    e=normalize(eye);on=_dot(e,beside);root=on*on-_dot(beside,beside)+distance*distance
    if root<0 or on+math.sqrt(root)<=0:return e
    return normalize(_sub(_mul(e,on+math.sqrt(root)),beside))


def turning_eye(axis,eye):
    """From where to look when a part is turned about `axis`, or None when `eye` will do. Blender turns it by the angle
    the mouse goes round on the screen: with the ring seen from its edge, a short way along it is half a turn.
    Seen flat from the front, the ring lies on Blender's white circle, and that one turns the part another way."""
    n,e=normalize(axis),normalize(eye)
    if n is None or e is None:return None
    if _dot(n,e)<0:n=_mul(n,-1)
    if _dot(n,e)>=.6:return pulling_eye(n,e,.78)
    return _add(_mul(n,math.cos(PULL_ANGLE)),_mul(normalize(_sub(e,_mul(n,_dot(n,e)))),math.sin(PULL_ANGLE)))


PULL_PX=30      # a pull shorter than this on the screen is hard to do and to see


def pulled_part(step):
    """(centre, radius) of the marked faces before and after: all that has to stay in the picture for a short pull."""
    return sphere([f['vertices'][i] for f in (step['frames'][0],step['frames'][-1]) for j in f.get('selected_faces') or () for i in f['faces'][j]])


def pull_zoom(pixels,most,radius,distance):
    """How much nearer (<1) or farther (>1) to look so that a pull of `pixels` can be done by hand: no longer than
    .65 of `most` (a handle that is drawn inward), and not tiny, as long as work of this radius stays in the picture."""
    if most and pixels>.65*most:return pixels/(.65*most)
    if not 0<pixels<PULL_PX:return 1.
    return min(1.,max(pixels/PULL_PX,.3,radius/(.24*distance)))


def facing(frame):
    """Which way the selected faces look, or else the selected edges; None when nothing is selected."""
    return selection_normal(frame) or edges_normal(frame)


def in_sight(frame,eye):
    """Whether any selected face or edge looks toward the eye position. True when nothing is selected.

    Only which way it faces: something else may still stand in front of it."""
    verts,faces=frame.get('vertices',[]),frame.get('faces',[])
    chosen=[f for f in frame.get('selected_faces',[]) if isinstance(f,int) and 0<=f<len(faces)]
    if not chosen:
        edges={frozenset(e) for e in frame.get('selected_edges',[])}
        chosen=[i for i,f in enumerate(faces) if any(frozenset(e) in edges for e in zip(f,list(f[1:])+[f[0]]))] if edges else []
    if not chosen:return True
    for i in chosen:
        n=selection_normal({'vertices':verts,'faces':faces,'selected_faces':[i]})
        points=[verts[j] for j in faces[i]]
        to_eye=normalize(_sub(eye,_mul(tuple(map(sum,zip(*points))),1/len(points))))
        if n is None or to_eye is None or _dot(n,to_eye)>IN_SIGHT:return True
    return False


def work_points(step,most=12):
    """Some points of what the step changes, spread over it."""
    a,b=(step['frames'][0]['vertices'],step['frames'][-1]['vertices']) if step.get('frames') else ((),())
    points=[w for v,w in zip(a,b) if v!=w] if len(a)==len(b) else b
    points=points or b;n=min(most,len(points))
    return [tuple(points[k*(len(points)-1)//max(1,n-1)]) for k in range(n)]


def suits(step):
    """Tells whether a face can be pulled, or a part moved, on the screen from an eye direction: no second turn later."""
    op=step.get('operator')
    if op=='mesh.extrude_region_move':
        n=selection_normal(step['frames'][0]);return lambda v:n is None or pulling_eye(n,v) is None
    if op=='object.duplicate' or op=='object.transform' and (step.get('args') or {}).get('transform')=='translate':
        way=[abs(x) for x in step['args'].get('value') or (0,0,0)];axis=tuple(float(i==way.index(max(way))) for i in range(3))
        return lambda v:handle_eye(axis,v) is None
    return lambda v:True


def free_eye(eye,points,distance,behind,suits=lambda v:True,most=.34,gain=.25):
    """From where to look when more than a third of the work is behind other parts (behind(point,origin)), or None when
    it is seen well enough or no side is clearly better. The nearest free side, never from below: that turns people round."""
    e=normalize(eye);centre=_mul(tuple(map(sum,zip(*points))),1/len(points))
    hidden=lambda v:sum(bool(behind(p,_add(centre,_mul(v,distance)))) for p in points)/len(points)
    if e is None:return None
    now=hidden(e)
    if now<=most:return None
    turn,up=math.atan2(e[1],e[0]),math.asin(max(-1.,min(1.,e[2])));ways=[]
    for h in sorted({max(up,math.radians(10)),math.radians(60),math.radians(30)}):
        for k in range(12):ways.append((math.cos(h)*math.cos(turn+k*math.pi/6),math.cos(h)*math.sin(turn+k*math.pi/6),math.sin(h)))
    ways=[(hidden(v),v) for v in ways if suits(v)];near=lambda v:_dot(v,e)
    free=[(h,v) for h,v in ways if h<=most and h<=now-gain]
    if free:return max(free,key=lambda x:near(x[1])-x[0])[1]
    best=min(ways,key=lambda x:(x[0],-near(x[1])),default=None)
    return best[1] if best and best[0]<=now-gain else None


def faces_seen(frame,most=24):
    """Points on a part's sides, where one would click it: the middle of each, and toward its corners."""
    vs,faces=frame['vertices'],[f for f in frame['faces'] if len(f)>2];out=[]
    for f in faces[::max(1,len(faces)//most)]:
        c=tuple(sum(vs[i][k] for i in f)/len(f) for k in range(3));out.append(c)
        out+=[tuple(c[k]+.6*(vs[i][k]-c[k]) for k in range(3)) for i in f[::max(1,len(f)//4)]]
    return out


def each_seen_eye(eye,parts,distance,behind,suits=lambda v:True,enough=.3):
    """From where to look when several parts have to be clicked and one of them is hidden, or None when a good share of each is free.
    parts: the points of each one. The nearest side from which all are; else the one that shows most of the least seen."""
    e=normalize(eye);points=[p for ps in parts for p in ps];centre=_mul(tuple(map(sum,zip(*points))),1/len(points))
    least=lambda v:min(sum(not behind(p,_add(centre,_mul(v,distance))) for p in ps)/len(ps) for ps in parts)
    if e is None or least(e)>=enough:return None
    turn=math.atan2(e[1],e[0]);ways=[(math.cos(h)*math.cos(turn+k*math.pi/8),math.cos(h)*math.sin(turn+k*math.pi/8),math.sin(h)) for h in map(math.radians,(20,35,50)) for k in range(16)]
    ways=[(least(v),v) for v in ways if suits(v)];good=[v for n,v in ways if n>=enough]
    if good:return max(good,key=lambda v:_dot(v,e))
    return max(ways,key=lambda x:(x[0],_dot(x[1],e)),default=(0,None))[1]


def focus_target(model_points,selected_points,kind,offset=(0,0,0)):
    """Return (center, view_distance) for a chapter overview or a detail stop."""
    model=sphere(model_points)
    if model is None:return None
    mc,mr=model
    sel=sphere(selected_points) if selected_points else None
    sc,sr=sel if sel else (mc,mr)
    if kind=='chapter':
        # Whole artifact in view, slightly biased toward this decision's region.
        center=_add(mc,_mul(_sub(sc,mc),.35));distance=mr*4.0
    else:
        # Closer than the chapter view, but never so close that context is lost.
        center=sc;distance=max(mr*2.0,min(sr*3.4,mr*3.2))
    return _add(center,tuple(offset)),max(.5,distance)


SMALLEST_EDIT=.035   # a part of which one face has to be clicked
SMALLEST_CHANGE=.11  # a part that gets a modifier: seen about a third of the picture tall, to click it and to look at what comes of it
TOO_FAR=1.4          # a view left this many times farther than the next work needs comes back to it
SMALLEST=.017        # work smaller than this share of the view distance cannot be made out
DRAWN=12.            # a shape drawn on a face is seen from this many times its size: its height is judged by eye
SHAPING=('object.primitive_add','object.primitive_draw','object.transform','object.transform_apply')


def move_zoom(pixels,way,at,distance):
    """The same for a part that is moved: nearer for a short way, and farther when the part, or the place where it goes
    (`way`, the sphere around both), is out of the picture."""
    centre,radius=way;near=pull_zoom(pixels,None,radius,distance)
    if near<1:return near
    return 1. if _len(_sub(centre,at))+radius<.26*distance else max(1.01,radius/(.24*distance))


NARROWEST=28       # the shortest side of an outline is some 40 pixels long, seen from this many times its length
def work_target(steps,index,model_radius,asked=()):
    """(centre, radius, view distance) around what one step changes: the part as it is and as it will be.
    Adding, scaling and turning a part share one view, so the picture does not jump at each step;
    moving it to its place has its own. A whole part is seen with what is around it, an edit from nearer."""
    step=steps[index];drawn=outline_view(steps,index);turned=turned_shape(steps,index)
    if step.get('operator')=='mesh.draw_outline':      # seen large: its corners are clicked. First the point it starts from is in the picture too
        begins=[v for f in step['frames'][:2] for v in f['vertices']] if step['args']['start'] and not {'line','all','fill'}&set(asked) else []
        centre,radius=sphere([*(drawn[1] if drawn else step['frames'][-1]['vertices']),*begins]);points=step['args']['points']
        near=NARROWEST*min(_len(_sub(a,b)) for a,b in zip(points,points[1:]))
        if begins or near>=4.2*radius:return centre,radius,4.2*radius
        centre,own=sphere(points);return centre,own,max(4.2*own,near)       # a short piece of a larger outline, with corners close together: nearer
    if drawn:
        begins=[v for f in step['frames'][:1]+step['frames'][-1:] for v in f['vertices']] if step.get('operator') in ('mesh.merge','transform.translate','object.primitive_add') else []      # and the point that is taken there
        centre,radius=sphere([*drawn[1],*begins]);return centre,radius,max(4.2*radius,min(1.3*model_radius,DRAWN*radius))      # one view for the whole outline
    def shaping(i):
        s=steps[i] if 0<=i<len(steps) else {}
        return s.get('operator') in SHAPING and s.get('object')==step.get('object') and (s.get('args') or {}).get('transform')!='translate'
    first=last=index
    if shaping(index):
        while shaping(first-1):first-=1
        while shaping(last+1):last+=1
    found=sphere([v for s in steps[first:last+1] for f in (s['frames'][0],s['frames'][-1]) for v in f['vertices']]+list(turned['vertices'] if turned else ()))
    if found is None:return None
    centre,radius=found
    if step.get('operator')=='object.primitive_draw':return centre,radius,max(4.2*radius,min(1.3*model_radius,DRAWN*radius))
    whole=smallest(step)==SMALLEST
    return centre,radius,max(4.2*radius,min((1.3 if whole else .85)*model_radius,radius/smallest(step)))


def smallest(step):
    operator=str(step.get('operator'))
    return SMALLEST_CHANGE if operator.startswith('object.modifier') else SMALLEST if operator.startswith('object.') else SMALLEST_EDIT


def fits(centre,radius,at,distance,wanted=0,least=SMALLEST):
    """Whether a view at this place and distance shows the work whole and large enough beside the panel,
    and not from so much nearer than wanted that what is around it is lost."""
    return distance>=.7*wanted and _len(_sub(centre,at))+radius<.26*distance and radius>=.9*least*distance


def looks_elsewhere(angle,offset,distance,goal_distance):
    """Has the view left the teacher's framing? `angle` in radians between the two directions,
    `offset` between the two centres. Small nudges and a little zoom do not count."""
    zoom=distance/max(goal_distance,1e-9)
    return angle>.26 or offset>.45*goal_distance or not .55<zoom<1.8


def eye_direction(normal,current_eye):
    """Keep the learner's orbit unless the referent faces away or is seen from below.

    Directions point from the target toward the eye (Blender view +Z)."""
    base=normalize(DEFAULT_EYE)
    current=normalize(current_eye) if current_eye else None
    if normal is None:
        if current and current[2]>-.15:return current
        return base
    if current and _dot(current,normal)>.3 and current[2]>-.15:return current
    return normalize(_add(_mul(normal,.8),_mul(base,.6))) or base


def ease(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)


ROUND_SECONDS=14.       # once round the finished model


def round_angle(seconds):
    """How far round the finished model the view is, in radians: off slowly, and gently to a stop where it began."""
    return math.tau*ease(seconds/ROUND_SECONDS)


def may_refocus(now,last_learner_input):
    return last_learner_input is None or now-last_learner_input>=LEARNER_GRACE


CURVE_BUILD=('object.curve_add','curve.point_move','object.curve_settings','object.convert')
CURVE_FOLLOW=CURVE_BUILD+('object.transform',)


def curve_target(steps,index):
    """A curve being drawn (user requests 2026-12-19, "镜头对准正在画的曲线",
    "继续跟着"): (key, center, distance) framing the curve close up. One
    framing while its points, thickness and conversion are set; then a new
    framing for each scale/move/rotate of it, close on where it lands (the
    distance follows the curve's size, not how far it travels). None for any
    other step."""
    step=steps[index] if 0<=index<len(steps) else None
    if not step or step.get('operator') not in CURVE_FOLLOW:return None
    ob=step.get('object');start=index
    while steps[start].get('operator')!='object.curve_add':
        if start==0 or steps[start-1].get('object')!=ob or steps[start-1].get('operator') not in CURVE_FOLLOW:return None
        start-=1
    if step.get('operator')=='object.transform':
        span,key=[{'frames':(step.get('frames') or [])[-1:]}],('curve',ob,index)
    else:
        end=index
        while end+1<len(steps) and steps[end+1].get('object')==ob and steps[end+1].get('operator') in CURVE_BUILD[1:]:end+=1
        span=[st for st in steps[start:end+1] if st.get('operator') in CURVE_BUILD];key=('curve',ob,start)
    points=[v for st in span for f in st.get('frames') or () for v in f.get('vertices') or ()]
    found=sphere(points)
    if found is None:return None
    center,radius=found
    return key,center,max(.3,radius*3.)
