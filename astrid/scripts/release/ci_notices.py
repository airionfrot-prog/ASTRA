"""Collect actual installed npm/Rust/wheel license metadata and notices for test package.
Do not fetch outside links or copy source, binaries, secrets, or unknown paths.
"""
import argparse,email.parser,json,re,zipfile
from pathlib import Path
MAX=16*1024*1024
NAMES=re.compile(r'(?i)^(?:licen[cs]e|copying|notice|copyright|third[-_ ]party)(?:[._ -].*)?$')

def text_file(p):
 if not p.is_file() or p.is_symlink() or p.stat().st_size>256*1024:return None
 try:return p.read_text(encoding='utf-8-sig')
 except UnicodeError:return None

def files(root,explicit=None):
 x=[]
 for p in sorted(root.iterdir(),key=lambda x:x.name.casefold()):
  if NAMES.fullmatch(p.name):
   t=text_file(p)
   if t:x.append((p.name,t))
 if explicit:
  p=(root/explicit).resolve()
  if p.is_relative_to(root.resolve()) and not any(p.name==n for n,_ in x):
   t=text_file(p)
   if t:x.append((p.name,t))
 return x

def main():
 p=argparse.ArgumentParser();p.add_argument('--desktop',type=Path,required=True);p.add_argument('--cargo-metadata',type=Path,required=True);p.add_argument('--wheelhouse',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();rows=[]
 lock=json.loads((a.desktop/'package-lock.json').read_text(encoding='utf8'))
 for path,item in sorted(lock['packages'].items()):
  if not path or not path.startswith('node_modules/') or item.get('dev') or item.get('devOptional'):continue
  folder=a.desktop/path;manifest=folder/'package.json'
  if not manifest.is_file():continue # not applicable optional platform package
  d=json.loads(manifest.read_text(encoding='utf8'));lic=d.get('license',item.get('license','not declared'));lic=lic if isinstance(lic,str) else json.dumps(lic,sort_keys=True)
  rows.append(('npm',d.get('name',path.rsplit('/',1)[-1]),d.get('version','?'),lic,files(folder)))
 for d in json.loads(a.cargo_metadata.read_text(encoding='utf-8-sig'))['packages']:
  if not d.get('source'):continue # project code, not third party
  folder=Path(d['manifest_path']).parent;rows.append(('Rust',d['name'],d['version'],d.get('license') or 'see license file',files(folder,d.get('license_file'))))
 for w in sorted(a.wheelhouse.glob('*.whl')):
  with zipfile.ZipFile(w) as z:
   m=email.parser.BytesParser().parsebytes(z.read(next(n for n in z.namelist() if n.endswith('.dist-info/METADATA'))));texts=[]
   for i in z.infolist():
    n=Path(i.filename).name
    if i.file_size<=256*1024 and (NAMES.fullmatch(n) or '.dist-info/licenses/' in i.filename):
     try:texts.append((n,z.read(i).decode('utf-8-sig')))
     except UnicodeError:pass
   rows.append(('Python',m.get('Name','unknown'),m.get('Version','?'),m.get('License-Expression') or m.get('License') or 'see wheel license metadata',texts))
 # Existing Apache attribution is also embedded in the native frontend bundle;
 # include a plain text copy for review without launching the app.
 gen=a.desktop/'public/astrid-office-docs';notes=[]
 for n in ('GENOFFICE-LICENSE.txt','THIRD-PARTY-NOTICES.txt'):
  t=text_file(gen/n)
  if not t:raise ValueError('Missing original GenOffice notice: '+n)
  notes.append((n,t))
 rows.append(('Browser renderer','GenOffice Docs extracted Apache assets','pinned source hash','Apache-2.0 plus preserved notices',notes))
 out=['ASTRID test build — actual installed third-party dependency notices','No ONLYOFFICE server binary, GenOffice EE, model weights, or developer credentials are bundled.','CPython PSF license is in embedded runtime LICENSE.txt. Package licenses and notices below do not certify legal/publisher identity.']
 for ecosystem,name,version,lic,texts in sorted(rows,key=lambda x:(x[0],x[1].lower(),x[2])):
  out.append(f'\n=== {ecosystem}: {name} {version} | {lic[:2000]} ===')
  for n,t in texts:out.append(f'\n--- {n} ---\n{t}')
 result='\n'.join(out).encode();
 if len(result)>MAX:raise ValueError('Third-party notice size limit')
 a.output.write_bytes(result);print(f'Actual dependency records: {len(rows)}, notice bytes: {len(result)}')
if __name__=='__main__':main()
