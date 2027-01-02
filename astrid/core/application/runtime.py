"""Authenticated local bridge. No shell/eval/dynamic dispatch on model text.
Machine-facing reads and human-facing edits use separate registration paths.
Local-only preparation is expressly not confirmation of a remote action.
"""
import base64, hashlib, json, os, shutil, sqlite3, sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
from core.application.runtime_entities import (RuntimeProblem,stop,now,enc,uid,txt,integer,flag,obj,kind,event,native,legacy,get,save,listing,link,search,context,MEMORIES,KINDS)

# tool: level, args, adapter; level is set by the program, not by stored content.
TOOLS={
 'office.author':('local',['spec'],'office-author'),
 'office.inspect':('read',['id','revision','digest'],'office-binary'), 'office.edit':('local',['id','revision','digest','changes'],'office-binary'),
 'source.extract':('read',['sourceIds','query'],'local'), 'source.verify':('read',['citations'],'local'), 'source.compose':('prepare',['title','citations'],'local'),
 'memory.search':('read',['query'],'local'), 'study.get_subject':('read',['id'],'local'),
 'study.find_topic':('read',['query'],'local'), 'calendar.find_events':('read',['start','end','timezone'],'local'),
 'calendar.create_event':('local',['title','start','end','timezone'],'calendar'),
 'recording.start':('critical',[],'recording-device'), 'recording.get_transcript':('read',['recordingId'],'local'),
 'pdf.open_page':('prepare',['id','page'],'local'), 'document.create':('local',['name','text'],'workspace'),
 'document.edit':('local',['id','revision','find','text'],'workspace'), 'slides.create':('local',['name','text'],'workspace'),
 'workspace.open_file':('prepare',['id'],'local'), 'note.extract':('prepare',['sourceId'],'local'),
 'organizer.tomorrow':('read',['start','end','timezone'],'local'), 'telegram.prepare_send':('prepare',['personId','fileId'],'local'),
 'telegram.send':('external',['personId','fileId'],'telegram-session'), 'browser.open':('external',['url'],'browser-session'),
 'browser.download':('external',['url'],'browser-session'), 'plotter.prepare_job':('prepare',['pages'],'local'),
 'plotter.start':('critical',['id'],'physical-plotter'), 'course.import':('prepare',['courseId','materials'],'local'),
 'attention.review':('read',['date','timezone'],'local'),'course.download':('external',['courseId','moduleId','fileKey'],'coursorium-session'),'course.my_grades':('external',['courseId'],'coursorium-session'),'course.sync':('external',['courseId'],'coursorium-session'),'system.health':('read',[],'local'),
 'speech.synthesize':('local',['id'],'espeak-ng'),'photo.ocr':('prepare',['id'],'tesseract'),'recording.transcribe':('local',['recordingId'],'stt-provider')}
READS={'office.file.inspect','office.file.status','office.file.previewEdit','study.series.list','recording.suggestions.preview','notifications.list','source.extract','source.verify','source.compose','task.series.preview','privacy.folders.get','model.prices.get','model.usage.list','permissions.list','plan.get','plan.list','plan.preview','catalog','context.get','entity.list','entity.get','entity.versions','entity.related','memory.search','events.list','run.list','run.get','proposal.list','system.status','recording.get_transcript','person.resolve','model.routes'}
WRITES={'office.file.share','model.monitor.configure','model.monitor.check','model.monitor.read','recording.semantic.accept','study.series.configure','recording.suggestions.accept','notifications.read','privacy.folders.set','model.prices.set','task.series.materialize','permissions.set','plan.enqueue','plan.control','plan.revise','plan.retry','automation.create','device.report','entity.forget','context.set','entity.save','entity.link','entity.delete','entity.merge','entity.restore','entity.pin','run.enqueue','run.control','proposal.prepare','proposal.resolve','recording.begin','recording.mark','recording.segment','recording.finish','recording.edit','model.configure','memory.reindex'}
RUNSTATES={'queued','context','planning','running','checking','waiting_approval','paused','completed','error','cancelled'}
def route_catalog(db=None):
    from core.application.runtime_policy import denied
    from core.application.runtime_connectors import status as connector_status
    from core.application.runtime_contracts import schema
    from core.application.runtime_voice import ready as tts_ready
    live=connector_status(db)
    from core.application.runtime_media import tiny_ready
    try:
        from core.application.office_author import dependency_status
        office=dependency_status()
        office_available=office.get('pptx') or office.get('xlsx')
    except ImportError:office_available=False
    try:
        from core.application.runtime_office_edit import dependencies
        binary_available=dependencies()
    except ImportError:binary_available=False
    def available(k,v):return v[2] in ('local','workspace','calendar') or k=='office.author' and office_available or k in ('office.inspect','office.edit') and binary_available or k=='telegram.send' and live['telegramBot'] or k in ('course.sync','course.download','course.my_grades') and live['coursoriumReadOnly'] or k=='speech.synthesize' and tts_ready() or k=='photo.ocr' and bool(shutil.which('tesseract')) or k=='recording.transcribe' and tiny_ready(db)
    return {'version':1,'items':[{'name':k,'permission':v[0],'inputSchema':schema(k,v[1])[0],'outputSchema':schema(k,v[1])[1],'adapter':v[2],'available':available(k,v) and not denied(db,k,v[0]),'permissionDenied':denied(db,k,v[0]),'error':'permission_denied' if denied(db,k,v[0]) else None if available(k,v) else 'adapter_required'} for k,v in TOOLS.items()], 'entityKinds':list(KINDS.values()),'memoryKinds':sorted(MEMORIES),'runStates':sorted(RUNSTATES)}
def params(tool,args,allow_refs=False):
    from core.application.runtime_contracts import validate
    if tool not in TOOLS:stop('unknown_tool')
    args=obj(args,131072)
    if any(k not in args for k in TOOLS[tool][1]):stop('missing_argument')
    validate(tool,TOOLS[tool][1],args,allow_refs)
    return args
