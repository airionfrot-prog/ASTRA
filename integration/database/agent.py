"""Bounded tools for the current ASTRID profile, called only by the host."""
from datetime import date,time
from uuid import uuid4
import json
from core.application.universe import snapshot,sync
from core.application.agent_reliability import candidate_rows

SCOPES=('memory','organizer','study','workspace')
TASKS=('task','note','goal','project')
WIDGETS=('today','workspace','tasks','notes','study','automation','memory')
FIELDS={
 'memory':{'text','type','collection','source','date','pending'},
 'organizer':{'text','kind','date','time','minutes','done','project','course'},
 'study':{'text','academic','course','la','ru','en','context','source','type','date'},
 'workspace':{'name','text','tool','project','date'}
}

for allowed in FIELDS.values():
    allowed.update({'folderId','project','course'})


def require(ok, message='invalid'):
    if not ok:
        raise ValueError(message)


def scope_of(stream,row):
    if stream=='memory' and row.get('academic'):
        return 'study'
    return stream


def validate(db,scope,fields,old):
    require(isinstance(fields,dict) and fields and fields.keys()<=FIELDS[scope])
    for key,v in fields.items():
        if key in ('done','pending'):
            require(type(v) is bool)
        elif key in ('minutes','tool'):
            require(type(v) is int and (1<=v<=1440 if key=='minutes' else 0<=v<=9))
        else:
            require(isinstance(v,str) and len(v)<=(200000 if key=='text' else 2000))
    if fields.get('date'):
        require(date.fromisoformat(fields['date']).isoformat()==fields['date'])
    if fields.get('time'):
        require(time.fromisoformat(fields['time']).strftime('%H:%M')==fields['time'])
    if fields.get('folderId'):
        require(any(f['id']==fields['folderId'] for f in snapshot(db,'library')['data']),'not_found')
    if 'project' in fields:
        require(0<len(fields['project'].strip())<=200)
        fields={**fields,'project':fields['project'].strip()}
    if 'course' in fields:
        fields={**fields,'course':course_id(db,fields['course'])}
    if fields.get('course'):
        require(db.execute('SELECT 1 FROM astrid_courses WHERE id=?',(fields['course'],)).fetchone(),'course')
    if 'kind' in fields:
        require(fields['kind'] in TASKS)
        fields={**fields,'kind':TASKS.index(fields['kind'])+2}
    row={**old,**fields}
    if not old:
        default_date=date.today().isoformat()
        if scope=='organizer':
            from datetime import datetime
            from core.domain.lesson import ZONE
            default_date=datetime.now(ZONE).date().isoformat()
        row.update(id=str(uuid4()),date=fields.get('date',default_date))
    if scope=='memory' and fields.get('course'):
        row.update(academic='material',collection=db.execute('SELECT short_title FROM astrid_courses WHERE id=?',(row['course'],)).fetchone()[0])
    if scope=='workspace':
        if old.get('sourceId'):
            require(row.get('tool')==1,'presentation')
            if 'text' in fields:
                before=old['text'].split('\n---\n')
                after=row['text'].split('\n---\n')
                require(len(before)==len(after) and all(a.count('\n')==b.count('\n') and (a or not b) for a,b in zip(before,after)),'preserve_slide_paragraphs')
        row.setdefault('tool',0)
        row.setdefault('project','Без проекта')
        require(row.get('name','').strip())
        row.setdefault('text','')
        if row['tool'] in (6,8):
            import re
            require(re.fullmatch(r'[MmLlHhVvCcSsQqTtAaZz0-9., +\-\n]*',row['text']))
        import time as clock
        row['updated']=int(clock.time()*1000)
        if old and row['text']!=old.get('text'):
            row['history']=([dict({k:old[k] for k in ('text','rich','richText','docKey','darkSlides','index','sourceId') if k in old},time=row['updated'])]+old.get('history',[]))[:8]
    if scope=='organizer':
        row.setdefault('kind',2)
        row.setdefault('done',False)
    if scope=='study':
        require(old.get('academic')!='progress','protected')
        if not old or old.get('academic'):
            row.setdefault('academic','material')
            require(row['academic'] in ('term','material','question'))
            require(row.get('course'),'course')
            course=db.execute('SELECT short_title FROM astrid_courses WHERE id=?',(row['course'],)).fetchone()
            require(course,'course')
            row['collection']=course[0]
            if row['academic'] in ('term','question'):
                require(all(row.get(k,'').strip() for k in ('la','ru','source')))
                if row['academic']=='term':
                    require(row.get('en','').strip())
                else:
                    row['en']='Экзаменационный вопрос'
                row['text']=' · '.join(row.get(k,'') for k in ('la','ru','en','context')).strip(' ·')
    if scope!='workspace':
        require(row.get('text','').strip())
    return row


