"""Prepare manifest for exact Windows CI wheels, checking PyPI release digests.
Only public official PyPI wheel metadata; no user credentials or arbitrary URL.
This records reviewed transport + registry hashes, not publisher signatures.
"""
import argparse,email.parser,hashlib,json,re,urllib.request,zipfile
from pathlib import Path

def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def wheel_record(p):
 with zipfile.ZipFile(p) as z:
  info=[i for i in z.infolist() if i.filename.endswith('.dist-info/METADATA') and i.file_size<=512*1024]
  if len(info)!=1:raise ValueError('Wheel metadata unavailable')
  m=email.parser.BytesParser().parsebytes(z.read(info[0]));name=m.get('Name','');version=m.get('Version','')
 name=re.sub(r'[-_.]+','-',name).lower()
 if not re.fullmatch('[a-z0-9-]+',name) or not re.fullmatch('[0-9A-Za-z.+-]+',version):raise ValueError('Invalid wheel identity')
 url=f'https://pypi.org/pypi/{name}/{version}/json'
 request=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'ASTRID-release-verifier/1'})
 # Require official HTTPS metadata and the exact filename, not a result index
 # that can transparently redirect to an arbitrary host.
 with urllib.request.urlopen(request,timeout=30) as r:
  if r.geturl()!=url:raise ValueError('Unexpected PyPI metadata redirect')
  raw=r.read(8*1024*1024+1)
 if len(raw)>8*1024*1024:raise ValueError('PyPI metadata too large')
 data=json.loads(raw);v=sha(p);matches=[a for a in data['urls'] if a['filename']==p.name and a['packagetype']=='bdist_wheel' and a['digests']['sha256']==v and a.get('yanked') is False]
 if len(matches)!=1 or not matches[0]['url'].startswith('https://files.pythonhosted.org/'):raise ValueError('Wheel not verified: '+p.name)
 return v

def main():
 p=argparse.ArgumentParser();p.add_argument('--inputs',required=True,type=Path);p.add_argument('--commit');p.add_argument('--python-version',default='3.12.16');p.add_argument('--version',default='0.1.0-ci');p.add_argument('--builder-only',action='store_true');args=p.parse_args();d=args.inputs.resolve()
 if args.builder_only:
  files=sorted(d.glob('*.whl'));assert {x.name.split('-')[0] for x in files}=={'pip','packaging'} and len(files)==2;print(json.dumps({x.name:wheel_record(x) for x in files}));return
 if not args.commit or not re.fullmatch('[a-f0-9]{40}',args.commit):raise ValueError('Exact Git SHA required')
 py=d/f'python-{args.python_version}-embed-amd64.zip';exe=d/'astrid.exe';wheels=[{'file':x.relative_to(d).as_posix(),'sha256':wheel_record(x)} for x in sorted((d/'wheelhouse').glob('*.whl'))]
 if not wheels:raise ValueError('Empty wheelhouse')
 record={'schema':'astrid-reviewed-release-inputs-v1','version':args.version,'sourceCommit':args.commit,'pythonVersion':args.python_version,'python':{'file':py.name,'sha256':sha(py)},'exe':{'file':exe.name,'sha256':sha(exe)},'wheels':wheels}
 notice=d/'THIRD-PARTY-NOTICES.txt'
 if not notice.is_file():raise ValueError('Actual third-party notices required')
 record['notices']={'file':notice.name,'sha256':sha(notice)}
 (d/'reviewed-inputs.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf8')
 print(json.dumps({'wheelCount':len(wheels),'embeddedSHA256':record['python']['sha256'],'exeSHA256':record['exe']['sha256']}))
if __name__=='__main__':main()
