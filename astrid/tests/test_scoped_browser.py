from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import os,json,threading
from urllib.parse import parse_qsl
from uuid import uuid4
from core.application import scoped_browser as sb
from core.application.runtime_entities import RuntimeProblem,native
from core.adapters.storage import profile

class ScopeBrowserTest(TestCase):
    def test_exact_form_and_isolation(self):
        if not os.getenv('ASTRID_QA_CHROMIUM'):self.skipTest('Set ASTRID_QA_CHROMIUM to the explicitly selected local test engine.')
        hits=[];outside=[]
        class Other(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):outside.append(self.path);self.send_response(200);self.end_headers()
        other=ThreadingHTTPServer(('127.0.0.1',0),Other);threading.Thread(target=other.serve_forever,daemon=True).start()
        class Local(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers()
                self.wfile.write(f"""<!doctype html><title>ASTRID QA</title><p>Проверяемый фрагмент учебного сайта.</p>
                  <img src="http://127.0.0.1:{other.server_port}/outside"><form name="exercise" action="/submit" method="post"><label>Тема<input name="topic" required></label><label>Балл<select name="grade"><option value="4">4</option><option value="5">5</option></select></label><button>Применить</button></form>
                  <form action="/password" method="post"><label>Password<input type="password" name="password" value="this-must-not-be-returned"></label><button>Войти</button></form><form method="post" action="http://127.0.0.1:{other.server_port}/deny"><input name="name"></form>""".encode())
            def do_POST(self):
                data=self.rfile.read(int(self.headers['Content-Length'])).decode('utf-8');hits.append((self.path,parse_qsl(data,keep_blank_values=True)))
                self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write('Подтверждённый ответ сервера'.encode())
        server=ThreadingHTTPServer(('127.0.0.1',0),Local);threading.Thread(target=server.serve_forever,daemon=True).start()
        origin='http://127.0.0.1:'+str(server.server_port)
        try:
            with TemporaryDirectory() as tmp,patch.dict(os.environ,{'ASTRID_SCOPED_BROWSER_ENABLE':'1','ASTRID_SCOPED_BROWSER_TEST_ORIGIN':origin,'ASTRID_SCOPED_CHROMIUM':os.environ['ASTRID_QA_CHROMIUM']}),profile(Path(tmp)) as db:
                def call(a,**kw):return sb.handle(db,Path(tmp),{'op':'browser','action':a,**kw})
                with self.assertRaises(RuntimeProblem):call('open',url=origin,confirm='wrong')
                with self.assertRaises(RuntimeProblem):call('open',url='http://127.0.0.1:'+str(other.server_port),confirm='open-fresh-origin')
                opened=call('open',url=origin,confirm='open-fresh-origin');sid=opened['sessionId'];self.assertTrue(opened['fresh'] and opened['test'])
                try:
                    with self.assertRaises(RuntimeProblem):call('read',sessionId='not-current',confirm='read-selected-origin')
                    r=call('read',sessionId=sid,confirm='read-selected-origin')
                    self.assertTrue(r['forms'][0]['supported']);self.assertFalse(r['forms'][1]['supported']);self.assertFalse(r['forms'][2]['supported'])
                    self.assertNotIn('this-must-not-be-returned',json.dumps(r))
                    self.assertFalse(outside);self.assertFalse(hits)
                    s=call('save_selection',sessionId=sid,snapshotDigest=r['digest'],quote='Проверяемый фрагмент учебного сайта.',share=False,requestId=str(uuid4()),confirm='save-exact-browser-quote')['entity']
                    self.assertTrue(s['private']);self.assertIsNone(native(db,s['id'],False))
                    with self.assertRaises(RuntimeProblem):call('prepare',sessionId=sid,snapshotDigest='bad',formIndex=0,values={'topic':'Тест','grade':'5'},confirm='preview-form-only')
                    plan=call('prepare',sessionId=sid,snapshotDigest=r['digest'],formIndex=0,values={'topic':'Тест','grade':'5'},confirm='preview-form-only')
                    self.assertFalse(hits)
                    with self.assertRaises(RuntimeProblem):call('execute',sessionId=sid,draftId=plan['id'],confirm='wrong')
                    db.execute('INSERT INTO rt_state VALUES(?,?)',('policy:class:external',json.dumps({'deny':True})));db.commit()
                    with self.assertRaises(RuntimeProblem):call('execute',sessionId=sid,draftId=plan['id'],confirm='submit:'+plan['digest'])
                    db.execute("DELETE FROM rt_state WHERE k='policy:class:external'");db.commit()
                    result=call('execute',sessionId=sid,draftId=plan['id'],confirm='submit:'+plan['digest'])
                    self.assertEqual('response_received',result['state'],result);self.assertEqual(200,result['httpStatus']);self.assertTrue(result['submitted'])
                    self.assertEqual([('/submit',[('topic','Тест'),('grade','5')])],hits)
                    self.assertFalse(outside)
                    with self.assertRaises(RuntimeProblem):call('execute',sessionId=sid,draftId=plan['id'],confirm='submit:'+plan['digest'])
                finally:call('close',sessionId=sid)
        finally:server.shutdown();other.shutdown();server.server_close();other.server_close()
