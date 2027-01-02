"""Owner-only, loopback ASTRID plotter PREVIEW. Never sends a job or opens serial.
Contract taken from owner's existing service: POST /api/gcode/preview, scene.paths in mm, Y down.
"""
from __future__ import annotations
import hashlib,http.client,json,math,os,re
from urllib.parse import urlsplit
from core.application.runtime_entities import stop,txt,enc,RuntimeProblem
LIMIT=850_000;RESPONSE=750_000;MAX_POINTS=60000;EPS=.0016

def endpoint():
 if os.getenv('ASTRID_PLOTTER_PREVIEW_ENABLE')!='1':return None
 try:
  u=urlsplit(os.getenv('ASTRID_PLOTTER_PREVIEW_URL',''));port=u.port
  if u.scheme!='http' or u.hostname!='127.0.0.1' or not port or u.netloc!=f'127.0.0.1:{port}' or u.path not in ('','/','/api/gcode/preview') or u.query or u.fragment:return None
  return ('127.0.0.1',port)
 except (ValueError,TypeError):return None

def finite(v,lo,hi):
 return type(v) in (float,int) and lo<=v<=hi and math.isfinite(v)

def validate_scene(scene,w,h):
 if not isinstance(scene,dict) or set(scene)!={'objects'} or not isinstance(scene['objects'],list) or not 1<=len(scene['objects'])<=100:stop('plotter_invalid_scene')
 objects=[];paths=[];seen=set();points=0
 for o in scene['objects']:
  if not isinstance(o,dict) or set(o)-{'id','name','visible','no_optimize','paths','textSpec'} or o.get('no_optimize') is not True:stop('plotter_no_optimize_required')
  i=txt(o.get('id'),100,True);name=txt(o.get('name','Страница'),160,True)
  if i in seen or type(o.get('visible',True)) is not bool or not isinstance(o.get('paths'),list) or not o['paths']:stop('plotter_invalid_scene')
  seen.add(i);clean=[]
  for p in o['paths']:
   if not isinstance(p,list) or not p:stop('plotter_invalid_path')
   row=[]
   for xy in p:
    if not isinstance(xy,list) or len(xy)!=2 or not (finite(xy[0],0,w) and finite(xy[1],0,h)):stop('plotter_out_of_bounds')
    row.append([float(xy[0]),float(xy[1])]);points+=1
    if points>MAX_POINTS:stop('plotter_point_limit')
   clean.append(row)
   if o.get('visible',True):paths.append(row)
  # textSpec can contain editable text, but the service sees only actual paths.
  objects.append({'id':i,'name':name,'visible':o.get('visible',True),'no_optimize':True,'paths':clean})
 if not paths:stop('plotter_no_visible_paths')
 return {'objects':objects},paths

def validate_cfg(cfg):
 if not isinstance(cfg,dict) or len(cfg)>60 or cfg.get('origin')!='top-left' or cfg.get('pen_mode') not in ('z','servo','servo_bachin'):stop('plotter_explicit_origin_and_pen_required')
 c={}
 for k,v in cfg.items():
  if not isinstance(k,str) or not re.fullmatch('[a-z][a-z0-9_]{0,47}',k) or any(t in k for t in ('gcode','serial','command','script','shell','url','port','device','laser','custom','path')):stop('plotter_unsafe_config_field')
  if type(v) is bool:c[k]=v
  elif type(v) in (int,float) and finite(v,-100000,100000):c[k]=v
  elif isinstance(v,str) and re.fullmatch('[A-Za-z0-9_ .-]{1,60}',v):c[k]=v
  else:stop('plotter_unsafe_config_value')
 if c['pen_mode']=='z' and (not finite(c.get('z_up'),-50,50) or not finite(c.get('z_down'),-50,50) or c['z_up']==c['z_down']):stop('plotter_explicit_z_required')
 for k in ('feed_rate','travel_speed','z_feed'):
  if k in c and not finite(c[k],.01,100000):stop('plotter_invalid_feed')
 return c

