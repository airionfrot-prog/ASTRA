"""Official TDLib JSON DTO contract against an explicit fixture, never a real login."""
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
import hashlib,json
from core.adapters.storage import profile
from core.application import telegram_personal as t
from core.application.runtime_entities import RuntimeProblem,native

class Fixture:
    def __init__(self):self.calls=[];self.sent={};self.folder=None;self.change=False;self.pending=False
    def msg(self,mid=333):
        return {'@type':'message','id':mid,'chat_id':111,'date':1700000000,'edit_date':1 if self.change else 0,'can_be_saved':True,'is_outgoing':False,'content':{'@type':'messageDocument','caption':{'text':'QA revision' if self.change else 'QA private source'},'document':{'file_name':'qa.txt','mime_type':'text/plain','document':{'id':987,'size':6}}}}
    def request(self,method,**kw):
        self.calls.append((method,kw))
        if method=='getAuthorizationState':return {'@type':'authorizationStateReady'}
        if method=='getMe':return {'id':55}
        if method=='getChats':return {'chat_ids':[111,222]}
        if method=='getChat':return {'id':kw['chat_id'],'title':'Allowed fixture' if kw['chat_id']==111 else 'Other fixture','type':{'@type':'chatTypePrivate'},'permissions':{'can_send_basic_messages':True}}
        if method=='getChatHistory':return {'messages':[self.msg(),{**self.msg(444),'can_be_saved':False},{**self.msg(445),'chat_id':222}]}
        if method=='getMessage':return self.msg(kw['message_id'])
        if method=='downloadFile':
            path=self.folder/'qa.txt';path.write_bytes(b'actual')
            return {'id':987,'local':{'is_downloading_completed':True,'path':str(path)}}
        if method=='sendMessage':
            self.pending=True
            return {'chat_id':111,'id':999,'sending_state':{'@type':'messageSendingStatePending'}}
        if method=='close':return {'@type':'ok'}
        raise AssertionError(method)
    def poll(self):
        if self.pending:self.sent[(111,999)]={'state':'sent','messageId':'1000'}

