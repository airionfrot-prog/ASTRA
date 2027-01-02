"""Objective rational-polynomial comparison and explicit rubric evidence.
No eval/sympify/exec; bounded symbolic operations. Non-equivalent or unknown
domain never becomes a success. Source citations verified at the current revision."""
from __future__ import annotations
from fractions import Fraction
import re,unicodedata
from core.application.runtime_entities import stop,native
MAX_TERMS=128;MAX_DEGREE=14;MAX_BITS=512
class Unsupported(ValueError):pass
def norm(s):
    if not isinstance(s,str) or len(s)>4000:raise Unsupported('text_limit')
    return unicodedata.normalize('NFKC',s).replace('−','-').replace('·','*').replace('×','*')
def compact(s):return re.sub(r'\s+','',norm(s))
def bound(coefs):
    coefs={m:c for m,c in coefs.items() if c}
    if len(coefs)>MAX_TERMS or any(sum(m)>MAX_DEGREE or c.numerator.bit_length()>MAX_BITS or c.denominator.bit_length()>MAX_BITS for m,c in coefs.items()):raise Unsupported('symbolic_limit')
    return coefs
def add(a,b,sgn=1):
    out=dict(a)
    for m,c in b.items():out[m]=out.get(m,Fraction(0))+sgn*c
    return bound(out)
def mul(a,b):
    if len(a)*len(b)>MAX_TERMS*8:raise Unsupported('symbolic_limit')
    out={}
    for m,c in a.items():
        for n,d in b.items():
            k=tuple(x+y for x,y in zip(m,n));out[k]=out.get(k,Fraction(0))+c*d
    return bound(out)
def scale(a,n):return bound({m:c*n for m,c in a.items()})
TOKEN=re.compile(r"\s*(?:(\d{1,12}(?:\.\d{1,12})?)|([A-Za-zΑ-Ωα-ωА-Яа-яЁё][A-Za-zΑ-Ωα-ωА-Яа-яЁё0-9_]{0,20})|([+\-*/^()]))")
class Parser:
    def __init__(self,s,vars):
        raw=norm(s).strip()
        if len(raw)>250 or not raw:raise Unsupported('expression_limit')
        if not isinstance(vars,list) or not 1<=len(vars)<=8 or len(set(vars))!=len(vars) or any(not re.fullmatch(r"[A-Za-zΑ-Ωα-ωА-Яа-яЁё][A-Za-zΑ-Ωα-ωА-Яа-яЁё0-9_]{0,20}",v) for v in vars):raise Unsupported('variables_invalid')
        self.vars=vars;self.tokens=[];pos=0
        while pos<len(raw):
            m=TOKEN.match(raw,pos)
            if not m:raise Unsupported('unsupported_symbol')
            self.tokens.append(next(x for x in m.groups() if x is not None));pos=m.end()
        if len(self.tokens)>100:raise Unsupported('expression_limit')
        self.i=0;self.z=(0,)*len(vars);self.one={self.z:Fraction(1)};self.domain=[]
    def peek(self):return self.tokens[self.i] if self.i<len(self.tokens) else ''
    def eat(self,t):
        if self.peek()==t:self.i+=1;return True
        return False
    def pop(self):
        v=self.peek()
        if not v:raise Unsupported('unexpected_end')
        self.i+=1;return v
    def expr(self):
        a,b=self.term()
        while self.peek() in ('+','-'):
            op=self.pop();c,d=self.term();a,b=add(mul(a,d),mul(c,b),1 if op=='+' else -1),mul(b,d)
        return a,b
    def term(self):
        a,b=self.unary()
        while self.peek() in ('*','/'):
            op=self.pop();c,d=self.unary()
            if op=='*':a,b=mul(a,c),mul(b,d)
            else:
                if not c:raise Unsupported('division_by_zero')
                self.domain.append(c);a,b=mul(a,d),mul(b,c)
        return a,b
    def unary(self):
        if self.eat('+'):return self.unary()
        if self.eat('-'):
            a,b=self.unary();return scale(a,-1),b
        return self.power()
    def power(self):
        a,b=self.atom()
        if self.eat('^'):
            sign=-1 if self.eat('-') else 1
            q=self.pop()
            if not re.fullmatch(r'\d{1,2}',q) or int(q)>8:raise Unsupported('integer_power_limit')
            n=int(q)
            if sign<0:
                if not a:raise Unsupported('division_by_zero')
                self.domain.append(a);a,b=b,a
            elif n==0:
                if not a:raise Unsupported('zero_power_undefined')
                self.domain.append(a)
            x,y=self.one,self.one
            for _ in range(n):x,y=mul(x,a),mul(y,b)
            a,b=x,y
        return a,b
    def atom(self):
        if self.eat('('):
            a=self.expr()
            if not self.eat(')'):raise Unsupported('missing_parenthesis')
            return a
        t=self.pop()
        if re.fullmatch(r'\d{1,12}(?:\.\d{1,12})?',t):return bound({self.z:Fraction(t)}),self.one
        if t not in self.vars:raise Unsupported('unknown_variable_or_function')
        m=list(self.z);m[self.vars.index(t)]=1
        return {tuple(m):Fraction(1)},self.one
    def parse(self):
        a,b=self.expr()
        if self.peek() or not b:raise Unsupported('unsupported_expression')
        # Preserve every explicitly excluded denominator, including canceled
        # factors. Ignore only nonzero constant denominators.
        def monic(p):
            first=p[min(p)];return tuple(sorted(scale(p,1/first).items()))
        domain={monic(q) for q in self.domain if q and set(q)!={self.z}}
        return a,b,domain
