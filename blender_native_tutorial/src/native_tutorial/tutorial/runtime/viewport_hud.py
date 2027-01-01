"""Native viewport player. Layout is pure Python; drawing/input use the host adapter.

All rectangles are in WINDOW-region pixels (bottom-left origin). The same
layout is used for hit-testing and drawing; no browser, Qt, or web server.
"""
import textwrap

STAGES = ('TOOL', 'SELECT', 'OPERATE', 'PARAMETER', 'WHY')
SPEEDS = (.25, .5, .75, 1., 1.25, 1.5, 2., 3.)
# Every visible word serves the research thesis (wording audit 2026-12-06).
# Two modes (user decision 2026-12-06): Watch (teacher plays through) and
# Practice (take turns; the granularity is fixed by design at one feature).
FOLLOW_LABELS = {}     # Watch | Practice removed (2026-12-08): Practice only
# Timeline-card palette in the spirit of History in Motion: one outline colour
# per design decision; the overview is slate.
SLATE = (.30, .39, .47, 1.)
CHAPTER_COLORS = ((.56, .36, .71, 1.), (.27, .62, .57, 1.), (.88, .50, .47, 1.),
                  (.31, .37, .66, 1.), (.76, .56, .12, 1.), (.35, .58, .30, 1.))
PANEL_BG = (.965, .970, .976, 1.)
INK = (.13, .16, .20, 1.)
MUTED = (.45, .49, .55, 1.)
DONE = (.13, .60, .33, 1.)
STAR = (.96, .60, .07, 1.)     # a step the author explains extra, as in the Studio
PLAYHEAD = (.91, .22, .22, 1.)
WELL = (.945, .937, .973, 1.)  # behind every picture of the model
NOW = (.44, .28, .80, 1.)      # the step being done: the same purple as the teacher's cursor (user decision 2026-12-24)


def chapter_color(i):
    return SLATE if i <= 0 else CHAPTER_COLORS[(i-1) % len(CHAPTER_COLORS)]


def tint(color, amount):
    return tuple(c*amount+(1-amount) for c in color[:3])+(1.,)


def clamp(n, lo, hi):
    return max(lo, min(n, max(lo, hi)))


def contains(rect, x, y):
    a, b, w, h = rect
    return a <= x < a+w and b <= y < b+h


OUTLINE_ROLES=('block','mark','playhead','chapter_head','section','part_card','part_now','tool','slim_head','slim_part','slim_now','slim_tool')
SLIM=266      # width of the panel while the learner works


