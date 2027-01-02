# FRID shell — implementation and QA

FRID changes the actual DSH shell using its UI slots, registered-panel navigation, native settings service, and theme token API. Monochrome palette, restrained mesh, ceramic FRID mascot, and paired functional rail/chat history replace decorative extras; native composer and session flow stay intact. The native plugin manager and Settings use the same palette, without arbitrary selectors inside third-party panels. The native Light setting remains available; light-specific CSS is implemented but has not been visually re-tested.

## Real runtime checks
- DSH 0.4.0-rc.2, actual Chromium Web client, isolated profile (no production keys).
- Actual ASTRID shell; Memory navigation, local note add and search; Calendar panel navigation; official Plugins manager; official General Settings; native Add workspace picker. `Все разделы` distinguishes available registered panels from absent ones. No browser JS errors during final navigation pass.
- Backend was unavailable (503, incomplete source overlay): local-only and stale status were visible, not fictitious connected status. In QA, missing no-op plugin entrypoints/manifests were staged in a temporary directory, not replaced in repository. Incomplete source means third-party Browser, Study, Workspace and other unavailable external plugins could not be exercised. Windows native desktop, real LLM calls and credentials were not tested.
- Uncertain mutations: 2 automated tests cover canonical read reconciliation without replay, divergent network result surviving a reload, local data preservation and blocked automatic replay. JS syntax checked on changed modules.

## Screens (actual runtime, dark)
- Home: `libfile_01bf14c244188191b655de5593859e36`
- Memory: `libfile_310543871c24819199716f3a203f5c8a`
- Settings: `libfile_5bcd8c029fe081918e13b6bba87d0040`
- Plugins: `libfile_c1978a03c8108191b3cc94beeae8403f`

Run `node --test harness-plugins/dsh-astrid-memory/tests/sync-uncertain.test.cjs` to repeat focused regression. All screenshots are evidence from the isolated DSH Web host, not design mockups.

## Full repository follow-up (FRID)
After the base source and all 11 migrations were restored, a separate official DSH 0.4.0-rc.2 QA profile loaded all seven ASTRID packages. The real Node host used the project's Python environment and an isolated SQLite database. No original user sessions or files were used.

- Memory: create note, modify, searchable via Overview's real full-text backend, restart DSH + fresh browser, read, delete. SQLite confirmed the active payloads and final `deleted` status; `PRAGMA integrity_check` returned `ok`.
- Study: add dictionary term, grade 4, both persisted to SQLite; after full restart, both visible in the actual Study UI (grade displayed 4.00 and grade 4). Manual grade input clearly labelled as such, no connected university portal claimed.
- Overview: registered native navigation replaces old hashed DOM selectors, functional local full-text search, no generated fictitious records, simpler widgets and quick actions. Study and Overview use the official UI workspace service for unsent chat drafts.
- Native workspace selection successfully opened an isolated QA folder, created a session, and displayed the real composer; typed draft, never sent. Native Settings, Plugins manager, Workspace module, PenLab and Calendar opened; no JS or console errors in the full route test. Browser's `ru-RU` locale resolved to official native `ru`; Settings displayed Russian. No user preference modified. External Browser extension, third-party office/voice plugins, LLM provider calls, Windows native binaries and personal credentials remain untested.
- Reference-matched updated sidebar: fine outline around rail and history, top collapse and white plus button using documented native action slot, actual grouped session row/search/filter/workspace creation. Native session data not re-rendered or copied. Original user screenshot not included in source or test data.

Full-source evidence (all real DSH):
- Russian home with actual QA session and new sidebar: `libfile_013f315592688191ab82199757592a29`
- Russian Settings: `libfile_d50bfdda2c688191b84e73a559db3ded`; Plugins: `libfile_f9cbff57307481918771d65c8a1a96a2`
- Actual SQLite full-text search: `libfile_0ea704bd12608191aff452372c78c9c2`; Memory after restart: `libfile_d3aec03f1aa881919958f5ebb9e63cfd`
- Study: `libfile_e93ee6a70a788191a71ed594ad862f3e`; vocabulary: `libfile_38c671388ea481918b75baa004523429`; grades: `libfile_767378f0946081919dc8355e33a0730b`
- Real Calendar: `libfile_760ab781d68c8191b445393e63a6907e`; local unsent composer draft: `libfile_a17ea3a127f88191a1e7139937796295`

Final sidebar/active composer refinement: scoped native send tokens set monochrome white fill/black arrow in dark mode (disabled opacity and sending spinner unchanged). The native workspace header wraps its Russian title instead of truncating; no localization replacement. Actual Russian browser re-test: Overview quick action populated unsent draft, white plus opened native chat, collapse/expand restored navigation, zero JS and console errors. Final screenshots: `libfile_f9fed53d4d788191b9e0777dd6912ea7` (visible active white send) and `libfile_96fae4e8adac8191a5059804ad043007` (full home).

