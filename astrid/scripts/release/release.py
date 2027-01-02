"""Offline, owner-prepared, versioned Windows release staging. No downloads or license acceptance.
Manifest hashes establish byte equality with reviewed inputs, not publisher identity/signature.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, os, re, shutil, stat, subprocess, sys, tempfile, zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
ROOT=Path(__file__).resolve().parents[2]
MAX_FILE=1500*1024*1024;MAX_TOTAL=5*1024*1024*1024;MAX_FILES=30000
VERSION=re.compile(r'^[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*)?$');HEX=re.compile(r'^[a-f0-9]{64}$')
BAD_NAMES=re.compile(r'(?i)^(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?$')
CORE_SUFFIX={'.py','.sql','.json','.md','.csv','.html','.txt','.svg','.png','.yaml','.yml'}
class Error(ValueError):pass

def fail(s):raise Error(s)
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def safe_rel(s):
 if not isinstance(s,str) or not s or len(s)>400 or '\\' in s or '\0' in s or re.search(r'[<>:"|?*\x00-\x1f]',s):fail('invalid_relative_name')
 p=PurePosixPath(s)
 if p.is_absolute() or p.as_posix()!=s or any(x in ('.','..') or x.endswith(('.', ' ')) or BAD_NAMES.fullmatch(x) for x in p.parts):fail('unsafe_windows_path')
 return p

def regular(path):
 try:s=path.lstat()
 except FileNotFoundError:fail('input_missing')
 if not stat.S_ISREG(s.st_mode) or stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400 or s.st_size>MAX_FILE:fail('unsafe_input')
 return s.st_size

def source_file(base,s):
 p=base
 for n in safe_rel(s).parts:
  p=p/n
  if p.is_symlink() or getattr(p.lstat(),'st_file_attributes',0)&0x400:fail('unsafe_link')
 regular(p);return p

def approved(base,row,suffix):
 if set(row)!={'file','sha256'} or not isinstance(row['sha256'],str) or not HEX.fullmatch(row['sha256']):fail('invalid_input_manifest')
 p=source_file(base,row['file']);
 if not p.name.lower().endswith(suffix) or digest(p)!=row['sha256']:fail('input_hash_or_format_mismatch')
 return p

def archive_entries(z):
 entries={};total=0
 for info in z.infolist():
  if info.is_dir():continue
  rel=safe_rel(info.filename);key=rel.as_posix().casefold();mode=(info.external_attr>>16)&0o170000
  if key in entries or mode not in (0,stat.S_IFREG) or info.flag_bits&1 or info.file_size>MAX_FILE:fail('unsafe_archive_member')
  total+=info.file_size
  if len(entries)>=MAX_FILES or total>MAX_TOTAL:fail('archive_limits')
  entries[key]=(rel,info)
 return entries

def unpack_embedded(path,target):
 with zipfile.ZipFile(path) as z:
  entries=archive_entries(z)
  for name in ('python.exe','python312.dll','python312.zip','python312._pth'):
   if name not in entries:fail('wrong_python_distribution')
  for rel,info in entries.values():
   if len(rel.parts)!=1:fail('unexpected_python_embed_layout')
   dst=target/rel.name
   with z.open(info) as r,dst.open('xb') as f:shutil.copyfileobj(r,f,1024*1024)
 # Deliberately no site import; app paths are exact and shipped wheels are vendored.
 (target/'python312._pth').write_text('python312.zip\n.\nLib/site-packages\n../app\n',encoding='utf8')

def package_meta(path):
 with zipfile.ZipFile(path) as z:
  entries=archive_entries(z);found=[i for rel,i in entries.values() if len(rel.parts)==2 and rel.parts[0].endswith('.dist-info') and rel.name=='METADATA']
  if len(found)!=1 or found[0].file_size>512*1024:fail('wheel_metadata_invalid')
  m=BytesParser().parsebytes(z.read(found[0]));name=m.get('Name');ver=m.get('Version')
  if not name or not re.fullmatch(r'[A-Za-z0-9_.-]+',name) or not ver or not re.fullmatch(r'[A-Za-z0-9_.+-]+',ver):fail('wheel_metadata_invalid')
  # The manifest is trusted input; do not run setup.py or executable .pth lines.
  for rel,i in entries.values():
   if rel.name.lower().endswith('.pth'):fail('wheel_pth_forbidden')
  return re.sub(r'[-_.]+','-',name).lower(),ver,m.get_all('Requires-Dist',[])
def direct_lock(root):
 out={}
 for f in ('requirements.lock','requirements-office.txt'):
  for line in (root/f).read_text(encoding='utf8').splitlines():
   if not line or line.lstrip().startswith('#'):continue
   m=re.fullmatch(r'([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+-]+)',line.strip())
   if not m:fail('unpinned_direct_requirement')
   key=re.sub(r'[-_.]+','-',m[1]).lower();out[key]=m[2]
 return out

def wheel_set(root,inputs,rows,python_version="3.12.16"):
 if not isinstance(rows,list) or not 1<=len(rows)<=80:fail('invalid_wheel_list')
 from packaging.requirements import Requirement
 from packaging.markers import default_environment
 from packaging.utils import parse_wheel_filename
 # Validate the Windows Python 3.12 target independent of builder environment;
 # native smoke after staging is still mandatory on the real Windows builder.
 marker={**default_environment(),'os_name':'nt','sys_platform':'win32','platform_system':'Windows','platform_machine':'AMD64','python_version':'3.12','python_full_version':python_version,'implementation_name':'cpython','platform_python_implementation':'CPython','extra':''}
 selected={}
 for row in rows:
  p=approved(inputs,row,'.whl');name,version,deps=package_meta(p)
  try:_,wheel_version,_,tags=parse_wheel_filename(p.name)
  except Exception:fail('invalid_wheel_filename')
  if str(wheel_version)!=version or not any(t.platform in ('any','win_amd64') and (t.interpreter in ('py3','py312','cp312') or t.abi=='abi3' and re.fullmatch('cp3(?:[2-9]|1[01])',t.interpreter)) for t in tags):fail('wheel_target_incompatible')
  if name in selected:fail('duplicate_wheel_project')
  selected[name]=(p,version,deps,row['sha256'])
 for name,ver in direct_lock(root).items():
  if name not in selected or selected[name][1]!=ver:fail('direct_pin_mismatch:'+name)
 for name,(_p,_version,deps,_hash) in selected.items():
  for dep in deps:
   r=Requirement(dep)
   if r.url:fail('direct_url_dependency_forbidden')
   if r.marker and not r.marker.evaluate(marker):continue
   n=re.sub(r'[-_.]+','-',r.name).lower()
   if n not in selected or selected[n][1] not in r.specifier:fail('unresolved_wheel_dependency:'+n)
 return selected

def copy_app(root,dst):
 # Read exact named Git blobs of the reviewed HEAD, not working-directory files
 # (untracked profiles, caches, symlinks, CRLF conversion must not enter payload).
 repo=Path(subprocess.check_output(['git','-C',str(root),'rev-parse','--show-toplevel'],text=True).strip()).resolve()
 prefix=root.resolve().relative_to(repo).as_posix()
 prefix='' if prefix=='.' else prefix+'/'
 selected=('core','docs','tests/fixtures','requirements.lock','requirements-office.txt','requirements-browser.txt','requirements-embeddings.txt','requirements-keychain.txt','requirements-model-verification.txt','scripts/OfficePreflight.ps1')
 rows=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','-z','HEAD','--',*(prefix+x for x in selected)])
 for row in rows.split(b'\0'):
  if not row:continue
  meta,name=row.split(b'\t',1);mode,kind,oid=meta.decode('ascii').split();name=name.decode('utf8')
  if not name.startswith(prefix):fail('unexpected_source_path')
  rel=name[len(prefix):];path=Path(rel)
  if path.parts[0] in ('core','docs','tests'):
   if path.suffix.lower() not in CORE_SUFFIX or any(x.startswith('.') or x=='__pycache__' for x in path.parts):continue
  elif rel not in selected:continue
  safe_rel(rel)
  if mode not in ('100644','100755') or kind!='blob':fail('linked_source')
  data=subprocess.check_output(['git','-C',str(repo),'cat-file','blob',oid])
  if len(data)>MAX_TOTAL:fail('source_file_limit')
  target=dst/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
 if not (dst/'core/api/desktop.py').is_file():fail('core_missing')

def scan_payload(root,exclude_manifest=True):
 rows=[];seen=set();total=0
 for p in sorted(root.rglob('*'),key=lambda p:p.relative_to(root).as_posix()):
  if p.is_symlink() or getattr(p.lstat(),'st_file_attributes',0)&0x400:fail('payload_unsafe_link')
  if p.is_dir():continue
  rel=p.relative_to(root).as_posix();safe_rel(rel)
  if rel=='ASTRID_RELEASE.json' and exclude_manifest:continue
  if rel.casefold() in seen or len(rows)>=MAX_FILES:fail('payload_collision_or_limit')
  seen.add(rel.casefold());size=regular(p);total+=size
  if total>MAX_TOTAL:fail('payload_limit')
  rows.append({'path':rel,'size':size,'sha256':digest(p)})
 return rows

def write_manifest(root,version,inputs,source_commit):
 if not VERSION.fullmatch(version) or not re.fullmatch('[a-f0-9]{40}',source_commit):fail('invalid_release_identity')
 marker={'schema':'astrid-release-v1','version':version,'sourceCommit':source_commit,'platform':'windows-x64','signed':False,'nativeAcceptance':False,'inputHashes':inputs,'files':scan_payload(root)}
 (root/'ASTRID_RELEASE.json').write_text(json.dumps(marker,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n',encoding='utf8');return marker

def validate_payload(root,expected_manifest=None,installed=False):
 m=source_file(root,'ASTRID_RELEASE.json')
 if expected_manifest and (not HEX.fullmatch(expected_manifest) or digest(m)!=expected_manifest):fail('manifest_digest_mismatch')
 data=json.loads(m.read_text(encoding='utf8'))
 actual=scan_payload(root)
 if installed:
  # Inno creates these exact root uninstall records after unpacking. Never
  # exclude an arbitrary directory, modified payload file or path wildcard.
  uninstall={'unins000.dat','unins000.exe','unins000.msg'}
  if any(row['path'].casefold() in uninstall for row in data.get('files',[])):fail('unexpected_manifest_uninstaller')
  extra={row['path'].casefold() for row in actual}&uninstall
  if not {'unins000.dat','unins000.exe'}<=extra:fail('installed_uninstaller_missing')
  actual=[row for row in actual if row['path'].casefold() not in uninstall]
 if data.get('schema')!='astrid-release-v1' or data.get('platform')!='windows-x64' or data.get('files')!=actual:fail('payload_integrity_mismatch')
 if not VERSION.fullmatch(str(data.get('version',''))) or not all((root/p).is_file() for p in ('ASTRID.exe','runtime/python.exe','app/core/api/desktop.py')):fail('payload_layout_invalid')
 return data

def zip_payload(root,out):
 if out.exists():fail('output_exists')
 validate_payload(root)
 with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=True) as z:
  for row in scan_payload(root,False):
   info=zipfile.ZipInfo(row['path'],(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
   with (root/row['path']).open('rb') as src,z.open(info,'w',force_zip64=True) as dst:shutil.copyfileobj(src,dst,1024*1024)
 return digest(out)

def installer_script(root,version,output,manifest_sha):
 if not VERSION.fullmatch(version) or not HEX.fullmatch(manifest_sha):fail('invalid_version_or_manifest')
 release_id=version+'-'+manifest_sha[:12]
 # Separate AppIds and default versioned destinations protect old releases.
 # A user may select a different dedicated folder; never merge two releases or
 # silently clean an unrelated directory. Inno manages its own shortcut records.
 directory=str(root.resolve());output=str(output.resolve());
 if any(c in directory+output for c in ('"','\n','\r','{','}')):fail('invalid_installer_path')
 return f'''[Setup]
AppId=ASTRID-release-{release_id}-x64
AppName=ASTRID
AppVersion={version}
AppPublisher=ASTRID
DefaultDirName={{localappdata}}\\Programs\\ASTRID\\releases\\{release_id}
DefaultGroupName=ASTRID {release_id}
UsePreviousAppDir=yes
UsePreviousTasks=yes
UsePreviousGroup=no
DisableDirPage=no
AppendDefaultDirName=no
AllowRootDirectory=no
AlwaysShowDirOnReadyPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
RestartApplications=no
Uninstallable=yes
UninstallDisplayIcon={{app}}\\ASTRID.exe
OutputDir={output}
OutputBaseFilename=ASTRID-{version}-unsigned-setup
Compression=lzma2
SolidCompression=yes
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\\Russian.isl"
[CustomMessages]
english.DirNotEmpty=Choose a new or empty folder for this ASTRID release. Another installation or other files are already there.
russian.DirNotEmpty=Выберите новую или пустую папку для этой версии ASTRID. Здесь уже есть другая установка или другие файлы.
english.ReleaseAlreadyInstalled=This exact release is already installed in another folder. Uninstall that copy before moving it.
russian.ReleaseAlreadyInstalled=Эта версия уже установлена в другой папке. Перед переносом удалите ту установку.
[Tasks]
Name: "desktopicon"; Description: "{{cm:CreateDesktopIcon}}"; GroupDescription: "{{cm:AdditionalIcons}}"
[InstallDelete]
Type: files; Name: "{{userdesktop}}\\ASTRID {release_id}.lnk"; Tasks: not desktopicon; Check: SameReleaseAtDestination
[Files]
Source: "{directory}\\*"; DestDir: "{{app}}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{{userprograms}}\\ASTRID {release_id}"; Filename: "{{app}}\\ASTRID.exe"; WorkingDir: "{{app}}"; IconFilename: "{{app}}\\ASTRID.exe"; IconIndex: 0
Name: "{{userdesktop}}\\ASTRID {release_id}"; Filename: "{{app}}\\ASTRID.exe"; WorkingDir: "{{app}}"; IconFilename: "{{app}}\\ASTRID.exe"; IconIndex: 0; Tasks: desktopicon
[Code]
function IsSameReleaseDir(const Dir: String): Boolean;
var Marker: String;
begin
  Result := False;
  Marker := AddBackslash(Dir) + 'ASTRID_RELEASE.json';
  if FileExists(Marker) then
    try
      Result := CompareText(GetSHA256OfFile(Marker), '{manifest_sha}') = 0;
    except
      Result := False;
    end;
end;

function SameReleaseAtDestination: Boolean;
begin
  Result := IsSameReleaseDir(WizardDirValue());
end;

function DirectoryHasEntries(const Dir: String): Boolean;
var FindRec: TFindRec;
begin
  Result := False;
  if FindFirst(AddBackslash(Dir) + '*', FindRec) then
    try
      repeat
        if (FindRec.Name <> '.') and (FindRec.Name <> '..') then begin
          Result := True;
          Break;
        end;
      until not FindNext(FindRec);
    finally
      FindClose(FindRec);
    end;
end;

function DestinationError: String;
var Dir, Previous: String;
begin
  Result := '';
  Dir := WizardDirValue();
  Previous := GetPreviousData('InstalledReleaseDirectory', '');
  if (Previous <> '') and DirExists(Previous) and
      (CompareText(RemoveBackslashUnlessRoot(Dir), RemoveBackslashUnlessRoot(Previous)) <> 0) then begin
    Result := CustomMessage('ReleaseAlreadyInstalled');
    Exit;
  end;
  if DirectoryHasEntries(Dir) and not IsSameReleaseDir(Dir) then
    Result := CustomMessage('DirNotEmpty');
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var ErrorText: String;
begin
  Result := True;
  if (CurPageID = wpSelectDir) and not WizardSilent() then begin
    ErrorText := DestinationError();
    if ErrorText <> '' then begin
      MsgBox(ErrorText, mbError, MB_OK);
      Result := False;
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := DestinationError();
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'InstalledReleaseDirectory', WizardDirValue());
end;
'''

def stage(args):
 if os.name!='nt':fail('windows_builder_required')
 if not args.confirm_stage:fail('explicit_stage_confirmation_required')
 if sys.version_info[:2]!=(3,12):fail('builder_python_312_required')
 from importlib.metadata import version as installed_version
 if installed_version('pip')!='26.3' or installed_version('packaging')!='26.4':fail('reviewed_builder_dependency_versions_required')
 inp=args.inputs.resolve();config=json.loads((inp/'reviewed-inputs.json').read_text(encoding='utf8'))
 if set(config) not in ({'schema','version','sourceCommit','pythonVersion','python','exe','wheels'},{'schema','version','sourceCommit','pythonVersion','python','exe','wheels','notices'}) or config['schema']!='astrid-reviewed-release-inputs-v1':fail('invalid_input_manifest')
 version=config['version'];commit=config['sourceCommit'];python_version=config['pythonVersion'];
 if not isinstance(python_version,str) or not re.fullmatch(r'3\.12\.[0-9]+',python_version):fail('invalid_python_version')
 if not VERSION.fullmatch(version) or not re.fullmatch('[a-f0-9]{40}',commit):fail('invalid_release_identity')
 git=subprocess.run(['git','-C',str(ROOT),'rev-parse','HEAD'],check=True,capture_output=True,text=True).stdout.strip()
 if git!=commit:fail('source_commit_mismatch')
 if subprocess.run(['git','-C',str(ROOT),'status','--porcelain','--untracked-files=no'],check=True,capture_output=True,text=True).stdout.strip():fail('source_has_uncommitted_changes')
 target=args.output.resolve();
 if target.exists():fail('output_exists')
 pyzip=approved(inp,config['python'],'.zip');exe=approved(inp,config['exe'],'.exe');wheels=wheel_set(ROOT,inp,config['wheels'],python_version)
 with exe.open('rb') as f:
  if f.read(2)!=b'MZ':fail('native_exe_not_pe')
 target.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='astrid-release-',dir=target.parent) as tmp:
  draft=Path(tmp)/'payload';draft.mkdir();runtime=draft/'runtime';runtime.mkdir();app=draft/'app';app.mkdir()
  unpack_embedded(pyzip,runtime);copy_app(ROOT,app);shutil.copyfile(exe,draft/'ASTRID.exe')
  if 'notices' in config:shutil.copyfile(approved(inp,config['notices'],'.txt'),app/'THIRD-PARTY-NOTICES.txt')
  wh=Path(tmp)/'wheels';wh.mkdir();lines=[]
  for n,(p,v,_deps,h) in sorted(wheels.items()):shutil.copyfile(p,wh/p.name);lines.append(f'{n}=={v} --hash=sha256:{h}')
  lock=Path(tmp)/'vendor.lock';lock.write_text('\n'.join(lines)+'\n',encoding='utf8')
  vendor=runtime/'Lib'/'site-packages';vendor.mkdir(parents=True)
  env={k:v for k,v in os.environ.items() if not k.startswith(('PIP_','PYTHON','ASTRID_'))};env['PIP_CONFIG_FILE']=os.devnull;env['PYTHONDONTWRITEBYTECODE']='1'
  subprocess.run([sys.executable,'-I','-m','pip','install','--disable-pip-version-check','--no-index','--no-deps','--only-binary=:all:','--no-compile','--require-hashes','--find-links',str(wh),'--target',str(vendor),'-r',str(lock)],cwd=tmp,env=env,check=True,timeout=300)
  shutil.copyfile(lock,app/'release-vendor.lock')
  # The real embedded Windows Python must successfully load pinned dependencies and run core against a temporary new profile.
  init='import sys,sqlite3,docx,pptx,openpyxl,icalendar,fsrs,keyring;assert sys.version_info[:2]==(3,12);sqlite3.connect(\":memory:\").execute(\"create virtual table v using fts5(x)\")'
  init+=';assert sys.version.split()[0]=='+repr(python_version)
  subprocess.run([str(runtime/'python.exe'),'-B','-I','-c',init],cwd=app,env=env,check=True,timeout=60)
  smoke=Path(tmp)/'fixture-profile';e={**env,'ASTRID_DATA_DIR':str(smoke)};q=subprocess.run([str(runtime/'python.exe'),'-B','-I','-m','core.api.desktop'],input=b'{"action":"day","date":""}\n',cwd=app,env=e,capture_output=True,timeout=90,check=True)
  if not json.loads(q.stdout).get('date'):fail('embedded_core_smoke_failed')
  write_manifest(draft,version,{'python':config['python']['sha256'],'exe':config['exe']['sha256'],'wheels':{n:h for n,(_p,_v,_d,h) in sorted(wheels.items())},**({'notices':config['notices']['sha256']} if 'notices' in config else {})},commit);validate_payload(draft);draft.rename(target)
 print(json.dumps({'staged':True,'nativeDependenciesSmoke':True,'nativePackageAccepted':False,'manifestSha256':digest(target/'ASTRID_RELEASE.json')}))

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
 a=sub.add_parser('stage');a.add_argument('--inputs',required=True,type=Path);a.add_argument('--output',required=True,type=Path);a.add_argument('--confirm-stage',action='store_true')
 a=sub.add_parser('verify');a.add_argument('--payload',required=True,type=Path);a.add_argument('--manifest-sha256',required=True)
 a=sub.add_parser('verify-installed');a.add_argument('--payload',required=True,type=Path);a.add_argument('--manifest-sha256',required=True)
 a=sub.add_parser('zip');a.add_argument('--payload',required=True,type=Path);a.add_argument('--manifest-sha256',required=True);a.add_argument('--output',required=True,type=Path)
 a=sub.add_parser('installer');a.add_argument('--payload',required=True,type=Path);a.add_argument('--manifest-sha256',required=True);a.add_argument('--output',required=True,type=Path);a.add_argument('--compiler',required=True,type=Path);a.add_argument('--compiler-sha256',required=True);a.add_argument('--confirm-compile',action='store_true')
 args=p.parse_args(argv)
 try:
  if args.cmd=='stage':stage(args);return 0
  payload=args.payload.resolve();m=validate_payload(payload,args.manifest_sha256,installed=args.cmd=='verify-installed')
  if args.cmd in ('verify','verify-installed'):print(json.dumps({'verified':True,'files':len(m['files']),'nativeAcceptance':False}));return 0
  if args.cmd=='zip':print(json.dumps({'zipSha256':zip_payload(payload,args.output),'nativeAcceptance':False}));return 0
  if os.name!='nt' or not args.confirm_compile:fail('windows_compiler_and_explicit_confirmation_required')
  compiler=args.compiler.resolve();regular(compiler)
  if compiler.name.casefold()!='iscc.exe' or not HEX.fullmatch(args.compiler_sha256) or digest(compiler)!=args.compiler_sha256:fail('compiler_digest_mismatch')
  out=args.output.resolve();out.mkdir(parents=True,exist_ok=False);script=out/'ASTRID.iss';script.write_text(installer_script(payload,m['version'],out,args.manifest_sha256),encoding='utf-8-sig');subprocess.run([str(compiler),str(script)],check=True,timeout=600,cwd=out)
  exe=out/f"ASTRID-{m['version']}-unsigned-setup.exe";regular(exe);print(json.dumps({'installerSha256':digest(exe),'signed':False,'nativeAcceptance':False}));return 0
 except (Error,OSError,zipfile.BadZipFile,ValueError,TypeError,KeyError,subprocess.SubprocessError) as e:print('Release refused: '+str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