def course_id(db, value):
    import re
    def clean(t):
        return re.sub(r'[^а-яa-z0-9]+',' ',t.casefold().replace('ё','е')).strip()
    term=clean(value)
    courses=db.execute('SELECT id,title,short_title FROM astrid_courses WHERE archived=0').fetchall()
    for key,name,short in courses:
        if term in (clean(key),clean(name),clean(short)):
            return key
    stem=re.sub(r'(ии|ия|ию|ие|ика|ике|ы|а|у|е)$','',term)
    matches=[key for key,_,s in courses if len(stem)>=4 and clean(s).startswith(stem)]
    require(len(matches)==1,'course')
    return matches[0]


def academic(db,req):
    key=course_id(db,req['course'])
    snap=snapshot(db,'memory')
    rows=snap.get('data',[])
    from core.application.runtime_exclusion import excluded
    all_active=[r for r in rows if r.get('course')==key and not r.get('pending') and not r.get('rejected')]
    active=[r for r in all_active if not r.get('private') and not r.get('excluded') and not excluded(db,r)]
    if any(r.get('academic')=='progress' and r not in active for r in all_active):raise ValueError('not_found')
    logs=[r for r in active if r.get('academic')=='progress']
    require(len(logs)<=1,'conflict')
    course=db.execute('SELECT short_title FROM astrid_courses WHERE id=?',(key,)).fetchone()[0]
    log=logs[0] if logs else {}
    if req['action']=='grade_add':
        value=req['grade']
        require(type(value) is int and value in (2,3,4,5))
        if not log:
            log=dict(id=str(uuid4()),course=key,collection=course,academic='progress',
                     type='Заметка',text='Учебный журнал · '+course+' #StudyOS')
            rows.insert(0,log)
        call=req.get('request_id')
        if not call or call not in log.get('grade_calls',[]):
            log.setdefault('grades',[]).append(value)
            if call:
                log['grade_calls']=(log.get('grade_calls',[])+[call])[-100:]
            log['date']=date.today().isoformat()
            sync(db,{'memory':dict(rev=snap['rev'],data=rows)})
        log=next(r for r in snapshot(db,'memory')['data'] if r['id']==log['id'])
    grades=log.get('grades',[])
    tests=log.get('tests',[])
    latest={r['card']:r for r in tests}
    cards={r['id']:r.get('la',r['text']) for r in active if r.get('academic') in ('term','question')}
    return dict(course=key,name=course,grades=grades[-30:],grade_count=len(grades),
                average=round(sum(grades)/len(grades),2) if grades else None,
                attempts=len(tests),mastered=sum(bool(r.get('ok')) for r in latest.values()),
                review=[cards.get(k,k) for k,v in latest.items() if not v.get('ok')][:30],
                journal=log.get('id'),source='Study OS · локальный журнал')