def runout(r):
    return {'id':r[0],'tool':r[1],'state':r[2],'priority':r[3],'due':r[4],'attempts':r[5],'result':json.loads(r[6]) if r[6] else None,'error':r[7],'updated':r[8],'parent':r[9]}
RC='id,tool,state,priority,due,attempts,result,error,updated,parent'
def runget(db,i):
    row=db.execute('SELECT '+RC+' FROM rt_run WHERE id=?',(txt(i,180,True),)).fetchone()
    return runout(row) if row else stop('not_found')
def enqueue(db,tool,args,q,parent=None,approved=False):
    from core.application.runtime_policy import denied
    params(tool,args)
    if denied(db,tool,TOOLS[tool][0]):stop('permission_denied')
    if tool=='telegram.send':
        from core.application.runtime_connectors import telegram_intent
        args={**args,'approvedIntent':telegram_intent(db,args)}
    p=integer(q.get('priority',0),-10,10); due=q.get('due') or now()
    try:
        dt=datetime.fromisoformat(due)
        if not dt.tzinfo:stop('invalid_due')
        due=dt.astimezone(timezone.utc).isoformat(timespec='milliseconds')
    except (ValueError,TypeError):stop('invalid_due')
    i=uid();s='waiting_approval' if TOOLS[tool][0] in ('local','external','critical') and not approved else 'queued';t=now()
    db.execute('INSERT INTO rt_run(id,tool,args,state,priority,due,created,updated,parent) VALUES(?,?,?,?,?,?,?,?,?)',(i,tool,enc(args),s,p,due,t,t,parent));event(db,'agent.run.'+s,i)
    if s=='waiting_approval':
        proposal(db,tool,args,q.get('reason') or 'Операция требует подтверждения пользователя',q.get('source') or 'agent.run',i)
    return runget(db,i)
def proposal(db,tool,args,reason,src,run=None):
    from core.application.runtime_policy import denied
    params(tool,args)
    if denied(db,tool,TOOLS[tool][0]):stop('permission_denied')
    if tool=='telegram.send':
        from core.application.runtime_connectors import telegram_intent
        args={**args,'approvedIntent':telegram_intent(db,args)}
    i=uid();db.execute('INSERT INTO rt_proposal(id,tool,args,reason,source,status,created,run) VALUES(?,?,?,?,?,?,?,?)',(i,tool,enc(args),txt(reason,1000,True),txt(src,200,True),'pending',now(),run));event(db,'proposal.created',i);return i
def showproposal(r):return dict(id=r[0],tool=r[1],args=json.loads(r[2]),reason=r[3],source=r[4],status=r[5],created=r[6],runId=r[7],revision=r[8])
def resolve(db,q):
    r=db.execute('SELECT * FROM rt_proposal WHERE id=?',(txt(q.get('id'),160,True),)).fetchone()
    if not r:stop('not_found')
    p=showproposal(r); decision=q.get('decision')
    if decision not in ('accept','reject') or p['status']!='pending':stop('conflict')
    if 'revision' in q and q['revision']!=p['revision']:stop('conflict')
    args=params(p['tool'],q.get('edited',p['args']));rid=p['runId']
    if decision=='accept' and p['tool']=='office.edit':
        from core.application.runtime_office_edit import preview as office_preview
        office_preview(db,args)
    if decision=='accept' and p['tool']=='office.author' and 'citations' in args:
        from core.application.runtime_evidence import checks
        if not checks(db,{'citations':args['citations']})['allVerified']:stop('source_context_changed')
    if decision=='accept' and p['tool']=='telegram.send':
        from core.application.runtime_connectors import telegram_intent
        if args!=p['args'] or telegram_intent(db,args)!=args.get('approvedIntent'):stop('approval_stale')
    if rid and runget(db,rid)['state']!='waiting_approval':stop('conflict')
    if rid and decision=='accept':
        from core.application.runtime_plan import parent_gate
        gate=parent_gate(db,runget(db,rid)['parent'])
        if gate!='ready':stop(gate)
    db.execute('UPDATE rt_proposal SET args=?,status=?,revision=revision+1 WHERE id=?',(enc(args),'accepted' if decision=='accept' else 'rejected',p['id']))
    if decision=='accept' and not rid:
        rid=enqueue(db,p['tool'],args,{},approved=True)['id'];db.execute('UPDATE rt_proposal SET run=? WHERE id=?',(rid,p['id']))
    elif rid:
        s='queued' if decision=='accept' else 'cancelled';db.execute('UPDATE rt_run SET args=?,state=?,updated=? WHERE id=?',(enc(args),s,now(),rid));event(db,'agent.run.'+s,rid)
    event(db,'proposal.'+decision,p['id']);return dict(id=p['id'],decision=decision,run=runget(db,rid) if rid else None)
def step(db,i,s):
    db.execute('UPDATE rt_run SET state=?,updated=? WHERE id=?',(s,now(),i));event(db,'agent.run.'+s,i)
