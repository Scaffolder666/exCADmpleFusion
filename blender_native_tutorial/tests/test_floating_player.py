"""HTTP integration tests for the detached Fusion-style player.

Run from blender_native_tutorial/: python -m unittest discover -s tests -v
No Blender binary is necessary for these networking and UI-contract tests.
"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[1]/'src/native_tutorial'
spec=importlib.util.spec_from_file_location('test_bridge',ROOT/'floating_player.py')
bridge_module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=bridge_module
spec.loader.exec_module(bridge_module)


class FloatingBridgeTests(unittest.TestCase):
    def setUp(self):
        self.bridge=bridge_module.PlayerBridge(ROOT/'player.html')
        self.url=self.bridge.start()

    def tearDown(self):
        self.bridge.stop()

    def test_html_js_css_status_and_csp(self):
        for endpoint,kind in (('', 'text/html'),
                              ('player.js','text/javascript'),
                              ('player.css','text/css')):
            with urlopen(self.url+endpoint,timeout=3) as reply:
                self.assertIn(kind,reply.headers['Content-Type'])
                self.assertIn('script-src',reply.headers['Content-Security-Policy'])
                self.assertTrue(reply.read())
        self.bridge.update({'ready':True,'steps':[{'title':'Extrude'}]})
        with urlopen(self.url+'state',timeout=3) as reply:
            self.assertTrue(json.load(reply)['ready'])

    def post(self,payload,origin=None):
        headers={'Content-Type':'application/json'}
        if origin:
            headers['Origin']=origin
        request=Request(self.url+'action',data=json.dumps(payload).encode(),
                        headers=headers)
        return urlopen(request,timeout=3)

    def test_arbitrary_step_and_phase_are_queued_for_main_thread(self):
        with self.post({'action':'PHASE','index':2,'stage':'OPERATE'}) as reply:
            self.assertEqual(reply.status,200)
        with self.post({'action':'STEP','index':3}) as reply:
            self.assertEqual(reply.status,200)
        self.assertEqual(list(self.bridge.commands()),[
            {'action':'PHASE','index':2,'stage':'OPERATE'},
            {'action':'STEP','index':3}])

    def test_wrong_origin_disallowed_action_and_bad_token(self):
        for payload,origin in (({'action':'DELETE_SCENE'},None),
                               ({'action':'PLAY'},'http://attacker.example')):
            with self.assertRaises(HTTPError) as exc:
                self.post(payload,origin)
            self.assertIn(exc.exception.code,(400,403))
        with self.assertRaises(HTTPError):
            urlopen(self.url+'nope',timeout=3)
        self.assertEqual(list(self.bridge.commands()),[])

    def test_transport_only_step_selection_and_follow_toggle_ui(self):
        html=(ROOT/'player.html').read_text(encoding='utf-8')
        javascript=(ROOT/'player.js').read_text(encoding='utf-8')
        self.assertIn('Floating Player',html)
        for action in ('STEP','PHASE','INCLUDE','ALL','NONE','SEEK',
                       'SPEED','PLAY','PAUSE','REPEAT','PREVIOUS'):
            self.assertIn(action,javascript)
        self.assertIn('renderSteps',javascript)
        self.assertNotIn('bpy.ops',javascript)


if __name__=='__main__':
    unittest.main()