def compare(reference,answer,variables,expected_unit='',unit=''):
    try:
        if compact(expected_unit)!=compact(unit):return {'status':'different','reason':'unit_mismatch'}
        x,y,xd=Parser(reference,variables).parse();a,b,ad=Parser(answer,variables).parse()
        if mul(x,b)!=mul(a,y):return {'status':'different','reason':'exact_rational_difference'}
        if xd!=ad:return {'status':'inconclusive','reason':'common_domain_only'}
        return {'status':'equivalent','reason':'exact_rational_and_explicit_denominators'}
    except (Unsupported,ValueError,TypeError,OverflowError,RecursionError) as e:
        return {'status':'inconclusive','reason':str(e)[:100]}
def check_citation(db,c,phrase):
    try:
        from core.application.runtime_evidence import verify_one
    except ImportError:stop('verified_evidence_adapter_unavailable')
    if not isinstance(c,dict):stop('assessment_citation_required')
    result=verify_one(db,c)
    if result.get('status')!='verified':stop('assessment_source_'+result.get('status','unavailable'))
    try:
        if not compact(phrase) or compact(phrase) not in compact(c.get('quote','')):stop('assessment_reference_not_in_quote')
    except Unsupported:stop('assessment_reference_invalid')
    return result
def validate(db,s):
    if not isinstance(s,dict):stop('assessment_spec_invalid')
    mode=s.get('mode')
    if mode=='formula':
        if set(s)-{'mode','reference','variables','unit','condition','citation'}:stop('assessment_spec_invalid')
        ref=s.get('reference');vs=s.get('variables');unit=s.get('unit','');condition=s.get('condition','')
        check_citation(db,s.get('citation'),ref)
        if unit:check_citation(db,s['citation'],unit)
        if condition:check_citation(db,s['citation'],condition)
        result=compare(ref,ref,vs,unit,unit)
        if result['status']!='equivalent':stop('assessment_reference_unsupported')
        return {'valid':True,'mode':mode,'interpretationVerified':False}
    if mode=='rubric':
        if set(s)-{'mode','criteria'}:stop('assessment_spec_invalid')
        cs=s.get('criteria')
        if not isinstance(cs,list) or not 1<=len(cs)<=12:stop('assessment_criteria_invalid')
        for q in cs:
            if not isinstance(q,dict) or set(q)!={'phrase','citation','points'} or type(q['points'])!=int or not 1<=q['points']<=20 or not isinstance(q['phrase'],str) or not 2<=len(q['phrase'])<=350:stop('assessment_criteria_invalid')
            check_citation(db,q['citation'],q['phrase'])
        if len({compact(q['phrase']).casefold() for q in cs})!=len(cs):stop('assessment_duplicate_criteria')
        return {'valid':True,'mode':mode,'interpretationVerified':False}
    if mode=='cloze':
        if set(s)!={'mode','reference','citation'} or not isinstance(s.get('reference'),str) or not 1<=len(s['reference'])<=350:stop('assessment_spec_invalid')
        check_citation(db,s['citation'],s['reference'])
        if s['reference'] not in s['citation']['quote']:stop('assessment_reference_not_in_quote')
        return {'valid':True,'mode':mode,'interpretationVerified':False}
    if mode=='choice':
        if set(s)!={'mode','options','correct','citation'}:stop('assessment_spec_invalid')
        values=s['options'];correct=s['correct']
        if not isinstance(values,list) or not 2<=len(values)<=8 or any(not isinstance(v,str) or not 1<=len(v)<=350 for v in values) or len({strict(v) for v in values})!=len(values) or type(correct)!=int or not 0<=correct<len(values):stop('assessment_spec_invalid')
        check_citation(db,s['citation'],values[correct])
        if values[correct] not in s['citation']['quote']:stop('assessment_reference_not_in_quote')
        return {'valid':True,'mode':mode,'interpretationVerified':False,'distractorsOwnerAuthored':True}
    if mode=='matching':
        if set(s)!={'mode','pairs'} or not isinstance(s['pairs'],list) or not 2<=len(s['pairs'])<=8:stop('assessment_spec_invalid')
        for pair in s['pairs']:
            if not isinstance(pair,dict) or set(pair)!={'left','right','citation'} or any(not isinstance(pair.get(k),str) or not 1<=len(pair[k])<=350 for k in ('left','right')):stop('assessment_spec_invalid')
            for k in ('left','right'):
                check_citation(db,pair['citation'],pair[k])
                if pair[k] not in pair['citation']['quote']:stop('assessment_reference_not_in_quote')
        if any(len({strict(p[k]) for p in s['pairs']})!=len(s['pairs']) for k in ('left','right')):stop('assessment_duplicate_criteria')
        return {'valid':True,'mode':mode,'interpretationVerified':False,'pairsOwnerReviewed':True}
    stop('assessment_mode_invalid')
