"""Puree view: declarative components, callbacks, and reactive state.

No Blender modeling calls here. All semantic commands are sent to bridge.py.
"""
import excam_puree_bridge as bridge
from puree.mouse_op import mouse_state

STAGES=('TOOL','SELECT','OPERATE','PARAMETER','WHY')
ACTIVE='#28616b'
NORMAL='#2d333a'

def clamp(x,lo,hi):return max(lo,min(x,max(lo,hi)))

def text(node,value):
    value=str(value)
    if node.text!=value:
        node.text=value
        node.mark_dirty()

def prop(node,key,value):
    node.set_property(key,value)
    node.mark_dirty()

class Player:
    def __init__(self,app):
        self.root=app.theme.root
        self.panel=self.root.player
        self.body=self.panel.body
        self.header=self.panel.header
        self.rows=[]
        self.signature=None
        self.last={}
        self.x,self.y=72,64
        self.w,self.h=366,610
        self.collapsed=False
        self.capture=None
        self.size=None
        self.header.close.click.append(lambda _:bridge.send('CLOSE'))
        self.header.collapse.click.append(lambda _:self.collapse())
        for node,action in (
            (self.body.selection.all,'ALL'),(self.body.selection.none,'NONE'),
            (self.body.transport.previous,'PREVIOUS'),(self.body.transport.next,'NEXT'),
            (self.body.transport.repeat,'REPEAT'),(self.body.transport.restart,'RESTART'),
            (self.body.utilities.explore,'EXPLORE'),(self.body.utilities.frame,'FRAME'),
            (self.body.utilities.speed,'SPEED'),(self.body.utilities.import_file,'IMPORT_FILE')):
            node.click.append(lambda _,a=action:bridge.send(a))
        for mode in ('WATCH','FOLLOW','FREEFORM'):
            getattr(self.body.modes,mode.lower()).click.append(
                lambda _,m=mode:bridge.send('MODE',m))
        for mode in ('CURRENT','STEP','FINAL'):
            getattr(self.body.previews,mode.lower()).click.append(
                lambda _,m=mode:bridge.send('PREVIEW',m))
        self.body.assist.opacity.click.append(lambda _:bridge.send('OPACITY',
            {1.:.75,.75:.5,.5:.25,.25:0.,0.:1.}.get(self.last.get('opacity',1.),1.)))
        self.body.assist.callouts.click.append(lambda _:bridge.send('CALLOUTS'))
        self.body.assist.continue_step.click.append(lambda _:bridge.send('CONTINUE'))
        for node,action in (
            (self.body.assistance_actions.apply_step,'APPLY_STEP'),
            (self.body.assistance_actions.overlay,'OVERLAY'),
            (self.body.assistance_actions.concept,'CONCEPT')):
            node.click.append(lambda _,a=action:bridge.send(a))
        self.body.transport.play.click.append(lambda _:bridge.send(
            'PAUSE' if self.last.get('playing') or self.last.get('autoplay') else 'PLAY'))
        for stage in STAGES:
            getattr(self.body.phases,stage.lower()).click.append(
                lambda _,s=stage:bridge.send('PHASE',(self.last.get('index',0),s)))
        # Use the actual Puree mouse event stream for pointer gestures, not a
        # second Blender modal handler. Puree's InputRouter retains capture.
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
        h=min(36 if self.collapsed else self.h,max(1,vh-16))
        self.x=clamp(self.x,8,vw-w-8)
        self.y=clamp(self.y,8,vh-h-8)
        for key,val in (('left',self.x),('top',self.y),('width',w),('height',h)):
            prop(self.panel,key,f'{round(val)}px')
        self.size=(vw,vh)
        self.rendered=(w,h)
        # Backend uses bottom-left coordinates for contextual annotation.
        bridge.set_bounds((self.x,vh-self.y-h,w,h))

    def mouse_pos(self):
        vw,vh=bridge.region_size()
        return ((mouse_state.mouse_pos[0]+1)*vw/2,
                (mouse_state.mouse_pos[1]+1)*vh/2)

    def seek(self,x):
        # Track spans the body content width (10px body padding + 1px border).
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
                self.w=clamp(a+x-sx,290,vw-self.x-8)
                self.h=clamp(b+y-sy,465,vh-self.y-8)
                self.update_layout()
            elif action=='seek':self.seek(x)

    def rebuild_steps(self,steps):
        self.body.steps.clear_children()
        self.rows=[]
        for i,step in enumerate(steps):
            row=self.body.steps.add_child('[step_row]',id=f'operation_{i}')
            text(row.label,f"{i+1:02d}  {step.get('title','Operation')}")
            row.label.click.append(lambda _,j=i:bridge.send('STEP',j))
            row.follow.click.append(lambda _,j=i:bridge.send('INCLUDE',j))
            self.rows.append(row)
        self.body.steps.mark_dirty()

    def sync(self,state):
        steps=state.get('steps',[])
        sig=tuple((s.get('id'),s.get('title')) for s in steps)
        if sig!=self.signature:
            self.rebuild_steps(steps)
            self.signature=sig
            self.last={}
        if self.size!=bridge.region_size():self.update_layout()
        index=state.get('index',0)
        included=tuple(state.get('included',[]))
        completed=tuple(state.get('completed',[]))
        skipped=tuple(state.get('skipped',[]))
        if index!=self.last.get('index') or included!=self.last.get('included') or completed!=self.last.get('completed') or skipped!=self.last.get('skipped'):
            for i,row in enumerate(self.rows):
                on=i<len(included) and included[i]
                text(row.follow,'+' if on else '-')
                mark='✓ ' if i in completed else '– ' if i in skipped else ''
                text(row.label,f"{mark}{i+1:02d}  {steps[i].get('title','Operation')}")
                prop(row.follow,'background-color',ACTIVE if on else NORMAL)
                prop(row.label,'background-color',ACTIVE if i==index else NORMAL)
        stage=state.get('stage')
        if stage!=self.last.get('stage'):
            for s in STAGES:prop(getattr(self.body.phases,s.lower()),'background-color',ACTIVE if s==stage else NORMAL)
        mode=state.get('mode','WATCH')
        if mode!=self.last.get('mode'):
            for m in ('WATCH','FOLLOW','FREEFORM'):
                prop(getattr(self.body.modes,m.lower()),'background-color',ACTIVE if m==mode else NORMAL)
        preview=state.get('preview')
        if preview!=self.last.get('preview'):
            for m in ('CURRENT','STEP','FINAL'):
                prop(getattr(self.body.previews,m.lower()),'background-color',ACTIVE if m==preview else NORMAL)
        step=steps[index] if 0<=index<len(steps) else {}
        next_tool=steps[index+1].get('tool','') if index+1<len(steps) else ''
        if state.get('waiting'):
            instruction='Waiting: '+step.get('tool','operation')+' · or Continue'
        elif mode=='FREEFORM':
            instruction='Freeform · tutorial progress is frozen'
        elif state.get('feedback'):
            instruction=state['feedback']
        elif mode=='FOLLOW':
            instruction='Try: '+step.get('tool','operation')+' ('+step.get('shortcut','')+')'
        else:
            instruction='Next: '+next_tool if next_tool else 'Watch the reference'
        text(self.body.progress,instruction)
        text(self.body.assist.opacity,f"Opacity {round(state.get('opacity',1)*100)}%")
        text(self.body.assist.callouts,'Hints on' if state.get('callouts',True) else 'Hints off')
        text(self.body.assistance_actions.overlay,'On model' if state.get('overlay') else 'Side by side')
        playing=state.get('playing') or state.get('autoplay')
        text(self.body.transport.play,'Pause' if playing else 'Play')
        text(self.body.utilities.explore,'Resume' if state.get('explore') else 'Explore')
        text(self.body.utilities.speed,f"{state.get('speed',1):g}x")
        text(self.body.title,state.get('title','Design steps'))
        elapsed=state.get('elapsed',0);total=state.get('total',0)
        text(self.body.time,f'{elapsed:.1f} / {total:.1f} s')
        percent=round(100*clamp(elapsed/max(.001,total),0,1),1)
        if percent!=self.last.get('percent'):prop(self.body.timeline.fill,'width',f'{percent}%')
        text(self.body.footer.status,state.get('error') or state.get('status',''))
        self.last=dict(state,index=index,included=included,stage=stage,percent=percent,completed=completed,skipped=skipped)

def main(self,app):
    player=Player(app)
    bridge.bind(player)
    player.sync(bridge.state())
    return app
