"""Native viewport player. Layout is pure Python; drawing/input use the host adapter.

All rectangles are in WINDOW-region pixels (bottom-left origin). The same
layout is used for hit-testing and drawing; no browser, Qt, or web server.
"""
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
        self.w, self.h = 310, 390
        self.collapsed = False
        self.scroll = 0
        self.capture = None
        self.last_active = None
        self.hover = None

    def reset_input(self):
        self.capture = None
        self.hover = None

    def layout(self, width, height, state):
        """Return the panel and its visible controls, with semantic actions."""
        margin = 8
        w = min(max(250, self.w), max(1, width-2*margin))
        h = 32 if self.collapsed else min(max(300, self.h), max(1, height-2*margin))
        x = clamp(width-w-18 if self.x is None else self.x, margin, width-w-margin)
        top = clamp(height-45 if self.top is None else self.top, h+margin, height-margin)
        y = top-h
        panel = (x,y,w,h)
        items = []
        def add(label, rect, action=None, value=None, selected=False, enabled=True):
            items.append(dict(label=label, rect=rect, action=action, value=value,
                              selected=selected, enabled=enabled))
        studio=state.get('studio',False)
        add('exCAMple  /  Library' if studio else 'exCAMple  /  Tutorial', (x,top-32,max(1,w-60),32), 'MOVE')
        add('+' if self.collapsed else '-', (x+w-60,top-30,28,28), 'COLLAPSE')
        add('x', (x+w-30,top-30,28,28), 'CLOSE')
        if self.collapsed or h < 212 or w < 220:
            return panel, items, 0
        if studio:
            busy=state.get('busy',False)
            add('Upload Model',(x+10,top-57,w-20,20))
            add(state.get('model') or 'Load STEP Model',(x+10,top-86,w-20,26),'STUDIO_MODEL',enabled=not busy)
            add(state.get('context') or 'Load Context (Optional)',(x+10,top-117,w-50,26),'STUDIO_CONTEXT',enabled=not busy)
            add('x',(x+w-36,top-117,26,26),'STUDIO_CLEAR',enabled=bool(state.get('context')) and not busy)
            add('Generating…' if busy else 'Upload',(x+10,top-151,w-20,30),'STUDIO_UPLOAD',selected=True,enabled=bool(state.get('model')) and not busy)
            add('Tutorial Library',(x+10,top-177,w-20,20))
            entries=state.get('entries',[])
            list_top=top-180;list_bottom=y+27;row_h=30
            capacity=max(0,int((list_top-list_bottom)/row_h))
            max_scroll=max(0,len(entries)-capacity)
            self.scroll=int(clamp(self.scroll,0,max_scroll))
            for k,entry in enumerate(entries[self.scroll:self.scroll+capacity]):
                add('▶  '+entry['title'],(x+10,list_top-(k+1)*row_h+2,w-28,26),'STUDIO_PLAY',entry['id'],enabled=not busy)
            if max_scroll:
                track_h=max(1,list_top-list_bottom);thumb=max(14,track_h*capacity/max(1,len(entries)))
                thumb_y=list_top-thumb-(track_h-thumb)*self.scroll/max_scroll
                add('',(x+w-13,list_bottom,4,track_h),'SCROLL_TRACK')
                add('',(x+w-13,thumb_y,4,thumb),'SCROLL_THUMB')
            add(state.get('status',''),(x+10,y+4,w-30,18))
            add('//',(x+w-18,y,18,18),'RESIZE')
            return panel,items,max_scroll
        add('‹ Library',(x+10,top-57,80,22),'LIBRARY')
        steps = state.get('steps', [])
        active = state.get('index', 0)
        add(state.get('title','Design steps'), (x+96,top-57,w-106,22))
        list_top=top-64
        list_bottom=y+117
        row_h=32
        capacity=max(0,int((list_top-list_bottom)/row_h))
        max_scroll=max(0,len(steps)-capacity)
        if active!=self.last_active:
            self.last_active=active
            if active<self.scroll:self.scroll=active
            if active>=self.scroll+capacity:self.scroll=max(0,active+1-capacity)
        self.scroll=int(clamp(self.scroll,0,max_scroll))
        for k,step in enumerate(steps[self.scroll:self.scroll+capacity]):
            i=self.scroll+k
            bottom=list_top-(k+1)*row_h
            label=f'{i+1:02d}  '+str(step.get('title','Operation'))
            add(label,(x+10,bottom+2,w-28,28),'STEP',i,i==active)
        if max_scroll:
            track_h=max(1,list_top-list_bottom)
            thumb=max(14,track_h*capacity/max(1,len(steps)))
            thumb_y=list_top-thumb-(track_h-thumb)*self.scroll/max_scroll
            add('',(x+w-13,list_bottom,4,track_h),'SCROLL_TRACK')
            add('',(x+w-13,thumb_y,4,thumb),'SCROLL_THUMB')
        elapsed=state.get('elapsed',0.)
        total=max(.001,state.get('total',0.))
        add(f'{elapsed:.1f} / {total:.1f} s',(x+10,y+95,w-20,17))
        add('',(x+10,y+81,w-20,12),'SEEK',clamp(elapsed/total,0,1))
        running=state.get('playing') or state.get('autoplay')
        labels=[('Prev','PREVIOUS'),('Pause' if running else 'Play','PAUSE' if running else 'PLAY'),
                ('Next','NEXT'),('Repeat','REPEAT')]
        bw=(w-28)/4
        for i,(label,action) in enumerate(labels):
            add(label,(x+10+i*bw,y+52,bw-3,24),action,enabled=action in ('PLAY','PAUSE') or state.get('ready',False))
        bw=(w-28)/3
        for i,mode in enumerate(('WATCH','FOLLOW')):
            add(mode.title(),(x+10+i*bw,y+24,bw-3,24),'MODE',mode,selected=state.get('mode')==mode)
        add(f"{state.get('speed',1):g}x",(x+10+2*bw,y+24,bw-3,24),'SPEED')
        status=state.get('error') or ('Waiting for your operation' if state.get('waiting') else state.get('feedback') or state.get('status',''))
        add(status,(x+10,y+4,w-30,15))
        add('//',(x+w-18,y,18,18),'RESIZE')
        return panel, items, max_scroll

    def draw(self, width, height, state, rect, font, measure):
        panel, items, _ = self.layout(width,height,state)
        x,y,w,h=panel
        rect(x-2,y-2,w+4,h+4,(.015,.017,.021,.88))
        rect(x,y,w,h,(.12,.13,.15,.97))
        rect(x,y+h-32,w,32,(.20,.22,.25,1))
        for item in items:
            a,b,c,d=item['rect']
            action=item['action']
            selected=item['selected']
            enabled=item['enabled']
            if action=='SEEK':
                rect(a,b+3,c,6,(.30,.32,.36,1))
                rect(a,b+3,c*item['value'],6,(.32,.68,.78,1))
                rect(a+clamp(c*item['value']-3,0,c-6),b,6,12,(.74,.91,.94,1))
                continue
            if action in ('SCROLL_TRACK','SCROLL_THUMB'):
                rect(a,b,c,d,(.55,.58,.63,1) if action=='SCROLL_THUMB' else (.25,.27,.30,1))
                continue
            if action and action not in ('MOVE','RESIZE'):
                hot=self.hover is not None and contains(item['rect'],*self.hover)
                bg=(.20,.38,.45,1) if selected else (.24,.26,.29,1)
                if hot and enabled: bg=(.33,.39,.43,1) if not selected else (.25,.51,.59,1)
                if not enabled: bg=(.17,.18,.20,1)
                rect(a,b,c,d,bg)
            size=12 if action=='MOVE' else 11 if action!='PHASE' else 10
            label=str(item['label'])
            color=(.93,.95,.97,1) if enabled else (.50,.52,.56,1)
            if action is None: color=(.72,.76,.81,1)
            if action is None and state.get('error') and label==state['error']: color=(1,.55,.42,1)
            available=max(0,c-8)
            if measure(label,size)>available:
                # Avoid drawing labels outside the same hit rectangle.
                lo,hi=0,len(label)
                while lo<hi:
                    mid=(lo+hi+1)//2
                    if measure(label[:mid]+'…',size)<=available:lo=mid
                    else:hi=mid-1
                label=label[:lo]+'…' if lo else ''
            left=a+4 if action in (None,'MOVE','STEP') else a+max(2,(c-measure(label,size))/2)
            if label: font(left,b+(d-size)/2+2,label,size,color)

    def handle(self, event, x, y, width, height, state, send):
        """Return True ONLY for pointer events owned by this HUD.

        send(action, value) is the main-thread adapter. Keyboard and middle
        mouse navigation remain Blender's, including when hovering the panel.
        """
        panel, items, max_scroll=self.layout(width,height,state)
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
                    self.w=clamp(original[2]+x-start_x,250,width-self.x-8)
                    self.h=clamp(original[3]-y+start_y,300,self.top-8)
                elif action=='SEEK':
                    send('SEEK',clamp((x-original[0])/max(1,original[2]),0,1))
                elif action=='SCROLL':
                    self.scroll=int(clamp(original[0]+round((start_y-y)*max_scroll/max(1,original[1])),0,max_scroll))
                return True
            return False
        if typ in ('WHEELUPMOUSE','WHEELDOWNMOUSE') and inside and not self.collapsed:
            self.scroll=int(clamp(self.scroll+(-2 if typ=='WHEELUPMOUSE' else 2),0,max_scroll))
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
