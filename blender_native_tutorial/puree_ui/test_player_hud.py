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
    def test_group_outline_is_one_kind_of_row(self):
        # User decision 2026-12-22 (replaces the part chips of 2026-12-20): the current group
        # shows the part just made, the part being made and the next part as plain rows;
        # its card says "part k of N" with a bar; other groups say how many parts they have.
        hud=HUD();state=self.state()
        state['steps'][0].update(tools=['Block','Bores','OilPan','Mount'],parts=[{'name':'Block','state':'done'},
            {'name':'Bores','state':'now'},{'name':'OilPan','state':'next'},{'name':'Mount','state':'next'}])
        state['steps'][1].update(tools=['Crankshaft','Rod'],parts=[{'name':'Crankshaft','state':'next'},{'name':'Rod','state':'next'}])
        _,items,_=hud.layout(1600,1000,state)
        parts=[i for i in items if i.get('role')=='part']
        self.assertEqual([(p['label'],p['value'],p['selected']) for p in parts],
                         [('Block','done',False),('Bores','now',True),('OilPan','next',False)])
        self.assertFalse([i for i in items if i.get('role')=='chip'])      # no chips on group cards
        card=next(i for i in items if i['action']=='STEP' and i['value']==0)
        self.assertEqual(card['subtitle'],'part 2 of 4');self.assertAlmostEqual(card['progress'],.25)
        nxt=next(i for i in items if i['action']=='STEP' and i['value']==1)
        self.assertEqual(nxt['subtitle'],'2 parts');self.assertIsNone(nxt['progress'])
        self.assertTrue(all(p['rect'][1]+p['rect'][3]<=card['rect'][1] for p in parts))   # under its card
        self.assertEqual(len({round(p['rect'][2]) for p in parts}),1)                       # one row width
        self.assertLess(nxt['rect'][1]+nxt['rect'][3],min(p['rect'][1] for p in parts))   # the next card moves down
    def test_long_group_shows_three_parts(self):
        # A recorded robot's torso group has 70 parts: only three part rows are drawn.
        hud=HUD();state=self.state()
        names=[f'Part{k:02d}' for k in range(70)]
        state['steps'][0].update(tools=names,parts=[{'name':n,'state':'done' if k<40 else 'now' if k==40 else 'next'}
                                                    for k,n in enumerate(names)])
        panel,items,_=hud.layout(1600,1000,state)
        self.assertEqual([p['label'] for p in items if p.get('role')=='part'],['Part39','Part40','Part41'])
        card=next(i for i in items if i['action']=='STEP' and i['value']==0)
        self.assertEqual(card['subtitle'],'part 41 of 70')
        self.assertTrue(all(p['rect'][1]>=panel[1] for p in items if p.get('role')=='part'))
    def test_part_being_made_lists_its_small_steps(self):
        # User request 2026-12-20: group -> part -> small steps, one level each; the
        # "k earlier" / "+k more" counters are not drawn (user decision 2026-12-22).
        hud=HUD();state=self.state()
        state['steps'][0].update(tools=['Block','OilPan'],parts=[{'name':'Block','state':'done'},{'name':'OilPan','state':'now'}],
            substeps=[{'title':'1 earlier','state':'earlier'},{'title':'Scale the OilPan (S) ×3','state':'done'},
                      {'title':'Move the OilPan (G)','state':'now'},{'title':'+2 more','state':'more'}])
        _,items,_=hud.layout(1600,1000,state)
        subs=[i for i in items if i.get('role')=='substep']
        self.assertEqual([(i['label'],i['value'],i['selected']) for i in subs],
            [('Scale the OilPan (S) ×3','done',False),('Move the OilPan (G)','now',True)])
        oil=next(i for i in items if i.get('role')=='part' and i['label']=='OilPan')
        self.assertTrue(all(i['rect'][1]+i['rect'][3]<=oil['rect'][1] for i in subs))       # under the part
        self.assertGreater(subs[0]['rect'][0],oil['rect'][0]+8)                                # indented one level
        nxt=next(i for i in items if i['action']=='STEP' and i['value']==1)
        self.assertLess(nxt['rect'][1]+nxt['rect'][3],min(i['rect'][1] for i in subs))
    def test_lessons_without_parts_keep_their_chips(self):
        hud=HUD();state=self.state();state['index']=0
        state['steps'][1].update(tools=['Cube','Bevel'])
        _,items,_=hud.layout(1600,1000,state)
        self.assertEqual({i['label'] for i in items if i.get('role')=='chip'},{'CUBE','BEVEL'})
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
