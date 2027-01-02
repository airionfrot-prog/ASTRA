# Embedded Office in ASTRID — implementation and acceptance gates

ASTRID uses actual office engines, not a fictional ribbon.

## What opens

- **ONLYOFFICE Word / Excel / PowerPoint**: the stock ONLYOFFICE Docs Community web editors in an independently served iframe, including their real ribbon and edit/review/layout tools. The operator must install and configure the local service. ASTRID checks the live health endpoint, authenticated version command, and invalid-token rejection. An unconfigured or incompatible service stays unavailable instead of reporting success.
- **GenOffice Docs**: an entirely local optional DOCX editor for ASTRID Desktop. Reuses the existing Apache-2.0 browser renderer already checked into the DSH Workspace, with the original license/third-party notices. The build verifies the pinned JS and CSS bytes and puts the static resources in the packaged Vite distribution. No new download or GenOffice Enterprise component. The iframe has an opaque origin, no access to the parent profile or Tauri/DSH bridge; only the selected checked file crosses an explicit message port. This does not execute a remote provider or cloud AI. The editor supports its own ribbon, typing, formatting, tables and other renderer-supported objects; unavailable host commands are disclosed.
- **Exact Office / visual Office** remain for preserving OOXML parts not supported by a full editor. Existing native GenOffice/LibreOffice handoff remains separate.

Both embedded editors can deliberately expand into a full-window workspace. This is the actual editor, not a screenshot. Full-engine roundtrip can reserialize styles, charts and part structures. Old versions remain intact. Complex or potentially active files may be rejected.

## Local Document Server setup

Official Community edition AGPL-3.0:
- https://github.com/ONLYOFFICE/DocumentServer
- https://helpcenter.onlyoffice.com/docs/installation/community/linux/installing/install-ubuntu
- https://api.onlyoffice.com/docs/docs-api/usage-api/callback-handler
- https://helpcenter.onlyoffice.com/docs/installation/community/windows/install-community.aspx

The tested server is the officially signed Community Debian package version 10.0.0-169 (command version 10.0.0.169). Install the appropriate official supported distribution yourself. The Windows Server installer is not an ordinary Windows 10 desktop deployment. On Windows 10/11 a separately supported Linux service (for example a deliberately configured WSL environment, if supported and licensed) must be available to the Windows process at loopback; a Windows installer is **not** evidence this service exists. Do not silently install WSL, enable features, accept licenses, create accounts, map public ports or expose the Document Server.

Use port 8083 for the Docs service, bound to loopback only; ASTRID starts its restricted bridge on 127.0.0.1:8766 only during a reviewed local editing session. Configure the vendor service to require JWT and to allow its exact local integration source/callback. Do not allow arbitrary private network destinations or turn off JWT. Use a freshly generated local 32–160-character URL-safe secret shared between the service and a protected owner-only file. The raw secret never enters the UI, source tree, GitHub, profile ZIP or screenshots. On Windows ensure the file has owner-only ACL; Linux owner/mode0600. Set the following in the approved application process environment, then launch/restart ASTRID:

```text
ASTRID_OFFICE_WEB_ENABLE=1
ASTRID_OFFICE_WEB_JWT_FILE=<absolute path to protected local secret file>
ASTRID_OFFICE_WEB_VERSION=10.0.0.169
```

Actual setup readiness appears in the Office panel. If the check refuses startup, read the reported reason and repair the actual service; there is no remote URL fallback. Preserve ONLYOFFICE branding and its own licensing/attribution. A local service is a separate trusted process; its OS permissions, network access, and installed plugins are operator responsibilities. The product does not certify external/private document confidentiality: an owner explicitly declares each exact selected working copy nonconfidential before it is sent to the local service. Its original ASTRID private flag is not modified.

## Saving and recovery

For ONLYOFFICE, ASTRID uploads bounded, individually hashed chunks of the exact selected saved revision to its local gateway; signed vendor source access only. Edited bytes come from a verified vendor callback (final status 2 or 4), and return URL/key/SHA/format are checked. Intermediate status 6 does not prove a final save. ASTRID requires "Save and close ONLYOFFICE", waits for the final callback, revokes the token, inspects the OOXML changes, and requests owner review. Only then can new bytes replace the current revision via optimistic CAS; original and older versions remain. Stale base is never overwritten; download or a separately approved private copy are available. No accidental navigation while an editor is active. Interrupted sessions remain on disk for recovery/archival rather than silently deleting.

GenOffice Docs uses local IndexedDB checked content-addressed draft bytes, no external traffic. Autosave writes the candidate draft, never automatically creates a new document revision. Explicit version save checks the document stamp, and a stale candidate can be downloaded or copied privately. Journal ZIP includes and checks embedded Word draft asset references. Editor-generated formatting may not be byte-identical to the original; retained original is byte-identical.