def perform(db,folder,tool,a,run_id=None):
    # All effects outside this database must be handled by a configured adapter.
    # No synthetic transcript or receipt. Do not retry unknown external outcomes.
    from core.application.runtime_policy import denied
    if denied(db,tool,TOOLS[tool][0]):stop('permission_denied')
    adapter=TOOLS[tool][2]
    if tool=='attention.review':
        from core.application.runtime_flows import attention
        return attention(db,a)
    if tool=='speech.synthesize':
        from core.application.runtime_voice import synthesize
        return synthesize(db,a)
    if tool=='photo.ocr':
        from core.application.runtime_media import ocr
        return ocr(db,a)
    if tool=='recording.transcribe':
        from core.application.runtime_media import transcribe
        return transcribe(db,a)
    if tool=='telegram.send':
        from core.application.runtime_connectors import send_telegram
        return send_telegram(db,a)
    if tool=='course.download':
        from core.application.runtime_connectors import course_download
        return course_download(db,a)
    if tool=='course.my_grades':
        from core.application.runtime_connectors import my_grades
        return my_grades(a,db=db)
    if tool=='course.sync':
        from core.application.runtime_connectors import moodle
        return moodle(a,db=db)
    if tool=='office.inspect':
        from core.application.runtime_office_edit import inspect as office_inspect
        return office_inspect(db,a)
    if tool=='office.edit':
        from core.application.runtime_office_edit import apply as office_apply
        return office_apply(db,a,run_id)
    if tool=='office.author':
        # Only the already approved local run reaches this internal branch.
        # The owner author endpoint itself remains inaccessible to agent RPC.
        if not run_id:stop('approved_run_required')
        from core.application.runtime_evidence import checks
        if 'citations' in a and not checks(db,{'citations':a['citations']})['allVerified']:stop('source_context_changed')
        try:from core.application.office_author import handle as compose
        except ImportError:stop('adapter_required:office-author')
        descriptor=compose(db,dict(op='author',action='compose',requestId=run_id,confirm='create-editable-local-office',spec=a['spec']))['artifact']
        meta=dict(assetRef=descriptor['ref'],sha256=descriptor['digest'],size=descriptor['size'],mime=descriptor['mime'],format=descriptor['format'],source='office.author',interpretationVerified=False,
                  citations=[{'sourceId':c['sourceId'],'revision':c['revision'],'digest':c['digest']} for c in a.get('citations',[])],
                  evidenceSourceIds=list(dict.fromkeys(c['sourceId'] for c in a.get('citations',[]))))
        # Generated document may derive from multiple explicit sources.
        # Keep it private until owner manually promotes it to the shared library.
        f=save(db,dict(kind='File',title=descriptor['name'],meta=meta,private=True))
        return dict(artifactId=f['id'],revision=f['revision'],digest=descriptor['digest'],size=descriptor['size'],artifact=descriptor,private=True,ownerOnly=True)
    if adapter not in ('local','workspace','calendar'):stop('adapter_required:'+adapter)
    if tool=='memory.search':
        from core.application.runtime_models import hybrid
        return hybrid(db,a,search(db,a))
    if tool in ('calendar.find_events','organizer.tomorrow','calendar.create_event'):
        from core.application.calendar_api import handle as ch
        if tool=='calendar.create_event':return ch(db,folder,dict(op='calendar',action='event_create',request_id=run_id,fields={k:v for k,v in a.items() if k in ('title','start','end','timezone','location','description','allDay')}))
        result=ch(db,folder,dict(op='calendar',action='range',**{k:a[k] for k in ('start','end','timezone')}))
        from core.application.runtime_entities import sensitive
        result['tasks']=[t for t in result['tasks'] if not sensitive(db,t['id'])]
        return result
    if tool in ('document.create','slides.create','document.edit'):
        from core.application.agent import agent
        if tool=='document.edit':req={'op':'agent','action':'document_replace',**{k:a[k] for k in ('id','revision','find','text')}}
        else:req={'op':'agent','action':'office_create','format':'slides' if tool=='slides.create' else 'docs','name':txt(a['name'],180,True),'text':txt(a['text'],100000)}
        return agent(db,req)
    if tool=='study.get_subject':
        e=get(db,a['id'])
        if e['kind']!='Subject':stop('invalid_kind')
        return {'entity':e}
    if tool=='study.find_topic':return listing(db,{'query':a['query'],'kind':'Topic'})
    if tool=='recording.get_transcript':return transcript(db,a)
    if tool in ('workspace.open_file','pdf.open_page'):
        e=get(db,a['id']); page=integer(a.get('page',1),1,100000)
        if e['kind'] not in ('File','Artifact','Source','FileVersion'):stop('invalid_kind')
        return {'target':{'space':'workspace','documentId':e['id'],'page':page},'revision':e['revision'],'openInClient':True}
    if tool in ('source.extract','source.verify','source.compose'):
        from core.application import runtime_evidence as evidence
        result={'source.extract':evidence.extract,'source.verify':evidence.checks,'source.compose':evidence.compose}[tool](db,a)
        if tool=='source.verify':result['_citations']=a['citations']
        return result
    if tool=='note.extract':
        d=get(db,a['sourceId']);lines=[x.strip() for x in d['body'].splitlines() if x.strip()][:12]
        if not lines:stop('no_source_text')
        return {'mode':'extractive','sourceId':d['id'],'revision':d['revision'],'title':d['title'],'paragraphs':lines,'untrusted':True}
    if tool=='telegram.prepare_send':
        person=get(db,a['personId']);f=get(db,a['fileId'])
        if person['kind']!='Person' or f['kind'] not in ('File','Artifact','FileVersion'):stop('invalid_kind')
        return {'sent':False,'recipient':{'id':person['id'],'title':person['title']},'file':{'id':f['id'],'title':f['title'],'revision':f['revision']},'requiresConfirmation':True}
    if tool=='plotter.prepare_job':
        from math import hypot,isfinite
        pages=a['pages'];width=a.get('widthMm',210);height=a.get('heightMm',297)
        if type(width) not in (int,float) or type(height) not in (int,float) or not 1<=width<=3000 or not 1<=height<=3000 or not isinstance(pages,list) or not 1<=len(pages)<=100:stop('invalid')
        length=0;count=0
        for paths in pages:
            if not isinstance(paths,list) or not paths:stop('invalid')
            for path in paths:
                if not isinstance(path,list) or not path:stop('invalid')
                last=None
                for xy in path:
                    if not isinstance(xy,list) or len(xy)!=2 or not all(type(v) in (int,float) and isfinite(v) for v in xy):stop('invalid')
                    x,y=xy
                    if not 0<=x<=width or not 0<=y<=height:stop('out_of_bounds')
                    if last:length+=hypot(x-last[0],y-last[1])
                    last=xy;count+=1
        return {'pages':len(pages),'points':count,'drawingMm':round(length,3),'sent':False,'requiresPhysicalApproval':True}
    if tool=='course.import':
        course=get(db,a['courseId']);materials=a['materials']
        if course['kind']!='Subject' or not isinstance(materials,list) or len(materials)>100:stop('invalid')
        return {'course':course['id'],'drafts':[{'kind':'Source','title':txt(x['title'],200,True),'meta':{'subjectId':course['id'],'url':txt(x['url'],1500,True)}} for x in materials],'submitted':False}
    if tool=='system.health':return system(db,folder)
    stop('unknown_tool')
