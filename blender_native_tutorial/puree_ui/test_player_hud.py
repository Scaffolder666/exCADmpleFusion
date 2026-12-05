"""Pure UI regression checks for the larger player and direct chapter controls."""
import runpy
import unittest
from pathlib import Path
HUD=runpy.run_path(str(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'viewport_hud.py'))['PlayerHUD']
class Event:
    type='LEFTMOUSE'
    value='PRESS'
class PlayerTests(unittest.TestCase):
    def test_follow_switch_has_three_levels(self):
        hud=HUD();state=self.state();state['follow_level']='STEP'
        _,items,_=hud.layout(2300,1500,state)
        follow=[i for i in items if i['action']=='FOLLOW']
        self.assertEqual([i['value'] for i in follow],['STEP','FEATURE','CHAPTER'])
        self.assertEqual([i['selected'] for i in follow],[True,False,False])
        x,y,w,h=follow[2]['rect'];calls=[]
        self.assertTrue(hud.handle(Event(),x+w/2,y+h/2,2300,1500,state,lambda a,v:calls.append((a,v))))
        self.assertEqual(calls,[('FOLLOW','CHAPTER')])
    def state(self):
        return {'ready':True,'index':0,'overview_text':'A stand holds a phone.',
                'steps':[{'title':'Support','reasoning':'Stability'},
                         {'title':'Retention','reasoning':'Prevent sliding'}]}
    def test_step_and_final_thumbnails_in_the_navigation_panel(self):
        # Sketch-Sketch Revolution: the navigation dialog always shows the
        # step-complete image and the final image, above the controls.
        hud=HUD();state=self.state();state['thumbs']=[('This step',3),('Final',9)]
        _,items,_=hud.layout(1600,1000,state)
        thumbs=[i for i in items if i['role']=='step_thumb']
        self.assertEqual([(i['label'],i['entry']['step_index']) for i in thumbs],[('This step',3),('Final',9)])
        reason=next(i for i in items if i['role']=='reason_card');pills=[i for i in items if i['action']=='FOLLOW']
        for t in thumbs:
            self.assertGreaterEqual(t['rect'][1],pills[0]['rect'][1]+pills[0]['rect'][3])     # above the controls
            self.assertLessEqual(t['rect'][1]+t['rect'][3],reason['rect'][1]+1)                 # below the reasoning
        self.assertFalse([i for i in hud.layout(1600,1000,self.state())[1] if i['role']=='step_thumb'])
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
    def test_teacher_view_button(self):
        hud=HUD();state=self.state()
        _,items,_=hud.layout(1600,1000,state)
        item=next(i for i in items if i['action']=='TEACHER_VIEW')
        x,y,w,h=item['rect'];calls=[]
        self.assertTrue(hud.handle(Event(),x+w/2,y+h/2,1600,1000,state,lambda a,v:calls.append(a)))
        self.assertEqual(calls,['TEACHER_VIEW'])
    def test_timeline_cards_chips_and_speed_slider(self):
        hud=HUD();state=self.state()
        state['steps'][0].update(tools=['Extrude Region','Bevel Edges'],step_ids=['a','b'])
        _,items,_=hud.layout(1600,1000,state)
        cards=[i for i in items if i.get('role')=='card']
        self.assertEqual([c['action'] for c in cards],['OVERVIEW','STEP','STEP'])
        self.assertEqual(cards[1]['subtitle'],'Decision 1 · 2 operations')
        self.assertEqual({i['label'] for i in items if i.get('role')=='chip'},{'EXTRUDE REGION','BEVEL EDGES'})
        self.assertTrue(any(i.get('role')=='reason_card' for i in items))
        slider=next(i for i in items if i['action']=='SPEED_SET')
        x,y,w,h=slider['rect'];calls=[]
        hud.handle(Event(),x+w-.5,y+h/2,1600,1000,state,lambda a,v:calls.append((a,v)))
        self.assertEqual(calls[0][0],'SPEED_SET');self.assertGreater(calls[0][1],.99)
        self.assertTrue(any(i['action']=='PLAY' for i in items) and any(i['action']=='PAUSE' for i in items))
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
