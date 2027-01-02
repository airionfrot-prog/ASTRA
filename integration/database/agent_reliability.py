"""Small, dependency-free guards for ASTRID's local agent bridge.

A request receipt is committed BEFORE invoking a mutating tool. A replay with
the same call ID either returns the recorded response or a clearly unknown
status. It never issues the mutation twice. This protects the gap between a
committed local write and a disconnected model/tool client.
"""
import hashlib
import json
import time

CALENDAR_MUTATIONS = frozenset({
    'event_create','event_update','event_delete','task_create','task_update','task_delete','series_commit'
})
AGENT_MUTATIONS = frozenset({
    'create','update','delete','restore','memory_save','document_create','office_create',
    'document_replace','slide_write','cell_write','grade_add',
    *('calendar_'+action for action in CALENDAR_MUTATIONS if action!='series_commit')
})
MAX_RECEIPT_BYTES = 262144


class ReceiptError(ValueError):
    """Stable tool-facing code; contains no private content."""


def is_mutation(request):
    op, action = request.get('op'), request.get('action')
    return (
        op == 'sync'
        or op == 'calendar' and action in CALENDAR_MUTATIONS
        or op == 'agent' and (
            action in AGENT_MUTATIONS
            or action == 'folders' and isinstance(request.get('path'), list) and bool(request['path'])
            or action == 'widgets' and 'visible' in request
        )
    )


def needs_brief(request):
    """Read-only calls do not recompute the expensive local context summary."""
    return request.get('op') == 'brief' or is_mutation(request) or (request.get('op')=='runtime' and request.get('action')=='context.set')


def _digest(request):
    body = {k:v for k,v in request.items() if k != 'request_id'}
    raw = json.dumps(body,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False)
    return hashlib.sha256(raw.encode('utf8')).hexdigest()


def guarded_call(db, request, invoke):
    """Return (value,replayed); caller holds the profile's exclusive gate.

    The pending marker intentionally survives exceptions and process crashes.
    Some older actions commit their own transaction, so marking a failed call
    as safe to repeat would be incorrect. A *new* user-approved action can
    be issued after checking the actual state/revision.
    """
    # Native calendar creates already derive a stable UUID from request_id and
    # compare the saved values on replay. Preserve that existing form retry
    # contract (including correction after validation errors).
    if not is_mutation(request) or request.get('op') != 'agent':
        return invoke(),False
    rid = request.get('request_id')
    if rid is None:
        # Legacy local API callers may not supply a tool call ID. The DSH
        # model-facing registry supplies it and explicit retries must use it.
        return invoke(),False
    if not isinstance(rid,str) or not rid.strip() or len(rid)>256:
        raise ReceiptError('invalid')
    digest = _digest(request)
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS astrid_agent_receipts(
            request_id TEXT PRIMARY KEY, digest TEXT NOT NULL,
            response TEXT, created_at INTEGER NOT NULL
        )""")
        found = db.execute(
            'SELECT digest,response FROM astrid_agent_receipts WHERE request_id=?',(rid,)
        ).fetchone()
        if found is not None:
            if found[0] != digest:
                raise ReceiptError('request_conflict')
            if found[1] is None:
                raise ReceiptError('mutation_status_unknown')
            return json.loads(found[1]),True
        db.execute('INSERT INTO astrid_agent_receipts(request_id,digest,created_at) VALUES(?,?,?)',
                   (rid,digest,int(time.time())))
    value = invoke()
    response = json.dumps(value,ensure_ascii=True,separators=(',',':'),allow_nan=False)
    if len(response.encode('utf8')) <= MAX_RECEIPT_BYTES:
        with db:
            db.execute('UPDATE astrid_agent_receipts SET response=? WHERE request_id=? AND digest=?',
                       (response,rid,digest))
    # Oversized results are returned once but not duplicated in local storage.
    # Their durable marker prevents blind replay.
    return value,False


def candidate_rows(db, scope, state, browsing, rid=None):
    """Restrict the SQL cursor before decoding potentially large JSON payloads.

    Study is a logical projection of memory; browsing it also considers
    academic Workspace records. The caller still checks actual scope and
    metadata, preserving the existing ordering and pagination semantics.
    """
    streams = {
        'all': ('memory','organizer','study','workspace'),
        'memory': ('memory',),
        'organizer': ('organizer',),
        'study': ('memory','study','workspace') if browsing else ('memory','study'),
        'workspace': ('workspace',),
    }[scope]
    marks = ','.join('?' for _ in streams)
    sql = "SELECT stream,object_id,status,revision,payload FROM astrid_objects WHERE stream IN ("+marks+")"
    args = list(streams)
    sql += " AND coalesce(json_extract(payload,'$.private'),0)=0 AND coalesce(json_extract(payload,'$.excluded'),0)=0"
    from core.application.runtime_exclusion import criteria
    sql += ' AND '+criteria(db,'payload')
    if browsing and state != 'all':
        sql += " AND status=?"; args.append(state)
    if not browsing:
        sql += " AND object_id=?"; args.append(rid)
    return db.execute(sql+" ORDER BY modified DESC,oid DESC",args)