def tick(db,folder):
    # Existing profile gate is process-wide. One bounded action per wake; pure local
    # effects and state commit atomically except legacy services that commit internally.
    # Before invoking a service that can commit itself, mark and commit 'running'.
    # Crash recovery puts those runs in error/needs_review rather than re-applying.
    from core.application.runtime_plan import advance,parent_gate
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
    advanced=advance(db)
    from core.application.runtime_record_sync import cleanup as record_sync_cleanup
    record_sync_cleanup(db)
    from core.application.runtime_study_series import evaluate as study_evaluate
    from core.application.runtime_suggestions import evaluate as notification_evaluate
    from core.application.runtime_study_auto import evaluate as draft_evaluate
    sch=study_evaluate(db);notice=notification_evaluate(db);study_draft=draft_evaluate(db)
    nowt=now()
    recovering=db.execute("SELECT id,tool FROM rt_run WHERE state IN ('context','planning','running','checking')").fetchall()
    for i,tool in recovering:
        if TOOLS[tool][0] in ('read','prepare'):
            gate=parent_gate(db,runget(db,i)['parent'])
            if gate=='ready':step(db,i,'queued')
            elif gate=='plan_paused':step(db,i,'paused')
            elif gate=='plan_cancelled':step(db,i,'cancelled')
            else:
                db.execute('UPDATE rt_run SET error=? WHERE id=?',(gate,i));step(db,i,'error')
        else:
            db.execute("UPDATE rt_run SET state='error',error='mutation_status_unknown',updated=? WHERE id=?",(nowt,i));event(db,'agent.run.error',i,{'error':'mutation_status_unknown'})
    row=db.execute("SELECT id,tool,args FROM rt_run WHERE state='queued' AND due<=? ORDER BY priority DESC,due,created LIMIT 1",(nowt,)).fetchone()
    if not row:
        from core.application.runtime_flows import evaluate
        job=evaluate(db,enqueue)
        monitor=None
        if not (job or advanced or sch or notice or study_draft):
            from core.application.runtime_monitor import evaluate as monitor_evaluate
            monitor=monitor_evaluate(db)
        return {'worked':bool(job or advanced or sch or notice or study_draft or monitor),'scheduledId':job,'planId':advanced,'studySeries':sch,'notificationsCreated':notice,'studyDraft':study_draft,'modelMonitor':monitor}
    i,tool,raw=row
    from core.application.runtime_resources import acquire,release
    ticket=None
    if tool in ('recording.transcribe','photo.ocr','speech.synthesize'):
        try:ticket=acquire(folder,tool,360)
        except RuntimeProblem as exc:
            if str(exc)!='resource_busy':raise
            # A local, lightweight operation must not starve behind busy inference.
            alt=db.execute("SELECT id,tool,args FROM rt_run WHERE state='queued' AND due<=? AND tool NOT IN ('recording.transcribe','photo.ocr','speech.synthesize') ORDER BY priority DESC,due,created LIMIT 1",(nowt,)).fetchone()
            if alt:i,tool,raw=alt
            else:return {'worked':False,'deferred':'resource_busy'}
    for s in ('context','planning','running'):step(db,i,s)
    db.execute('UPDATE rt_run SET attempts=attempts+1 WHERE id=?',(i,));db.commit()
    try:
        gate=parent_gate(db,runget(db,i)['parent'])
        if gate in ('plan_paused','plan_cancelled'):
            step(db,i,'paused' if gate=='plan_paused' else 'cancelled')
            return {'worked':True,'run':runget(db,i)}
        if gate!='ready':stop(gate)
        result=perform(db,folder,tool,json.loads(raw),run_id=i);enc(result)
        step(db,i,'checking')
        if not isinstance(result,(dict,list)):stop('invalid_result')
        db.execute('UPDATE rt_run SET result=?,error=NULL WHERE id=?',(enc(result),i));step(db,i,'completed')
    except Exception as e:
        db.rollback();error=str(e) if isinstance(e,RuntimeProblem) else ('mutation_status_unknown' if TOOLS[tool][0] in ('external','local','critical') else 'tool_failed')
        db.execute('UPDATE rt_run SET error=? WHERE id=?',(error,i));step(db,i,'error')
    finally:
        if ticket:release(folder,ticket)
    return {'worked':True,'run':runget(db,i)}
def control(db,q):
    i=q.get('id');r=runget(db,i);s=r['state'];c=q.get('command')
    if c=='cancel' and s in ('queued','paused','waiting_approval'):
        step(db,i,'cancelled'); db.execute("UPDATE rt_proposal SET status='cancelled',revision=revision+1 WHERE run=? AND status='pending'",(i,))
    elif c=='pause' and s=='queued':step(db,i,'paused')
    elif c=='resume' and s=='paused':step(db,i,'queued')
    elif c=='retry' and s=='error' and r['error']!='mutation_status_unknown':
        from core.application.runtime_plan import parent_gate,parent_plan
        if parent_plan(db,r['parent']):stop('plan_retry_required')
        gate=parent_gate(db,r['parent'])
        if gate!='ready':stop(gate)
        tool,raw=db.execute('SELECT tool,args FROM rt_run WHERE id=?',(i,)).fetchone();return enqueue(db,tool,json.loads(raw),q,parent=i)
    else:stop('invalid_transition')
    return runget(db,i)