def strict(s):
    if not isinstance(s,str) or len(s)>4000:raise Unsupported('text_limit')
    return ' '.join(unicodedata.normalize('NFC',s).casefold().split())

def exact_result(s,answer):
    if s['mode']=='cloze':
        ok=strict(s['reference'])==strict(answer)
        return {'status':'equivalent' if ok else 'different','reason':'literal_normalized_reference','semanticAccuracyVerified':False}
    if s['mode']=='choice':
        if answer not in [str(i) for i in range(len(s['options']))]:stop('assessment_answer_invalid')
        ok=int(answer)==s['correct']
        return {'status':'equivalent' if ok else 'different','reason':'owner_reviewed_choice','semanticAccuracyVerified':False}
    import json
    try:a=json.loads(answer)
    except ValueError:stop('assessment_answer_invalid')
    if not isinstance(a,list) or len(a)!=len(s['pairs']) or any(not isinstance(v,str) or not v for v in a):stop('assessment_answer_invalid')
    correct=[strict(v)==strict(x['right']) for v,x in zip(a,s['pairs'])]
    return {'status':'equivalent' if all(correct) else 'different','reason':'owner_reviewed_matching','items':correct,'points':sum(correct),'maximum':len(correct),'semanticAccuracyVerified':False}
def coverage(text,criteria):
    text=norm(text)
    # exact contiguous normalized phrase only, no semantic grade claims.
    flat=' '.join(text.split());results=[]
    for i,c in enumerate(criteria):
        phrase=' '.join(norm(c['phrase']).split());match=re.search(re.escape(phrase),flat,re.IGNORECASE)
        results.append({'index':i,'points':c['points'],'status':'phrase_present' if match else 'not_found','evidence':match.group() if match else None})
    return {'items':results,'phrasePoints':sum(q['points'] for q in results if q['status']=='phrase_present'),'maximum':sum(q['points'] for q in criteria),'requiresHumanReview':True,'semanticAccuracyVerified':False}