def near(a,b):return abs(a[0]-b[0])<=EPS and abs(a[1]-b[1])<=EPS

def collapsed(rows):
 out=[]
 for p in rows:
  if not out or not near(out[-1],p):out.append(p)
 return out

def check_gcode(code,cfg,w,h,expected):
 if not isinstance(code,str) or not code or len(code.encode('utf8'))>RESPONSE:stop('plotter_bad_preview_code')
 mode=cfg['pen_mode'];pen=None;xy=[None,None];strokes=[];stroke=None;metric=False;absolute=False;motions=0
 def state(down):
  nonlocal pen,stroke
  if down:
   if pen is None:stop('plotter_pen_state_unknown')
   if not (metric and absolute) or None in xy:stop('plotter_start_position_unknown')
   if not pen:stroke=[tuple(xy)]
  elif pen and stroke is not None:strokes.append(stroke);stroke=None
  pen=down
 for raw in code.splitlines():
  if len(raw)>280:stop('plotter_line_limit')
  line=raw.split(';',1)[0].strip().upper()
  if not line:continue
  # Deliberately only original service's G0/G1 + explicit mm/absolute and approved pen mode.
  m=re.fullmatch(r'(G0?[01]|G21|G90|M0?[35])(?:\s*(.*))?',line)
  if not m:stop('plotter_unrecognized_preview_command')
  cmd=m[1];tail=(m[2] or '').strip();cmd={'G00':'G0','G01':'G1','M03':'M3','M05':'M5'}.get(cmd,cmd)
  args={};
  while tail:
   t=re.match(r'([XYZFS])([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*',tail)
   if not t or t[1] in args:stop('plotter_unrecognized_preview_argument')
   val=float(t[2]);
   if not math.isfinite(val):stop('plotter_nonfinite_preview_argument')
   args[t[1]]=val;tail=tail[t.end():]
  if cmd in ('G21','G90'):
   if args:stop('plotter_bad_modes')
   if cmd=='G21':metric=True
   else:absolute=True
   continue
  if not metric or not absolute:stop('plotter_absolute_mm_required')
  if cmd in ('M3','M5'):
   if mode=='z':stop('plotter_pen_mode_mismatch')
   if cmd=='M5':
    if args or mode=='servo_bachin':stop('plotter_pen_mode_mismatch')
    state(False)
   else:
    if set(args)!={'S'} or not finite(args['S'],0,1000):stop('plotter_bad_servo_value')
    if mode=='servo_bachin':
     if args['S'] not in (0,50):stop('plotter_bad_servo_value')
     state(args['S']==0)
    else:state(True)
   continue
  if set(args)-{'X','Y','Z','F'} or not args or 'F'in args and not finite(args['F'],.01,100000):stop('plotter_bad_motion')
  if 'Z'in args:
   if mode!='z' or cmd!='G1' or 'X'in args or 'Y'in args:stop('plotter_pen_mode_mismatch')
   z=args['Z'];up=abs(z-cfg['z_up'])<=EPS;down=abs(z-cfg['z_down'])<=EPS
   if up==down:stop('plotter_unexpected_pen_position')
   state(down)
  if 'X'in args or 'Y'in args:
   if pen is None:stop('plotter_pen_state_unknown')
   if 'X'in args:
    if not finite(args['X'],-EPS,w+EPS):stop('plotter_preview_out_of_bounds')
    xy[0]=args['X']
   if 'Y'in args:
    if not finite(args['Y'],-EPS,h+EPS):stop('plotter_preview_out_of_bounds')
    xy[1]=args['Y']
   if None in xy:stop('plotter_start_position_unknown')
   motions+=1
   if motions>MAX_POINTS*3+1000:stop('plotter_preview_motion_limit')
   if pen:
    if cmd!='G1' or stroke is None:stop('plotter_rapid_while_pen_down')
    stroke.append(tuple(xy))
 if pen is not False or stroke is not None:stop('plotter_missing_pen_up')
 a=[collapsed(p) for p in strokes];b=[collapsed(p) for p in expected]
 if len(a)!=len(b) or any(len(x)!=len(y) or any(not near(v,q) for v,q in zip(x,y)) for x,y in zip(a,b)):stop('plotter_preview_paths_mismatch')
 return {'paths':len(a),'points':sum(len(p) for p in a),'motionLines':motions,'toleranceMm':EPS}

