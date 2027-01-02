"""Single request via inherited pipes; no network listener."""
import sys
import os
import json
from pathlib import Path
from core.application.runtime_entities import RuntimeProblem
from core.adapters.storage import profile
from core.application.universe import handle
from core.application.calendar_time import CalendarError
from core.application.agent_reliability import ReceiptError, guarded_call, needs_brief

def main(raw):
    if len(raw)>16777216:
        raise ValueError('limit')
    request=json.loads(raw.decode('utf-8-sig'))
    if not isinstance(request,dict) or not isinstance(request.get('op'),str):
        raise ValueError('invalid')
    os.environ.setdefault('ASTRID_HOST_KIND','dsh')
    raw_path=os.environ.get('ASTRID_DATA_DIR','')
    if not raw_path or not Path(raw_path).expanduser().is_absolute():
        if request.get('op')=='runtime' and request.get('action')=='system.setup':
            from core.application.runtime_setup import unbound
            return {'ok':True,'value':unbound('dsh')}
        raise RuntimeProblem('profile_not_selected')
    folder=Path(raw_path).expanduser().resolve()
    with profile(folder) as db:
        replayed=False
        if request.get('op') in ('runtime','runtime_agent','runtime_worker'):
            from core.application.runtime import handle as runtime_handle
            value=runtime_handle(db,folder,request,agent=request['op']=='runtime_agent',internal=request['op']=='runtime_worker')
        elif request.get('op')=='office_web':
            from core.application.office_web import handle as office_web
            value=office_web(db,folder,request)
        elif request.get('op')=='office_handoff':
            from core.application.office_handoff import handle as office_handoff
            value=office_handoff(db,folder,request)
        elif request.get('op')=='restore':
            from core.application.profile_restore import handle as restore_handle
            value=restore_handle(db,folder,request)
        elif request.get('op')=='plotter':
            from core.application.plotter_preview import handle as plotter_handle
            value=plotter_handle(db,folder,request)
        elif request.get('op')=='assessment':
            from core.application.study_assessment import handle as assessment
            value=assessment(db,folder,request)
        elif request.get('op')=='browser':
            from core.application.scoped_browser import handle as browser_handle
            value=browser_handle(db,folder,request)
        elif request.get('op')=='author':
            from core.application.office_author import handle as office_author
            value=office_author(db,request)
        elif request.get('op')=='project':
            from core.application.project_console import handle as project_handle
            value=project_handle(folder,request,db=db)
        elif request.get('op')=='telegram':
            from core.application.telegram_personal import handle as td_handle
            value=td_handle(db,folder,request)
        elif request.get('op')=='agent':
            from core.application.agent import agent
            from core.application.runtime_policy import legacy_gate
            legacy_gate(db,request)
            value,replayed=guarded_call(db,request,lambda:agent(db,request))
        elif request.get('op')=='calendar':
            from core.application.calendar_api import handle as calendar_handle
            value,replayed=guarded_call(db,request,lambda:calendar_handle(db,folder,request))
        elif request.get('op')=='brief':
            value=None
        else:
            value=handle(db,folder,request)
        result={'ok':True,'value':value}
        if replayed:
            result['replayed']=True
        if not needs_brief(request):
            return result
        try:
            from core.application.brief import brief
            result['brief']=brief(db)
        except Exception:
            result['brief']=None
        return result

def respond(raw):
    try:
        result=main(raw)
    except RuntimeProblem as exc:
        result={'ok':False,'error':str(exc)}
    except CalendarError as exc:
        result={'ok':False,'error':exc.code,'detail':exc.detail}
    except ReceiptError as exc:
        result={'ok':False,'error':str(exc)}
    except ValueError as exc:
        result={'ok':False,'error':str(exc) if str(exc) in ('conflict','state','protected','not_found','course','unique_fragment_required','overlapping_fragments','select_single_format_fragment') else 'invalid'}
    except Exception:
        result={'ok':False,'error':'storage'}
    print(json.dumps(result,ensure_ascii=True,separators=(',',':')),flush=True)

if __name__=='__main__':
    if '--serve' in sys.argv:
        while True:
            line=sys.stdin.buffer.readline(16777219)
            if not line or not line.endswith(b'\n'): break
            respond(line[:-1])
    else:
        respond(sys.stdin.buffer.read(16777217))
