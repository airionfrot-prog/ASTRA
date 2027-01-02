"""Public tool descriptions: JSON schemas for materialized requests and structured results."""
import subprocess,shutil,time
from core.application.runtime_entities import stop
from core.application.office_author import FONTS, PALETTES
from core.application.runtime_evidence import MAX_CITATIONS
S={'type':'string'};O={'type':'object'};L={'type':'array'};B={'type':'boolean'};N={'type':'integer'};Q={'type':'number'}
OFFICE_SPEC={'type':'object','required':['format','title'],'additionalProperties':False,'properties':{
 'format':{'type':'string','enum':['docx','pptx','xlsx']},'title':S,'font':{'type':'string','enum':sorted(FONTS),'default':'Times New Roman'},'palette':{'type':'string','enum':sorted(PALETTES),'default':'mono'},'header':S,'footer':S,
 'sections':{'type':'array','description':'DOCX sections: title and blocks (paragraph, table, fraction, chart)'},'slides':{'type':'array','description':'PPTX slides: title, subtitle, notes and objects (text, shape, table, chart)'},'sheets':{'type':'array','description':'XLSX sheets: name, rectangular rows (string or number, empty cell as empty string, not null; formula cell as {formula: "=SUM(A2:A3)"}), bounded formulas/tables/charts'}
}}
SPECIAL={'spec':OFFICE_SPEC,'sourceIds':L,'citations':L,'speed':N,'private':B,'moduleId':N,'page':{'type':'integer','minimum':1},'revision':N,'allDay':B,'pages':L,'materials':L,'widthMm':Q,'heightMm':Q,'approvedIntent':O,'courseId':{'type':['integer','string']},'limit':N,'offset':N,'digest':{'type':'string','description':'Exact SHA-256 of selected saved file revision'},'changes':{'type':'array','minItems':1,'maxItems':32,'items':{'type':'object','required':['type'],'properties':{'type':{'type':'string','enum':['docx.run.set','docx.table.cell.set','docx.paragraph.add','docx.table.add','xlsx.cell.set','xlsx.chart.add','pptx.run.set','pptx.table.cell.set','pptx.slide.add']}}},'description':'1–32 format-specific operations. Each operation object uses a type field (not op). DOCX: docx.run.set(paragraph,run,expected,text), docx.table.cell.set(table,row,column,expected,text), docx.paragraph.add(text,style), docx.table.add(rows). XLSX: xlsx.cell.set(sheet,cell,expected,value OR formula), xlsx.chart.add(sheet,title,kind,categoryColumn,valueColumns,endRow,anchor). PPTX: pptx.run.set(slide,shape,paragraph,run,expected,text), pptx.table.cell.set(slide,shape,row,column,expected,text), pptx.slide.add(title,text,rows). Indices are zero-based; worksheet addresses A1.'}}
OPTS={'office.inspect':['offset','limit'],'office.author':['citations'],'source.extract':['page','limit'],'speech.synthesize':['language','speed'],'course.download':['subjectId','private'],'memory.search':['subjectId','projectId','personId','kind','from','to','limit','offset'],'calendar.create_event':['description','location','allDay'],'plotter.prepare_job':['widthMm','heightMm'],'telegram.send':['approvedIntent'],'photo.ocr':['lang']}
RESULT={'office.inspect':{'artifactId':S,'revision':N,'digest':S,'format':S,'items':L,'counts':O,'readOnly':B},'office.edit':{'artifactId':S,'revision':N,'digest':S,'size':N,'private':B,'ownerOnly':B,'appliedChanges':N},'office.author':{'artifactId':S,'revision':N,'digest':S,'size':N,'private':B,'ownerOnly':B},'source.extract':{'items':L,'mode':S},'source.verify':{'items':L,'allVerified':B},'source.compose':{'ready':B,'sections':L},'attention.review':{'items':L,'date':S,'timezone':S,'truncated':B},'speech.synthesize':{'artifactId':S,'sourceId':S,'durationMs':N,'synthetic':B},
 'memory.search':{'items':L,'mode':S},'study.get_subject':{'entity':O},'study.find_topic':{'items':L},
 'pdf.open_page':{'target':O,'openInClient':B},'workspace.open_file':{'target':O,'openInClient':B},
 'recording.get_transcript':{'recording':O,'items':L},'note.extract':{'sourceId':S,'paragraphs':L},
 'telegram.prepare_send':{'sent':B,'recipient':O,'file':O},'telegram.send':{'sent':B,'messageId':N},
 'plotter.prepare_job':{'pages':N,'points':N,'sent':B},'course.import':{'course':S,'drafts':L,'submitted':B},
 'course.download':{'id':S,'digest':S,'revision':N,'submitted':B},'course.my_grades':{'courseId':N,'items':L,'readOnly':B},'course.sync':{'courseId':N,'items':L,'readOnly':B},'system.health':{'schema':N,'disk':O},'photo.ocr':{'text':S,'revision':N},'recording.transcribe':{'segments':L,'durationMs':N},
 'calendar.find_events':{'events':L},'organizer.tomorrow':{'events':L},'calendar.create_event':{'id':S,'revision':N},
}
def schema(tool,required):
 inputs={n:SPECIAL.get(n,S) for n in required+OPTS.get(tool,[])}
 if tool=='office.author':inputs['citations']={'type':'array','minItems':1,'maxItems':MAX_CITATIONS,'description':'Verified source citation objects; omit this optional field when no citations are requested.'}
 out=RESULT.get(tool,{})
 return {'type':'object','required':required,'properties':inputs,'additionalProperties':False}, {'type':'object','properties':out,'required':list(out),'additionalProperties':True}
def validate(tool,required,a,allow_refs=False):
 ins,_=schema(tool,required)
 if set(a)-set(ins['properties']):stop('unexpected_argument')
 for k,v in a.items():
  if allow_refs and isinstance(v,dict) and set(v)=={'$step','path'}:continue
  t=ins['properties'][k]['type'];ts=t if isinstance(t,list) else [t]
  if not any({'string':isinstance(v,str),'integer':type(v)is int,'number':type(v) in (int,float),'object':isinstance(v,dict),'array':isinstance(v,list),'boolean':type(v) is bool}.get(x,False) for x in ts):stop('invalid_argument_type')
def telemetry():
 # Trusted OS-discovered utility only; no shell, user args or network. A host
 # without NVML is 'unknown', never a guessed VRAM reading.
 now=time.monotonic()
 if CACHE[0] and now-CACHE[0]<10:return CACHE[1]
 exe=shutil.which('nvidia-smi');data=None
 if exe:
  try:
   p=subprocess.run([exe,'--query-gpu=index,name,memory.total,memory.free,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,timeout=2,check=True)
   rows=[]
   for line in p.stdout.decode(errors='replace').splitlines()[:8]:
    ix,name,total,free,util=[w.strip() for w in line.split(',')];rows.append({'index':int(ix),'name':name[:120],'totalMiB':int(total),'freeMiB':int(free),'utilization':int(util)})
   if rows:data={'source':'nvidia-smi','devices':rows}
  except (OSError,ValueError,subprocess.SubprocessError):pass
 CACHE[:]=[now,data];return data
CACHE=[None,None]
