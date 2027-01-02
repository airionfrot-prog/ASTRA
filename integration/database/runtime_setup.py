"""Owner-only local readiness, not a promise of external service operation.
Read the selected profile, fixed dependency names and configured installation
roots; no network, installs, license acceptance, secrets or generic scans.
"""
from __future__ import annotations
import hashlib,json,os,platform,shutil,subprocess,sys,time
from importlib.util import find_spec
from pathlib import Path
from core.application.runtime_entities import stop
from core.application.runtime_assets import IDS,status as asset_status
ROOT=Path(__file__).resolve().parents[2]
def package(name):
    try:return find_spec(name) is not None
    except (ImportError,ValueError,AttributeError):return False

def item(i,title,state,reason,actions=None,details=None):
    return {'id':i,'title':title,'status':state,'reason':reason,'actions':actions or [],'details':details or {}}

def host_kind(default='unknown'):
    x=os.getenv('ASTRID_HOST_KIND',default)
    return x if x in ('desktop','dsh','standalone-worker','unknown') else 'unknown'

def unbound(kind='dsh'):
    return {'platform':platform.system(),'host':kind,'profileMode':'not-selected','items':[item('profile','Профиль ASTRID','missing','Рабочий каталог не выбран. Ни один старый или чужой профиль не будет открыт.', ['Запустите официальный launcher с явно выбранным абсолютным ASTRID_DATA_DIR.'])], 'modelAssets':[],'plugins':[],'nativeInstall':{'sourceTree':True,'nativePackageVerified':False},'selfCheck':{'profileSelected':False,'externalServicesTested':False}}

def profile_mode(folder):
    try:p=Path(folder).resolve()
    except (ValueError,OSError):return 'unknown'
    if p==ROOT/'.demo' or p==ROOT/'.demo/review':return 'demo'
    if os.getenv('ASTRID_DATA_DIR') and p==Path(os.environ['ASTRID_DATA_DIR']).expanduser().resolve():return 'explicit-local-profile'
    return 'isolated-local-profile'

def worker_status(folder):
    p=Path(folder)/'worker-health.json'
    try:
        if p.is_symlink() or p.stat().st_size>2048:return {'state':'unknown','mode':None}
        x=json.loads(p.read_text(encoding='utf8'));epoch=float(x['epoch']);age=time.time()-epoch
        mode=x.get('mode')
        if mode not in ('desktop-thread','dsh-worker','standalone-worker','test-worker') or not -5<=age<=45:return {'state':'not-recent','mode':mode if mode in ('desktop-thread','dsh-worker','standalone-worker') else None}
        try:
            import psutil
            pid=x.get('pid');proc=psutil.Process(pid)
            if not proc.is_running() or abs(proc.create_time()-float(x.get('started',0)))>1:return {'state':'not-recent','mode':mode}
        except ImportError:return {'state':'recent-heartbeat','mode':mode,'ageSec':max(0,int(age)),'processVerified':False}
        except (OSError,ValueError,TypeError,psutil.Error):return {'state':'not-recent','mode':mode}
        return {'state':'recent-heartbeat','mode':mode,'ageSec':max(0,int(age)),'processVerified':True}
    except (OSError,ValueError,TypeError,KeyError):return {'state':'not-observed','mode':None}