def day_plan(db,req):
    from datetime import datetime, timedelta
    from core.application.calendar_api import calendar_range
    from core.application.calendar_time import tz, day, DEFAULT_ZONE
    zone=tz(req.get('timezone',DEFAULT_ZONE))
    raw=req.get('date','today')
    selected=(datetime.now(zone).date()+timedelta(days=int(raw=='tomorrow')) if raw in ('today','tomorrow') else day(raw))
    d=selected.isoformat()
    value=calendar_range(db,d,(selected+timedelta(days=1)).isoformat(),zone.key)
    from core.application.runtime_entities import sensitive
    tasks=[dict(id=t['id'],title=t['title'],time=t['time'],minutes=t['minutes'],status=t['status'],revision=t['revision']) for t in value['tasks'][:100] if not sensitive(db,t['id'])]
    events=[dict(id=e['id'],subject=e['title'],room=e['location'],start=e['start'],end=e['end'],
                 allDay=e['allDay'],revision=e['revision'],timezone=e['timezone'],editable=e['editable']) for e in value['events'][:100]]
    return dict(date=d,tasks=tasks,events=events,organizer_synced=bool(snapshot(db,'organizer')['rev']),
                scope='Локальный профиль ASTRID, без университетского портала')


def office(db, req):
    import re
    op=req['action']
    if op=='office_create':
        kind=req['format']
        require(kind in ('docs','slides','sheets'))
        text=req.get('text','')
        require(isinstance(text,str))
        if kind=='slides':
            require(len(text.split('\n---\n'))<=150)
        if kind=='sheets':
            require(len(text.split('\n'))<=2000 and all(len(line.split(';'))<=100 for line in text.split('\n')))
        fields=dict(name=req['name'],text=text,tool=('docs','slides','sheets').index(kind))
        if req.get('project'):
            fields['project']=req['project']
        return agent(db,dict(action='create',space='workspace',fields=fields))
    rid=req['id']
    current=agent(db,dict(action='read',space='workspace',id=rid,offset=req.get('offset',0),_excerpt=req if op=='office_read' else None))
    require(current['status']=='active','state')
    if op=='office_read':
        record=current['record']
        require(record.get('tool',0) in (0,1,2))
        if record.get('sourceId'):
            current['edit_rule']='Imported PPTX. Preserve the number of slides and paragraphs per slide. Use slide_write on an existing slide only.'
        current['format']=('docs','slides','sheets')[record.get('tool',0)]
        return current
    require(current['revision']==req['revision'],'conflict')
    row=json.loads(db.execute("SELECT payload FROM astrid_objects WHERE stream='workspace' AND object_id=?",(rid,)).fetchone()[0])
    text=row.get('text','')
    tool=row.get('tool',0)
    if op=='document_replace':
        require(tool==0)
        changes=req.get('changes')
        if changes is None:
            changes=[dict(find=req.get('find'),text=req.get('text'))]
        else:
            require('find' not in req and 'text' not in req)
        require(isinstance(changes,list) and 1<=len(changes)<=40)
        edits=[]
        for change in changes:
            require(isinstance(change,dict) and set(change)=={'find','text'})
            needle,value=change['find'],change['text']
            require(isinstance(needle,str) and needle and isinstance(value,str))
            at=text.find(needle)
            require(at>=0 and text.find(needle,at+1)<0,'unique_fragment_required')
            edits.append((at,at+len(needle),value))
        edits.sort()
        require(all(a[1]<=b[0] for a,b in zip(edits,edits[1:])),'overlapping_fragments')
        for a,b,value in reversed(edits):
            text=text[:a]+value+text[b:]
        require(text.strip(),'empty_document')


    elif op=='slide_write':
        slides=text.split('\n---\n')
        i=req['slide']
        require(tool==1 and type(i) is int and 1<=i<=min(150,len(slides)+1))
        require(req['text'].strip() and '\n---\n' not in '\n'+req['text']+'\n')
        slides[i-1:i]=[req['text']]
        text='\n---\n'.join(slides)
    elif op=='cell_write':
        m=re.fullmatch(r'([A-Z]{1,2})([1-9]\d{0,3})',req['cell'].upper())
        require(tool==2 and m and not re.search(r'[;\r\n]',req['text']))
        x=0
        for c in m[1]:
            x=x*26+ord(c)-64
        y=int(m[2])
        require(x<=100 and y<=2000)
        rows=text.split('\n')
        rows.extend(['']*(y-len(rows)))
        cells=rows[y-1].split(';')
        cells.extend(['']*(x-len(cells)))
        cells[x-1]=req['text']
        rows[y-1]=';'.join(cells)
        text='\n'.join(rows)
    else:
        raise ValueError('action')
    rich=None
    if tool==0 and row.get('rich') and row.get('richText')==row.get('text'):
        import html
        segments=re.split(r'(<[^>]*>)',row['rich'])
        chunks={k:html.unescape(segments[k]) for k in range(0,len(segments),2)}
        by_chunk={}
        for change in changes:
            needle=change['find']
            hits=[k for k,v in chunks.items() if needle in v]
            require(len(hits)==1,'select_single_format_fragment')
            k=hits[0]
            a=chunks[k].index(needle)
            by_chunk.setdefault(k,[]).append((a,a+len(needle),change['text']))
        for k,ops in by_chunk.items():
            value=chunks[k]
            for a,b,sub in sorted(ops,reverse=True):
                value=value[:a]+sub+value[b:]
            segments[k]=html.escape(value,quote=False).replace('\n','<br>')
        rich=''.join(segments)


    result=agent(db,dict(action='update',space='workspace',id=rid,revision=current['revision'],fields=dict(text=text),_rich=rich))
    verified=json.loads(db.execute("SELECT payload FROM astrid_objects WHERE stream='workspace' AND object_id=?",(rid,)).fetchone()[0])
    require(verified['text']==text,'verification')
    return dict(result,verified=True,action=op,applied=len(edits) if op=='document_replace' else 1)



