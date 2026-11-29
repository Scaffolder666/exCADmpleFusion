"""Native viewport player. Layout is pure Python; drawing/input use the host adapter.

All rectangles are in WINDOW-region pixels (bottom-left origin). The same
layout is used for hit-testing and drawing; no browser, Qt, or web server.
"""
import textwrap

STAGES = ('TOOL', 'SELECT', 'OPERATE', 'PARAMETER', 'WHY')
STAGE_LABELS = ('Tool', 'Select', 'Operate', 'Param', 'Why')
SPEEDS = (.25, .5, .75, 1., 1.25, 1.5, 2., 3.)


def clamp(n, lo, hi):
    return max(lo, min(n, max(lo, hi)))


def contains(rect, x, y):
    a, b, w, h = rect
    return a <= x < a+w and b <= y < b+h


class PlayerHUD:
    def __init__(self):
        self.x = self.top = None
        self.w, self.h = 400, 665
        self.collapsed = False
        self.scroll = 0
        self.reason_scroll = 0
        self.reason_rect = None
        self.reason_max_scroll = 0
        self.reason_step = None
        self.reason_stage = None
        self.capture = None
        self.last_active = None
        self.hover = None
        # Large by design: logical size x Blender's display scale (Retina = 2).
        self.ui_scale = 0.9
        self.dpi = 1.

    def reset_input(self):
        self.capture = None
        self.hover = None

    def _layout(self, width, height, state):
        """Return the panel and its visible controls, with semantic actions."""
        margin = 8
        w = min(max(340, self.w), max(1, width-2*margin))
        h = 42 if self.collapsed else min(max(440, self.h), max(1, height-2*margin))
        x = clamp(width-w-18 if self.x is None else self.x, margin, width-w-margin)
        top = clamp(height-45 if self.top is None else self.top, h+margin, height-margin)
        y = top-h
        panel = (x,y,w,h)
        items = []
        self.reason_rect=None
        self.reason_max_scroll=0
        def add(label, rect, action=None, value=None, selected=False, enabled=True, role=None):
            items.append(dict(label=label, rect=rect, action=action, value=value,
                              selected=selected, enabled=enabled, role=role))
        studio=state.get('studio',False)
        add('exCAMple  /  Library' if studio else 'exCAMple  /  Tutorial', (x+5,top-42,max(1,w-83),42), 'MOVE')
        add('+' if self.collapsed else '-', (x+w-76,top-37,32,32), 'COLLAPSE')
        add('x', (x+w-38,top-37,32,32), 'CLOSE')
        if self.collapsed or h < 270 or w < 250:
            return panel, items, 0
        if studio:
            busy=state.get('busy',False)
            add('Upload Model',(x+10,top-73,w-20,25))
            add(state.get('model') or 'Load STEP Model',(x+10,top-110,w-20,34),'STUDIO_MODEL',enabled=not busy)
            add(state.get('context') or 'Load Context (Optional)',(x+10,top-150,w-58,34),'STUDIO_CONTEXT',enabled=not busy)
            add('x',(x+w-36,top-150,34,34),'STUDIO_CLEAR',enabled=bool(state.get('context')) and not busy)
            add('Generating…' if busy else 'Upload',(x+10,top-194,w-20,37),'STUDIO_UPLOAD',selected=True,enabled=bool(state.get('model')) and not busy)
            add('Tutorial Library',(x+10,top-227,w-20,25))
            entries=state.get('entries',[])
            list_top=top-230;list_bottom=y+32;row_h=38
            capacity=max(0,int((list_top-list_bottom)/row_h))
            max_scroll=max(0,len(entries)-capacity)
            self.scroll=int(clamp(self.scroll,0,max_scroll))
            for k,entry in enumerate(entries[self.scroll:self.scroll+capacity]):
                add('▶  '+entry['title'],(x+10,list_top-(k+1)*row_h+2,w-28,34),'STUDIO_PLAY',entry['id'],enabled=not busy)
            if max_scroll:
                track_h=max(1,list_top-list_bottom);thumb=max(14,track_h*capacity/max(1,len(entries)))
                thumb_y=list_top-thumb-(track_h-thumb)*self.scroll/max_scroll
                add('',(x+w-13,list_bottom,4,track_h),'SCROLL_TRACK')
                add('',(x+w-13,thumb_y,4,thumb),'SCROLL_THUMB')
            add(state.get('status',''),(x+10,y+4,w-30,18))
            add('//',(x+w-18,y,18,18),'RESIZE')
            return panel,items,max_scroll
        add('‹ Library',(x+10,top-79,105,30),'LIBRARY')
        chapters=state.get('steps',[])
        steps=[{'title':'Overview','reasoning':state.get('overview_text',''),'source':''}]+chapters
        active=state.get('index',0)+1
        add(state.get('title','Design decisions'),(x+124,top-79,w-134,30),role='heading')
        list_top=top-90
        # Reserve a persistent, independently scrollable transcript below steps.
        list_height=min(max(42,len(steps)*40),max(42,int((h-222)*.42)))
        list_bottom=list_top-list_height
        capacity=max(1,int(list_height/40))
        max_scroll=max(0,len(steps)-capacity)
        if active!=self.last_active:
            self.last_active=active
            if active<self.scroll:self.scroll=active
            if active>=self.scroll+capacity:self.scroll=max(0,active+1-capacity)
        self.scroll=int(clamp(self.scroll,0,max_scroll))
        for k,step in enumerate(steps[self.scroll:self.scroll+capacity]):
            i=self.scroll+k
            bottom=list_top-(k+1)*40
            symbols={'mesh.extrude_region_move':'↑','mesh.bevel':'◇','mesh.inset':'□',
                     'transform.translate':'↔','transform.rotate':'↻','transform.resize':'↗',
                     'mesh.intersect_boolean':'⊞','mesh.subdivide':'▦'}
            label=('▶  Overview' if i==0 else f'{i:02d}  ▶  '+str(step.get('title','Design decision')))
            add(label,(x+10,bottom+3,w-28,35),'OVERVIEW' if i==0 else 'STEP',None if i==0 else i-1,i==active)
        if max_scroll:
            track_h=max(1,list_height)
            thumb=max(18,track_h*capacity/max(1,len(steps)))
            thumb_y=list_top-thumb-(track_h-thumb)*self.scroll/max_scroll
            add('',(x+w-13,list_bottom,5,track_h),'SCROLL_TRACK')
            add('',(x+w-13,thumb_y,5,thumb),'SCROLL_THUMB')
        # Reasoning never disappears when playback is paused.
        rt=list_bottom-8
        rb=y+138
        if steps and 0<=active<len(steps) and rt-rb>=48:
            step=steps[active]
            add('Overview · Design goals' if active==0 else 'Decision '+str(active)+' · Reasoning',(x+10,rt-27,w-20,25),role='heading')
            body_top=rt-31
            self.reason_rect=(x+10,rb,w-20,max(0,body_top-rb))
            lines=[]
            phase=state.get('stage','TOOL')
            chars=max(15,int((w-48)/9.6))
            lines.append(('Purpose and goals' if active==0 else 'Design rationale','WHY','section'))
            lines.extend((line,'WHY','body') for line in textwrap.wrap(step.get('reasoning',''),width=chars,break_long_words=True,break_on_hyphens=False))
            if step.get('source')=='ai-inferred':
                lines.append(('', 'WHY','spacer'))
                lines.append(('AI-inferred design rationale','WHY','section'))
            line_h=24
            visible=max(1,int((body_top-rb-3)/line_h))
            self.reason_max_scroll=max(0,len(lines)-visible)
            if active!=self.reason_step:
                self.reason_scroll=0;self.reason_step=active;self.reason_stage=None
            if phase!=self.reason_stage:
                self.reason_stage=phase
                if state.get('playing'):
                    phase_i=next((i for i,(_,key,_) in enumerate(lines) if key==phase),0)
                    self.reason_scroll=min(self.reason_max_scroll,phase_i)
            self.reason_scroll=int(clamp(self.reason_scroll,0,self.reason_max_scroll))
            add('',self.reason_rect,role='transcript_bg')
            for j,(line,key,kind) in enumerate(lines[self.reason_scroll:self.reason_scroll+visible]):
                if kind=='spacer':continue
                add(line,(x+20,body_top-(j+1)*line_h,w-44,line_h),
                    selected=key==phase,role='reason_'+kind)
            if self.reason_max_scroll:
                track_h=max(1,body_top-rb)
                thumb=max(14,track_h*visible/len(lines))
                thumb_y=body_top-thumb-(track_h-thumb)*self.reason_scroll/self.reason_max_scroll
                add('',(x+w-16,rb,4,track_h),role='reason_track')
                add('',(x+w-16,thumb_y,4,thumb),role='reason_thumb')
        elapsed=state.get('elapsed',0.)
        total=max(.001,state.get('total',0.))
        time_label='Introduction' if state.get('overview') else f'{elapsed:.1f} / {total:.1f} s'

        add(time_label,(x+10,y+111,w-20,20))
        add('',(x+10,y+98,w-20,13),'SEEK',clamp(elapsed/total,0,1))
        running=state.get('playing') or state.get('autoplay')
        labels=[('‹ Prev','PREVIOUS'),('Ⅱ Pause' if running else '▶ Play','PAUSE' if running else 'PLAY'),('Next ›','NEXT')]
        bw=(w-28)/3
        for i,(label,action) in enumerate(labels):
            add(label,(x+10+i*bw,y+60,bw-3,32),action,enabled=action in ('PLAY','PAUSE') or state.get('ready',False))
        add('◎  Teacher view',(x+10,y+24,w-120,30),'TEACHER_VIEW',enabled=state.get('ready',False))
        add(f"{state.get('speed',1):g}x",(x+w-100,y+24,90,30),'SPEED')
        status=state.get('error') or ('Waiting for your operation' if state.get('waiting') else state.get('feedback') or state.get('status',''))
        if state.get('error'):add(state['error'],(x+10,y+3,w-30,18),role='status')
        add('//',(x+w-18,y,18,18),'RESIZE')
        return panel,items,max_scroll

    def _scale(self,width,height):
        target=self.ui_scale*max(.5,self.dpi)
        return max(.6,min(target,width/420,height/560))

    def layout(self,width,height,state):
        scale=self._scale(width,height)
        panel,items,scroll=self._layout(width/scale,height/scale,state)
        def scaled(r):return tuple(v*scale for v in r)
        return scaled(panel),[dict(item,rect=scaled(item['rect'])) for item in items],scroll

    def draw(self, width, height, state, rect, font, measure, rrect=None):
        scale=self._scale(width,height)
        orig_rect,orig_font,orig_measure=rect,font,measure
        rect=lambda x,y,w,h,c:orig_rect(x*scale,y*scale,w*scale,h*scale,c)
        if rrect is None:round_rect=lambda x,y,w,h,r,c:rect(x,y,w,h,c)
        else:round_rect=lambda x,y,w,h,r,c:rrect(x*scale,y*scale,w*scale,h*scale,r*scale,c)
        font=lambda x,y,t,s,c:orig_font(x*scale,y*scale,t,round(s*scale),c)
        measure=lambda t,s:orig_measure(t,round(s*scale))/scale
        panel, items, _ = self._layout(width/scale,height/scale,state)
        x,y,w,h=panel
        ink=(.04,.04,.05,1);accent=(.10,.46,.82,1)
        def card(a,b,c,d,r,fill,border,t):
            round_rect(a-t,b-t,c+2*t,d+2*t,r+t,border);round_rect(a,b,c,d,r,fill)
        # White rounded card with a black frame, distinct from Blender's dark UI.
        round_rect(x+5,y-6,w,h,14,(0,0,0,.20))
        card(x,y,w,h,12,(1.,1.,1.,1.),ink,2.5)
        rect(x,y+h-44,w,2,ink)
        for item in items:
            a,b,c,d=item['rect']
            action=item['action']
            selected=item['selected']
            enabled=item['enabled']
            role=item.get('role')
            if role=='transcript_bg':
                card(a,b,c,d,8,(.97,.98,.99,1),(.62,.64,.68,1),1);continue
            if role in ('reason_track','reason_thumb'):
                rect(a,b,c,d,(.60,.66,.72,1) if role=='reason_thumb' else (.88,.90,.92,1));continue
            if action=='SEEK':
                round_rect(a,b+3,c,7,3.5,(.85,.88,.91,1))
                round_rect(a,b+3,max(7,c*item['value']),7,3.5,accent)
                knob=clamp(c*item['value']-8,0,c-16)
                card(a+knob,b-2,16,16,8,(1,1,1,1),accent,2)
                continue
            if action in ('SCROLL_TRACK','SCROLL_THUMB'):
                rect(a,b,c,d,(.60,.66,.72,1) if action=='SCROLL_THUMB' else (.88,.90,.92,1))
                continue
            primary=action in ('GUIDE_NEXT','PLAY','PAUSE','STUDIO_UPLOAD') or (selected and action in ('STEP','OVERVIEW'))
            if action and action not in ('MOVE','RESIZE'):
                hot=self.hover is not None and contains(item['rect'],*self.hover)
                bg=accent if primary else (1,1,1,1)
                if hot and enabled: bg=(.06,.36,.68,1) if primary else (.93,.95,.97,1)
                if not enabled: bg=(.95,.96,.97,1);primary=False
                if action in ('COLLAPSE','CLOSE'):
                    if hot:round_rect(a,b,c,d,8,(.90,.92,.95,1))
                else:
                    card(a+1,b+1,c-2,d-2,8,bg,accent if primary else (ink if enabled else (.75,.77,.80,1)),1.5)
            size=20 if action=='MOVE' else 18 if role=='heading' else 15 if role=='status' else 17 if role and role.startswith('reason') else 17
            label=str(item['label'])
            color=(.10,.15,.22,1) if enabled else (.55,.60,.65,1)
            if action is None: color=(.22,.28,.36,1)
            if primary and action:color=(1,1,1,1)
            if role=='reason_section':color=(.07,.35,.67,1) if selected else (.27,.36,.46,1)
            elif role=='reason_body':color=(.08,.14,.22,1) if selected else (.23,.30,.39,1)
            elif role=='heading':color=(.08,.14,.22,1)
            if action is None and state.get('error') and label==state['error']: color=(.72,.13,.10,1)
            available=max(0,c-8)
            if measure(label,size)>available:
                # Avoid drawing labels outside the same hit rectangle.
                lo,hi=0,len(label)
                while lo<hi:
                    mid=(lo+hi+1)//2
                    if measure(label[:mid]+'…',size)<=available:lo=mid
                    else:hi=mid-1
                label=label[:lo]+'…' if lo else ''
            left=a+4 if action in (None,'MOVE','STEP','OVERVIEW','STUDIO_PLAY') else a+max(2,(c-measure(label,size))/2)
            if label: font(left,b+(d-size)/2+2,label,size,color)

    def handle(self,event,x,y,width,height,state,send):
        """Return True ONLY for pointer events owned by this HUD.

        send(action, value) is the main-thread adapter. Keyboard and middle
        mouse navigation remain Blender's, including when hovering the panel.
        """
        scale=self._scale(width,height)
        x,y,width,height=x/scale,y/scale,width/scale,height/scale
        panel, items, max_scroll=self._layout(width,height,state)
        typ,val=event.type,event.value
        inside=contains(panel,x,y)
        if typ=='MOUSEMOVE':
            self.hover=(x,y) if inside else None
            if self.capture:
                action,start_x,start_y,original=self.capture
                if action=='MOVE':
                    self.x=original[0]+x-start_x
                    self.top=original[1]+y-start_y
                elif action=='RESIZE':
                    self.x,self.top=original[:2]
                    self.w=clamp(original[2]+x-start_x,340,width-self.x-8)
                    self.h=clamp(original[3]-y+start_y,440,self.top-8)
                elif action=='SEEK':
                    send('SEEK',clamp((x-original[0])/max(1,original[2]),0,1))
                elif action=='SCROLL':
                    self.scroll=int(clamp(original[0]+round((start_y-y)*max_scroll/max(1,original[1])),0,max_scroll))
                return True
            return False
        if typ in ('WHEELUPMOUSE','WHEELDOWNMOUSE') and inside and not self.collapsed:
            direction=-2 if typ=='WHEELUPMOUSE' else 2
            if self.reason_rect and contains(self.reason_rect,x,y):
                self.reason_scroll=int(clamp(self.reason_scroll+direction,0,self.reason_max_scroll))
            else:self.scroll=int(clamp(self.scroll+direction,0,max_scroll))
            return True
        if typ!='LEFTMOUSE': return False
        if val=='RELEASE':
            if self.capture:
                self.capture=None
                return True
            return False
        if val!='PRESS' or not inside: return False
        # Track and thumb overlap intentionally; use reversed order for thumb.
        for item in reversed(items):
            if not contains(item['rect'],x,y): continue
            action=item['action']
            if not action or not item['enabled']: break
            a,b,w,h=panel
            if action=='MOVE':
                self.capture=('MOVE',x,y,(a,b+h))
            elif action=='RESIZE':
                self.capture=('RESIZE',x,y,(a,b+h,w,h))
            elif action=='COLLAPSE':
                self.x,self.top=a,b+h
                self.collapsed=not self.collapsed
                self.capture=('CLICK',x,y,None)
            elif action=='SEEK':
                self.capture=('SEEK',x,y,item['rect'])
                send(action,clamp((x-item['rect'][0])/max(1,item['rect'][2]),0,1))
            elif action in ('SCROLL_TRACK','SCROLL_THUMB'):
                track=next(r['rect'] for r in items if r['action']=='SCROLL_TRACK')
                if action=='SCROLL_TRACK':
                    self.scroll=round(clamp((track[1]+track[3]-y)/max(1,track[3]),0,1)*max_scroll)
                self.capture=('SCROLL',x,y,(self.scroll,track[3]))
            else:
                send(action,item['value'])
                # Consume the release of a control click too, so it cannot
                # finish a native select action in the model behind the HUD.
                self.capture=('CLICK',x,y,None)
            return True
        self.capture=('CLICK',x,y,None)
        return True