## Acceptance

- `npm run build` verifies and bundles the existing Apache Docs renderer.
- `tests/embedded_docs_e2e.py`: against production ASTRID Chromium + real core; imports actual synthetic DOCX, opens real GenOffice UI, checks opaque-origin/parent IPC isolation, types a paragraph, checks draft and saved version, original bytes and document structure, captures actual screenshot.
- `tests/onlyoffice_real_e2e.py`: explicitly requires actual official signed local Docs service, real private synthetic JWT file, and the actual ASTRID core. Bind production static test host to 127.0.0.1:8767 and authorize exact ancestors in the test server configuration. Test uses actual editor interaction and signed final callbacks; no simulated backend or replacement editor.

Windows native WebView2, real Windows/WSL setup, DSH custom-scheme framing, and user-device installation remain separate acceptance gates. Do not claim a tested native Windows setup or that installing the base ASTRID installer automatically installs the independent Docs service.

### Verified product results (isolated Linux QA)

- Actual ASTRID production web build + official local ONLYOFFICE Docs 10.0.0.169: Word, PowerPoint and Excel all opened in a full-window genuine ribbon. Actual edits saved via signed callback status 6 then final 2, checked source/candidate SHA, and CAS committed to ASTRID. DOCX retained table and edited text; PPTX retained table/chart and added textbox text; XLSX retained chart and formula B3 and added numeric A5=731. No page errors or external requests. These are synthetic acceptance documents, not personal data.
- Actual standalone GenOffice Docs browser engine: Russian ribbon opened; edited paragraph, local autosave, explicit new revision, original exact bytes, source SHA; opaque iframe could not access parent DOM/Tauri. A separate conflicting source revision was not overwritten; its saved checked candidate remained downloadable. Restricted local-font access produced a substitution notice, not an unsafe permission expansion.
- Actual generated PPTX used an empty chart workbook OPC relationship part; compatibility permits only empty standard relationship metadata with a matching embedded workbook. Actual embedded OLE, macros and external relationships remain blocked by the backend package gate.

This is working embedded Office on the tested Chromium/Linux configuration. The Windows installer still needs native CI artifacts and real Windows/WebView/loopback acceptance. No claim is made that the independent Community service ships inside the base installer or starts automatically.

## DSH agent and actual Office files

The legacy `office_create` / `office_read` / `document_replace` / `slide_write` / `cell_write` tools target the older text-oriented Workspace structure. For genuine editable packages, use the actual registered `astrid_runtime_catalog`, `astrid_runtime_prepare`, and `astrid_runtime_run` tools with:
- `office.author {spec}`: approved real editable DOCX, XLSX, PPTX with owner receipt; no screen scraping.
- `office.inspect {id,revision,digest,offset?,limit?}`: bounded actual paragraphs/runs/tables/cells/chart metadata; exact revision and SHA. Public content or owner-reviewed nonconfidential exact-version grant (15 minutes) only. Private ancestors, exclusions, stale revision, revocation and expiry deny output. No hidden worksheet content in agent result.
- `office.edit {id,revision,digest,changes}`: one to 32 validated structural changes, exact expected values/runs/addresses, mandatory owner proposal approval and repeated source validation. Actual package output preserved as new private revision, old immutable bytes and versions retained. For DOCX, targeted runs, table cells, appended paragraphs/tables; XLSX, cell values, safe formulas, added chart; PPTX, run/table-cell edits, new slides with text/tables. Complex runs/cells, unsafe formulas, unsupported active content and stale changes are refused rather than flattened. This is bounded structured editing, not a claim that every ribbon command has an agent API.

The owner sees exact structure, short-lived explicit share/revoke, proposed changes and actual verified preview; then can open the same binary result in the real office editor. Interactive edits stay local until the owner synchronizes the saved revision. If both core and local editor changed, do not overwrite either; open the exact core revision as a separate private copy. If the local prior source has no outstanding changes, verified new core version is appended to local history. Old run receipts do not silently open current bytes.

Acceptance: `tests.test_runtime_office_binary_agent` passes exact 3-format read/edit/CAS/privacy scenarios; `integration/tests/spec-office-binary-agent-host.test.mjs` invokes the actual registered DSH tools with no LLM, real host worker and owner HTTP approval; independently checks edited package structures for all 3 formats. `tests/office_agent_interactive_e2e.py` opens real GenOffice, saves/synchronizes interactive edits, rejects a stale agent procedure, opens the new exact agent version, and preserves both branches of a second conflict in separate private files. Zero page errors/external requests. Deterministic tool calls are not a live connected model or proof of autonomous model performance.
