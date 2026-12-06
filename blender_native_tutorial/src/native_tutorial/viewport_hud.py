"""Native viewport player. Layout is pure Python; drawing/input use the host adapter.

All rectangles are in WINDOW-region pixels (bottom-left origin). The same
layout is used for hit-testing and drawing; no browser, Qt, or web server.
"""
import textwrap

STAGES = ('TOOL', 'SELECT', 'OPERATE', 'PARAMETER', 'WHY')
SPEEDS = (.25, .5, .75, 1., 1.25, 1.5, 2., 3.)
# Assistance settings (Sketch-Sketch Revolution's set; no total-time setting).
ASSIST_SLIDERS = (('trace', 'Teacher on your turn'), ('target', 'Target highlight'), ('final', 'Finished model'))
ASSIST_TOGGLES = (('callouts', 'Callouts'), ('freeform', 'Freeform'))
# Timeline-card palette in the spirit of History in Motion: one outline colour
# per design decision; the overview is slate.
SLATE = (.30, .39, .47, 1.)
CHAPTER_COLORS = ((.56, .36, .71, 1.), (.27, .62, .57, 1.), (.88, .50, .47, 1.),
                  (.31, .37, .66, 1.), (.76, .56, .12, 1.), (.35, .58, .30, 1.))
PANEL_BG = (.965, .970, .976, 1.)
INK = (.13, .16, .20, 1.)
MUTED = (.45, .49, .55, 1.)


def chapter_color(i):
    return SLATE if i <= 0 else CHAPTER_COLORS[(i-1) % len(CHAPTER_COLORS)]


