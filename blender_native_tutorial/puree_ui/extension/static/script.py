"""Minimal HiM-inspired feature browser. The viewport carries the tutorial."""
import excam_puree_bridge as bridge
from puree.mouse_op import mouse_state

INK='#303b46'
MUTED='#71808d'
ACTIVE_MODE='#ffffff'
IDLE_MODE='#e5e9ed'
# Semantic hues distinguish feature types, not arbitrary step numbers.
PALETTE={
    'mesh.extrude_region_move':('E','#577da5','#e6effa','#d1e0ee'),
    'mesh.bevel':('B','#8b6ea6','#f0eaf6','#ded2e8'),
    'mesh.inset':('I','#4c9188','#e4f2ee','#c7e3dd'),
    'transform.translate':('G','#a07946','#f7efe1','#eadbc3'),
    'transform.rotate':('R','#a07946','#f7efe1','#eadbc3'),
    'transform.resize':('S','#a07946','#f7efe1','#eadbc3'),
    'mesh.subdivide':('S','#657c9d','#e8edf4','#d6dfe9'),
}
DEFAULT=('·','#677d8d','#e8eef2','#d4dfe5')

def clamp(x,lo,hi):return max(lo,min(x,max(lo,hi)))

def text(node,value):
    value=str(value)
    if node.text!=value:
        node.text=value
        node.mark_dirty()

def prop(node,key,value):
    node.set_property(key,value)
    node.mark_dirty()

def clock(value):
    seconds=max(0,int(value))
    return f'{seconds//60}:{seconds%60:02d}'