def _plays(tool,state):
    """This picture is what plays now: the step's tool, or the callout after it."""
    return tool['first']<=state.get('step',0)<=tool['last'] and bool(tool.get('callout'))==bool(state.get('callout'))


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
        # A lesson of parts, while the learner works: a slim panel (user decision 2026-12-26).
        self.slim = 0              # its height, 0 = the whole panel
        self.short = 0             # the first screen is only as high as its lessons need
        self.foot = None           # where the slim panel stands while its timeline is dragged
        self.under = 0.            # how much of the view's top Blender's own bars cover
        self.unfolded = False      # the learner asked for the whole panel
        self.section = None        # the section that is open, and whether its work has begun
        self.begun = False
        # Large by design: logical size x Blender's display scale (Retina = 2).
        self.ui_scale = 0.9
        self.dpi = 1.

    def reset_input(self):
        self.capture = self.foot = None
        self.hover = None

    def _panel(self, width, height):
        """Where the panel is, whatever it shows."""
        margin = 8
        w = self._whole(width)
        h = 42 if self.collapsed else min(max(440, self.h), max(1, height-2*margin))
        x = clamp(width-w-18 if self.x is None else self.x, margin, width-w-margin)
        top = clamp(self._highest(height) if self.top is None else self.top, h+margin, height-margin)
        if self.slim and not self.collapsed:      # the same corner at the top right
            x+=w-min(SLIM,w);w=min(SLIM,w);h=min(self.slim,top-margin)
            if self.capture and self.foot is not None:top=min(self.foot+h,height-margin)
        elif self.short:h=min(h,self.short)
        y = top-h
        return x,y,w,h

    def _fold(self,state,width,height):
        """Slim while the learner works on a section; whole when a section opens, so that it is seen first."""
        shown=state.get('outline');self.slim=self.short=0
        if state.get('studio'):
            rows=(len(state.get('entries',[]))+1)//2
            self.short=106+rows*((self._whole(width)-44)/2*.95+10)+(12 if rows else 0)+(24 if state.get('status') else 0);return
        if not shown or state.get('overview'):return
        chapter=shown['chapters'][min(max(state.get('index',0),0),len(shown['chapters'])-1)];now=state.get('step',0)
        section=next((s for s in chapter['sections'] if s['first']<=now<=s['last']),chapter['sections'][0])
        if self.section!=section['first']:self.section=section['first'];self.begun=False
        if state.get('asked'):self.begun=True
        if self.capture and self.capture[0]=='SEEK':      # the timeline stays under the pointer
            if self.foot is None:return
        elif not self.begun or self.unfolded:return
        parts=section['parts'];at=next((k for k,p in enumerate(parts) if p.get('state')=='now'),0)
        self.slim_parts=(chapter,parts[max(0,at-2):at],parts[at],parts[at+1:at+2])
        self.slim_tools=parts[at].get('copy') or (0,0,parts[at]['tools'])
        lines=-(-len(self.slim_tools[2])//4)+(.6 if self.slim_tools[0] else 0)
        self.slim=42+(len(self.slim_parts[1])+1)*23+34+max(66,lines*36)+8+38+(22 if state.get('error') else 0)
        if self.foot is not None:        # it grows upwards: names of parts before are left out under Blender's bars
            while self.slim_parts[1] and self.foot+self.slim>self._highest(height):self.slim_parts[1].pop(0);self.slim-=23

    def _highest(self,height):return height-max(45,self.under+6)

    def _whole(self,width):return min(max(340, self.w), max(1, width-16))

    def panel(self, width, height):
        """The panel's rectangle in window pixels."""
        scale=self._scale(width,height)
        return tuple(v*scale for v in self._panel(width/scale,height/scale))

    def over(self, x, y, width, height):
        """Is the pointer on the panel (or holding one of its controls)?"""
        scale=self._scale(width,height)
        return bool(self.capture) or contains(self._panel(width/scale,height/scale),x/scale,y/scale)

    def _layout(self, width, height, state):
        """Return the panel and its visible controls, with semantic actions."""
        self._fold(state,width,height)
        panel = (x,y,w,h) = self._panel(width,height);top = y+h
        items = []
        self.reason_rect=None
        self.reason_max_scroll=0
        def add(label, rect, action=None, value=None, selected=False, enabled=True, role=None, **extra):
            items.append(dict(label=label, rect=rect, action=action, value=value,
                              selected=selected, enabled=enabled, role=role, **extra))
        if self.slim and not self.collapsed:
            self._layout_slim(panel,state,add)
            return panel,items,0
        studio=state.get('studio',False)
        title='●  EXCAMPLE  ·  '+('LESSONS' if studio else str(state.get('title','Tutorial')).upper())
        add(title, (x+5,top-36,max(1,w-83),36), 'MOVE')
        add('+' if self.collapsed else '–', (x+w-72,top-33,30,30), 'COLLAPSE')
        add('×', (x+w-38,top-33,30,30), 'CLOSE')
        if self.collapsed or w < 250 or h < 270 and not studio:
            return panel, items, 0
        if studio:
            busy=state.get('busy',False);entries=state.get('entries',[])
            add('Open a lesson…',(x+12,top-94,w-24,46),'STUDIO_OPEN',selected=True,enabled=not busy)
            # The lessons opened before, as pictures: model above, title below.
            list_top=top-108;list_bottom=y+(28 if state.get('status') else 12);gap=10;cols=2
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
            if state.get('status'):add(state['status'],(x+10,y+6,w-20,18),role='status')
            if max_scroll:add('//',(x+w-18,y,18,18),'RESIZE')
            return panel,items,max_scroll
        if state.get('outline'):
            return panel,items,self._layout_outline(panel,state,add)
        running=bool(state.get('playing') or state.get('autoplay'))
        ready=state.get('ready',False)
        # Controls row: Library, then round Previous / Pause / Play buttons.
        row=top-36-56
        add('‹ Lessons',(x+12,row+9,104,32),'LIBRARY',role='pill')
        d=44
        add('↑',(x+w-12-3*d-20,row+3,d,d),'PREVIOUS',enabled=ready,role='round')
        add('Ⅱ',(x+w-12-2*d-8,row+3,d,d),'PAUSE',enabled=running,role='round')
        add('▶',(x+w-12-d,row+3,d,d),'PLAY',enabled=not running,role='round_primary')
        chapters=state.get('steps',[])
        steps=[{'title':'Overview','reasoning':state.get('overview_text',''),'source':'',
                'subtitle':'How it’s used · how it’s made','tools':[]}]+chapters
        active=state.get('index',0)+1
        # Vertical history timeline of design decisions.
        list_top=row-12
        bottom_area=106+(22 if state.get('error') else 0)   # no mode row (Practice only, 2026-12-08)
        reason_min=0      # the reasoning box was removed (2026-12-08)
        pitch=106      # bigger pictures of the model so far, four cards in the panel (user requests 2026-12-19)
        room=list_top-(y+bottom_area+reason_min)
        list_height=max(pitch,min(len(steps)*pitch,room if room>=pitch else pitch))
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
        slot_top=list_top
        for i in range(self.scroll,min(len(steps),self.scroll+capacity)):
            step=steps[i];card=(x+42,slot_top-86,w-42-24,82)
            tools=[str(t).upper() for t in step.get('tools',[])]
            # No subtitle on a decision: the title names it (user decision 2026-12-06).
            # Each row carries a picture (user-approved 2026-12-05): the teacher's
            # model at the end of that decision; Overview shows the finished model.
            pic=state.get('final_index') if i==0 else step.get('end')
            add(str(step.get('title','Design decision')).upper(),card,'OVERVIEW' if i==0 else 'STEP',
                None if i==0 else i-1,i==active,role='card',color=chapter_color(i),subtitle=step['subtitle'] if i==0 else '',
                badge='' if i==0 else f'{i:02d}',operator=step.get('operator',''),
                entry={'step_index':pic} if pic is not None else None)
            add('',(line_x-6,card[1]+card[3]/2-6,12,12),role='tl_dot',selected=i==active,color=chapter_color(i))
            cx=card[0]+card[2]-14
            shown=tools[:3]+([f'+{len(tools)-3}'] if len(tools)>3 else [])
            for tool in reversed(shown):
                cw=min(110,14+len(tool)*8.2)
                cx-=cw+6
                add(tool,(cx,card[1]-13,cw,22),role='chip',color=chapter_color(i))
            slot_top-=pitch
        if max_scroll:
            track_h=max(1,list_height)
            thumb=max(18,track_h*capacity/max(1,len(steps)))
            thumb_y=list_top-thumb-(track_h-thumb)*self.scroll/max_scroll
            add('',(x+w-13,list_bottom,5,track_h),'SCROLL_TRACK')
            add('',(x+w-13,thumb_y,5,thumb),'SCROLL_THUMB')
        # No "Why: fabrication" text box (user decision 2026-12-08): the design
        # reasoning is spoken and shown on the teacher's cards; the list gets the room.
        # Only the spoken overview is shown here while it plays (spoken = shown).
        if state.get('overview') and state.get('overview_text'):
            chars=max(15,int((w-60)/7.4));top=list_bottom-12
            for j,line in enumerate(textwrap.wrap(state['overview_text'],width=chars)):
                if top-(j+1)*19<y+bottom_area:break
                add(line,(x+26,top-(j+1)*19,w-56,19),role='reason_body',color=chapter_color(0))
        if state.get('error'):add(state['error'],(x+14,y+bottom_area-22,w-28,18),role='status')
        # Timeline seek and bottom row: Next, Reset view. No seconds readout or
        # speed slider: generic media controls serve no research claim (2026-12-06).
        elapsed=state.get('elapsed',0.)
        total=max(.001,state.get('total',0.))
        # No mode switch: Practice is the only mode (user decision 2026-12-08,
        # replacing Watch | Practice); the teacher always waits for the learner.
        add('',(x+14,y+72,w-28,13),'SEEK',clamp(elapsed/total,0,1))
        add('↓',(x+12,y+12,d,d),'NEXT',enabled=ready,role='round_dark')
        # Only while it does something: the learner has turned the view away (user decision 2026-12-25).
        if state.get('view_away'):add('◎  Reset view',(x+12+d+10,y+19,114,30),'RESET_VIEW',enabled=ready,role='pill')
        add('//',(x+w-16,y,16,16),'RESIZE')
        return panel,items,max_scroll

    # A lesson made of parts: the timeline of all chapters, and above it the step it stands at (user decision
    # 2026-12-28; no page to choose a chapter first). The same signs as in the Studio.
    def _layout_outline(self,panel,state,add):
        x,y,w,h=panel;top=y+h;chapters=state['outline']['chapters']
        running=bool(state.get('playing') or state.get('autoplay'));ready=state.get('ready',False)
        current=min(max(state.get('index',0),0),len(chapters)-1)
        row=top-36-54;d=42
        add('‹ Lessons',(x+12,row+8,104,32),'LIBRARY',role='pill')
        add('Ⅱ',(x+w-12-2*d-8,row+3,d,d),'PAUSE',enabled=running,role='round')
        add('▶',(x+w-12-d,row+3,d,d),'PLAY',enabled=not running,role='round_primary')
        self._timeline(panel,state,current,add)
        bottom=y+68
        if state.get('error'):
            add(state['error'],(x+14,bottom,w-28,18),role='status');bottom+=22
        if state.get('overview') and state.get('overview_text'):      # spoken = shown
            lines=textwrap.wrap(state['overview_text'],width=max(15,int((w-40)/7.4)))[:5]
            for j,line in enumerate(lines):add(line,(x+16,bottom+(len(lines)-1-j)*19,w-32,19),role='reason_body',color=SLATE)
            bottom+=len(lines)*19+8
        add('//',(x+w-16,y,16,16),'RESIZE')
        c=chapters[current]
        add(f"{current+1}  {c['title']}",(x+12,row-66,w-24-(120 if state.get('view_away') else 0),60),role='chapter_head',
            entry={'picture':('chapter',c['first'],c['last'])})
        if state.get('view_away'):add('◎  Reset view',(x+w-12-114,row-51,114,30),'RESET_VIEW',enabled=ready,role='pill')
        row-=70;rows=self._part_rows(panel,c,state)
        room=row-6-bottom
        def fits(start):                 # how many rows from this one on fill the room
            used=0
            for k in range(start,len(rows)):
                used+=rows[k]['height']
                if used>room and k>start:return k-start
            return len(rows)-start
        max_scroll=next(k for k in range(len(rows)) if k+fits(k)>=len(rows))
        at=next((k for k,r in enumerate(rows) if r.get('now')),0)
        key=(current,at)
        if key!=self.last_active:        # the row being made comes into view, with the one before it
            self.last_active=key
            if at<self.scroll or at>=self.scroll+fits(self.scroll):self.scroll=max(0,at-1)
        self.scroll=int(clamp(self.scroll,0,max_scroll))
        shown=fits(self.scroll);slot=row-6;right=16 if max_scroll else 0
        for r in rows[self.scroll:self.scroll+shown]:
            slot-=r['height']
            for i in r['items']:
                a,b,c,e=i.pop('box');label=i.pop('label')
                add(label,(a,slot+b,c-(right if i.pop('wide',False) else 0),e),**i)
        if max_scroll:
            track=max(1,room);thumb=max(18,track*shown/len(rows))
            add('',(x+w-13,bottom,5,track),'SCROLL_TRACK')
            add('',(x+w-13,row-6-thumb-(track-thumb)*self.scroll/max_scroll,5,thumb),'SCROLL_THUMB')
        return max_scroll

    def _layout_slim(self,panel,state,add):
        """Where we are, and nothing twice: the chapter, the parts around this one by name, this part with its tools, the timeline."""
        x,y,w,h=panel;top=y+h;chapter,before,part,after=self.slim_parts
        current=state['outline']['chapters'].index(chapter);running=bool(state.get('playing') or state.get('autoplay'))
        add(f"{current+1}  {chapter['title']}",(x+8,top-40,w-96,36),'MOVE',role='slim_head',entry={'picture':('chapter',chapter['first'],chapter['last'])})
        add('Ⅱ' if running else '▶',(x+w-86,top-35,26,26),'PAUSE' if running else 'PLAY')
        add('+',(x+w-58,top-35,26,26),'COLLAPSE');add('×',(x+w-31,top-35,26,26),'CLOSE')
        slot=top-42
        def name(p,wide=w-22):
            add(p['name'],(x+11,slot-23,wide,22),'GOTO',p['first'],role='slim_part',state=p.get('state'))
        for p in before:name(p);slot-=23
        copy,copies,tools=self.slim_tools;down=22 if copy else 0
        lines=-(-len(tools)//4)+(.6 if copy else 0);tall=34+max(66,lines*36)
        add(part['name'],(x+9,slot-tall,w-18,tall-2),role='slim_now',entry={'picture':('part',part['first'],part['last'])},
            tool=next((t['word'] for t in tools if _plays(t,state)),''),note=f'Copy {copy} of {copies}' if copy else '')
        for k,t in enumerate(tools):
            add(t['word'],(x+96+k%4*39,slot-64-down-k//4*36,32,32),'GOTO',t['first'],_plays(t,state),
                role='slim_tool',state=t.get('state'),icon=t['icon'])
        slot-=tall+4;away=state.get('view_away')
        for p in after:name(p,w-22-(114 if away else 0))
        if away:add('◎  Reset view',(x+w-122,slot-24,112,24),'RESET_VIEW',enabled=state.get('ready',False),role='pill')
        if state.get('error'):add(state['error'],(x+10,y+36,w-20,18),role='status')
        self._timeline(panel,state,current,add,True)

    def _timeline(self,panel,state,current,add,slim=False):
        """The whole lesson as one bar: a block per chapter as wide as it is long. It is also the seek bar."""
        x,y,w,h=panel;outline=state['outline'];box=(x+11,y+11,w-22,18) if slim else (x+12,y+16,w-24,42)
        for k,c in enumerate(outline['chapters']):
            add(str(k+1),(box[0]+box[2]*c['from'],box[1],max(3,box[2]*(c['to']-c['from'])-3),box[3]),role='block',
                selected=k==current and not state.get('overview'),done=bool(c.get('done')))
        if slim:return add('',(box[0],y+6,box[2],28),'SEEK',clamp(state.get('elapsed',0.)/max(.001,state.get('total',0.)),0,1),role='playhead')
        last=-99
        for m in outline['marks']:
            if box[2]*m-last>=8:last=box[2]*m;add('',(box[0]+last,box[1]+6,7,7),role='mark')     # one dot for steps next to each other
        add('',(x+12,y+10,w-24,54),'SEEK',clamp(state.get('elapsed',0.)/max(.001,state.get('total',0.)),0,1),role='playhead')

    def _part_rows(self,panel,chapter,state):
        now=state.get('step',0);x,y,w,h=panel;rows=[];left=x+12;wide=w-24
        for section in chapter['sections']:
            here=section['first']<=now<=section['last']
            if section['title']:
                rows.append({'height':34 if here else 30,'items':[dict(label=section['title'],box=(left,0,wide,28),wide=True,
                    role='section',action=None if here else 'GOTO',value=section['first'],selected=here,state=section.get('state'))]})
            if not here:continue          # only the section being made is open
            for part in section['parts']:
                if part.get('state')!='now':
                    rows.append({'height':72,'items':[dict(label=part['name'],box=(left,4,wide,64),wide=True,role='part_card',
                        action='GOTO',value=part['first'],state=part.get('state'),tools=[t['icon'] or t['word'] for t in part['tools']],
                        entry={'picture':('part',part['first'],part['last'])})]})
                    continue
                per=max(1,int((wide-16-104)//50));lines=max(1,-(-len(part['tools'])//per));height=max(98,40+lines*60)
                items=[dict(label=part['name'],box=(left,4,wide,height-8),wide=True,role='part_now',
                            entry={'picture':('part',part['first'],part['last'])})]
                for k,t in enumerate(part['tools']):
                    items.append(dict(label=t['word'],box=(left+100+k%per*50,height-36-(k//per+1)*60+6,46,54),role='tool',action='GOTO',
                        value=t['first'],selected=_plays(t,state),state=t.get('state'),icon=t['icon']))
                rows.append({'height':height,'items':items,'now':True})
        return rows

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
        if not self.slim or self.collapsed:round_rect(x,y+h-36,w,36,12,(1,1,1,1));rect(x,y+h-37,w,1,(.82,.84,.87,1))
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
            if role in OUTLINE_ROLES:
                self._draw_outline(item,hot,dict(round_rect=round_rect,card=card,font=font,fit=fit,centered=centered,measure=measure,
                    picture=lambda a,b,c,d,e:thumbnail and thumbnail(a*scale,b*scale,c*scale,d*scale,e),
                    icon=lambda a,b,size,name:icon and icon(a*scale,b*scale,size*scale,'icon:'+name)))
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
                if not item.get('subtitle'):ty=b+d/2+(3 if len(lines)>1 else -5)   # title alone: centred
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
            if action in ('COLLAPSE','CLOSE') or self.slim and action in ('PAUSE','PLAY'):
                if hot:round_rect(a,b,c,d,c/2,(.90,.92,.95,1))
                centered(label,a,b,c,d,18 if action in ('COLLAPSE','CLOSE') else 14,(.35,.40,.46,1));continue
            if action=='RESIZE':
                font(a+2,b+2,label,11,(.60,.64,.70,1));continue
            # Generic buttons (pills, studio controls and library entries).
            primary=action in ('STUDIO_OPEN','GUIDE_NEXT') or (action=='FOLLOW' and selected)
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

    def _draw_outline(self,item,hot,to):
        """The controls of a lesson made of parts. Purple = now, green tick = done, orange = explained extra."""
        a,b,c,d=item['rect'];role=item['role'];selected=item['selected'];label=str(item['label'])
        round_rect,card,font,fit,centered,measure=(to[k] for k in ('round_rect','card','font','fit','centered','measure'))
        line=(.86,.87,.92,1);paper=(1,1,1,1);faint=(.965,.95,.995,1) if hot else paper
        def picture(px,py,pw,ph,back=WELL):
            round_rect(px,py,pw,ph,8,back)
            try:to['picture'](px,py,pw,ph,item['entry'])
            except Exception:pass
        if role=='block':
            round_rect(a,b,c,d,6,NOW if selected else tint(NOW,.32) if item.get('done') else (.88,.89,.94,1))
            small=d<30;size=11 if small else 12
            if c>measure(label,size)+(5 if small else 10):font(a+(4 if small else 7),b+(4 if small else d-17),label,size,paper if selected else INK)
        elif role=='mark':card(a-c/2,b,c,d,c/2,STAR,paper,1)
        elif role=='playhead':round_rect(a+c*item['value']-1.5,b,3,d,1.5,PLAYHEAD)
        elif role=='chapter_head':
            picture(a,b,d,d,PANEL_BG)
            words=label.split(' ');lines=['']
            for word in words:
                if lines[-1] and len(lines)<2 and measure(lines[-1]+' '+word,18)>c-d-14:lines.append(word)
                else:lines[-1]=(lines[-1]+' '+word) if lines[-1] else word
            for n,text in enumerate(lines):font(a+d+12,b+(d-18)/2+2+(12 if len(lines)>1 else 0)-n*23,fit(text,18,c-d-14),18,NOW)
        elif role=='slim_head':
            picture(a,b+3,30,30,PANEL_BG);room=c-38;lines=[label]
            if measure(label,14)>room:       # a long name takes two lines, not a cut
                words=label.split(' ');n=next((n for n in range(len(words)-1,0,-1) if measure(' '.join(words[:n]),12)<=room),1)
                lines=[' '.join(words[:n]),' '.join(words[n:])]
            size=14 if len(lines)==1 else 12
            for n,text in enumerate(lines):font(a+36,b+(d-size)/2+2+(7 if len(lines)>1 else 0)-n*15,fit(text,size,room),size,NOW)
        elif role=='slim_part':
            if item['state']=='done':font(a+4,b+5,'✓',13,DONE)
            font(a+22,b+5,fit(label,13,c-26),13,INK if hot or item['state']=='done' else MUTED)
        elif role=='slim_now':
            card(a,b,c,d,8,tint(NOW,.10),tint(NOW,.45),1);side=measure(item['tool'],13)
            font(a+9,b+d-21,fit(label,14,c-24-side),14,INK);font(a+c-9-side,b+d-21,item['tool'],13,NOW)
            picture(a+7,b+d-91,70,56,tint(NOW,.10))
            if item.get('note'):font(a+87,b+d-44,item['note'],13,INK)
        elif role=='slim_tool':
            if selected or hot:round_rect(a-3,b-3,c+6,d+6,8,NOW)
            to['icon'](a,b,c,item['icon'] or label)
            if item['state']=='done':
                card(a+c-8,b+d-8,12,12,6,DONE,paper,1);centered('✓',a+c-8,b+d-9,12,12,8,paper)
        elif role=='section':
            if selected:font(a,b+8,fit(label,15,c),15,INK)
            else:
                done=item.get('state')=='done'
                font(a+2,b+8,'✓' if done else '▸',13,DONE if done else MUTED)
                font(a+20,b+8,fit(label,13,c-24),13,INK if hot else MUTED)
        elif role=='part_card':
            card(a,b,c,d,10,faint,NOW if hot else line,1.5);picture(a+5,b+5,78,d-10)
            done=item.get('state')=='done'
            font(a+94,b+d-22,fit(label,13,c-94-(30 if done else 10)),13,INK)
            if done:font(a+c-24,b+d-23,'✓',16,DONE)
            room=int((c-104)//27);tools=item['tools'];tools=tools if len(tools)<=room else tools[:room-1]
            for k,name in enumerate(tools):to['icon'](a+94+k*27,b+8,23,name)
            if len(tools)<len(item['tools']):font(a+94+len(tools)*27+2,b+13,f"+{len(item['tools'])-len(tools)}",11,MUTED)
        elif role=='part_now':
            card(a,b,c,d,10,tint(NOW,.10),NOW,2.5);picture(a+7,b+d-7-min(80,d-14),86,min(80,d-14),tint(NOW,.10))
            font(a+100,b+d-23,fit(label,15,c-110),15,INK)
        elif role=='tool':
            if selected or hot:card(a,b,c,d,7,NOW if selected else faint,NOW,1.5)       # a picture, not a button; the current one is purple
            to['icon'](a+(c-30)/2,b+19,30,item['icon'] or label)
            text=fit(label,10,c-2);centered(text,a,b+3,c,12,10,paper if selected else INK)
            if item['state']=='done':
                card(a+c-9,b+d-9,14,14,7,DONE,paper,1);centered('✓',a+c-9,b+d-10,14,14,9,paper)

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
                elif action=='SCROLL':
                    self.scroll=int(clamp(original[0]+round((start_y-y)*max_scroll/max(1,original[1])),0,max_scroll))
                return True
            return False
        if typ in ('WHEELUPMOUSE','WHEELDOWNMOUSE') and inside and not self.collapsed:
            direction=-2 if typ=='WHEELUPMOUSE' else 2
            if self.reason_rect and contains(self.reason_rect,x,y):
                self.reason_scroll=int(clamp(self.reason_scroll+direction,0,self.reason_max_scroll))
            else:self.scroll=int(clamp(self.scroll+(direction//2 if state.get('outline') else direction),0,max_scroll))
            return True
        if typ!='LEFTMOUSE': return False
        if val=='RELEASE':
            if self.capture:
                action,_,_,_=self.capture;self.capture=None;self.foot=None
                if action=='SEEK':send('SETTLE',self.went_on)      # let go: the step it stands at begins
                return True
            return False
        if val!='PRESS' or not inside: return False
        # Track and thumb overlap intentionally; use reversed order for thumb.
        for item in reversed(items):
            if not contains(item['rect'],x,y): continue
            action=item['action']
            if not action or not item['enabled']: break
            a,b,w,h=panel
            if self.slim and not self.collapsed:a-=self._whole(width)-w        # where the whole panel starts: both keep the same corner
            if action=='MOVE':
                self.capture=('MOVE',x,y,(a,b+h))
            elif action=='RESIZE':
                self.capture=('RESIZE',x,y,(a,b+h,w,h))
            elif action=='COLLAPSE':
                self.x,self.top=a,b+h
                if self.slim or self.begun and state.get('outline') and not self.collapsed and not state.get('overview'):self.unfolded=not self.unfolded
                else:self.collapsed=not self.collapsed
                self.capture=('CLICK',x,y,None)
            elif action in ('SEEK','SPEED_SET'):
                self.capture=(action,x,y,item['rect'])
                if action=='SEEK':self.foot=b if self.slim else None;self.went_on=bool(state.get('playing'))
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
