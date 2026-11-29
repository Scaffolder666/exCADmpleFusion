"""Pure UI regression checks for the larger player and direct chapter controls."""
import runpy
import unittest
from pathlib import Path
HUD=runpy.run_path(str(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'viewport_hud.py'))['PlayerHUD']
class Event:
    type='LEFTMOUSE'
    value='PRESS'
class PlayerTests(unittest.TestCase):
    def state(self):
        return {'ready':True,'index':0,'overview_text':'A stand holds a phone.',
                'steps':[{'title':'Support','reasoning':'Stability'},
                         {'title':'Retention','reasoning':'Prevent sliding'}]}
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
        self.assertGreater(panel[2],440)
        self.assertTrue(next(i for i in items if i['action']=='OVERVIEW')['selected'])
        self.assertTrue(any('A stand holds a phone.' in i['label'] for i in items))
if __name__=='__main__':unittest.main()
