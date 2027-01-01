# FRID+ selected — Workspace acceptance

The selected **CURRENT («Поток»)** desktop/native visual language is implemented in the Workspace's own CSS. The compact mobile treatment at 390px follows **ORBIT**. Only this package in the separate `frid-selected` staging copy was edited.

## Exact source
- Base publication-safe `client.js`: SHA256 `b8f9a8cf84f3adcddea248f8577bba759a67b6c2f9c9d9817e771c14fc833616`, 7,152,648 bytes.
- Final selected `client.js`: SHA256 `e6928774a56a414c07cc1d5acd8e9b00fad7b7b9d15f77089903a26166de7b3c`, 7,174,464 bytes.
- A scrubbed comparison replacing only the two local CSS string literals yields identical bytes; common non-CSS hash `d89ce9ece5c56d412c64df087c12297b5bf1ec652ce0dea2980acb910630297e`. The browser/native editor handlers, bundled vendor payload, data structures, export code, and tool contracts are unchanged.
- `FRIDPlus_Workspace_client.patch.json` (29,667 bytes, two edits) and `apply-fridplus-workspace-client-patch.py` are support files outside the product source. The patch verifies base, edit and result SHA256; exact reconstruction verified using `cmp`.

## Visual integration
- Soft grayscale CURRENT mesh, larger typography, white capsule primary/selected actions, horizontal dividers instead of repeated nested card borders.
- Workspace tools remain genuine buttons, not decorative tiles; all six navigation routes available on mobile in two compact rows. No fabricated data or agent activity.
- Office application chrome only: document contents, slide preview, worksheet values/styles and formatting palettes retain their original rendering. Mobile ribbon commands can scroll inside the toolbar. Slides filmstrip, preview and inspector stack without a blank gap; Word navigation remains closeable using its built-in control.
- Browser note still clearly states an external provider is required for a live browser. Audio original-file storage still names the absence of transcription explicitly; desktop waveform/transport/three work columns/composer fit 1440 × 900. On phone, work areas stack and all controls remain available by scrolling.

## Executed tests
Official DSH **0.4.0-rc.2** + real ASTRID Python/SQLite backend, installed local package tarballs in temporary independent profiles. No user content, external model requests or physical devices.

- `node --check lib/client.js`: PASS.
- Final `tests/workspace-browser.py`: complete PASS (DOCX 2,788 bytes, XLSX 4,205 bytes with `SUM` and calculated 5, PPTX 9,782 bytes, actual exported XML checked). WAV storage → fresh DSH process → real browser playback → byte-identical download; actual SQLite Workspace records all checked. This is the last CSS version, not a fixture or earlier result.
- `tests/office-host.test.mjs`: 1/1 PASS, genuine DSH registered Office actions + real SQLite.
- `tests/workspace-responsive.py`: actual 1440×900 and 390×844 responsive captures. Five routes passed both widths in one run (Workspace, Docs, Sheets, Slides fallback, Web note). A new audio context initially hit native shell initialization reselecting chat; the test was amended to reopen the saved audio if necessary, and isolated Audio `ASTRID_WORKSPACE_QA_ROUTES=audio` passed both widths. All 12 final screen checks succeeded, `document.scrollWidth` exactly viewport (1440 or 390), `workspaceScroll` exactly panel width (1160 or 390), and no page errors on the completed routes. This is a split responsive verification, not a claim that the first combined screenshot run passed without a native navigation race.
- Native Windows GenOffice Slides remains unavailable in Linux and exposes the real labeled editable PPTX fallback. Native Windows FFmpeg/TinyASR, external browser provider, positive agent chat handoff, Windows native shell/hardware remain unverified as in baseline; no new promise of their operation.

Run from the Workspace package; set executable paths for local installation:
```
ASTRID_DSH_CLI=/path/to/dsh ASTRID_TEST_PYTHON=/path/to/python \
ASTRID_TEST_CHROMIUM=/path/to/chromium python tests/workspace-browser.py
ASTRID_DSH_CLI=/path/to/dsh ASTRID_TEST_PYTHON=/path/to/python \
ASTRID_TEST_CHROMIUM=/path/to/chromium ASTRID_WORKSPACE_QA_ARTIFACTS=/path/to/output \
python tests/workspace-responsive.py
```
Optional `ASTRID_WORKSPACE_QA_ROUTES=audio` or a comma-separated subset restricts the second test. Both create isolated temp DSH profiles. Test routes only use synthetic content.

## Actual screenshots (desktop / phone)
- Workspace: `libfile_3b45f907552c8191bf129e7973974fe5` / `libfile_870e30e77a908191b39e96938da12dfe`
- Docs: `libfile_04141de376788191ac20b00f96361cfe` / `libfile_6df950528ba081919f5bcb37c555a78d`
- Sheets: `libfile_40e4e0e00a3481918eb9ff47d5499bf2` / `libfile_7c927494e0d08191a3872673650c1208`
- Slides fallback: `libfile_62f1c7ba110081918cee9e0bfa4a6147` / `libfile_5ecd746083b08191a607aeca157c7cee`
- Web note: `libfile_c2a96bbc9f188191b11eed5e87c49c08` / `libfile_2db63af410e881919abfd064c30bd4ae`
- Audio (actual saved WAV): `libfile_781b37806cd8819189c117d75d0cf6a4` / `libfile_b0bc0ea75df48191bc003189f6301db5`
