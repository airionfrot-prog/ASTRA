"""Demo-only JSON lines protocol over inherited pipes."""
import json
import os
import shutil
import sys
import sqlite3
from pathlib import Path
from datetime import date, datetime
from uuid import uuid4

from core.application.reminders import due, configure, dismiss
from core.application.context import lesson_context
from core.application.imports import review, Problem
from core.application.materials import manage, search
from core.application.study import STUDY_ACTIONS, handle as study_action, list_blocks as study_day_blocks
from core.adapters.storage import profile, backup
from core.application.calendar import apply, agenda, compact, snapshot, month_overview
from core.domain.lesson import normalize, ZONE
from core.application.calendar_time import CalendarError
from core.application.runtime_entities import RuntimeProblem

ROOT = Path(__file__).resolve().parents[2]


def dispatch(db, folder, request):
    if isinstance(request,dict) and request.get('op')=='dsh_session':
        if request.get('action') in ('status','unbind'):return {'available':False,'bound':False,'reason':'dsh_host_required'}
        return {'error':'dsh_host_required'}
    if isinstance(request,dict) and request.get('op')=='worker_restart':
        return {'error':'supervised_dsh_worker_required'}
    if isinstance(request,dict) and request.get('op')=='office_web':
        from core.application.office_web import handle as office_web
        return office_web(db,folder,request)
    if isinstance(request,dict) and request.get('op')=='office_handoff':
        from core.application.office_handoff import handle as office_handoff
        return office_handoff(db,folder,request)
    if isinstance(request,dict) and request.get('op')=='restore':
        from core.application.profile_restore import handle as restore_handle
        return restore_handle(db,folder,request)
    if isinstance(request,dict) and request.get('op')=='plotter':
        from core.application.plotter_preview import handle as plotter_handle
        return plotter_handle(db,folder,request)
    if isinstance(request,dict) and request.get('op')=='asset':
        from core.application.library import asset
        if request.get('action') not in ('stat','get','put','finish'):raise ValueError('action')
        return asset(db,request)
    if isinstance(request,dict) and request.get('op')=='assessment':
        from core.application.study_assessment import handle as assessment
        return assessment(db,folder,request)
    if isinstance(request,dict) and request.get('op')=='browser':
        from core.application.scoped_browser import handle as browser_handle
        return browser_handle(db,folder,request)
    if isinstance(request,dict) and request.get('op')=='author':
        from core.application.office_author import handle as office_author
        return office_author(db,request)
    if isinstance(request,dict) and request.get('op')=='project':
        from core.application.project_console import handle as project_handle
        return project_handle(folder,request,db=db)
    if isinstance(request,dict) and request.get('op')=='telegram':
        from core.application.telegram_personal import handle as td_handle
        return td_handle(db,folder,request)
    if isinstance(request,dict) and request.get('op')=='runtime':
        from core.application.runtime import handle as runtime_handle
        return runtime_handle(db,folder,request)
    if isinstance(request,dict) and request.get('op')=='calendar':
        from core.application.calendar_api import handle as calendar_handle
        return calendar_handle(db,folder,request)
    if not isinstance(request, dict) or not all(isinstance(v, str) for v in request.values()):
        raise ValueError
    action = request.get('action')
    if action == 'lesson_context' and set(request) == {'action', 'lesson'}:
        return lesson_context(db, request['lesson'])
    if action in STUDY_ACTIONS:
        return study_action(db, request)
    selected = request.get('date') or datetime.now(ZONE).date().isoformat()
    selected = date.fromisoformat(selected).isoformat()
    result = {}
    if action in ('calendar_sources','ics_export','series_preview','series_commit'):
        try:
            from core.application.schedules import handle
            return handle(db,folder,request)
        except Problem:
            raise
        except ImportError as exc:
            raise Problem('Установите зависимости календаря из requirements.lock.') from exc
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,RuntimeError) as exc:
            raise Problem('Проверьте даты, время и формат файла iCalendar.') from exc
    if action=='due' and len(request)==1:
        return dict(reminders=due(db))
    if action=='dismiss' and set(request)=={'action','id','revision'}:
        return dismiss(db,request)
    if action=='search' and set(request)=={'action','query'}:
        return search(db,request['query'])
    file_actions = {
        'materials': {'lesson'}, 'attach': {'lesson','data','name'},
        'save_note': {'lesson','base','source','text'},
        'read_text': {'lesson','item'}, 'export_text': {'lesson','item'},
        'save_doc': {'lesson','base','source','doc'},
        'html_preview': {'lesson','name','data'},
        'html_import': {'lesson','name','data','base'},
    }
    if action in file_actions and set(request)==file_actions[action]|{'action'}:
        return manage(db,folder,request)
    if action in ('csv_preview','csv_apply'):
        expected = {'action','encoding','feed','group','data'}
        if action=='csv_apply':
            expected.update(('keys','token'))
        if set(request)!=expected:
            raise ValueError
        with db:
            db.execute('BEGIN IMMEDIATE')
            result = review(db, request)
        if action=='csv_preview':
            return result
        selected = result.pop('date')
    elif action == 'add' and set(request) == {'action','date','title','room','start','end'}:
        if not request['date']:
            raise ValueError
        values = normalize('DEMO-06',request['title'],selected+'T'+request['start'],
                           selected+'T'+request['end'],ZONE.key,request['room'])
        apply(db,{str(uuid4()): values},'manual')
    elif action in ('preview','apply') and set(request) == {'action','date','fixture'}:
        name = request['fixture']
        if name not in ('first','moved','empty'):
            raise ValueError
        rows = snapshot(ROOT/'tests/fixtures'/f'{name}.csv')
        result['changes'] = []
        result['counts'] = apply(db,rows,preview=action=='preview',changes=result['changes'])
        if rows and action=='apply':
            selected = '2027-02-02' if name=='moved' else '2027-02-01'
    elif action=='reminder' and set(request)=={'action','date','lesson','revision','minutes'}:
        configure(db,request)
    elif action=='backup' and set(request)=={'action','date'}:
        result['backup'] = backup(db,folder).name
    elif action!='day' or set(request)-{'action','date'}:
        raise ValueError
    rows = agenda(db,selected)
    result['details'] = [r[:4] for r in rows]
    intervals = dict(db.execute("SELECT occurrence_id,minutes FROM local_reminders WHERE space_id='demo' AND deleted_at IS NULL"))
    result['entries'] = [dict(id=r[3],minutes=intervals.get(r[3],0),revision=r[2],name=r[4],room=r[5],group=r[6],subgroup=r[7],
                              start=r[8],end=r[9],allDay=bool(r[10]),anchor=r[11],
                              recurring=bool(r[12] and json.loads(r[12])['rule']),
                              editable=bool(r[12] and r[0]=='manual')) for r in rows]
    result['freeGB'] = round(shutil.disk_usage(folder).free / 1024**3,1)
    result['today'] = datetime.now(ZONE).date().isoformat()
    result['previewProfile'] = os.getenv('ASTRID_REVIEW') == '1'
    return dict(result,date=selected,rows=compact(rows),overview=month_overview(db,selected),
                studyBlocks=study_day_blocks(db,selected))