def tint(color, amount):
    return tuple(c*amount+(1-amount) for c in color[:3])+(1.,)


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
        def add(label, rect, action=None, value=None, selected=False, enabled=True, role=None, **extra):
            items.append(dict(label=label, rect=rect, action=action, value=value,
                              selected=selected, enabled=enabled, role=role, **extra))
        studio=state.get('studio',False)
        title='●  EXCAMPLE  ·  '+('LIBRARY' if studio else str(state.get('title','Tutorial')).upper())
        add(title, (x+5,top-36,max(1,w-83),36), 'MOVE')
        add('+' if self.collapsed else '–', (x+w-72,top-33,30,30), 'COLLAPSE')
        add('×', (x+w-38,top-33,30,30), 'CLOSE')
        if self.collapsed or h < 270 or w < 250:
            return panel, items, 0
        if studio:
            busy=state.get('busy',False)
            add('Upload Model',(x+10,top-73,w-20,25))
            add(state.get('model') or 'Load Model  (STEP · IGES · FreeCAD · Blender)',(x+10,top-110,w-20,34),'STUDIO_MODEL',enabled=not busy)
            add(state.get('context') or 'Load Context (Optional)',(x+10,top-150,w-58,34),'STUDIO_CONTEXT',enabled=not busy)
            add('x',(x+w-36,top-150,34,34),'STUDIO_CLEAR',enabled=bool(state.get('context')) and not busy)
            add('Generating…' if busy else 'Upload',(x+10,top-194,w-20,37),'STUDIO_UPLOAD',selected=True,enabled=bool(state.get('model')) and not busy)
            add('Tutorial Library',(x+10,top-227,w-20,25))
            entries=state.get('entries',[])
            # Library as a grid of tiles: model thumbnail above, title below.
            list_top=top-234;list_bottom=y+28;gap=10;cols=2
            tile_w=(w-20-14-gap*(cols-1))/cols;tile_h=tile_w*.95
            rows=max(1,int((list_top-list_bottom+gap)/(tile_h+gap)))
            total_rows=(len(entries)+cols-1)//cols
            max_scroll=max(0,total_rows-rows)
            self.scroll=int(clamp(self.scroll,0,max_scroll))
            capacity=rows*cols
            for k,entry in enumerate(entries[self.scroll*cols:self.scroll*cols+capacity]):
                r,c=divmod(k,cols)
                add(entry['title'],(x+10+c*(tile_w+gap),list_top-(r+1)*(tile_h+gap)+gap,tile_w,tile_h),
                    'STUDIO_PLAY',entry['id'],enabled=not busy,role='tile',entry=entry)
            if max_scroll:
                track_h=max(1,list_top-list_bottom);thumb=max(14,track_h*rows/max(1,total_rows))
                thumb_y=list_top-thumb-(track_h-thumb)*self.scroll/max_scroll
                add('',(x+w-13,list_bottom,4,track_h),'SCROLL_TRACK')
                add('',(x+w-13,thumb_y,4,thumb),'SCROLL_THUMB')
            add(state.get('status',''),(x+10,y+4,w-30,18))
            add('//',(x+w-18,y,18,18),'RESIZE')
            return panel,items,max_scroll
        running=bool(state.get('playing') or state.get('autoplay'))
        ready=state.get('ready',False)
        # Controls row: Library, then round Previous / Pause / Play buttons.
        row=top-36-56
        add('‹ Library',(x+12,row+9,104,32),'LIBRARY',role='pill')
        d=44
        add('↑',(x+w-12-3*d-20,row+3,d,d),'PREVIOUS',enabled=ready,role='round')
        add('Ⅱ',(x+w-12-2*d-8,row+3,d,d),'PAUSE',enabled=running,role='round')
        add('▶',(x+w-12-d,row+3,d,d),'PLAY',enabled=not running,role='round_primary')
        chapters=state.get('steps',[])
        steps=[{'title':'Overview','reasoning':state.get('overview_text',''),'source':'',
                'subtitle':'Artifact, use and fabrication context','tools':[]}]+chapters
        active=state.get('index',0)+1
        # Vertical history timeline of design decisions.
        list_top=row-12
        bottom_area=146+(22 if state.get('error') else 0)
        reason_min=126
        pitch=86
        room=list_top-(y+bottom_area+reason_min)
        list_height=max(pitch,min(len(steps)*pitch,int(room/pitch)*pitch if room>=pitch else pitch))
        list_bottom=list_top-list_height
        capacity=max(1,int(list_height/pitch))
        max_scroll=max(0,len(steps)-capacity)
        if active!=self.last_active:
            self.last_active=active
            if active<self.scroll:self.scroll=active
            if active>=self.scroll+capacity:self.scroll=max(0,active+1-capacity)
        self.scroll=int(clamp(self.scroll,0,max_scroll))
        line_x=x+24
        add('',(line_x-1.5,list_bottom+6,3,list_height-6),role='tl_line')
        for k,step in enumerate(steps[self.scroll:self.scroll+capacity]):
            i=self.scroll+k
            slot_top=list_top-k*pitch
            card=(x+42,slot_top-64,w-42-24,60)
            tools=[str(t).upper() for t in step.get('tools',[])]
            if i==0:subtitle=step['subtitle']
            else:
                n=len(step.get('step_ids',[])) or len(tools)
                subtitle=f'Decision {i} · {n} operation'+('s' if n!=1 else '')
            # Each row carries a picture (user-approved 2026-12-05): the teacher's
            # model at the end of that decision; Overview shows the finished model.
            pic=state.get('final_index') if i==0 else step.get('end')
            add(str(step.get('title','Design decision')).upper(),card,'OVERVIEW' if i==0 else 'STEP',
                None if i==0 else i-1,i==active,role='card',color=chapter_color(i),subtitle=subtitle,
                badge='' if i==0 else f'{i:02d}',operator=step.get('operator',''),
                entry={'step_index':pic} if pic is not None else None)
            add('',(line_x-6,card[1]+card[3]/2-6,12,12),role='tl_dot',selected=i==active,color=chapter_color(i))
            cx=card[0]+card[2]-14
            shown=tools[:3]+([f'+{len(tools)-3}'] if len(tools)>3 else [])
            for t in reversed(shown):
                cw=min(110,14+len(t)*8.2)
                cx-=cw+6
                add(t,(cx,card[1]-13,cw,22),role='chip',color=chapter_color(i))
        if max_scroll:
            track_h=max(1,list_height)
            thumb=max(18,track_h*capacity/max(1,len(steps)))
            thumb_y=list_top-thumb-(track_h-thumb)*self.scroll/max_scroll
            add('',(x+w-13,list_bottom,5,track_h),'SCROLL_TRACK')
            add('',(x+w-13,thumb_y,5,thumb),'SCROLL_THUMB')
        # Reasoning never disappears when playback is paused (F08).
        rt=list_bottom-14
        rb=max(y+bottom_area,rt-150)
        assist=state.get('assist') if state.get('assist_open') else None
        if assist is not None and rt-rb>=60:
            rb=min(rb,rt-190)
            add('',(x+12,rb,w-24,rt-rb),role='reason_card',color=SLATE)
            add('ASSIST',(x+26,rt-30,w-52,20),role='reason_heading',color=SLATE)
            row=rt-56
            for key,label in ASSIST_SLIDERS:
                add(label,(x+26,row,w-52,16),role='small')
                add('',(x+26,row-16,w-52,12),'ASSIST_SET',(key,float(assist.get(key,0.))),role='assist_slider')
                row-=38
            hw=(w-58)/2
            for j,(key,label) in enumerate(ASSIST_TOGGLES):
                add(label,(x+26+j*(hw+6),row-14,hw,26),'ASSIST_FLAG',key,selected=bool(assist.get(key)),role='pill')
        elif steps and 0<=active<len(steps) and rt-rb>=60:
            step=steps[active];color=chapter_color(active)
            add('',(x+12,rb,w-24,rt-rb),role='reason_card',color=color)
            heading='WHY · BACKGROUND'
            add(heading,(x+26,rt-30,w-52,20),role='reason_heading',color=color)
            body_top=rt-34
            self.reason_rect=(x+12,rb,w-24,max(0,body_top-rb))
            lines=[]
            phase=state.get('stage','TOOL')
            chars=max(15,int((w-60)/7.4))
            lines.extend((line,'WHY','body') for line in textwrap.wrap(step.get('reasoning',''),width=chars,break_long_words=True,break_on_hyphens=False))
            if step.get('source')=='ai-inferred':
                lines.append(('', 'WHY','spacer'))
                lines.append(('AI-inferred design rationale','WHY','section'))
            line_h=19
            visible=max(1,int((body_top-rb-8)/line_h))
            self.reason_max_scroll=max(0,len(lines)-visible)
            if active!=self.reason_step:
                self.reason_scroll=0;self.reason_step=active;self.reason_stage=None
            if phase!=self.reason_stage:
                self.reason_stage=phase
            self.reason_scroll=int(clamp(self.reason_scroll,0,self.reason_max_scroll))
            for j,(line,key,kind) in enumerate(lines[self.reason_scroll:self.reason_scroll+visible]):
                if kind=='spacer':continue
                add(line,(x+26,body_top-(j+1)*line_h,w-56,line_h),role='reason_'+kind,color=color)
            if self.reason_max_scroll:
                track_h=max(1,body_top-rb-8)
                thumb=max(14,track_h*visible/len(lines))
                thumb_y=body_top-thumb-(track_h-thumb)*self.reason_scroll/self.reason_max_scroll
                add('',(x+w-22,rb+4,4,track_h),role='reason_track')
                add('',(x+w-22,thumb_y,4,thumb),role='reason_thumb')
        if state.get('error'):add(state['error'],(x+14,y+bottom_area-22,w-28,18),role='status')
        # Timeline seek and bottom row: Next, Teacher view, animation speed.
        elapsed=state.get('elapsed',0.)
        total=max(.001,state.get('total',0.))
        time_label='Introduction' if state.get('overview') else f'{elapsed:.1f} / {total:.1f} s'
        # How much the teacher shows before the learner's turn (user-approved).
        labels=state.get('follow_labels') or {'STEP':'Step','FEATURE':'Feature','CHAPTER':'Decision'}
        level=state.get('follow_level','FEATURE')
        aw=74;pw=(w-28-18-aw)/3
        for k,key in enumerate(('STEP','FEATURE','CHAPTER')):
            add(labels.get(key,key.title()),(x+14+k*(pw+6),y+108,pw,28),'FOLLOW',key,selected=key==level,enabled=ready,role='pill')
        # Assistance settings, as in Sketch-Sketch Revolution (user-approved 2026-12-06).
        add('Assist',(x+w-14-aw,y+108,aw,28),'ASSIST_TOGGLE',selected=bool(state.get('assist_open')),enabled=ready,role='pill')
        add(time_label,(x+14,y+88,w-28,18),role='small')
        add('',(x+14,y+72,w-28,13),'SEEK',clamp(elapsed/total,0,1))
        add('↓',(x+12,y+12,d,d),'NEXT',enabled=ready,role='round_dark')
        add('◎  Teacher view',(x+12+d+10,y+19,128,30),'TEACHER_VIEW',enabled=ready,role='pill')
        speed=state.get('speed',1.)
        index=min(range(len(SPEEDS)),key=lambda i:abs(SPEEDS[i]-speed))
        sw=max(80,w-(12+d+10+128+12)-24)
        sx=x+w-12-sw
        add('Animation speed',(sx,y+40,sw,18),role='small_center')
        add('',(sx,y+24,sw,12),'SPEED_SET',index/(len(SPEEDS)-1),role='speed')
        add('slower',(sx,y+6,sw/2,14),role='tiny')
        add('faster',(sx+sw/2,y+6,sw/2,14),role='tiny_right')
        add('//',(x+w-16,y,16,16),'RESIZE')
        return panel,items,max_scroll

    def _scale(self,width,height):
        target=self.ui_scale*max(.5,self.dpi)
        return max(.6,min(target,width/420,height/560))

    def layout(self,width,height,state):
        scale=self._scale(width,height)
        panel,items,scroll=self._layout(width/scale,height/scale,state)
        def scaled(r):return tuple(v*scale for v in r)
        return scaled(panel),[dict(item,rect=scaled(item['rect'])) for item in items],scroll

    def draw(self, width, height, state, rect, font, measure, rrect=None, icon=None, thumbnail=None):
        scale=self._scale(width,height)
        orig_rect,orig_font,orig_measure=rect,font,measure
        rect=lambda x,y,w,h,c:orig_rect(x*scale,y*scale,w*scale,h*scale,c)
        if rrect is None:round_rect=lambda x,y,w,h,r,c:rect(x,y,w,h,c)
        else:round_rect=lambda x,y,w,h,r,c:rrect(x*scale,y*scale,w*scale,h*scale,r*scale,c)
        font=lambda x,y,t,s,c:orig_font(x*scale,y*scale,t,round(s*scale),c)
        measure=lambda t,s:orig_measure(t,round(s*scale))/scale
        panel, items, _ = self._layout(width/scale,height/scale,state)
        x,y,w,h=panel
        def card(a,b,c,d,r,fill,border,t):
            round_rect(a-t,b-t,c+2*t,d+2*t,r+t,border);round_rect(a,b,c,d,r,fill)
        def fit(label,size,available):
            if measure(label,size)<=available:return label
            lo,hi=0,len(label)
            while lo<hi:
                mid=(lo+hi+1)//2
                if measure(label[:mid]+'…',size)<=available:lo=mid
                else:hi=mid-1
            return label[:lo]+'…' if lo else ''
        def centered(label,a,b,c,d,size,color):
            font(a+(c-measure(label,size))/2,b+(d-size)/2+2,label,size,color)
        # Light panel with a thin dark frame, distinct from Blender's dark UI.
        round_rect(x+4,y-5,w,h,14,(0,0,0,.18))
        card(x,y,w,h,12,PANEL_BG,(.30,.33,.38,1),1.5)
        round_rect(x,y+h-36,w,36,12,(1,1,1,1));rect(x,y+h-37,w,1,(.82,.84,.87,1))
        for item in items:
            a,b,c,d=item['rect']
            action=item['action'];role=item.get('role')
            selected=item['selected'];enabled=item['enabled']
            label=str(item['label'])
            color=item.get('color',SLATE)
            hot=self.hover is not None and contains(item['rect'],*self.hover) and enabled
            if role=='tl_line':
                rect(a,b,c,d,(.80,.82,.85,1));continue
            if role=='tl_dot':
                card(a,b,c,d,c/2,color if selected else (1,1,1,1),color if selected else (.72,.75,.79,1),1.5)
                if selected:font(a-14,b-1,'▸',14,color)
                continue
            if role=='card':
                fill=tint(color,.14) if selected else tint(color,.06) if hot else (1,1,1,1)
                round_rect(a+2,b-3,c,d,22,(0,0,0,.08))
                card(a,b,c,d,22,fill,color,3 if selected else 2)
                ix=a+12
                if item.get('entry') and thumbnail:
                    size=d-8;ix=a+6
                    round_rect(ix,b+4,size,size,10,(.93,.95,.97,1))
                    try:thumbnail(ix*scale,(b+4)*scale,size*scale,size*scale,item['entry'])
                    except Exception:pass
                    ix+=size-30      # text starts after the picture
                elif icon:
                    icon_size=30
                    try:icon(ix*scale,(b+(d-icon_size)/2)*scale,icon_size*scale,item.get('operator',''))
                    except Exception:pass
                else:
                    round_rect(ix,b+(d-30)/2,30,30,7,tint(color,.85))
                tx=ix+42;room=c-(tx-a)-30
                words=label.split();lines=['']
                for word in words:
                    cand=(lines[-1]+' '+word).strip()
                    if lines[-1] and measure(cand,13)>room and len(lines)<2:lines.append(word)
                    else:lines[-1]=cand
                lines=[fit(l,13,room) for l in lines]
                ty=b+d-21 if len(lines)>1 else b+d-26
                for n,line in enumerate(lines):font(tx,ty-n*16,line,13,color)
                font(tx,b+8,fit(item.get('subtitle',''),11,c-(tx-a)-12),11,MUTED)
                badge=item.get('badge')
                if badge:
                    card(a+c-20,b+d-14,24,24,12,(1,1,1,1),color,1.5)
                    centered(badge,a+c-20,b+d-14,24,24,10,color)
                continue
            if role=='tile':
                # Thumbnail tile: light picture well, title below (two lines).
                border=SLATE if hot else (.78,.81,.85,1)
                round_rect(a+2,b-3,c,d,14,(0,0,0,.08))
                card(a,b,c,d,14,(1,1,1,1),border,2 if hot else 1.5)
                pic=(a+8,b+44,c-16,d-52)
                round_rect(*pic,10,(.93,.95,.97,1))
                if thumbnail:
                    try:thumbnail(pic[0]*scale,pic[1]*scale,pic[2]*scale,pic[3]*scale,item.get('entry',{}))
                    except Exception:pass
                words=label.split();lines=['']
                for word in words:
                    cand=(lines[-1]+' '+word).strip()
                    if lines[-1] and measure(cand,14)>c-20 and len(lines)<2:lines.append(word)
                    else:lines[-1]=cand
                lines=[fit(l,14,c-20) for l in lines]
                for n,line in enumerate(lines):
                    font(a+10,b+(24 if len(lines)>1 else 16)-n*17,line,14,INK if enabled else MUTED)
                continue
            if role=='chip':
                card(a,b,c,d,10,(1,1,1,1),tint(color,.45),1.5)
                centered(fit(label,10,c-8),a,b,c,d,10,tint(color,.75))
                continue
            if role=='reason_card':
                card(a,b,c,d,12,(1,1,1,1),tint(color,.5),1);continue
            if role=='reason_heading':
                font(a,b+4,fit(label,11,c),11,tint(color,.8));continue
            if role in ('reason_body','reason_section'):
                font(a,b+4,label,13 if role=='reason_body' else 11,MUTED if role=='reason_body' else color);continue
            if role in ('reason_track','reason_thumb'):
                round_rect(a,b,c,d,2,(.60,.66,.72,1) if role=='reason_thumb' else (.90,.91,.93,1));continue
            if action=='SEEK':
                round_rect(a,b+3,c,7,3.5,(.85,.88,.91,1))
                round_rect(a,b+3,max(7,c*item['value']),7,3.5,SLATE)
                knob=clamp(c*item['value']-8,0,c-16)
                card(a+knob,b-2,16,16,8,(1,1,1,1),SLATE,2)
                continue
            if role=='assist_slider':
                v=clamp(item['value'][1],0,1)
                round_rect(a,b+3,c,6,3,(.84,.86,.89,1))
                round_rect(a,b+3,max(6,c*v),6,3,(.55,.62,.70,1))
                round_rect(a+clamp(c*v-4,0,c-8),b-1,8,14,2,(.25,.30,.36,1))
                continue
            if role=='speed':
                round_rect(a,b+3,c,6,3,(.84,.86,.89,1))
                round_rect(a,b+3,max(6,c*item['value']),6,3,(.55,.62,.70,1))
                for t in range(len(SPEEDS)):
                    rect(a+c*t/(len(SPEEDS)-1)-.5,b,1,3,(.60,.64,.70,1))
                knob=clamp(c*item['value']-4,0,c-8)
                round_rect(a+knob,b-1,8,14,2,(.25,.30,.36,1))
                continue
            if role in ('small','small_center','tiny','tiny_right'):
                size=12 if role.startswith('small') else 10
                text=fit(label,size,c)
                tx=a+(c-measure(text,size))/2 if role=='small_center' else a+c-measure(text,size) if role=='tiny_right' else a
                font(tx,b+(d-size)/2+2,text,size,MUTED);continue
            if action in ('SCROLL_TRACK','SCROLL_THUMB'):
                round_rect(a,b,c,d,2,(.60,.66,.72,1) if action=='SCROLL_THUMB' else (.88,.90,.92,1));continue
            if role in ('round','round_primary','round_dark'):
                dark=role!='round'
                fill=SLATE if dark else (.80,.82,.85,1)
                if not enabled:fill=tint(fill,.35)
                elif hot:fill=tint(fill,.85) if dark else (.72,.75,.79,1)
                card(a,b,c,d,c/2,fill,(.25,.30,.36,1) if enabled and not dark else fill,1.5)
                centered(label,a,b,c,d,20,(1,1,1,1) if dark else (.25,.30,.36,1) if enabled else (.62,.66,.70,1))
                continue
            if action=='MOVE':
                font(a+10,b+(d-12)/2+2,fit(label,12,c-12),12,(.30,.34,.40,1));continue
            if action in ('COLLAPSE','CLOSE'):
                if hot:round_rect(a,b,c,d,c/2,(.90,.92,.95,1))
                centered(label,a,b,c,d,18,(.35,.40,.46,1));continue
            if action=='RESIZE':
                font(a+2,b+2,label,11,(.60,.64,.70,1));continue
            # Generic buttons (pills, studio controls and library entries).
            primary=action in ('STUDIO_UPLOAD','GUIDE_NEXT') or (action=='FOLLOW' and selected)
            if action:
                fill=SLATE if primary else (1,1,1,1)
                if hot:fill=tint(SLATE,.85) if primary else (.93,.95,.97,1)
                if not enabled:fill=(.95,.96,.97,1);primary=False
                radius=d/2 if role=='pill' or action=='STUDIO_PLAY' else 10
                card(a+1,b+1,c-2,d-2,radius,fill,SLATE if enabled else (.78,.80,.83,1),1.5)
            size=16 if role=='heading' else 13 if role in ('status','pill') else 15
            text_color=(1,1,1,1) if primary and action else INK if enabled else (.60,.64,.68,1)
            if action is None:text_color=INK
            if role=='status':text_color=(.72,.13,.10,1)
            text=fit(label,size,max(0,c-12))
            left=a+14 if action in (None,'STUDIO_PLAY') else a+max(2,(c-measure(text,size))/2)
            if text:font(left,b+(d-size)/2+2,text,size,text_color)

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
                elif action in ('SEEK','SPEED_SET'):
                    send(action,clamp((x-original[0])/max(1,original[2]),0,1))
                elif action=='ASSIST_SET':
                    r,key=original
                    send(action,(key,clamp((x-r[0])/max(1,r[2]),0,1)))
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
            elif action=='ASSIST_SET':
                key=item['value'][0]
                self.capture=(action,x,y,(item['rect'],key))
                send(action,(key,clamp((x-item['rect'][0])/max(1,item['rect'][2]),0,1)))
            elif action in ('SEEK','SPEED_SET'):
                self.capture=(action,x,y,item['rect'])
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