## Final Pixel Mini update (0.3.2)
All 18 original Pixel Mini SVG states plus the mic concept are included under `lib/mascot/`, normalized filenames, byte-for-byte identical to the supplied assets. Hero state uses the original idle SVG, with original wink triggered directly by interaction and automatic return to idle. No simulated agent processing/listening or cloud response state. Unused states remain available for future confirmed SDK event binding, no random activity. Reduced-motion suppresses breathing animation. Remove the three custom hero action tiles; equivalent functions remain available through actual registered modules and Overview. Rail icons have stronger strokes, and quiet charcoal mesh retains monochrome white controls.

Official DSH RU browser re-test: decoded idle and wink data URIs verified byte-identical to packaged source; idle→wink→idle; no three hero CTA buttons; Overview opens an unsent native draft; white plus and collapse/expand work; no JS or console errors. Actual npm archive has all 19 SVG files.
- Clean hero: `libfile_47b430358f7081918dfb611d03124a49`
- Native composer with active white send and unsent text: `libfile_3042aea6dfa08191bb0f42a5c7234ce7`
- Original wink: `libfile_e4d67aa10a2c8191ba54f09fe1048bf2`

## Selected release: CURRENT desktop + compact ORBIT phone
The actual shell's bundled CSS now implements the selected asymmetric CURRENT desktop layout and centered ORBIT phone layout through viewport CSS only, with no preview attribute. `lib/current-orbit.css` mirrors the integrated overlay for inspection. Original Pixel Mini assets, native grouped chat history, plus, native drawer, composer and true controls are preserved. Own Memory/Overview/Study, native Settings and Plugins share neutral surfaces, typography and white highlights. Selected active-chat styling uses stable DSH conversation/message/status data seats and preserves native Markdown, sizing preferences, scroll, Stop and completion.

Official installed DSH 0.4.0-rc.2 + seven packages, real core bridge/SQLite, RU native locale: all routes (Calendar, Memory, Overview, Study, Workspace, Plugins, Settings) opened; widths 1440/1024/768/390 matched document scrollWidth exactly; real 390 drawer opened. No JavaScript or console errors. Actual native screenshots:
- CURRENT 1440: `libfile_47ab5a9d7c488191838b1cddae140976`; ORBIT 390: `libfile_7913842fcf8c81918eda86c0634ae087`; mobile drawer: `libfile_7d3bb6c0a5d48191831cb9ed869424de`.
- Memory `libfile_b7e21c65263c8191aeabbda0135a90db`; Study `libfile_f00a34f554ac81918a6962e5f27b20e4`; Settings `libfile_42bd4bd0fa808191a1dd2a54c87d8afe`; Plugins `libfile_207436e880948191a1ff24c35e6a3c8c`.

Real chat/streaming visual QA: a disposable DSH profile used the official `dsh-llm-pi-ai` OpenAI-compatible provider schema pointing only to a deterministic local SSE server, labeled «Локальная QA-модель (fixture)» in model picker and answer. No paid or external model, real credentials or user data. The temporary provider was restored/removed afterward and is not included in the product. Actual UI submitted a synthetic prompt, received native streamed assistant tokens, displayed Stop/live elapsed and finalized Markdown; two loopback HTTP calls (main + title). No simulated chat DOM, tool-call claims, or error. The native Russian running copy «Астрид обдумывает · …» projects only the text inside stable `[data-chat-running]`, including its real aria-live status, because the official locale registry rejects duplicate dictionary ownership. Elapsed/stop/turn state remain native; no user/model message or prompt is changed. Final screenshot at 1440×1000 and 390×844, zero JS/console errors and no mobile horizontal overflow. Evidence: streaming `libfile_cc1a0e1c9e2c8191a3313424389ce2b6`, final desktop `libfile_37a88d8102708191b13905c43715e16d`, final mobile `libfile_f6dbafeb6a188191b8ae530dc3e3d631`.

Memory visual follow-up: six synthetic records created through native Memory UI (five active and one incoming), real isolated SQLite integrity `ok`. Actual Overview, timeline, library, record details, editor, search and inbox rendered at 1440; mobile library/timeline 390 no horizontal overflow. Fixed selected CSS light-ink-on-dark Timeline snapshot contrast in shell 0.3.3: #202020 surface / #f2f2f2 ink / #c4c4c4 small labels, white accent. Real installed package retest verified the computed colors, readable date and number at both widths, canonical data after DSH restart, actual edit/search/create/delete and fresh-browser reload from SQLite. Seven records including the deleted test row, `PRAGMA integrity_check=ok`, zero JS/console errors. Evidence: Overview `libfile_4072038a8a5c8191934999e6cebb0b38`; fixed Timeline `libfile_70db0ac4dd8881918445d742321e0e6a`; 390 snapshot `libfile_f6c8ee2115908191b1b310cc6ef77736`; Library `libfile_6f1ad8087ec48191b95c217b98893e1f`; detail `libfile_651dddfffc088191b999e78d3b0b8ee4`; editor `libfile_ae26187da4248191a45f2cde0d2976af`; search `libfile_1c5839052f448191b13c0f08eda28dd6`; inbox `libfile_ab7c44e8538c81918dce0fa3c4fc5529`.
