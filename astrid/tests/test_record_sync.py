"""Selected record review: exact revision, privacy, ownership, atomic writers."""
import tempfile,unittest,uuid,time,json
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import native
from core.application import runtime_record_sync as rs,calendar_api as cal
from core.application.runtime_entities import RuntimeProblem
U=lambda:str(uuid.uuid4())
class RecordSync(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name);self.cm=profile(self.folder);self.db=self.cm.__enter__()
 def tearDown(self):self.cm.__exit__(None,None,None);self.tmp.cleanup()
 def call(self,action,agent=False,**kw):return handle(self.db,self.folder,dict(action=action,requestId=U(),**kw),agent=agent)
 def native(self,title,**kw):return self.call('entity.save',entity=dict(kind='Note',title=title,**kw))['entity']
 def select(self,items):
    first=self.call('record.sync.preview',items=items)['items'];items=[{k:x[k] for k in ('kind','id','revision','digest')} for x in first];g=self.call('record.sync.share',items=items,confirm='share-selected-records-for-review');return g['grantId'],first
 def proposal(self,g,x,fields,request=None):
    with self.db:
        self.db.execute('BEGIN IMMEDIATE');return rs.submit(self.db,g,dict(requestId=request or U(),kind=x['kind'],id=x['id'],baseRevision=x['revision'],baseDigest=x['digest'],fields=fields))
 def review(self,g,p,decision='accept'):
    return self.call('record.sync.review',grantId=g,proposalId=p['proposalId'],digest=p['digest'],decision=decision,confirm='review-selected-record-change')
 def test_exact_native_conflict_replay_private(self):
    n=self.native('Selected note',body='Fixture body',meta={'privateInternalPath':'never shared'});other=self.native('Unselected secret',body='not shared');private=self.native('Private',private=True)
    with self.assertRaisesRegex(RuntimeProblem,'unavailable'):self.select([{'kind':'native','id':private['id']}])
    with self.assertRaisesRegex(RuntimeProblem,'permission_denied'):self.call('record.sync.preview',agent=True,items=[{'kind':'native','id':n['id']}])
    g,[x]=self.select([{'kind':'native','id':n['id']}]);self.assertNotIn('privateInternalPath',json.dumps(rs.remote_state(self.db,g)));self.assertNotIn('Unselected secret',json.dumps(rs.remote_state(self.db,g)))
    bad={**x,'id':other['id']}
    with self.assertRaisesRegex(RuntimeProblem,'scope_denied'):self.proposal(g,bad,{'title':'not allowed'})
    rid=U();p=self.proposal(g,x,{'body':'Selected edit'},rid);self.assertEqual(self.proposal(g,x,{'body':'Selected edit'},rid),p)
    with self.assertRaisesRegex(RuntimeProblem,'request_conflict'):self.proposal(g,x,{'body':'different'},rid)
    self.assertEqual(native(self.db,n['id'])['body'],'Fixture body');report=self.call('record.sync.list')['proposals'][0];self.assertEqual(report['baseFields']['body'],'Fixture body');self.assertEqual(report['fields']['body'],'Selected edit')
    r=self.review(g,p);self.assertEqual(r['status'],'accepted');self.assertEqual(self.review(g,p),r);cur=native(self.db,n['id']);self.assertEqual(cur['revision'],2);self.assertEqual(cur['body'],'Selected edit');self.assertEqual(cur['meta'],n['meta'])
    newer=rs.remote_state(self.db,g)['items'][0];self.assertEqual(newer['revision'],2)
    incoming=self.proposal(g,newer,{'body':'Conflicting remote text'});changed=self.call('entity.save',entity={**cur,'body':'New local body'})['entity'];conflict=next(x for x in self.call('record.sync.list')['proposals'] if x['proposalId']==incoming['proposalId']);self.assertEqual(conflict['status'],'conflict');self.assertEqual(conflict['fields']['body'],'Conflicting remote text');self.assertEqual(conflict['current']['fields']['body'],'New local body')
    with self.assertRaisesRegex(RuntimeProblem,'conflict'):self.review(g,incoming)
    self.assertEqual(native(self.db,n['id'])['body'],'New local body');self.review(g,incoming,'reject')
    new=rs.remote_state(self.db,g)['items'][0];pending=self.proposal(g,new,{'body':'Sensitive proposal'});self.call('entity.save',entity={**changed,'private':True})
    with self.assertRaisesRegex(RuntimeProblem,'grant_unavailable'):rs.remote_state(self.db,g)
    reopened=self.call('entity.get',id=n['id'])['entity'];self.call('entity.save',entity={**reopened,'private':False})
    with self.assertRaisesRegex(RuntimeProblem,'grant_unavailable'):rs.remote_state(self.db,g)
    self.assertNotIn('Sensitive proposal',json.dumps(self.call('record.sync.list')))
    with self.assertRaisesRegex(RuntimeProblem,'conflict|unavailable'):self.review(g,pending)
    self.call('record.sync.revoke',grantId=g,confirm='revoke-selected-records')
    with self.assertRaisesRegex(RuntimeProblem,'grant_unavailable'):rs.remote_state(self.db,g)
 def test_real_calendar_and_task_preserve_identity_and_index(self):
    ev=cal.mutate_event(self.db,{'fields':{'title':'Fixture event','start':'2027-01-03T09:00:00+03:00','end':'2027-01-03T10:00:00+03:00','timezone':'Europe/Moscow','allDay':False}},'event_create')['event']
    task=cal.mutate_task(self.db,{'fields':{'title':'Fixture task','date':'2027-01-03','time':'09:00'}},'task_create')['task']
    g,items=self.select([{'kind':'calendar-event','id':ev['id']},{'kind':'calendar-task','id':task['id']}]);a,b=items
    for x,fields in [(a,{'start':'2027-01-03T10:00:00+03:00','end':'2027-01-03T11:00:00+03:00'}),(b,{'done':True,'title':'Reviewed task title'})]:
        p=self.proposal(g,x,fields);self.assertEqual(rs.snap(self.db,x['kind'],x['id'])['revision'],x['revision']);self.assertEqual(self.review(g,p)['status'],'accepted')
    report=cal.calendar_range(self.db,'2027-01-03','2027-01-04','Europe/Moscow');self.assertEqual(report['events'][0]['id'],ev['id']);self.assertEqual(report['events'][0]['originalStart'],'2027-01-03T10:00:00+03:00');self.assertEqual(report['tasks'][0]['id'],task['id']);self.assertTrue(report['tasks'][0]['done']);self.assertEqual(report['tasks'][0]['title'],'Reviewed task title')
    p=self.proposal(g,rs.snap(self.db,'calendar-task',task['id']),{'title':'Rollback fixture'})
    # A late failure after the actual calendar mutation must rollback both data
    # and acceptance receipt; no nested commit may escape the outer transaction.
    from unittest.mock import patch
    original=rs.event
    def fail(*a,**k):
        if a[1]=='record.sync.reviewed':raise RuntimeError('fixture rollback')
        return original(*a,**k)
    with patch.object(rs,'event',fail),self.assertRaisesRegex(RuntimeError,'fixture rollback'):self.review(g,p)
    self.assertEqual(rs.snap(self.db,'calendar-task',task['id'])['fields']['title'],'Reviewed task title');self.assertEqual(self.review(g,p)['status'],'accepted')
 def test_expiry_forget_and_revoke_no_candidate_replay(self):
    d=self.native('Delete source');g,[x]=self.select([{'kind':'native','id':d['id']}]);p=self.proposal(g,x,{'body':'Transient draft'})
    self.call('entity.forget',id=d['id'],revision=d['revision'],confirmId=d['id']);self.assertFalse(self.db.execute('SELECT 1 FROM rt_state WHERE k LIKE ?',(rs.P+g+':%',)).fetchone())
    with self.assertRaisesRegex(RuntimeProblem,'grant_unavailable'):rs.remote_state(self.db,g)
    n=self.native('Expiry fixture');g,[x]=self.select([{'kind':'native','id':n['id']}]);self.proposal(g,x,{'body':'expires'})
    with self.db:self.db.execute("UPDATE rt_state SET v=json_set(v,'$.expires',0) WHERE k=?",(rs.G+g,));rs.cleanup(self.db)
    self.assertFalse(self.db.execute('SELECT 1 FROM rt_state WHERE k LIKE ?',(rs.P+g+':%',)).fetchone())
    with self.assertRaisesRegex(RuntimeProblem,'grant_unavailable'):rs.remote_state(self.db,g)
if __name__=='__main__':unittest.main()
