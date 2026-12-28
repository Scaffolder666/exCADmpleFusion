"""Pure UI regression checks for the larger player and direct chapter controls."""
import runpy
import unittest
from pathlib import Path
HUD=runpy.run_path(str(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'viewport_hud.py'))['PlayerHUD']
class Event:
    type='LEFTMOUSE'
    value='PRESS'
class PlayerTests(unittest.TestCase):
    def test_no_mode_switch(self):
        # User decision 2026-12-08: Practice is the only mode; no Watch | Practice row.
        hud=HUD();_,items,_=hud.layout(2300,1500,self.state())
        self.assertFalse([i for i in items if i['action']=='FOLLOW'])
        self.assertFalse([i for i in items if i['label'] in ('Watch','Practice')])
    def state(self):
        return {'ready':True,'index':0,'overview_text':'A stand holds a phone.',
                'steps':[{'title':'Support','reasoning':'Stability'},
                         {'title':'Retention','reasoning':'Prevent sliding'}]}
    def test_the_panel_stays_below_blenders_bars(self):
        hud=HUD();hud.under=80.;_,y,_,h=hud._panel(1500,900)
        self.assertLessEqual(y+h,900-80)
    def test_no_assist_button(self):
        # User decision 2026-12-06: no separate settings button; freeform is the
        # Watch mode and the checklist closes with its own ×.
        hud=HUD();_,items,_=hud.layout(2300,1500,self.state())
        self.assertFalse([i for i in items if str(i['action']).startswith('ASSIST')])
    def test_every_row_has_a_picture(self):
        # User decision: each row (Overview and every decision) shows the
        # teacher's model at its end; Overview shows the finished model.
        hud=HUD();state=self.state();state['final_index']=9
        state['steps'][0]['end']=4;state['steps'][1]['end']=9
        _,items,_=hud.layout(2300,1500,state)
        cards=[i for i in items if i['role']=='card']
        self.assertEqual([c['entry']['step_index'] for c in cards],[9,4,9])
        self.assertFalse([i for i in items if i['role']=='step_thumb'])          # no separate picture row
        drawn=[]
        hud.draw(2300,1500,state,lambda *a:None,lambda *a:None,lambda t,s:len(str(t))*s*.5,
                 lambda *a:None,None,lambda x,y,w,h,e:drawn.append(e['step_index']))
        self.assertEqual(drawn,[9,4,9])
    def test_direct_chapter_click_and_no_repeat(self):
        hud=HUD();state=self.state()
        _,items,_=hud.layout(2300,1500,state)
        self.assertFalse(any(i['action']=='REPEAT' for i in items))
        item=next(i for i in items if i['action']=='STEP' and i['value']==1)
        x,y,w,h=item['rect'];calls=[]
        self.assertTrue(hud.handle(Event(),x+w/2,y+h/2,2300,1500,state,lambda a,v:calls.append((a,v))))
        self.assertEqual(calls,[('STEP',1)])
    def test_overview_and_scaled_layout(self):
        hud=HUD();state=self.state();state['index']=-1;state['overview']=True
        panel,items,_=hud.layout(2300,1500,state)
        self.assertGreaterEqual(panel[2],340)
        hud.dpi=2.  # Retina: same logical size, twice the pixels
        retina,_,_=hud.layout(2300,1500,state)
        self.assertAlmostEqual(retina[2],panel[2]*2,delta=2)
        hud.dpi=1.
        self.assertTrue(next(i for i in items if i['action']=='OVERVIEW')['selected'])
        self.assertTrue(any('A stand holds a phone.' in i['label'] for i in items))
    def test_reset_view_button(self):
        # User decision 2026-12-25: shown only while the learner has turned the view away.
        hud=HUD();state=self.state()
        _,items,_=hud.layout(1600,1000,state)
        self.assertFalse([i for i in items if i['action']=='RESET_VIEW'])
        state['view_away']=True
        _,items,_=hud.layout(1600,1000,state)
        item=next(i for i in items if i['action']=='RESET_VIEW')
        self.assertIn('Reset view',item['label'])
        x,y,w,h=item['rect'];calls=[]
        self.assertTrue(hud.handle(Event(),x+w/2,y+h/2,1600,1000,state,lambda a,v:calls.append(a)))
        self.assertEqual(calls,['RESET_VIEW'])
    def test_when_the_view_counts_as_turned_away(self):
        away=runpy.run_path(str(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'tutorial'/'runtime'/'camera.py'))['looks_elsewhere']
        self.assertFalse(away(0.,0.,10.,10.));self.assertFalse(away(.1,1.,12.,10.))
        self.assertTrue(away(.5,0.,10.,10.));self.assertTrue(away(0.,6.,10.,10.));self.assertTrue(away(0.,0.,30.,10.))
    def test_timeline_cards_chips_and_no_media_controls(self):
        hud=HUD();state=self.state()
        state['steps'][0].update(tools=['Extrude Region','Bevel Edges'],step_ids=['a','b'])
        _,items,_=hud.layout(1600,1000,state)
        cards=[i for i in items if i.get('role')=='card']
        self.assertEqual([c['action'] for c in cards],['OVERVIEW','STEP','STEP'])
        self.assertEqual(cards[1]['subtitle'],'')   # the title names the decision; no counter
        self.assertEqual({i['label'] for i in items if i.get('role')=='chip'},{'EXTRUDE REGION','BEVEL EDGES'})
        self.assertFalse(any(i.get('role')=='reason_card' for i in items))   # removed by user decision 2026-12-08
        # Wording audit 2026-12-06: no speed slider, no seconds readout.
        self.assertFalse(any(i['action']=='SPEED_SET' for i in items))
        labels=[i['label'] for i in items]
        self.assertNotIn('Animation speed',labels)
        self.assertFalse(any(str(l).endswith(' s') and '/' in str(l) for l in labels))
        self.assertNotIn('WHY: FABRICATION',labels)
        self.assertTrue(any(i['action']=='PLAY' for i in items) and any(i['action']=='PAUSE' for i in items))
    def outline(self,parts=3):
        """Two chapters; the first has two sections, the first of them with three parts of two steps each."""
        def made(k,state):return {'name':f'Part {k}','first':2*k,'last':2*k+1,'state':state,'tools':[
            {'icon':'cube','word':'Cube','first':2*k,'last':2*k,'star':False,'state':'done'},{'icon':'move','word':'Move','first':2*k+1,'last':2*k+1,'star':True,'state':'now'}]}
        rows=[made(k,'done' if k==0 else 'now' if k==1 else 'next') for k in range(parts)];n=2*parts
        one={'title':'Base','first':0,'last':n+1,'from':0.,'to':.75,'minutes':8,'progress':.3,'done':False,'resume':3,'sections':[
            {'title':'Mount the plate','first':0,'last':n-1,'state':'now','parts':rows},{'title':'Shape the foot','first':n,'last':n+1,'state':'next','parts':[made(parts,'next')]}]}
        two={'title':'Housing','first':n+2,'last':n+3,'from':.75,'to':1.,'minutes':3,'progress':0.,'done':False,'resume':n+2,'sections':[{'title':'','first':n+2,'last':n+3,'state':'next','parts':[made(parts+1,'next')]}]}
        return dict(self.state(),outline={'chapters':[one,two],'marks':[.1,.11,.9]},step=3,elapsed=30.,total=100.)
    def click(self,hud,state,test):
        _,items,_=hud.layout(1600,1000,state);x,y,w,h=next(i for i in items if test(i))['rect'];calls=[]
        self.assertTrue(hud.handle(Event(),x+w/2,y+h/2,1600,1000,state,lambda a,v:calls.append((a,v))));hud.reset_input()
        return calls
    def test_parts_timeline_with_the_step_above(self):
        # User decision 2026-12-28: no page to choose a chapter first; the timeline is the way around.
        hud=HUD();state=self.outline()
        panel,items,_=hud.layout(1600,1000,state)
        self.assertEqual([(i['label'],i.get('state')) for i in items if i['role'] in ('part_card','part_now')],[('Part 0','done'),('Part 1',None),('Part 2','next')])
        self.assertEqual([i['label'] for i in items if i['role']=='section'],['Mount the plate','Shape the foot'])   # only the open one shows its parts
        self.assertEqual([(i['label'],i['selected'],i['star']) for i in items if i['role']=='tool'],[('Cube',False,False),('Move',True,True)])
        self.assertFalse([i for i in items if i['role'] in ('card','chip')])
        self.assertTrue(all(i['rect'][1]>=panel[1] and i['rect'][0]>=panel[0] for i in items))
        self.assertFalse([i for i in items if i['role']=='chapter' or i['action'] in ('BROWSE','OVERVIEW')])
        self.assertEqual(self.click(hud,state,lambda i:i['label']=='Part 2'),[('GOTO',4)])
        self.assertEqual(self.click(hud,state,lambda i:i['label']=='Shape the foot'),[('GOTO',6)])
    def test_the_panel_is_slim_while_the_learner_works(self):
        # User decision 2026-12-26: whole when a section opens, slim once its work begins.
        hud=HUD();state=self.outline();whole,_,_=hud.layout(1600,1000,state);ask=dict(state,asked=True)
        slim,items,_=hud.layout(1600,1000,ask)
        self.assertLess(slim[2]*slim[3],.33*whole[2]*whole[3])
        self.assertAlmostEqual(slim[0]+slim[2],whole[0]+whole[2]);self.assertAlmostEqual(slim[1]+slim[3],whole[1]+whole[3])   # the same corner
        self.assertEqual(hud.panel(1600,1000),slim)                                                       # what the view keeps clear of
        self.assertEqual([(i['role'],i['label']) for i in items if i['role'] in ('slim_head','slim_part','slim_now')],
                         [('slim_head','1  Base'),('slim_part','Part 0'),('slim_now','Part 1'),('slim_part','Part 2')])
        self.assertTrue(all(i['rect'][1]>=slim[1] and i['rect'][0]>=slim[0] and i['rect'][0]+i['rect'][2]<=slim[0]+slim[2]+.1 for i in items))
        self.assertEqual(hud.layout(1600,1000,state)[0],slim)                                             # not back and forth at every step
        self.assertEqual(self.click(hud,ask,lambda i:i['label']=='Part 2'),[('GOTO',4)])
        self.assertEqual(self.click(hud,ask,lambda i:i['action']=='SEEK')[0][0],'SEEK')
        self.click(hud,ask,lambda i:i['action']=='COLLAPSE');self.assertEqual(hud.layout(1600,1000,ask)[0],whole)
        self.click(hud,ask,lambda i:i['action']=='COLLAPSE');self.assertEqual(hud.layout(1600,1000,ask)[0],slim)
        self.assertGreater(hud.layout(1600,1000,dict(state,step=6))[0][3],slim[3])                        # the next section is seen whole first
    def test_slim_panel_draws(self):
        drawn=[]
        HUD().draw(1600,1000,dict(self.outline(),asked=True,view_away=True,error='Off'),lambda *a:None,lambda *a:drawn.append(a[2]),lambda t,s:len(str(t))*s*.5,lambda *a:None,lambda *a:drawn.append(a[3]),lambda x,y,w,h,e:drawn.append(e['picture'][0]))
        for what in ('chapter','part','icon:cube','Part 1','Move','◎  Reset view','Off'):self.assertIn(what,drawn)
    def test_parts_opening_shows_the_first_step_and_its_words(self):
        hud=HUD();state=dict(self.outline(),overview=True,index=-1,step=0);_,items,_=hud.layout(1600,1000,state)
        self.assertEqual([i['label'] for i in items if i['role']=='chapter_head'],['1  Base'])
        self.assertTrue([i for i in items if 'A stand holds a phone.' in i['label']])
    def test_dragging_the_timeline(self):
        # It stays under the pointer, shows the step it stands at, and that step begins when it is let go.
        hud=HUD();state=dict(self.outline(),asked=True,playing=True);size=(1600,1000);calls=[];send=lambda a,v:calls.append((a,v))
        def event(kind,value,x):e=Event();e.type,e.value=kind,value;return hud.handle(e,x,y,*size,state,send)
        slim,items,_=hud.layout(*size,state);x,y,w,h=next(i for i in items if i['action']=='SEEK')['rect'];y+=h/2
        self.assertTrue(event('LEFTMOUSE','PRESS',x+w*.3));state.update(asked=False,playing=False,step=8,index=1)     # dragged into chapter 2
        self.assertTrue(event('MOUSEMOVE','NOTHING',x+w*.9))
        panel,items,_=hud.layout(*size,state)
        self.assertEqual(panel[2],slim[2]);self.assertAlmostEqual(panel[1],slim[1])
        self.assertEqual([i['label'] for i in items if i['role'] in ('slim_head','slim_now')],['2  Housing','Part 4'])
        hud.foot=1000/hud._scale(*size)-60-slim[3]/hud._scale(*size);state.update(step=3,index=0);panel,items,_=hud.layout(*size,state)
        self.assertLessEqual(panel[1]+panel[3],1000-45*hud._scale(*size)+.1)                             # never under Blender's own bars
        self.assertTrue(event('LEFTMOUSE','RELEASE',x+w*.9))
        self.assertEqual([a for a,_ in calls],['SEEK','SEEK','SETTLE']);self.assertAlmostEqual(calls[1][1],.9);self.assertIs(calls[2][1],True)
        self.assertGreater(hud.layout(*size,state)[0][3],slim[3])                                         # the new section, whole
    def test_parts_timeline_is_the_seek_bar(self):
        hud=HUD();state=self.outline();_,items,_=hud.layout(1600,1000,state)
        a,b=[i['rect'] for i in items if i['role']=='block'];self.assertGreater(a[2],2.5*b[2])       # as wide as the chapter is long
        self.assertEqual(len([i for i in items if i['role']=='mark']),2)                              # neighbours share a dot
        calls=self.click(hud,state,lambda i:i['action']=='SEEK');self.assertEqual(calls[0][0],'SEEK');self.assertAlmostEqual(calls[0][1],.5)
        self.assertEqual(len([i for i in items if i['action']=='SEEK']),1)
    def test_long_section_keeps_the_part_being_made_in_view(self):
        hud=HUD();state=self.outline(27);rows=state['outline']['chapters'][0]['sections'][0]['parts']
        for k,p in enumerate(rows):p['state']='now' if k==20 else 'next'
        state['step']=40;panel,items,most=hud.layout(1600,1000,state)
        self.assertGreater(most,0);self.assertEqual([i['label'] for i in items if i['role']=='part_now'],['Part 20'])
        self.assertTrue(all(i['rect'][1]>=panel[1]+60*hud.ui_scale for i in items if i['role'] in ('part_card','part_now')))
    def test_parts_panel_draws(self):
        for over in (False,True):
            drawn=[];state=dict(self.outline(),overview=over)
            HUD().draw(1600,1000,state,lambda *a:None,lambda *a:drawn.append(a[2]),lambda t,s:len(str(t))*s*.5,lambda *a:None,lambda *a:drawn.append(a[3]),lambda x,y,w,h,e:drawn.append(e['picture'][0]))
            self.assertIn('chapter',drawn)
            if not over:self.assertIn('icon:cube',drawn);self.assertIn('part',drawn)
    def test_lessons_without_parts_keep_their_chips(self):
        hud=HUD();state=self.state();state['index']=0
        state['steps'][1].update(tools=['Cube','Bevel'])
        _,items,_=hud.layout(1600,1000,state)
        self.assertEqual({i['label'] for i in items if i.get('role')=='chip'},{'CUBE','BEVEL'})
    def test_the_first_screen_only_opens_lessons(self):
        # User decision 2026-12-28: no examples, nothing to upload or build.
        hud=HUD();panel,items,_=hud.layout(1600,1000,{'studio':True,'entries':[]})
        self.assertEqual([(i['label'],i['action']) for i in items if i['action'] not in ('MOVE','COLLAPSE','CLOSE')],[('Open a lesson…','STUDIO_OPEN')])
        self.assertLess(panel[3],.3*1000)
        two=dict(studio=True,entries=[{'id':'a','title':'V4','lesson':None}]);self.assertGreater(hud.layout(1600,1000,two)[0][3],panel[3])
    def test_library_is_a_grid_of_tiles(self):
        hud=HUD()
        state={'studio':True,'entries':[{'id':str(i),'title':f'Tutorial {i}','lesson':None} for i in range(7)]}
        _,items,max_scroll=hud.layout(1600,1000,state)
        tiles=[i for i in items if i.get('role')=='tile']
        self.assertGreaterEqual(len(tiles),2)
        self.assertEqual(len({round(t['rect'][1]) for t in tiles[:2]}),1)   # two per row
        self.assertGreater(tiles[0]['rect'][2],120)                        # not tiny
        self.assertTrue(all(t['action']=='STUDIO_PLAY' for t in tiles))
        x,y,w,h=tiles[1]['rect'];calls=[]
        hud.handle(Event(),x+w/2,y+h/2,1600,1000,state,lambda a,v:calls.append((a,v)))
        self.assertEqual(calls,[('STUDIO_PLAY','1')])
        self.assertGreater(max_scroll,0)
if __name__=='__main__':unittest.main()
