"""Read-only first-run dependency check; no installers, SDK license acceptance, network, or project builds."""
from __future__ import annotations
import argparse, importlib.metadata, json, os, re, shutil, sqlite3, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def row(i,title,status,reason,required=False):
    return dict(id=i,title=title,status=status,reason=reason,required=required)

def version(command):
    executable=shutil.which(command[0]);
    if not executable:return None
    try:
        q=subprocess.run([executable,*command[1:]],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=8,check=False,text=True,errors='replace')
        if q.returncode:return None
        return q.stdout[:800].strip()
    except (OSError,subprocess.TimeoutExpired):return None

def pinned(path,required):
    result=[]
    for line in path.read_text(encoding='utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith('#'):continue
        m=re.fullmatch(r'([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)',line)
        if not m:continue
        name,expected=m.groups()
        try:actual=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:actual=None
        status='missing' if actual is None else 'ready' if actual==expected else 'invalid'
        result.append(row('python.'+name,name,status,'Требуется '+expected+'; '+('обнаружено '+actual if actual else 'пакет не установлен'),required))
    return result

def runtime():
    ver='.'.join(map(str,sys.version_info[:3]));items=[row('python','Python','ready' if sys.version_info[:2]==(3,12) else 'invalid','Версия '+ver+'; штатный профиль проверяется на Python 3.12.',True)]
    try:
        with sqlite3.connect(':memory:') as db:db.execute('CREATE VIRTUAL TABLE check_fts USING fts5(value)')
        items.append(row('fts5','SQLite / FTS5','ready','Создание временной FTS5-таблицы прошло.',True))
    except sqlite3.Error:items.append(row('fts5','SQLite / FTS5','invalid','FTS5 не доступен в этом Python.',True))
    items.extend(pinned(ROOT/'requirements.lock',True))
    for path in ('requirements-office.txt','requirements-browser.txt','requirements-embeddings.txt','requirements-model-verification.txt'):
        if (ROOT/path).is_file():items.extend(pinned(ROOT/path,False))
    return items

def need_version(items,tag,command,required=True,valid=lambda s:True):
    actual=version(command);status='missing' if not actual else 'ready' if valid(actual) else 'invalid'
    items.append(row(tag,tag,status,actual.splitlines()[0][:180] if actual else 'Команда отсутствует, ошибка проверки или тайм-аут.',required))

def node_supported(v):
    m=re.match(r'v?(\d+)\.(\d+)',v)
    if not m:return False
    major,minor=map(int,m.groups());return major==20 and minor>=19 or major==22 and minor>=12 or major>22

def webview2():
    # Detect installed product version via the documented EdgeUpdate clients key. No writes or launch.
    try:import winreg as r
    except ImportError:return False
    key=r'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    # WebView2 Runtime product ID is not a license check. Scan exact DisplayName as fallback for different installation views.
    for hive in (r.HKEY_LOCAL_MACHINE,r.HKEY_CURRENT_USER):
        for view in (r.KEY_WOW64_32KEY,r.KEY_WOW64_64KEY):
            try:
                with r.OpenKey(hive,key,0,r.KEY_READ|view) as h:
                    pv=r.QueryValueEx(h,'pv')[0]
                    if isinstance(pv,str) and pv not in ('','0.0.0.0'):return True
            except OSError:pass
            try:
                with r.OpenKey(hive,r'SOFTWARE\Microsoft\EdgeUpdate\Clients',0,r.KEY_READ|view) as h:
                    for i in range(r.QueryInfoKey(h)[0]):
                        try:
                            with r.OpenKey(h,r.EnumKey(h,i)) as c:
                                name=r.QueryValueEx(c,'name')[0];pv=r.QueryValueEx(c,'pv')[0]
                                if isinstance(name,str) and 'webview2 runtime' in name.lower() and isinstance(pv,str) and pv not in ('','0.0.0.0'):return True
                        except OSError:pass
            except OSError:pass
    return False

def desktop():
    items=runtime();need_version(items,'node',['node','--version'],valid=node_supported);need_version(items,'npm',['npm.cmd' if os.name=='nt' else 'npm','--version']);need_version(items,'rustc',['rustc','--version']);need_version(items,'cargo',['cargo','--version'])
    if os.name!='nt':
        items.append(row('windows','Windows / WebView2 / MSVC','unsupported','Эта машина не Windows; нативная сборка и открытие Windows не проверены.',True));return items
    vs=Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'Microsoft Visual Studio/Installer/vswhere.exe';found=shutil.which('cl.exe') is not None
    if not found and vs.is_file():
        try:
            q=subprocess.run([str(vs),'-latest','-products','*','-requires','Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-property','installationPath'],stdin=subprocess.DEVNULL,capture_output=True,timeout=8,check=False,text=True,errors='replace');found=q.returncode==0 and bool(q.stdout.strip())
        except (OSError,subprocess.TimeoutExpired):pass
    items.append(row('msvc','MSVC C++ Build Tools','ready' if found else 'unverified','Обнаружен компилятор/компонент.' if found else 'Не удалось подтвердить MSVC; проверьте установку C++ Desktop Workload.',True))
    w=webview2();items.append(row('webview2','Microsoft Edge WebView2 Runtime','ready' if w else 'unverified','Регистрация установленной версии обнаружена; живой запуск ещё не проверен.' if w else 'Не найдена зарегистрированная версия; установите штатный Runtime или проверьте существующую.',True))
    return items

def sdk_root():
    for name in ('ANDROID_SDK_ROOT','ANDROID_HOME'):
        val=os.environ.get(name)
        if val:return Path(val).expanduser()
    # Gradle local.properties can point to an existing SDK even without environment variables.
    path=ROOT/'apps/orbit-android/local.properties'
    if path.is_file():
        try:
            for line in path.read_text(encoding='utf-8').splitlines():
                if line.startswith('sdk.dir='):return Path(line[8:].replace('\\:',':').replace('\\\\','\\'))
        except (OSError,UnicodeError):pass
    return Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Android/Sdk' if os.name=='nt' else Path.home()/'Android/Sdk'

def android():
    items=[];need_version(items,'JDK 17',['java','-version'],valid=lambda s: bool(re.search(r'version\s+"17(?:\.|\")',s)));need_version(items,'javac',['javac','-version'],valid=lambda s:bool(re.match(r'javac 17(?:\.|$)',s)))
    sdk=sdk_root();plat=(sdk/'platforms/android-35/android.jar').is_file();tools=sdk/'build-tools/35.0.0';names=('aapt2.exe','zipalign.exe') if os.name=='nt' else ('aapt2','zipalign');build=all((tools/n).is_file() for n in names)
    items.append(row('sdk35','Android SDK API 35','ready' if plat else 'missing','Обнаружен android.jar платформы 35.' if plat else 'Платформа 35 не найдена в указанном SDK.',True));items.append(row('buildtools35','Android Build Tools 35.0.0','ready' if build else 'missing','Обнаружены aapt2 и zipalign.' if build else 'Не найдены требуемые инструменты 35.0.0.',True));
    wrapper=ROOT/'apps/orbit-android/gradle/wrapper';config=(wrapper/'gradle-wrapper.properties').read_text(encoding='utf-8');ok=(wrapper/'gradle-wrapper.jar').is_file() and bool(re.search(r'(?m)^distributionSha256Sum=[a-f0-9]{64}$',config))
    items.append(row('gradle','Gradle Wrapper','ready' if ok else 'invalid','Проверены наличие wrapper JAR и закреплённая SHA-256 дистрибутива; скачивание не запускалось.',True));lic=(sdk/'licenses/android-sdk-license').is_file();items.append(row('sdk-license','Лицензии Android SDK','unverified','Файл лицензии существует, но согласие и соответствие SDK не проверяются автоматически.' if lic else 'Файл лицензии не найден. Владелец SDK принимает действующие условия самостоятельно.',True))
    return items

def harness():
    items=runtime();need_version(items,'node',['node','--version'],valid=node_supported);need_version(items,'npm',['npm.cmd' if os.name=='nt' else 'npm','--version']);need_version(items,'dsh',['dsh','--version']);items.append(row('dsh-integration','DSH / плагины в профиле','unverified','Версия команды не доказывает установку и запуск плагинов в выбранном профиле.'));return items

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--target',choices=('runtime','desktop','harness','android'),default='runtime');ap.add_argument('--json',action='store_true');ap.add_argument('--strict',action='store_true',help='Return nonzero if any essential dependency is not confirmed');args=ap.parse_args(argv)
    items=globals()[args.target]();ready=all(i['status']=='ready' for i in items if i['required']);obj=dict(target=args.target,platform=sys.platform,dependenciesReady=ready,liveAcceptance=False,items=items)
    if args.json:print(json.dumps(obj,ensure_ascii=False))
    else:
        for i in items:print(f"[{i['status']}] {i['title']}: {i['reason']}")
        print('Обязательные зависимости '+('обнаружены' if ready else 'не полностью подтверждены')+'. Это не проверка установленного приложения или устройств.')
    return 0 if ready or not args.strict else 2
if __name__=='__main__':raise SystemExit(main())