def transcript(db,q):
    i=q.get('recordingId');e=get(db,i)
    if e['kind']!='Recording':stop('invalid_kind')
    rows=db.execute("SELECT id FROM rt_entity WHERE kind='TranscriptSegment' AND private=0 AND deleted=0 AND json_extract(meta,'$.recordingId')=? ORDER BY json_extract(meta,'$.timeMs'),id LIMIT 1000",(i,)).fetchall()
    return {'recording':e,'items':[n for r in rows if (n:=native(db,r[0]))],'truncated':len(rows)==1000}
def recording(db,q):
    a=q['action'];i=q.get('recordingId')
    if a=='recording.begin':
        eid=q.get('eventId');ev=get(db,eid) if eid else None
        if ev and ev['kind']!='Event':stop('invalid_kind')
        meta={'status':'capturing','subjectId':q.get('subjectId'),'eventId':eid,'audioRef':txt(q.get('audioRef',''),300,True),'started':now(),'offline':flag(q.get('offline',False))}
        # A registered capture session is metadata, not proof hardware is recording.
        return {'recording':save(db,dict(kind='Recording',title=q.get('title') or (ev or {}).get('title') or 'Запись',meta=meta)),'hardwareStarted':False}
    r=get(db,i)
    if r['kind']!='Recording':stop('invalid_kind')
    if a=='recording.get_transcript':return transcript(db,q)
    if a=='recording.finish':
        if r['meta'].get('status')!='capturing':stop('invalid_transition')
        duration=integer(q.get('durationMs'),0,604800000)
        latest=db.execute("SELECT max(coalesce(json_extract(meta,'$.endMs'),json_extract(meta,'$.timeMs'),0)) FROM rt_entity WHERE deleted=0 AND json_extract(meta,'$.recordingId')=?",(i,)).fetchone()[0]
        if latest is not None and latest>duration:stop('duration_before_last_mark')
        r['meta'].update(status='stopped',durationMs=duration,stopped=now());r=save(db,r);event(db,'recording.completed',i);return {'recording':r}
    if a=='recording.edit':
        seg=get(db,q.get('id'))
        if seg['kind']!='TranscriptSegment' or seg['meta'].get('recordingId')!=i:stop('not_found')
        seg['revision']=q.get('revision');seg['body']=txt(q.get('text'),30000,True);seg['meta']['edited']=True;return {'entity':save(db,seg)}
    t=integer(q.get('timeMs'),0,r['meta'].get('durationMs',604800000));m={'timeMs':t,'recordingId':i,'subjectId':r['meta'].get('subjectId'),'eventId':r['meta'].get('eventId')}
    if a=='recording.segment':
        m.update(endMs=integer(q.get('endMs'),t,r['meta'].get('durationMs',604800000)),provider=txt(q.get('provider'),160,True),uncertain=flag(q.get('uncertain',False)))
        k='TranscriptSegment';body=txt(q.get('text'),30000,True)
    else:
        k='Photo' if q.get('photoRef') else 'Bookmark';body=txt(q.get('text',''),12000)
        if k=='Photo':m['photoRef']=txt(q.get('photoRef'),300,True)
    d=save(db,dict(kind=k,title=q.get('title') or r['title'],body=body,meta=m));link(db,dict(fromId=i,toId=d['id'],kind='contains'))
    return {'entity':d}
def system(db,folder):
    from core.application.runtime_models import routes
    import platform
    try:
        import psutil
        vm=psutil.virtual_memory();avail=vm.available;total=vm.total;cpu=psutil.cpu_percent(interval=None)
    except (ImportError,OSError):avail=total=cpu=None
    from core.application.runtime_contracts import telemetry
    from core.application.runtime_resources import status as slot_status
    usage=shutil.disk_usage(folder)
    from core.application.runtime_connectors import status as connector_status
    return {'connectors':connector_status(db),'schema':db.execute('PRAGMA user_version').fetchone()[0],'platform':platform.system(),'disk':{'free':usage.free,'total':usage.total},'memory':{'availableBytes':avail,'totalBytes':total},'cpuPercent':cpu,'gpuTelemetry':telemetry(),'activeLocalInference':slot_status(folder),'models':routes(db),'runs':dict(db.execute('SELECT state,count(*) FROM rt_run GROUP BY state')),'entities':db.execute('SELECT count(*) FROM rt_entity WHERE NOT deleted').fetchone()[0],'offlineCapable':True,'externalActionsEnabled':any(connector_status(db).values())}
