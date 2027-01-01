"""Single request via inherited pipes; no network listener."""
import sys
import os
import json
from pathlib import Path
from core.adapters.storage import profile
from core.application.universe import handle
from core.application.calendar_time import CalendarError

def main(raw):
    folder=Path(os.environ['ASTRID_DATA_DIR']).expanduser().resolve() if os.environ.get('ASTRID_DATA_DIR') else Path.home()/'.dsh/profiles/desktop/astrid-data'
    if len(raw)>16777216:
        raise ValueError('limit')
    request=json.loads(raw.decode('utf-8-sig'))
    with profile(folder) as db:
        if request.get('op')=='agent':
            from core.application.agent import agent
            value=agent(db,request)
        elif request.get('op')=='calendar':
            from core.application.calendar_api import handle as calendar_handle
            value=calendar_handle(db,folder,request)
        elif request.get('op')=='brief':
            value=None
        else:
            value=handle(db,folder,request)
        if request.get('op') in ('read','asset','retrieve') or request.get('action') in ('office_read','search'):
            return {'ok':True,'value':value}
        try:
            from core.application.brief import brief
            summary=brief(db)
        except Exception:
            summary=None
        return {'ok':True,'value':value,'brief':summary}

def respond(raw):
    try:
        result=main(raw)
    except CalendarError as exc:
        result={'ok':False,'error':exc.code,'detail':exc.detail}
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