def plugin_status():
    cfg=ROOT/'docs/DSH-EXTERNAL-CONTRACTS.json'
    try:spec=json.loads(cfg.read_text(encoding='utf8'))['packages']
    except (OSError,ValueError,KeyError):return []
    # The operator or real DSH installed host supplies ONLY a node_modules root.
    raw=os.getenv('ASTRID_DSH_NODE_MODULES') or os.getenv('ASTRID_DSH_MODULE_ROOT')
    try:root=Path(raw).expanduser().resolve() if raw and Path(raw).expanduser().is_absolute() else None
    except (ValueError,OSError,RuntimeError):root=None
    out=[]
    for r in spec:
        n=r['package'];want=r['version'];entry=r.get('entry','');verified=r.get('mainSha256')
        a={'id':'plugin:'+n,'title':n,'requiredVersion':want,'installedVersion':None,'status':'unverified','reason':'installation-root-not-selected','loaded':None,'mainVerified':False}
        if root and root.is_dir():
            try:
                base=(root/n).resolve(strict=True);base.relative_to(root)
                p=base/'package.json'
                if p.stat().st_size>128*1024:raise ValueError
                meta=json.loads(p.read_text(encoding='utf8'))
                ver=meta.get('version');a['installedVersion']=ver if isinstance(ver,str) and len(ver)<=100 else None
                if meta.get('name')!=n or ver!=want:a.update(status='invalid',reason='installed-pinned-version-mismatch')
                else:
                    f=(base/entry).resolve(strict=True);f.relative_to(base)
                    if not f.is_file() or f.stat().st_size>4*1024*1024:raise ValueError
                    good=hashlib.sha256(f.read_bytes()).hexdigest()==verified
                    a.update(status='ready' if good else 'invalid',reason='exact-main-source-and-version-match; runtime-not-tested' if good else 'installed-main-digest-mismatch',mainVerified=good)
            except FileNotFoundError:a.update(status='missing',reason='pinned-package-not-found')
            except (OSError,ValueError,RuntimeError,TypeError):a.update(status='invalid',reason='package-path-or-manifest-invalid')
        elif root:a.update(status='missing',reason='installation-root-not-found')
        if n=='dsh-speech-to-text-gigaam' and platform.system()!='Darwin':
            # Exact official manifest: auto-setup is macOS ARM only. No claim
            # that a separately prepared local Python runtime is installed.
            a['runtimeAutoSetup']='unsupported';a['runtimeReason']='explicit prepared Python and official voice-input bundle required'
        out.append(a)
    return out