def model_result(db,run):
    """Only still-visible observations from local source revisions, not arbitrary receipts."""
    from core.application.runtime_entities import sensitive
    def current(i,revision=None):
        d=(native(db,i) or legacy(db,i)) if isinstance(i,str) else None
        return d if d and not sensitive(db,i) and (revision is None or d['revision']==revision) else None
    def same(d):
        return isinstance(d,dict) and bool(current(d.get('id'),d.get('revision')))
    value=run.get('result')
    if not isinstance(value,dict):return {'verified':False}
    tool=run['tool'];base={'verified':True,'untrusted':True}
    if tool in ('source.extract','source.verify','source.compose'):
        from core.application.runtime_evidence import model_result as safe_evidence
        return safe_evidence(db,tool,value)
    if tool=='office.inspect':
        from core.application.runtime_office_edit import model_inspect
        return model_inspect(db,value)
    if tool in ('office.author','office.edit'):
        f=native(db,value.get('artifactId'),True)
        if f and f['revision']==value.get('revision') and f['meta'].get('sha256')==value.get('digest'):
            return {**base,'ownerOnly':True,'artifactId':f['id'],'artifactAvailable':True,'revision':f['revision'],'digest':value['digest'],'size':value.get('size')}
        return {**base,'contentUnavailable':True}
    if tool in ('course.my_grades','course.sync','course.download','telegram.prepare_send','telegram.send'):
        return {**base,'ownerOnly':True}
    if tool in ('pdf.open_page','workspace.open_file'):
        target=value.get('target',{})
        if current(target.get('documentId'),value.get('revision')):return dict(base,target=target,revision=value['revision'],openInClient=True)
    elif tool in ('memory.search','study.find_topic'):
        return {**base,'items':[d for d in value.get('items',[]) if same(d)],'mode':value.get('mode','local')}
    elif tool=='study.get_subject' and same(value.get('entity')):
        return {**base,'entity':value['entity']}
    elif tool=='recording.get_transcript' and same(value.get('recording')):
        return {**base,'recording':value['recording'],'items':[d for d in value.get('items',[]) if same(d)],'truncated':value.get('truncated',False)}
    elif tool in ('note.extract','photo.ocr') and current(value.get('sourceId'),value.get('revision')):
        return {**value,**base}
    elif tool=='speech.synthesize' and current(value.get('sourceId')) and current(value.get('artifactId')):
        return {**value,**base}
    elif tool=='recording.transcribe' and current(value.get('recordingId')):
        return {**base,'recordingId':value['recordingId'],'segments':[x for x in value.get('segments',[]) if current(x)],'durationMs':value['durationMs']}
    elif tool in ('calendar.find_events','organizer.tomorrow'):
        return {**base,**{k:value[k] for k in ('start','end','timezone') if k in value},
                'events':[x for x in value.get('events',[]) if same(x)],
                'tasks':[x for x in value.get('tasks',[]) if same(x)]}
    elif tool=='attention.review':
        return {**base,'items':[x for x in value.get('items',[]) if x.get('kind')=='run_attention' or all(current(i) for i in x.get('ids',[]))]}
    elif tool in ('document.create','document.edit','slides.create','calendar.create_event'):
        if current(value.get('id'),value.get('revision')):return dict(base,id=value['id'],revision=value['revision'])
    elif tool=='plotter.prepare_job':return {**value,**base}
    elif tool=='system.health':return {**value,**base}
    return {**base,'contentUnavailable':True}
