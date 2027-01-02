"""Synthetic loopback service: exact preview endpoint, no serial/device API calls."""
import json,os,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
from core.adapters.storage import profile
from core.application import plotter_preview as p
from core.application.runtime_entities import RuntimeProblem
SCENE={'objects':[{'id':'penlab-1','name':'Учебная фикстура','visible':True,'no_optimize':True,'paths':[[[4.2,3.8],[5.3,4.1],[6,4.6]],[[8,7]]]}]}
CFG={'origin':'top-left','pen_mode':'z','z_up':-2,'z_down':2,'feed_rate':1500,'travel_speed':2500,'z_feed':3000}
CODE='G21\nG90\nG1 Z-2 F3000\nG0 X4.200 Y3.800\nG1 Z2 F3000\nG1 X5.300 Y4.100 F1500\nG1 X6.000 Y4.600 F1500\nG1 Z-2 F3000\nG0 X8.000 Y7.000\nG1 Z2 F3000\nG1 Z-2 F3000\nG0 X0 Y0\n'
class PlotterPreview(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
  self.calls=[];owner=self
  class H(BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_POST(self):
    owner.calls.append((self.path,json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
    if owner.redirect:self.send_response(302);self.send_header('Location','/api/job/send');self.end_headers();return
    x=json.dumps({'gcode':owner.code,'blocked':owner.blocked,'preview_id':'synthetic-preview-only','stats':{'fixture':True}}).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(x)));self.end_headers();self.wfile.write(x)
  self.code=CODE;self.blocked=False;self.redirect=False;self.srv=ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=self.srv.serve_forever,daemon=True).start();self.addCleanup(self.srv.server_close);self.addCleanup(self.srv.shutdown)
  env=patch.dict(os.environ,{'ASTRID_PLOTTER_PREVIEW_ENABLE':'1','ASTRID_PLOTTER_PREVIEW_URL':f'http://127.0.0.1:{self.srv.server_port}'});env.start();self.addCleanup(env.stop)
 def call(self,requestId='test-one',**fields):
  with profile(self.folder) as db:return p.handle(db,self.folder,dict(op='plotter',action='preview',requestId=requestId,scene=SCENE,cfg=CFG,widthMm=210,heightMm=297,confirm='preview-only-no-motion')|fields)['receipt']
 def test_actual_loopback_exact_paths_and_idempotence(self):
  r=self.call();self.assertTrue(r['verified']);self.assertFalse(r['physicalSent']);self.assertEqual(r['checkedPaths']['paths'],2);self.assertEqual(r,self.call());self.assertEqual(len(self.calls),1);self.assertEqual(self.calls[0][0],'/api/gcode/preview');self.assertEqual(self.calls[0][1]['scene']['objects'][0]['paths'],SCENE['objects'][0]['paths'])
  with self.assertRaises(RuntimeProblem):self.call(widthMm=200)
 def test_refusal_before_network_and_no_redirect(self):
  with self.assertRaises(RuntimeProblem):self.call(confirm='send')
  with self.assertRaises(RuntimeProblem):self.call(scene={'objects':[{'id':'x','no_optimize':True,'paths':[[[211,1]]]}]})
  self.assertEqual(self.calls,[]);self.redirect=True
  with self.assertRaises(RuntimeProblem):self.call()
  self.assertEqual([x[0] for x in self.calls],['/api/gcode/preview'])
 def test_reject_wrong_paths_modes_and_blocked(self):
  for n,bad in enumerate((CODE.replace('X6.000','X7.000'),CODE.replace('G1 X6.000','G0 X6.000'),CODE.replace('G90','G91'),CODE.replace('G0 X8.000','G0 X1000'),CODE+'G4 P0.1\n',CODE.replace('G1 Z2 F3000','G1 Z20 F3000'))):
   self.code=bad
   with self.subTest(n=n),self.assertRaises(RuntimeProblem):self.call(requestId='bad-'+str(n))
  self.blocked=True;self.code='';r=self.call(requestId='blocked');self.assertTrue(r['blocked']);self.assertIsNone(r['gcode']);self.assertFalse(r['physicalSent'])
if __name__=='__main__':unittest.main()