def executable(name,args=None):
    p=shutil.which(name)
    if not p:return None
    if args is None:return True
    try:
        r=subprocess.run([p,*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=4,shell=False)
        return r.stdout.decode('utf8','replace')[:8000] if r.returncode==0 else None
    except (OSError,subprocess.SubprocessError):return None

def setup(db,folder):
    kind=host_kind();mode=profile_mode(folder);assets=[asset_status(db,i) for i in IDS]
    plugins=plugin_status();items=[]
    def add(*a,**kw):items.append(item(*a,**kw))
    add('profile','Локальный профиль','ready' if mode!='unknown' else 'unverified',('Изолированный '+('демопрофиль' if mode=='demo' else 'локальный профиль')+'; оболочка '+kind+'. База не переносилась.'),details={'mode':mode,'host':kind})
    version=db.execute('PRAGMA user_version').fetchone()[0]
    fts=bool(db.execute("SELECT 1 FROM pragma_module_list WHERE name='fts5'").fetchone())
    idx=bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='rt_fts'").fetchone())
    add('sqlite','SQLite / версии / FTS5','ready' if version==12 and fts and idx else 'invalid','Текущая схема и индекс прочитаны; полная проверка integrity и восстановления — отдельный тест.',details={'schema':version,'fts5':fts,'runtimeIndex':idx})
    worker=worker_status(folder)
    add('worker','Фоновый обработчик','ready' if worker['state']=='recent-heartbeat' and worker.get('processVerified') else 'unverified','Получена недавняя квитанция процесса.' if worker['state']=='recent-heartbeat' else 'Нет свежей квитанции фонового процесса; длительная работа может временно задерживать heartbeat.', ['Смотрите журнал поручений. Для автономного worker запустите явный профиль.'],worker)
    add('office','Редактируемый Office','ready' if all(package(x) for x in ('docx','pptx','openpyxl')) else 'missing','Зависимости форматов проверены, не рендер в реальном Word.', ['При необходимости установите зависимости requirements-office.txt вручную.'],{x:package(x) for x in ('docx','pptx','openpyxl')})
    for a in assets:
        add(a['id'],a['title'],a['status'],a['reason'],['Проверьте хэши каждого файла из доверенного источника. Никаких автоматических скачиваний.'],{'roleCount':len(a['roles']),'manifestDigest':a.get('manifestDigest')})
    from core.application.runtime_media import ffmpeg_path
    ff=ffmpeg_path();ff_ok=False
    if ff:
        try:ff_ok=subprocess.run([ff,'-version'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=4,shell=False).returncode==0
        except (OSError,subprocess.SubprocessError):pass
    add('ffmpeg','FFmpeg','ready' if ff_ok else 'unverified' if ff else 'missing','Фиксированный вызов version выбранного FFmpeg прошёл.' if ff_ok else 'Не подтверждён выбранный FFmpeg; LFS pointer не считается executable.', ['Установите официальный FFmpeg или задайте доверенный ASTRID_FFMPEG.'])
    langs=executable('tesseract',['--list-langs']);ru=bool(langs and 'rus' in langs.splitlines());en=bool(langs and 'eng' in langs.splitlines())
    add('ocr','OCR Tesseract','ready' if ru and en and package('PIL') else 'missing','Проверены установленные rus / eng и декодер изображений; точность фото не измерялась.',details={'rus':ru,'eng':en,'imageDecoder':package('PIL')})
    from core.application.runtime_voice import ready as tts_ready
    add('tts','Локальное озвучивание','unverified' if tts_ready() else 'missing','Зависимость обнаружена, живой голос ещё не подтверждён.' if tts_ready() else 'Нет eSpeak NG runtime.')
    from core.application.runtime_credentials import status as credential_status
    for c in credential_status(db)['items']:
        add('credential:'+c['service'],'Хранилище '+c['service'],'unverified' if c['configured'] else 'missing','Настройка существует, доступ к ключу/сервису не проверялся.' if c['configured'] else 'Не настроено или системный vault недоступен.',details={'configured':c['configured'],'backendAvailable':c['backendAvailable'],'vaultUnlocked':None})
    from core.application.runtime_connectors import status as connector_status
    for n,configured in connector_status(db).items():
        add('connector:'+n,n,'unverified' if configured else 'missing','Конфигурация обнаружена; живой аккаунт не проверялся.' if configured else 'Доступ не настроен.')
    for a in plugins:
        add(a['id'],a['title'],a['status'],a['reason'],details={k:v for k,v in a.items() if k not in ('id','title','status','reason')})
    from core.application.scoped_browser import enabled as browser_enabled
    add('scoped-browser','Изолированный браузер','unverified' if browser_enabled() else 'missing','Playwright и явный opt-in имеются, загрузка реального сайта не проводилась.' if browser_enabled() else 'Выключен или отсутствует Playwright.')
    from core.application.project_sandbox import backend as build_backend
    add('project-builder','Изолированная сборка','unverified' if build_backend() else 'missing','Локальный движок и ID образа указаны; реально не запущены.' if build_backend() else 'Не выбран доверенный локальный Docker/Podman image; запуск запрещён.')
    add('windows-native','Windows native пакет','unverified' if platform.system()=='Windows' else 'unsupported','Работает source-tree интерфейс; упакованный sidecar и нативный WebView не подтверждены.')
    add('android-wear','Android / Wear OS','unverified','Исходники есть, APK и физические устройства требуют отдельной проверки. Лицензии/подписи не принимаются автоматически.')
    return {'platform':platform.system(),'host':kind,'profileMode':mode,'items':items,'modelAssets':assets,'plugins':plugins,'nativeInstall':{'sourceTree':True,'nativePackageVerified':False},'selfCheck':{'profileSelected':True,'schema':version,'fts5':fts,'indexPresent':idx,'worker':worker,'externalServicesTested':False}}