def handle(db,folder,q):
    a=q.get('action')
    if a=='validate':
        if set(q)-{'op','action','spec'}:stop('assessment_spec_invalid')
        return validate(db,q.get('spec'))
    if a not in ('evaluate','save_review'):stop('unknown_action')
    question=native(db,q.get('questionId'),True)
    if not question or question['kind']!='Question' or question['revision']!=q.get('revision'):stop('assessment_question_changed')
    s=question['meta'].get('assessment');validate(db,s)
    answer=q.get('answer')
    if not isinstance(answer,str) or not answer.strip() or len(answer)>4000:stop('assessment_answer_invalid')
    if s['mode'] in ('cloze','choice','matching'):
        result=exact_result(s,answer)
    elif s['mode']=='formula':
        result=compare(s['reference'],answer,s['variables'],s.get('unit',''),q.get('unit',''))
    else:
        try:result=coverage(answer,s['criteria'])
        except Unsupported:stop('assessment_answer_invalid')
    if a=='evaluate':return {**result,'sourceVerified':True,'officialGrade':False}
    if q.get('confirm')!='save-local-reviewed-assessment':stop('confirmation_required')
    if s['mode'] in ('formula','cloze','choice','matching'):
        if result['status']=='inconclusive':stop('manual_review_required')
        ok=result['status']=='equivalent';quality='known' if ok else 'again';meta={'assessmentResult':result}
    else:
        marks=q.get('reviewed')
        if not isinstance(marks,list) or len(marks)!=len(s['criteria']) or any(type(v)!=bool for v in marks):stop('assessment_human_review_required')
        points=sum(c['points'] for c,m in zip(s['criteria'],marks) if m);maximum=result['maximum'];quality='known' if points==maximum else 'again';meta={'selfReviewedRubric':marks,'selfReviewedPoints':points,'maximum':maximum,'phraseCoverage':result}
    from datetime import datetime,timedelta,timezone
    from core.application.runtime import handle as runtime
    try:
        at=datetime.fromisoformat(q.get('at','').replace('Z','+00:00'))
        if at.tzinfo is None or abs((datetime.now(timezone.utc)-at).total_seconds())>86400:raise ValueError
    except (ValueError,TypeError,AttributeError):stop('assessment_review_time_invalid')
    meta.update(subjectId=question['meta'].get('subjectId'),sourceId=question['id'],evidenceSourceIds=list(dict.fromkeys([s['citation']['sourceId']] if s['mode'] in ('formula','cloze','choice') else [c['citation']['sourceId'] for c in (s['pairs'] if s['mode']=='matching' else s['criteria'])])),questionId=question['id'],questionRevision=question['revision'],quality=quality,mode=s['mode'],interval=3 if quality=='known' else 1,due=(at+timedelta(days=3 if quality=='known' else 1)).isoformat(),sourceVerified=True,officialGrade=False)
    return runtime(db,folder,{'op':'runtime','action':'entity.save','requestId':q.get('requestId'),'entity':{'kind':'Review','title':'Проверяемое упражнение: '+question['title'][:230],'body':answer,'private':question['private'],'meta':meta}})
