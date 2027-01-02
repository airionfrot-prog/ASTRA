"""Owner-configured connectors. RPC has no URL/credential parameter.
Tests inject a local transport; production is TLS only, fixed origins, no redirect,
bounded response, no cookie jar. A send with ambiguous outcome cannot be retried.
"""
import base64, hashlib, json, os, re, secrets, urllib.request, urllib.error, urllib.parse
from core.application.runtime_entities import stop,txt,integer,get
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*_):return None
def transmit(url,body,ctype):
    with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url,data=body,headers={'Content-Type':ctype,'Accept':'application/json'},method='POST'),timeout=15) as response:
        raw=response.read(4_000_001)
        if len(raw)>4_000_000:stop('response_too_large')
        return json.loads(raw)
def status(db=None):
    from core.application.runtime_credentials import configured
    return {'telegramBot':configured(db,'telegram-bot'),'telegramPersonal':False,'coursoriumReadOnly':configured(db,'moodle')}
def telegram_intent(db,a):
    person=get(db,a.get('personId'));f=get(db,a.get('fileId'))
    if person['kind']!='Person' or f['kind'] not in ('File','FileVersion','Artifact'):stop('invalid_kind')
    chat=str(person['meta'].get('telegramChatId',''))
    if not re.fullmatch(r'-?[1-9][0-9]{0,18}',chat):stop('unverified_recipient')
    from core.application.runtime_credentials import bot_id
    bot=bot_id(db)
    if not re.fullmatch(r'[1-9][0-9]{0,18}',bot):stop('adapter_required:telegram-bot')
    fref=txt(f['meta'].get('assetRef'),180,True)
    asset=db.execute('SELECT digest,size,ready FROM astrid_assets WHERE ref=?',(fref,)).fetchone()
    if not asset or not asset[2]:stop('asset_not_ready')
    if asset[1]>15*1024*1024:stop('asset_too_large')
    if any(ord(x)<32 for x in f['title']):stop('invalid_filename')
    return {'personId':person['id'],'recipientName':person['title'],'chatId':chat,'personRevision':person['revision'],'fileId':f['id'],'fileName':f['title'],'fileRevision':f['revision'],'assetRef':fref,'digest':asset[0],'size':asset[1],'botId':bot}