def http_preview(addr,body):
 c=http.client.HTTPConnection(*addr,timeout=12)
 try:
  c.request('POST','/api/gcode/preview',body=body,headers={'Content-Type':'application/json','Accept':'application/json','Connection':'close'})
  r=c.getresponse()
  if r.status!=200 or 'application/json' not in (r.getheader('Content-Type','').lower()):stop('plotter_preview_service_refused')
  raw=r.read(RESPONSE+1)
  if len(raw)>RESPONSE:stop('plotter_preview_response_limit')
  return json.loads(raw)
 except (OSError,http.client.HTTPException,ValueError,UnicodeError):stop('plotter_preview_service_failed')
 finally:c.close()

def handle(db,folder,request):
 a=request.get('action')
 if a=='catalog':return {'available':endpoint() is not None,'reason':'owner_loopback_preview_configured_not_live_test' if endpoint() else 'plotter_preview_disabled_or_invalid_loopback','physicalSend':False,'maxPoints':MAX_POINTS}
 if a!='preview' or set(request)-{'op','action','scene','cfg','widthMm','heightMm','confirm','requestId'}:stop('plotter_unknown_action')
 if request.get('confirm')!='preview-only-no-motion':stop('confirmation_required')
 rid=txt(request.get('requestId'),180,True);addr=endpoint()
 if not addr:stop('plotter_preview_disabled')
 w=request.get('widthMm');h=request.get('heightMm')
 if not (finite(w,1,3000) and finite(h,1,3000)):stop('plotter_bounds_required')
 scene,paths=validate_scene(request.get('scene'),w,h);cfg=validate_cfg(request.get('cfg'));body=enc({'scene':scene,'cfg':cfg}).encode('utf8')
 if len(body)>LIMIT:stop('plotter_request_limit')
 sha=hashlib.sha256(body).hexdigest();key='plotter-preview:'+hashlib.sha256(rid.encode()).hexdigest()
 old=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
 scope=hashlib.sha256(enc([addr,w,h,sha]).encode()).hexdigest()
 if old:
  r=json.loads(old[0]);
  if r['scope']!=scope:stop('request_conflict')
  return {'receipt':r['receipt']}
 data=http_preview(addr,body)
 if not isinstance(data,dict) or type(data.get('blocked'))is not bool or not isinstance(data.get('preview_id'),str) or not 1<=len(data['preview_id'])<=180:stop('plotter_bad_preview_receipt')
 stats=data.get('stats',{});
 if not isinstance(stats,(dict,list)) or len(enc(stats))>32000:stop('plotter_bad_preview_stats')
 if data['blocked']:
  receipt={'previewId':data['preview_id'],'gcode':None,'stats':stats,'blocked':True,'verified':False,'sha256':sha,'checkedBounds':False,'physicalSent':False}
 else:
  code=data.get('gcode');checks=check_gcode(code,cfg,w,h,paths);receipt={'previewId':data['preview_id'],'gcode':code,'stats':stats,'blocked':False,'verified':True,'sha256':sha,'gcodeSha256':hashlib.sha256(code.encode()).hexdigest(),'checkedBounds':True,'checkedPaths':checks,'physicalSent':False}
 # Receipt is owner-only and bounded; no model tool or job/send capability.
 with db:db.execute('INSERT INTO rt_state VALUES(?,?)',(key,enc({'scope':scope,'receipt':receipt})))
 return {'receipt':receipt}
