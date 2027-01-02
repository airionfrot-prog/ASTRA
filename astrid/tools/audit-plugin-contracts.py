"""Offline-safe: reads pinned published package sources as data; never installs/executes them."""
import io,json,hashlib,tarfile,urllib.request,urllib.parse,concurrent.futures,re,base64,sys
PACKAGES={'dsh-browser-plugin':'0.7.0','dsh-workbench':'0.16.1','dsh-sidebar-notes':'0.1.1','@fylar/dsh-fylar-office-editor':'0.1.6','dsh-drawai':'0.6.0','dsh-speech-to-text-gigaam':'0.4.0','dsh-mobile-access':'1.1.11','dsh-gui-customization':'0.6.5','@having5548/dsh-backup':'0.5.1'}
def audit(item):
 n,v=item
 row={'package':n,'version':v};url='https://registry.npmjs.org/'+urllib.parse.quote(n,safe='')+'/'+v
 try:
  with urllib.request.urlopen(url,timeout=20) as r:m=json.load(r)
  url=m['dist']['tarball'];assert urllib.parse.urlparse(url).hostname=='registry.npmjs.org'
  with urllib.request.urlopen(url,timeout=50) as r:raw=r.read(85*1024*1024+1)
  if len(raw)>85*1024*1024:raise ValueError('artifact_size_limit')
  integrity=m['dist']['integrity'];alg,digest=integrity.split('-',1);assert base64.b64encode(hashlib.new(alg,raw).digest()).decode()==digest
  with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
   files={x.name.removeprefix('package/'):x for x in t if x.isfile()}
   manifest=json.load(t.extractfile(files['package.json']))
   main=manifest.get('main','index.js').removeprefix('./')
   if main not in files:main=next((k for k in files if re.search(r'(?:^|/)(?:index|main)\.[mc]?js$',k)),None)
   names=[k for k in files if re.search(r'\.[mc]?js$',k) and 'node_modules/' not in k and files[k].size<3_000_000][:150]
   if main and main not in names and files[main].size<8_000_000:names.insert(0,main)
   def snippets():
    for k in names:
     if 'vendor' in k or 'assets/' in k:continue
     value=t.extractfile(files[k]).read().decode('utf8','replace')
     for z in re.findall(r'\b(?:ctx|context)\.(?:[A-Za-z_$][\w$]*\.)?[A-Za-z_$][\w$]*(?=\s*\()',value):yield z
   row.update(status='verified_source',tarball=url,integrity=integrity,entry=main,reviewedJs=len(names),observedServices=sorted(set(snippets()))[:90],mainSha256=hashlib.sha256(t.extractfile(files[main]).read()).hexdigest() if main else None,dependencies=sorted(manifest.get('peerDependencies',{})))
 except Exception as e:row.update(status='not_verified',reason=type(e).__name__+': '+str(e)[:120])
 return row
with concurrent.futures.ThreadPoolExecutor(4) as exe:rows=list(exe.map(audit,PACKAGES.items()))
print(json.dumps({'method':'Published npm archive integrity verified, static evidence only; not a runtime test. No package code executed.','packages':rows},ensure_ascii=False,indent=2))