def send_telegram(db,args,transport=None):
    expected=telegram_intent(db,args)
    if args.get('approvedIntent')!=expected:stop('approval_stale')
    from core.application.runtime_credentials import values
    token=values(db,'telegram-bot').get('token','')
    if not re.fullmatch(r'[1-9][0-9]*:[A-Za-z0-9_-]+',token) or token.split(':')[0]!=expected['botId']:stop('adapter_required:telegram-bot')
    raw=b''.join(r[0] for r in db.execute('SELECT bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(expected['assetRef'],)))
    import hashlib
    if hashlib.sha256(raw).hexdigest()!=expected['digest'] or len(raw)!=expected['size']:stop('asset_changed')
    boundary='ASTRID'+secrets.token_hex(18);fname=re.sub(r'[^A-Za-z0-9. _-]','_',expected['fileName'])[:160] or 'document'
    req=(f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{expected["chatId"]}\r\n--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{fname}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+raw+f'\r\n--{boundary}--\r\n'.encode()
    try:out=(transport or transmit)('https://api.telegram.org/bot'+token+'/sendDocument',req,'multipart/form-data; boundary='+boundary)
    except Exception:stop('mutation_status_unknown')
    if not isinstance(out,dict) or not out.get('ok'):stop('mutation_status_unknown')
    m=out.get('result',{});mid=m.get('message_id')
    if type(mid) is not int or str(m.get('chat',{}).get('id'))!=expected['chatId']:stop('mutation_status_unknown')
    return {'sent':True,'adapter':'telegram_bot','messageId':mid,'recipientId':expected['personId'],'fileId':expected['fileId'],'revision':expected['fileRevision']}
def activity_dates(module):
    from datetime import datetime,timezone
    rows=module.get('dates') or []
    if not isinstance(rows,list):return []
    result=[]
    for row in rows[:24]:
        if not isinstance(row,dict):continue
        stamp=row.get('timestamp');label=row.get('label')
        if type(stamp) is not int or not 1<=stamp<=253402300799 or not isinstance(label,str) or not label.strip():continue
        result.append({'label':label.strip()[:120],'atUtc':datetime.fromtimestamp(stamp,timezone.utc).isoformat()})
    return result
def my_grades(a,transport=None,db=None):
    """No user ID input and NEVER userid=0, which on Moodle can select a whole class."""
    import math
    from core.application.runtime_credentials import values
    course=integer(a.get('courseId'),1,2147483647);token=values(db,'moodle').get('token')
    if not token:stop('adapter_required:coursorium-token')
    def get_selected(function,options):
        body=urllib.parse.urlencode(dict(wstoken=token,wsfunction=function,moodlewsrestformat='json',**options)).encode()
        try:value=(transport or transmit)('https://study.volgmed.ru/webservice/rest/server.php',body,'application/x-www-form-urlencoded')
        except Exception:stop('course_unavailable')
        if not isinstance(value,dict) or 'exception' in value:stop('course_access_denied')
        return value
    profile=get_selected('core_webservice_get_site_info',{})
    me=profile.get('userid')
    if type(me) is not int or not 0<me<2147483648:stop('identity_unverified')
    out=get_selected('gradereport_user_get_grade_items',{'courseid':course,'userid':me})
    users=out.get('usergrades')
    if not isinstance(users,list) or any(not isinstance(x,dict) or x.get('userid')!=me or x.get('courseid')!=course for x in users):stop('identity_mismatch')
    result=[];truncated=False
    def number(x):return x if type(x) in (float,int) and math.isfinite(x) else None
    for user in users:
        rows=user.get('gradeitems') or []
        if not isinstance(rows,list):stop('invalid_grade_report')
        for row in rows:
            if len(result)>=300:truncated=True;break
            if not isinstance(row,dict) or type(row.get('id'))!=int or row.get('gradeishidden') or row.get('gradehiddenbydate'):continue
            # Deliberately omit user identities, feedback, rank, averages, and tokens.
            result.append({'id':row['id'],'title':str(row.get('itemname') or '')[:240],
                           'score':number(row.get('graderaw')),'maximum':number(row.get('grademax')),
                           'minimum':number(row.get('grademin')),'moduleId':row.get('cmid') if type(row.get('cmid')) is int else None})
    return {'courseId':course,'items':result,'truncated':truncated,'readOnly':True,'actualScope':'authenticated_student_only'}
def moodle(args,transport=None,db=None,token=None):
    from core.application.runtime_credentials import values
    course=integer(args.get('courseId'),1,2147483647);token=values(db,'moodle').get('token') if token is None else token
    if not token:stop('adapter_required:coursorium-token')
    data=urllib.parse.urlencode(dict(wstoken=token,wsfunction='core_course_get_contents',moodlewsrestformat='json',courseid=course)).encode()
    try:sections=(transport or transmit)('https://study.volgmed.ru/webservice/rest/server.php',data,'application/x-www-form-urlencoded')
    except Exception:stop('course_unavailable')
    if not isinstance(sections,list):stop('course_access_denied')
    items=[]
    for section in sections[:2000]:
        for m in section.get('modules',[])[:500]:
            if len(items)>=2000:break
            if type(m.get('id')) is not int or m.get('uservisible',True) in (0,False):continue
            u=urllib.parse.urlsplit(str(m.get('url','')))
            clean=urllib.parse.urlunsplit(('https','study.volgmed.ru',u.path,urllib.parse.urlencode([(k,v) for k,v in urllib.parse.parse_qsl(u.query) if k=='id' and v.isdigit()]),'')) if u.scheme=='https' and u.hostname=='study.volgmed.ru' else None
            files=[]
            for item in (m.get('contents') or [])[:200]:
                item=file_descriptor(item)
                if item:files.append(item)
            items.append({'dates':activity_dates(m),'files':files,'id':m['id'],'title':str(m.get('name',''))[:300],'type':str(m.get('modname',''))[:60],'section':str(section.get('name',''))[:250],'url':clean})
    return {'courseId':course,'items':items,'source':'Курсориум','readOnly':True,'submitted':False}

def file_descriptor(item):
    if not isinstance(item,dict) or item.get('type')!='file':return None
    raw=str(item.get('fileurl',''));loc=urllib.parse.urlsplit(raw)
    if loc.scheme!='https' or loc.netloc!='study.volgmed.ru' or not loc.path.startswith('/webservice/pluginfile.php/') or loc.fragment:return None
    path=urllib.parse.unquote(loc.path)
    if any(w in path for w in ('..','\\','\x00','?','#','%')) or len(path)>2000:return None
    name=str(item.get('filename',''))
    if not name or len(name)>200 or any(ord(x)<32 or x in '/\\' for x in name):return None
    size=item.get('filesize')
    if type(size)!=int or not 1<=size<=20*1024*1024:return None
    # Key is derived only after reading an actual, authorized course file listing.
    url=urllib.parse.urlunsplit(('https','study.volgmed.ru',loc.path,'',''))
    key=hashlib.sha256(json.dumps([url,size,name],ensure_ascii=False).encode()).hexdigest()
    return {'fileKey':key,'name':name,'size':size,'mime':str(item.get('mimetype',''))[:100],'url':url}
def download_bytes(url,token,limit):
    # Moodle documents this fixed endpoint and token query specifically for
    # web-service file download. Never log the URL; disallow redirects.
    req=urllib.request.Request(url+'?'+urllib.parse.urlencode({'token':token}),method='GET')
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as response:
        b=response.read(limit+1)
        if len(b)>limit:stop('asset_too_large')
        return b
def course_download(db,a,metadata_transport=None,file_transport=None):
    from core.application.library import asset,PART
    from core.application.runtime_entities import save,flag
    from core.application.runtime_credentials import values
    token=values(db,'moodle').get('token')
    listing=moodle(a,transport=metadata_transport,db=db,token=token);mid=integer(a.get('moduleId'),1,2147483647)
    key=txt(a.get('fileKey'),64,True)
    if not re.fullmatch('[0-9a-f]{64}',key):stop('invalid_file_key')
    descriptor=next((x for row in listing['items'] if row['id']==mid for x in row['files'] if x['fileKey']==key),None)
    if not descriptor:stop('course_file_no_longer_available')
    subject=a.get('subjectId')
    if subject and get(db,subject)['kind']!='Subject':stop('invalid_subject')
    protected=flag(a.get('private',True));size=descriptor['size']
    try:raw=(file_transport or download_bytes)(descriptor['url'],token,size)
    except Exception:stop('download_failed')
    if len(raw)!=size:stop('size_changed_refresh_listing')
    sha=hashlib.sha256(raw).hexdigest();ref='doc:'+('private:' if protected else 'shared:')+sha
    mime='application/pdf' if descriptor['name'].lower().endswith('.pdf') and raw.startswith(b'%PDF-') else 'application/octet-stream'
    if not asset(db,{'ref':ref,'action':'stat'}):
        for i in range(0,len(raw),PART):
            asset(db,dict(action='put',ref=ref,digest=sha,size=size,mime=mime,part=i//PART,data=base64.b64encode(raw[i:i+PART]).decode()))
        asset(db,dict(action='finish',ref=ref,digest=sha),private=protected)
    e=save(db,dict(kind='File',title=descriptor['name'],private=protected,meta={'assetRef':ref,'sha256':sha,'courseId':listing['courseId'],'moduleId':mid,'subjectId':subject,'source':'Курсориум','fileKey':key}))
    return {'id':e['id'],'revision':e['revision'],'digest':sha,'size':size,'private':protected,'submitted':False}