def agent(db,req):
    from core.application.library import folders,folder_scope,folder_paths
    if req['action']=='folders':
        return folders(db,req)
    if req['action'] in ('list','search') and req.get('course'):
        req={**req,'course':course_id(db,req['course'])}
    if req['action']=='search' and req.get('passages') is True:
        from core.application.library import retrieve
        return retrieve(db,req)
    if req["action"] in ['office_create', 'office_read', 'document_replace', 'slide_write', 'cell_write']:
        return office(db,req)
    op=req['action']
    scope=req.get('space','all')
    if op in ('grade_add','study_progress'):
        return academic(db,req)
    if isinstance(op,str) and op.startswith('calendar_'):
        from core.application.calendar_api import handle as calendar_handle, ACTIONS
        action=op.removeprefix('calendar_')
        require(action in ACTIONS,'action')
        from core.application.runtime_entities import sensitive
        if req.get('id') and action.startswith('task_') and sensitive(db,req['id']):raise ValueError('not_found')
        result=calendar_handle(db,None,{**req,'action':action})
        if action=='range':result['tasks']=[x for x in result['tasks'] if not sensitive(db,x['id'])]
        return result
    if op=='agenda':
        return day_plan(db,req)
    if op in ('memory_save','document_create'):
        section='memory' if op=='memory_save' else 'workspace'
        return agent(db,dict(action='create',space=section,fields={k:v for k,v in req.items() if k in FIELDS[section]}))
    if op=='courses':
        return [dict(id=i,name=n) for i,n in db.execute('SELECT id,title FROM astrid_courses ORDER BY ordinal')]
    if op=='widgets':
        snap=snapshot(db,'widgets')
        if 'visible' in req:
            require(req.get('revision')==snap['rev'],'conflict')
            require(req.get('widget') in WIDGETS and type(req['visible']) is bool)
        saved=snap.get('data',[])
        require(isinstance(saved,list))
        rows=[dict(id=x['id'],visible=x['visible']) for x in saved if x.get('id') in WIDGETS]
        rows.extend(dict(id=v,visible=i<4) for i,v in enumerate(WIDGETS) if not any(x['id']==v for x in rows))
        if 'visible' in req:
            for x in rows:
                if x['id']==req['widget']:
                    x['visible']=req['visible']
            snap['rev']=sync(db,{'widgets':dict(data=rows,rev=snap['rev'])})['widgets']
        return dict(revision=snap['rev'],items=rows)
    require(scope in SCOPES or scope=='all')
    require(op in ('list','search','read','create','update','delete','restore'))
    objects=[]
    if op=='create':
        require(scope in SCOPES)
        stream='memory' if scope=='study' else scope
        row=validate(db,scope,req['fields'],{})
        rid=row['id']
    else:
        browsing=op in ('list','search')
        selected=folder_scope(db,req) if browsing else None
        paths=folder_paths(db) if browsing else {}
        terms=req.get('query','').casefold().split()
        require(op!='search' or terms)
        state=req.get('state','active')
        require(state in ('active','pending','deleted','rejected','done','all'))
        offset=req.get('offset',0)
        require(type(offset) is int and offset>=0)
        if not browsing:
            require(isinstance(req.get('id'),str) and bool(req['id']))
        for stream,rid,status,revision,payload in candidate_rows(db,scope,state,browsing,req.get('id')):
            row=json.loads(payload)
            section=scope_of(stream,row)
            if scope not in ('all',section) and not (browsing and scope=='study' and section=='workspace' and row.get('course')):
                continue
            if browsing:
                if selected is not None and (row.get('folderId') or '') not in selected:continue
                if req.get('project') is not None and req['project']!=row.get('project'):continue
                if state!='all' and status!=state:
                    continue
                if req.get('course') and req['course']!=row.get('course'):
                    continue
                if terms:
                    text=' '.join(str(row.get(k,'')) for k in ('id','text','name','source','project','collection','course','date','context','type')).casefold()
                    if not all(t in text for t in terms):
                        continue
                objects.append(dict(space=section,id=rid,status=status,revision=revision,
                                    project=row.get('project'),folderId=row.get('folderId',''),path=paths.get(row.get('folderId'),[]),
                                    title=(row.get('name') or row.get('text',''))[:160],date=row.get('date'),course=row.get('course')))
                if len(objects)>offset+25:
                    break
            else:
                require(scope!='all')
                if op=='read':
                    data={k:v for k,v in row.items() if k not in ('history','tests','grade_calls','rich','richText')}
                    if 'tests' in row:
                        data['tests']=row['tests'][-30:]
                    text=data.get('text','')
                    extra=req.get('_excerpt') or {}
                    query=extra.get('query','')
                    limit=extra.get('limit',1200 if query else 8000)
                    require(type(limit) is int and 1<=limit<=8000 and isinstance(query,str))
                    if extra:
                        data.pop('docKey',None)
                        data['length']=len(text)
                        if query:
                            import re
                            match=re.search(re.escape(query),text[offset:],re.IGNORECASE)
                            data['found']=bool(match)
                            if not match:
                                return dict(space=scope,status=status,revision=revision,record={**data,'text':''},nextOffset=None)
                            at=offset+match.start()
                            offset=max(offset,at-max(0,limit-len(query))//3)
                        data['offset']=offset

                    data['text']=text[offset:offset+limit]
                    return dict(space=scope,status=status,revision=revision,record=data,
                                nextOffset=offset+limit if len(text)>offset+limit else None)
                require(req.get('revision')==revision,'conflict')
                require((op=='restore')==(status=='deleted'),'state')
                if op=='update':
                    row=validate(db,scope,req['fields'],row)
                    if scope=='workspace' and req.get('_rich') is not None:
                        row.update(rich=req['_rich'],richText=row['text'])
                break
        else:
            if not browsing:
                raise ValueError('not_found')
        if browsing:
            return dict(items=objects[offset:offset+25],nextOffset=offset+25 if len(objects)>offset+25 else None)
    snap=snapshot(db,stream)
    items=snap.get('data',[])
    if op in ('create','restore'):
        items.insert(0,row)
    elif op=='delete':
        items=[x for x in items if x['id']!=rid]
    else:
        items=[row if x['id']==rid else x for x in items]
    sync(db,{stream:dict(rev=snap['rev'],data=items)})
    version,status=db.execute('SELECT revision,status FROM astrid_objects WHERE stream=? AND object_id=?',(stream,rid)).fetchone()
    return dict(space=scope_of(stream,row),id=rid,status=status,revision=version,action=op,folderId=row.get('folderId',''),course=row.get('course'),project=row.get('project'))