def serve(folder):
    os.environ['ASTRID_HOST_KIND']='desktop'
    from threading import Event,Thread
    from core.api.runtime_worker import iteration
    closed=Event()
    def background():
        while not closed.wait(2):
            try:iteration(folder,mode='desktop-thread')
            except (OSError,sqlite3.Error,RuntimeError,ValueError):pass
    worker=Thread(target=background,name='astrid-local-scheduler',daemon=True);worker.start()
    try:
        for line in sys.stdin.buffer:
            try:
                if len(line)>1_100_000:
                    raise ValueError
                with profile(folder) as db:
                    result = dispatch(db, folder, json.loads(line.decode('utf8')))
            except RuntimeProblem as exc:
                result={'error':str(exc)}
            except CalendarError as exc:
                result={'error':exc.code,'detail':exc.detail}
            except Problem as exc:
                result = {"error":str(exc)}
            except (ValueError,TypeError,OverflowError,RecursionError):
                result = {'error':'Проверьте поля и время занятия'}
            except (OSError,sqlite3.Error):
                result = {'error':'Ошибка хранилища. Проверьте доступ и свободное место.'}
            print(json.dumps(result),flush=True)
    finally:
        closed.set()


def select_startup_profile():
    raw=os.environ.get('ASTRID_DATA_DIR','');review=os.getenv('ASTRID_REVIEW')=='1'
    if raw:
        p=Path(raw).expanduser()
        if review or not p.is_absolute():raise RuntimeProblem('profile_selection_invalid')
        return p.resolve()
    return ROOT / ('.demo/review' if review else '.demo')

if __name__ == '__main__':
    try:folder=select_startup_profile()
    except RuntimeProblem:
        print('ASTRID: choose one explicit absolute profile or review mode',file=sys.stderr);raise SystemExit(2)
    serve(folder)