def run_request(db,folder,q,agent=False,internal=False):
    a=q.get('action')
    if a=='model.usage.record' and internal:
        from core.application.runtime_metering import record
        return record(db,q)
    if a in ('lease.acquire','lease.release','lease.renew') and internal:
        from core.application.runtime_resources import acquire,release,renew
        if a=='lease.acquire':return {'token':acquire(folder,q.get('kind'),q.get('seconds'))}
        token=txt(q.get('token'),40,True)
        return {'renewed':renew(folder,token,q.get('seconds'))} if a=='lease.renew' else {'released':release(folder,token) is None}
    if a=='scheduler.tick' and internal:return tick(db,folder)
    if a in ('model.monitor.status','model.monitor.configure','model.monitor.check','model.monitor.read'):
        if agent or internal:stop('permission_denied')
        from core.application.runtime_monitor import owner as monitor_owner
        return monitor_owner(db,q)
    if a in ('recording.semantic.preview','recording.semantic.read','recording.semantic.reserve','recording.semantic.store','recording.semantic.fail','recording.semantic.list','recording.semantic.accept'):
        if agent or internal!=(a in ('recording.semantic.read','recording.semantic.reserve','recording.semantic.store','recording.semantic.fail')):stop('permission_denied')
        from core.application import runtime_lecture_semantic as semantic
        return {'recording.semantic.preview':semantic.packet,'recording.semantic.read':semantic.exact,'recording.semantic.reserve':semantic.reserve,'recording.semantic.store':semantic.store,'recording.semantic.fail':semantic.fail,'recording.semantic.list':semantic.listing,'recording.semantic.accept':semantic.accept}[a](db,q)
    if a in ('vision.image.preview','vision.image.read','vision.image.recheck'):
        if agent or internal!=(a!='vision.image.preview'):stop('permission_denied')
        from core.application import runtime_vision as v
        return v.preview(db,q) if a=='vision.image.preview' else v.selected(db,q,a=='vision.image.read')
    if a in ('office.file.inspect','office.file.status','office.file.share','office.file.previewEdit'):
        if agent or internal:stop('permission_denied')
        from core.application import runtime_office_edit as office
        if a=='office.file.inspect':return office.inspect(db,q,owner=True)
        if a=='office.file.share':return office.share(db,q)
        if a=='office.file.status':
            f,_=office.metadata(db,q)
            return {'readAvailable':office.permitted_read(db,f,q['digest']),'private':f['private'],'revision':f['revision'],'digest':q['digest']}
        p=q.get('proposalId')
        r=db.execute("SELECT tool,args,status FROM rt_proposal WHERE id=?",(txt(p,160,True),)).fetchone()
        if not r or r[0]!='office.edit' or r[2]!='pending':stop('office_proposal_unavailable')
        f,fmt,candidate,count=office.preview(db,json.loads(r[1]))
        return {'artifactId':f['id'],'title':f['title'],'revision':f['revision'],'baseDigest':f['meta'].get('sha256',f['meta'].get('hash')),'candidateDigest':hashlib.sha256(candidate).hexdigest(),'format':fmt,'changes':count,'private':f['private'],'reviewRequired':True}
    if a in ('study.series.list','study.series.configure','recording.suggestions.preview','recording.suggestions.accept','notifications.list','notifications.read'):
        if agent or internal:stop('permission_denied')
        from core.application import runtime_study_series as ss, runtime_suggestions as sug
        if a=='study.series.list':return ss.list_configs(db)
        if a=='study.series.configure':return ss.configure(db,q)
        return {'recording.suggestions.preview':sug.preview,'recording.suggestions.accept':sug.accept,'notifications.list':sug.listing,'notifications.read':sug.read}[a](db,q)
    if agent:
        from core.application.runtime_policy import agent_read_gate
        agent_read_gate(db,a)
    if a not in READS|WRITES|{'model.select'}:stop('unknown_action')
    # No approval/recording/settings/private listing through model-exposed routes.
    if agent and a not in ('context.get','catalog','memory.search','run.enqueue','run.get','plan.enqueue','plan.get','model.select'):stop('permission_denied')
    if a in ('automation.create','device.report','entity.forget'):
        from core.application.runtime_flows import automation,device,privacy
        return {'automation.create':automation,'device.report':device,'entity.forget':privacy}[a](db,q)
    if a.startswith('plan.'):
        from core.application import runtime_plan as rp
        if a=='plan.enqueue':return {'plan':rp.create(db,q)}
        if a=='plan.get':
            p=rp.get(db,q.get('id'))
            return {'plan':rp.model_describe(db,p) if agent else rp.describe(p,db)}
        if a=='plan.control':return {'plan':rp.control(db,q)}
        if a=='plan.preview':return {'plan':rp.preview(db,q)}
        if a=='plan.revise':return {'plan':rp.revise(db,q)}
        if a=='plan.retry':return {'plan':rp.retry(db,q)}
        n=integer(q.get('limit',40),1,100)
        return {'items':[rp.describe(json.loads(r[0]),db) for r in db.execute("SELECT v FROM rt_state WHERE k LIKE 'plan:%' ORDER BY json_extract(v,'$.created') DESC LIMIT ?",(n,))]}
    if a.startswith('permissions.'):
        from core.application.runtime_policy import list_rules,settings
        return list_rules(db) if a=='permissions.list' else settings(db,q,TOOLS)
    if a in ('source.extract','source.verify','source.compose'):
        if agent or internal:stop('permission_denied')
        from core.application import runtime_evidence as evidence
        return {'source.extract':evidence.extract,'source.verify':evidence.checks,'source.compose':evidence.compose}[a](db,q)
    if a=='catalog':return route_catalog(db)
    if a.startswith('context.'):return context(db,q.get('view') if a=='context.set' else None,agent)
    if a=='entity.save':return {'entity':save(db,q.get('entity'))}
    if a=='entity.get':return {'entity':get(db,q.get('id'),not agent)}
    if a=='entity.list':return listing(db,q,not agent)
    if a=='entity.link':return {'relation':link(db,q)}
    if a=='entity.related':
        i=get(db,q.get('id'),not agent)['id'];items=[]
        for rel,k in db.execute('SELECT b,kind FROM rt_link WHERE a=? UNION SELECT a,kind FROM rt_link WHERE b=?',(i,i)):
            d=native(db,rel,not agent)
            if d:items.append(dict(entity=d,relation=k))
        return {'items':items}
    if a=='entity.versions':
        get(db,q.get('id'),not agent);return {'items':[json.loads(r[0]) for r in db.execute('SELECT snapshot FROM rt_version WHERE id=? ORDER BY revision DESC LIMIT 50',(q['id'],))]}
    if a in ('entity.pin','entity.delete','entity.merge','entity.restore'):
        i=txt(q.get('id'),180,True)
        if a=='entity.restore':
            r=db.execute('SELECT revision FROM rt_entity WHERE id=? AND deleted=1',(i,)).fetchone()
            if not r:stop('not_found')
            if q.get('revision')!=r[0]:stop('conflict')
            db.execute('UPDATE rt_entity SET deleted=0,revision=revision+1,updated=? WHERE id=?',(now(),i));event(db,'entity.restored',i);return {'entity':get(db,i,True)}
        d=native(db,i,True)
        if not d:stop('not_found')
        if type(q.get('revision')) is not int or q['revision']!=d['revision']:stop('conflict')
        if a=='entity.pin':d['meta']['pinned']=flag(q.get('pinned',True));return {'entity':save(db,d)}
        if a=='entity.merge':
            dest=native(db,q.get('into'),True)
            if not dest or dest['id']==i or d['kind']!=dest['kind'] or d['private']!=dest['private']:stop('invalid_merge')
            j=dest['id']
            db.execute('INSERT OR IGNORE INTO rt_link SELECT ?,b,kind FROM rt_link WHERE a=? AND b<>?',(j,i,j));db.execute('INSERT OR IGNORE INTO rt_link SELECT a,?,kind FROM rt_link WHERE b=? AND a<>?',(j,i,j))
        from core.application.runtime_entities import seal_descendants
        if a=='entity.delete':seal_descendants(db,i)
        else:
            from core.application.runtime_record_sync import forget as revoke_record_sync
            revoke_record_sync(db,i)
        if d['kind']=='Conversation':
            from core.application.runtime_conversation import revoke
            revoke(db,i,all_turns=True)
        db.execute('UPDATE rt_entity SET deleted=1,revision=revision+1,updated=? WHERE id=?',(now(),i));db.execute('DELETE FROM rt_vec WHERE id=?',(i,));event(db,'entity.deleted',i);return {'id':i,'deleted':True,'revision':d['revision']+1}
    if a=='memory.search':
        from core.application.runtime_models import hybrid
        return hybrid(db,q,search(db,q))
    if a=='memory.reindex':
        from core.application.runtime_models import indexing
        return indexing(db,q)
    if a=='events.list':
        after=integer(q.get('after',0),0,2**53-1);n=integer(q.get('limit',60),1,200)
        return {'items':[{'seq':s,'topic':t,'entityId':i,'at':at,'data':json.loads(d)} for s,t,i,at,d in db.execute('SELECT seq,topic,entity,at,data FROM rt_event WHERE seq>? ORDER BY seq LIMIT ?',(after,n))]}
    if a=='run.enqueue':return {'run':enqueue(db,q.get('tool'),q.get('args',{}),q)}
    if a=='run.get':
        r=runget(db,q.get('id'))
        if agent and r.get('result'):r['result']=model_result(db,r)
        return {'run':r}
    if a=='run.list':return {'items':[runout(r) for r in db.execute('SELECT '+RC+' FROM rt_run ORDER BY updated DESC,id LIMIT ?',(integer(q.get('limit',50),1,100),))]}
    if a=='run.control':return {'run':control(db,q)}
    if a=='proposal.prepare':return {'id':proposal(db,q.get('tool'),q.get('args',{}),q.get('reason'),q.get('source'))}
    if a=='proposal.resolve':return resolve(db,q)
    if a=='proposal.list':return {'items':[showproposal(r) for r in db.execute('SELECT * FROM rt_proposal ORDER BY created DESC LIMIT ?',(integer(q.get('limit',50),1,100),))]}
    if a=='task.series.preview':
        if agent or internal:stop('permission_denied')
        from core.application.runtime_rrule import preview
        return preview(db,q)
    if a=='task.series.materialize':
        if 'occurrences' in q:
            from core.application.runtime_rrule import materialize
        else:
            from core.application.runtime_flows import materialize
        return materialize(db,q)
    if a.startswith('recording.'):return recording(db,q)
    if a=='person.resolve':
        name=txt(q.get('name'),200,True);ls=listing(db,{'query':name,'kind':'Person','limit':100},True)['items']
        same=[d for d in ls if d['title'].casefold()==name.casefold()]
        return {'items':same,'status':'unique' if len(same)==1 else 'ambiguous' if same else 'not_found'}
    if a in ('privacy.folders.get','privacy.folders.set'):
        from core.application.runtime_exclusion import rules,configure
        return rules(db) if a=='privacy.folders.get' else configure(db,q)
    if a in ('model.prices.get','model.prices.set','model.usage.list'):
        from core.application.runtime_metering import prices,configure,reports
        return prices(db) if a=='model.prices.get' else configure(db,q) if a=='model.prices.set' else reports(db,q)
    if a.startswith('model.'):
        from core.application.runtime_models import routes,select,configure
        if a=='model.routes':return routes(db)
        return select(db,q) if a=='model.select' else configure(db,q)
    if a=='system.status':return system(db,folder)
    stop('unknown_action')
