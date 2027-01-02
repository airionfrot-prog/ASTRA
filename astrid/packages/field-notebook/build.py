"""Rebuild checked-in, installable DSH client from the same sources as Desktop."""
from pathlib import Path
import re, json, base64
root=Path(__file__).resolve().parents[3]
here=Path(__file__).resolve().parent
dest=root/'harness-plugins/dsh-astrid/lib/client.js'
s=dest.read_text()
a=s.find('/* ASTRID_FIELD_START */')
if a>=0:s=s[:a]+s[s.index('/* ASTRID_FIELD_END */',a)+len('/* ASTRID_FIELD_END */'):]
a=s.find('/* ASTRID_FIELD_HOST_START */')
if a>=0:s=s[:a]+s[s.index('/* ASTRID_FIELD_HOST_END */',a)+len('/* ASTRID_FIELD_HOST_END */'):]
anchor="function startAstrid(ctx){"
assert anchor in s
s=s.replace(anchor,'/* ASTRID_FIELD_HOST_START */'+(here/'dsh.js').read_text()+'/* ASTRID_FIELD_HOST_END */'+anchor,1)
if "['astrid-field','Полевой журнал'" not in s:s=s.replace("['astrid-overview','Обзор',names.overview[1]],","['astrid-overview','Обзор',names.overview[1]],\n ['astrid-field','Полевой журнал','M4 5h16v14H4zM7 9h10M7 13h7'],")
s='/* ASTRID_FIELD_START */'+'\n'.join((here/f).read_text() for f in ('data.js','theme.js','editor-drafts.js','ui.js','objects.js','tools.js','sync.js','operations.js','transfers.js','learn.js','developer.js','sessions.js','policy.js','live.js','exports.js','integrations.js','exercises.js','planner.js','maintenance.js','vendor/fflate-sync.js','office.js','word-notes.js','presence.js','planning-cycle.js','grade-rules.js','transcript-outline.js','profile-controls.js','vendor/isolated-engine.js','script-sandbox.js','owner-console.js','telegram-personal.js','voice-session.js','keychain-rules.js','rrule-panel.js','orbit-deck.js','office-author.js','scoped-browser.js','build-sandbox.js','verified-assessment.js','window-context.js','setup-panel.js','handoff.js','restore-panel.js','plotter-preview.js','office-visual.js','office-native.js','office-embedded.js','office-web.js','office-agent.js','workspace-tabs.js','review-center.js','vision-owner.js','study-auto.js','study-verified-practice.js','orbit-selected.js'))+'/* ASTRID_FIELD_END */'+s
# Keep exactly the supplied mascot assets in the native client; update a single declaration idempotently.
assets={p.stem[11:]: 'data:image/svg+xml;base64,'+base64.b64encode(p.read_bytes()).decode('ascii') for p in (dest.parent/'mascot').glob('pixel-mini-*.svg')}
s=re.sub(r'const pixelMini=\{[^\n]*?\};',lambda _:'const pixelMini='+json.dumps(assets,separators=(',',':'),sort_keys=True)+';',s,count=1)
assert "'data-mascot-state'" in s
dest.write_text(s)
