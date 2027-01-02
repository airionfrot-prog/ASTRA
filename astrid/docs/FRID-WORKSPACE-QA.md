# ASTRID FRID — Workspace / Office / Media acceptance

## Scope and pinned source
- Only `harness-plugins/dsh-astrid-workspace/` changed: application-owned regions of `lib/client.js`, scoped FRID CSS sources, official native Host office test. Bundled third-party document libraries and licensed vendor payloads were preserved. No GitHub commit/push performed by its author.
- Original Git blob `0b358593ab55f46dcacdec98795da47bc56da2bf`, 7,138,417 bytes. SHA256 `82135afca46138ea18e8572174437384f0f82b11a491476ca9360c5158d970b5`.
- Final bundle 7,152,648 bytes. SHA256 `b8f9a8cf84f3adcddea248f8577bba759a67b6c2f9c9d9817e771c14fc833616`.
- `FRID_Workspace_client.patch.json` is a deterministic byte patch (28,405 bytes, 25 edits), guarded by both source and output SHA256 and per-edit hashes. `apply-frid-workspace-client-patch.py` recreates the complete final JS from exact pinned source; `cmp` verified byte-identical result. Patch script is not required by the runtime. Wrong base is rejected.

## What changed
- Workspace rail entry actually renders an SDK main panel in the Web version of Harness rather than depending on obsolete hashed DOM containers. Legacy dock remains only under the desktop protocol and when its specific target exists. This corrects an observed before/after navigation failure. Office agent action uses the actual Harness session/draft SDK, includes the full file UUID, and does not send an unsolicited prompt. Missing workspace shows a clear action.
- Quiet FRID graphite chrome, white active state, simpler launcher/file list, no decorative demo workflow or icon for every card; neutral Word and fallback Slides/Sheets chrome. Native document art and formatting remain intact, including user-selected colors.
- New blank documents/tables no longer contain sample lecture/task data. Persist changes before updating optimistic UI, use latest records when patching, and report a failed save.
- Browser is accurately named **Веб-заметка**: URL plus notes, external HTTP(S) opening. Embedded browsing requires a separately connected provider. No imitation of a live browser.
- Media offers **Сохранить звук**: preserve original browser-decodable audio up to 128 MiB using the existing local attachment store, without TinyASR/FFmpeg. It validates metadata, records real duration, preserves previous clip notes, and explicitly reports no transcript. Import with transcription remains distinct.

## Actual executed QA
Environment: official `dsh` **0.4.0-rc.2**, installed plugin tarballs in an isolated `DSH_HOME`, Chromium, real ASTRID local Memory Host/Python SQLite with locked project requirements. No user files or paid agent credentials used.

| Test | Result |
|---|---|
| Baseline Workspace rail click | FAIL (old bundle `.wsLab=0`; remained in chat) |
| Final rail click | PASS (`.wsLab=1`, no JS/console errors) |
| Real GenOffice Word iframe | PASS; editable content rendered; wrote Russian content; UI showed save |
| DOCX export | PASS; downloaded 2,788 bytes, verified Russian content from `word/document.xml` |
| Sheets | PASS; edited cells and visible `SUM(B1:B2)=5`; XLSX exported 4,205 bytes, verified formula in `xl/worksheets/sheet1.xml` |
| Slides | PASS for fallback; official native backend honestly returned HTTP 422 explaining Windows restriction; clicked base editor, edited Russian title, content and speaker notes; PPTX 9,782 bytes and Russian text verified in `ppt/slides/slide1.xml` |
| Web note route | PASS: presents correct non-provider scope and local editable URL/text controls; external navigation/provider not exercised |
| Media original WAV | PASS: imported synthetic one-second WAV, persisted in actual Memory local store, reopened it in a new DSH process/new Chromium context, actual playback `currentTime=0.244184`, `duration=1`; downloaded WAV exactly equals original bytes |
| Office chat without a workspace | PASS: shows actionable missing-workspace error, retains document; no external model call |
| Official DSH registered agent tools | PASS 1/1 against real SQLite; schema-driven create/list/read, document replacement, slide write, cell write, stale revision refusal, deletion and restoration |
| JS syntax | PASS `node --check lib/client.js` |
| Scoped Impeccable CSS regex scan | completed; 2 files, no reported findings. CSS-only scan cannot assess contrast/tiny-text; screenshots manually inspected. |

## Screenshots (real running Chromium)
- Workspace: `libfile_39ff7bc5b6b0819190ec993fbff040c6`
- Docs: `libfile_9e2e61ea853c8191b7922c508c5e8de6`
- Sheets (calculated 5): `libfile_5715770c7f6c8191b9fdfa60b98b2772`
- Slides fallback: `libfile_7b48fe7ec1208191ae12fdda404a98b3`
- Web note: `libfile_bc66ef64f5a88191910d2479cbda8f60`
- Audio (actual playback): `libfile_9c72600f96d08191bdb360c2cf1bc8c9`

## Reproduction
From workspace package:
```
ASTRID_DSH_NODE_MODULES=/path/to/official/node_modules \
ASTRID_TEST_PYTHON=/path/to/python \
PYTHONDONTWRITEBYTECODE=1 node --test tests/office-host.test.mjs
node --check lib/client.js
```
The disposable runtime QA used temporary scripts/logs: `qa_original.py`, `qa_current.py`, `qa_e2e.py`, `qa_e2e2.py`, `qa_media_restart.py`. Office exports and screenshots were generated, not mocked. The first combined Media test hit a duplicated-text Playwright locator after actual successful save; fresh-profile restart/playback/download independently passed.

## Not claimed as tested
- Native Windows GenOffice Slides, Windows FFmpeg/TinyASR binaries (LFS/native checkout not included in this staging) and live speech recognition/microphone/phone hardware; browser-only original audio is tested instead.
- A separately installed browser provider, external websites, external agent generation/API credits, native `dsh-app:` desktop runtime or physical plotter.
- Full complex imported Office fidelity; fallback supports subset, especially current-sheet spreadsheets and PPTX text editing. A real Windows environment is required for native acceptance.

## Release package retest

`Workspace 0.1.1`: `tests/workspace-browser.py` executed from the product with
a fresh official DSH 0.4.0-rc.2 profile, real Memory/Python and transient generated
inputs. Full portable regression PASS (DOCX/XLSX/PPTX exports and inter-process
Media playback/download). Repeat with `ASTRID_DSH_CLI`, `ASTRID_TEST_PYTHON`,
`ASTRID_TEST_CHROMIUM` set to your official binaries. Positive navigation from
Workspace to a newly configured native chat was not independently confirmed
(Playwright observed a detached UI during that attempt); the missing-workspace
error, retained local document and official agent tools were verified. This is
not a claim that the external model executed a request.