def handle(db,folder,q,agent=False,internal=False):
    """Atomically store receipt *and* local changes; retries return the same result.
    The scheduler is the only path to adapters that can commit independently.
    """
    q=obj(q,196608)
    if isinstance(q.get('action'),str) and q['action'].startswith('record.sync.'):
        if agent or internal:stop('permission_denied')
        from core.application.runtime_record_sync import owner
        with db:
            db.execute('BEGIN IMMEDIATE')
            return owner(db,q)
    if isinstance(q.get('action'),str) and q['action'].startswith('study.auto.'):
        if agent or internal:stop('permission_denied')
        from core.application.runtime_study_auto import owner as local_study_draft
        with db:
            db.execute('BEGIN IMMEDIATE')
            return local_study_draft(db,q)
    if isinstance(q.get('action'),str) and q['action'].startswith('context.window.'):
        if agent or internal:stop('permission_denied')
        from core.application.runtime_context_windows import owner
        with db:
            db.execute('BEGIN IMMEDIATE')
            return owner(db,q)
    if isinstance(q.get('action'),str) and q['action'].startswith('voice.'):
        from core.application.runtime_conversation import owner,worker
        if agent or internal != q['action'].startswith('voice.worker.'):stop('permission_denied')
        # No model routes or arbitrary RPC are exposed to the companion.
        with db:
            db.execute('BEGIN IMMEDIATE')
            return worker(db,q) if internal else owner(db,q)
    if q.get('action') in ('recording.semantic.reserve','recording.semantic.store','recording.semantic.fail'):
        if agent or not internal:stop('permission_denied')
        with db:
            db.execute('BEGIN IMMEDIATE')
            return run_request(db,folder,q,agent,internal)
    if q.get('action')=='system.setup':
        if agent or internal:stop('permission_denied')
        from core.application.runtime_setup import setup
        return setup(db,folder)
    if isinstance(q.get('action'),str) and q['action'].startswith('model.assets.'):
        if agent:stop('permission_denied')
        from core.application.runtime_assets import owner,admitted,status as asset_status
        a=q['action']
        if internal:
            if a!='model.assets.check':stop('permission_denied')
            if q.get('fast') is True:
                r=asset_status(db,q.get('assetId'))
                return {'verified':r['status']=='ready' and r.get('manifestDigest')==q.get('manifestDigest')}
            if q.get('assetId')=='tinyasr-batch':
                from core.application.runtime_media import ffmpeg_path
                if not ffmpeg_path():stop('adapter_required:ffmpeg')
            _,rec=admitted(db,q.get('assetId'),keep=False)
            return {'verified':True,'manifestDigest':rec['manifestDigest'],'binaryName':rec.get('filenames',{}).get('binary')}
        if a=='model.assets.check':stop('permission_denied')
        with db:return owner(db,q)
    if q.get('action') in ('credentials.status','credentials.set','credentials.remove','credentials.useEnvironment'):
        # No write receipt, request digest or stored plaintext arguments.
        if agent or internal:stop('permission_denied')
        from core.application.runtime_credentials import owner
        with db:return owner(db,q)
    if q.get('action') in ('profile.export.begin','profile.export.stat','profile.export.get','profile.export.drop'):
        if agent or internal:stop('permission_denied')
        from core.application.runtime_export import begin,query
        return begin(db,folder,q) if q['action']=='profile.export.begin' else query(folder,q)
    if agent and q.get('action') in WRITES and q.get('action') not in ('run.enqueue','plan.enqueue'):stop('permission_denied')
    if q.get('action') not in WRITES:
        with db:return run_request(db,folder,q,agent,internal)
    rid=txt(q.get('requestId'),256,True);body={k:v for k,v in q.items() if k!='requestId'}
    digest=hashlib.sha256(enc([bool(agent),body]).encode()).hexdigest()
    with db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT digest,response FROM rt_receipt WHERE id=?',(rid,)).fetchone()
        if row:
            if row[0]!=digest:stop('request_conflict')
            return json.loads(row[1])
        result=run_request(db,folder,q,agent,internal)
        db.execute('INSERT INTO rt_receipt VALUES(?,?,?,?)',(rid,digest,enc(result),now()))
        return result
