"""Provider-supplied token counts. Cost is a user-configured estimate, never a bill."""
import json,re,math
from core.application.runtime_entities import stop,txt,obj,integer,enc,now
PRICE={'inputPerMillion','outputPerMillion','cacheReadPerMillion','cacheWritePerMillion'}
TOKENS=('inputTokens','outputTokens','totalTokens','cacheReadTokens','cacheWriteTokens','reasoningTokens')
def prices(db):
    r=db.execute("SELECT v FROM rt_state WHERE k='model:prices'").fetchone()
    return {'items':json.loads(r[0]) if r else []}
def configure(db,q):
    rows=q.get('items')
    if not isinstance(rows,list) or len(rows)>100:stop('invalid_prices')
    out=[];seen=set()
    for x in rows:
        x=obj(x,1600)
        if set(x)-{'provider','model','currency'}-PRICE:stop('invalid_prices')
        row={k:txt(x.get(k),180,True) for k in ('provider','model','currency')}
        if not re.fullmatch('[A-Z]{3}',row['currency']) or (row['provider'],row['model']) in seen:stop('invalid_prices')
        seen.add((row['provider'],row['model']))
        for k in PRICE:
            if k not in x and k not in ('inputPerMillion','outputPerMillion'):continue
            val=x.get(k)
            if type(val) not in (int,float) or not math.isfinite(val) or not 0<=val<=1000000:stop('invalid_prices')
            row[k]=val
        out.append(row)
    db.execute("INSERT INTO rt_state VALUES('model:prices',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",(enc(out),))
    return {'items':out}
def record(db,q):
    purpose=q.get('purpose')
    if purpose not in ('routed-text','lecture'):stop('invalid_purpose')
    provider=txt(q.get('provider'),180,True);model=txt(q.get('model'),180,True)
    jid=txt(q.get('callId'),100,True);key='model:usage:'+jid
    previous=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
    if previous:return json.loads(previous[0])
    raw=q.get('usage');usage=None
    if isinstance(raw,dict) and set(raw)<={*TOKENS} and all(type(v) is int and 0<=v<=1000000000 for v in raw.values()) and all(k in raw for k in ('inputTokens','outputTokens')):
        usage={k:raw[k] for k in TOKENS if k in raw}
        if 'totalTokens' in usage and usage['totalTokens']!=sum(usage.get(k,0) for k in ('inputTokens','outputTokens','cacheReadTokens','cacheWriteTokens')):usage.pop('totalTokens')
    estimate=None;currency=None
    price=next((x for x in prices(db)['items'] if (x['provider'],x['model'])==(provider,model)),None)
    if usage and price:
        cache=[('cacheReadTokens','cacheReadPerMillion'),('cacheWriteTokens','cacheWritePerMillion')]
        # DSH TokenUsage *already separates* uncached input from cache reads/writes.
        counts=[usage.get(k,0) for k,_ in cache]
        # Unknown cache pricing or a missing provider cache breakdown for a
        # differently priced stream cannot yield a meaningful cost estimate.
        valid=all((not usage.get(k) or p in price) and (p not in price or k in usage or price[p]==price['inputPerMillion']) for k,p in cache)
        if valid:
            estimate=round((usage['inputTokens']*price['inputPerMillion']+usage['outputTokens']*price['outputPerMillion']+sum(usage.get(k,0)*price.get(p,0) for k,p in cache))/1000000,8)
            currency=price['currency']
    row={'provider':provider,'model':model,'purpose':purpose,'at':now(),'usage':usage,'estimatedCost':estimate,'currency':currency}
    db.execute('INSERT INTO rt_state VALUES(?,?)',(key,enc(row)));return row
def reports(db,q):
    limit=integer(q.get('limit',50),1,100);offset=integer(q.get('offset',0),0,10000000)
    rows=db.execute("SELECT v FROM rt_state WHERE k LIKE 'model:usage:%' ORDER BY json_extract(v,'$.at') DESC,k LIMIT ? OFFSET ?",(limit+1,offset)).fetchall()
    return {'items':[json.loads(r[0]) for r in rows[:limit]],'nextOffset':offset+limit if len(rows)>limit else None}