class TdPersonalTest(TestCase):
    def test_scoped_import_revision_files_receipt(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'profile';folder.mkdir()
            f=Fixture();s=t.Session(folder,f);f.folder=s.files
            key=str(folder.resolve());t.CLIENTS[key]=s
            try:
                with profile(folder) as db:
                    def call(action,**kw):return t.handle(db,folder,{'op':'telegram','action':action,**kw})
                    with self.assertRaises(RuntimeProblem):call('list')
                    self.assertFalse(any(c[0]=='getChats' for c in f.calls))
                    chats=call('list',confirm='list-chat-titles')['items'];self.assertEqual(2,len(chats))
                    with self.assertRaises(RuntimeProblem):call('history',chatId='222',confirm='read-selected-chat')
                    self.assertFalse(any(c[0]=='getChatHistory' for c in f.calls))
                    with self.assertRaises(RuntimeProblem):call('select',chatId='111',title='wrong',confirm='allow-one-chat')
                    call('select',chatId='111',title='Allowed fixture',confirm='allow-one-chat')
                    items=call('history',chatId='111',confirm='read-selected-chat')['items'];self.assertEqual(1,len(items));m=items[0]
                    params={'chatId':'111','messageId':'333','digest':m['digest'],'includeFile':True,'confirm':'import-selected-message'}
                    f.change=True
                    with self.assertRaises(RuntimeProblem):call('import',**params)
                    self.assertFalse(any(c[0]=='downloadFile' for c in f.calls))
                    f.change=False
                    a=call('import',**params);source=native(db,a['sourceId'],True);doc=native(db,a['fileId'],True)
                    self.assertTrue(source['private']);self.assertTrue(doc['private']);self.assertEqual('QA private source',source['body'])
                    self.assertEqual(hashlib.sha256(b'actual').hexdigest(),doc['meta']['sha256'])
                    self.assertIsNone(native(db,a['sourceId'],False));self.assertIsNone(native(db,a['fileId'],False))
                    self.assertTrue(call('import',**params)['reused'])
                    f.change=True;m=call('history',chatId='111',confirm='read-selected-chat')['items'][0];params['digest']=m['digest']
                    b=call('import',**params)
                    self.assertEqual(a['sourceId'],b['sourceId'])
                    self.assertEqual('QA revision',native(db,b['sourceId'],True)['body'])
                    draft=call('draft',chatId='111',text='QA exact recipient',confirm='prepare-message')['draft']
                    with self.assertRaises(RuntimeProblem):call('send',draftId=draft['id'],confirm='wrong')
                    self.assertFalse(any(c[0]=='sendMessage' for c in f.calls))
                    db.execute('INSERT INTO rt_state VALUES(?,?)',('policy:class:external',json.dumps({'deny':True})));db.commit()
                    with self.assertRaises(RuntimeProblem):call('send',draftId=draft['id'],confirm='send:111:'+draft['digest'])
                    db.execute("DELETE FROM rt_state WHERE k='policy:class:external'");db.commit()
                    receipt=call('send',draftId=draft['id'],confirm='send:111:'+draft['digest'])['receipt'];self.assertEqual('pending',receipt['state'])
                    self.assertEqual(111,[c[1]['chat_id'] for c in f.calls if c[0]=='sendMessage'][0])
                    self.assertEqual(0,[c[1]['options']['paid_message_star_count'] for c in f.calls if c[0]=='sendMessage'][0])
                    self.assertEqual('sent',call('send_status',draftId=draft['id'])['receipt']['state'])
                    self.assertTrue(call('send',draftId=draft['id'],confirm='send:111:'+draft['digest'])['replayed'])
                    self.assertEqual(1,sum(c[0]=='sendMessage' for c in f.calls))
                    call('unselect',chatId='111')
                    with self.assertRaises(RuntimeProblem):call('history',chatId='111',confirm='read-selected-chat')
            finally:t.CLIENTS.pop(key,None)

    def test_exact_document_draft_and_private_scope(self):
        from core.application.library import asset
        from core.application.runtime_entities import save
        import base64
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/'profile';folder.mkdir()
            f=Fixture();s=t.Session(folder,f);f.folder=s.files
            key=str(folder.resolve());t.CLIENTS[key]=s
            try:
                with profile(folder) as db:
                    call=lambda a,**q:t.handle(db,folder,dict(op='telegram',action=a,**q))
                    call('list',confirm='list-chat-titles');call('select',chatId='111',title='Allowed fixture',confirm='allow-one-chat')
                    binary=b'Exact document fixture payload';sha=hashlib.sha256(binary).hexdigest();ref='doc:fixture:'+sha
                    asset(db,dict(action='put',ref=ref,digest=sha,size=len(binary),mime='application/octet-stream',part=0,data=base64.b64encode(binary).decode()))
                    asset(db,dict(action='finish',ref=ref,digest=sha))
                    with db:
                        e=save(db,dict(kind='File',title='Документ.txt',private=True,meta={'assetRef':ref}))
                    with self.assertRaises(RuntimeProblem):call('draft',chatId='111',fileId=e['id'],text='',confirm='prepare-message')
                    d=call('draft',chatId='111',fileId=e['id'],text='Fixture caption',confirm='prepare-document')['draft']
                    self.assertTrue(d['attachment']['private']);self.assertEqual(d['attachment']['sha256'],sha);self.assertNotIn('ref',d['attachment'])
                    with db:e=save(db,{**e,'title':'Исправленный документ.txt'})
                    with self.assertRaisesRegex(RuntimeProblem,'attachment_changed_review_again'):call('send',draftId=d['id'],confirm='send:111:'+d['digest'])
                    self.assertFalse(any(c[0]=='sendMessage' for c in f.calls))
                    d=call('draft',chatId='111',fileId=e['id'],text='Fixture caption',confirm='prepare-document')['draft']
                    with self.assertRaises(RuntimeProblem):call('send',draftId=d['id'],confirm='wrong')
                    r=call('send',draftId=d['id'],confirm='send:111:'+d['digest'])['receipt']
                    self.assertEqual('pending',r['state']);self.assertEqual(sha,r['attachment']['sha256'])
                    sent=[c[1] for c in f.calls if c[0]=='sendMessage'];self.assertEqual(len(sent),1)
                    content=sent[0]['input_message_content'];self.assertEqual(content['@type'],'inputMessageDocument')
                    self.assertEqual(content['caption']['text'],'Fixture caption')
                    path=Path(content['document']['path']);self.assertEqual(path.read_bytes(),binary)
                    self.assertTrue(path.is_relative_to(s.folder/'outbound'));self.assertEqual(sent[0]['chat_id'],111)
                    self.assertEqual(call('send_status',draftId=d['id'])['receipt']['state'],'sent')
                    self.assertFalse(path.exists())
                    self.assertTrue(call('send',draftId=d['id'],confirm='send:111:'+d['digest'])['replayed']);self.assertEqual(len([c for c in f.calls if c[0]=='sendMessage']),1)
            finally:t.CLIENTS.pop(key,None)