class Player:
    def __init__(self,app):
        self.root=app.theme.root
        self.panel=self.root.player
        self.body=self.panel.body
        self.header=self.panel.header
        self.rows=[]
        self.signature=None
        self.last={}
        self.w,self.h=268,408
        vw,vh=bridge.region_size()
        self.x,self.y=max(8,vw-self.w-32),48
        self.collapsed=False
        self.capture=None
        self.size=None
        self.header.close.click.append(lambda _:bridge.send('CLOSE'))
        self.header.collapse.click.append(lambda _:self.collapse())
        for node,action in (
            (self.body.transport.previous,'PREVIOUS'),
            (self.body.transport.next,'NEXT'),
            (self.body.transport.repeat,'REPEAT'),
            (self.body.footer.speed,'SPEED')):
            node.click.append(lambda _,a=action:bridge.send(a))
        for mode in ('WATCH','FOLLOW'):
            getattr(self.body.modes,mode.lower()).click.append(
                lambda _,m=mode:bridge.send('MODE',m))
        self.body.transport.play.click.append(lambda _:bridge.send(
            'PAUSE' if self.last.get('playing') or self.last.get('autoplay') else 'PLAY'))
        mouse_state.register_callback(self.mouse)
        self.update_layout()

    def dispose(self):
        mouse_state.unregister_callback(self.mouse)
        self.capture=None

    def collapse(self):
        self.collapsed=not self.collapsed
        prop(self.body,'display','none' if self.collapsed else 'flex')
        text(self.header.collapse,'+' if self.collapsed else '-')
        self.update_layout()

    def update_layout(self):
        vw,vh=bridge.region_size()
        if not vw or not vh:return
        w=min(self.w,max(1,vw-16))
        h=min(32 if self.collapsed else self.h,max(1,vh-16))
        self.x=clamp(self.x,8,vw-w-8)
        self.y=clamp(self.y,8,vh-h-8)
        for key,val in (('left',self.x),('top',self.y),('width',w),('height',h)):
            prop(self.panel,key,f'{round(val)}px')
        self.size=(vw,vh)
        self.rendered=(w,h)
        bridge.set_bounds((self.x,vh-self.y-h,w,h))

    def mouse_pos(self):
        vw,vh=bridge.region_size()
        return ((mouse_state.mouse_pos[0]+1)*vw/2,
                (mouse_state.mouse_pos[1]+1)*vh/2)

    def seek(self,x):
        w,_=self.rendered
        bridge.send('SEEK',clamp((x-self.x-11)/max(1,w-22),0,1))

    def mouse(self,kind,value):
        if not bridge.active or not hasattr(self,'rendered'):return
        x,y=self.mouse_pos()
        if kind=='click':
            if not value:
                self.capture=None
                return
            if self.header.grip._hovered:
                self.capture=('move',x,y,self.x,self.y)
            elif not self.collapsed and self.body.footer.resize._hovered:
                self.capture=('resize',x,y,self.w,self.h)
            elif not self.collapsed and self.body.timeline._hovered:
                self.capture=('seek',x,y,0,0)
                self.seek(x)
        elif kind=='mouse' and self.capture:
            action,sx,sy,a,b=self.capture
            if action=='move':
                self.x=a+x-sx;self.y=b+y-sy;self.update_layout()
            elif action=='resize':
                vw,vh=bridge.region_size()
                self.w=clamp(a+x-sx,220,vw-self.x-8)
                self.h=clamp(b+y-sy,270,vh-self.y-8)
                self.update_layout()
            elif action=='seek':self.seek(x)

    def rebuild_steps(self,steps):
        self.body.steps.clear_children()
        self.rows=[]
        for i,step in enumerate(steps):
            row=self.body.steps.add_child('[step_row]',id=f'operation_{i}')
            text(row.rail.number,f'{i+1:02d}')
            glyph,hue,tint,outline=PALETTE.get(step.get('operator'),DEFAULT)
            text(row.card.glyph,glyph)
            text(row.card.details.feature,step.get('tool') or 'Operation')
            text(row.card.details.description,step.get('title',''))
            prop(row.card.glyph,'background-color',tint)
            prop(row.card.glyph,'color',hue)
            prop(row.card.details.feature,'color',hue)
            row.card.click.append(lambda _,j=i:bridge.send('STEP',j))
            self.rows.append(row)
        self.body.steps.mark_dirty()

    def sync(self,state):
        steps=state.get('steps',[])
        sig=tuple((s.get('id'),s.get('title'),s.get('tool'),s.get('operator')) for s in steps)
        if sig!=self.signature:
            self.rebuild_steps(steps)
            self.signature=sig
            self.last={}
        if self.size!=bridge.region_size():self.update_layout()
        index=state.get('index',0)
        completed=tuple(state.get('completed',[]))
        skipped=tuple(state.get('skipped',[]))
        if (index,completed,skipped)!=(self.last.get('index'),self.last.get('completed'),self.last.get('skipped')):
            for i,row in enumerate(self.rows):
                _,hue,tint,outline=PALETTE.get(steps[i].get('operator'),DEFAULT)
                selected=i==index
                prop(row.card,'background-color',tint if selected else '#ffffff')
                prop(row.card,'border-color',hue if selected else outline)
                prop(row.card,'border-width','2px' if selected else '1px')
                text(row.rail.number,'✓' if i in completed else '–' if i in skipped else f'{i+1:02d}')
                prop(row.rail.number,'color',hue if selected or i in completed else MUTED)
        mode=state.get('mode','WATCH')
        if mode!=self.last.get('mode'):
            for m in ('WATCH','FOLLOW'):
                node=getattr(self.body.modes,m.lower())
                prop(node,'background-color',ACTIVE_MODE if m==mode else IDLE_MODE)
                prop(node,'color',INK if m==mode else MUTED)
        playing=state.get('playing') or state.get('autoplay')
        text(self.body.transport.play,'Pause' if playing else 'Play')
        # Only show operational status. Explanations stay anchored in 3D.
        if state.get('error'):status=state['error']
        elif not state.get('ready'):status=state.get('status') or 'Preparing tutorial…'
        elif state.get('waiting'):status='Waiting for your operation'
        else:status=f'Step {min(index+1,len(steps))} of {len(steps)}' if steps else ''
        text(self.body.progress,status)
        text(self.body.title,state.get('title','Tutorial').split(' — ')[0])
        text(self.body.footer.speed,f"{state.get('speed',1):g}x")
        elapsed=state.get('elapsed',0);total=state.get('total',0)
        text(self.body.footer.time,f'{clock(elapsed)} / {clock(total)}')
        percent=round(100*clamp(elapsed/max(.001,total),0,1),1)
        if percent!=self.last.get('percent'):prop(self.body.timeline.fill,'width',f'{percent}%')
        self.last=dict(state,index=index,percent=percent,completed=completed,skipped=skipped)

def main(self,app):
    player=Player(app)
    bridge.bind(player)
    player.sync(bridge.state())
    return app
