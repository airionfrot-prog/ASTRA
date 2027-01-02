# fflate-sync
The checked-in sync-only browser bundle is built from the pinned MIT dependency fflate 0.8.2, https://github.com/101arrowz/fflate. Run in apps/desktop after npm ci:
```sh
printf "import {unzipSync,zipSync} from 'fflate';globalThis.AstridField.officeCodec={unzipSync,zipSync};\n" | node_modules/.bin/esbuild --bundle --platform=browser --minify --format=iife --legal-comments=inline --outfile=../../packages/field-notebook/vendor/fflate-sync.js
```
Keep FFLATE-LICENSE.txt. After bundling, prepend the complete FFLATE-LICENSE.txt contents as a /*! … */ notice to fflate-sync.js. The checked-in result includes this notice in the DSH and Desktop distributions. No service is contacted to open an Office package.

# Isolated engine
QuickJS bindings and embedded browser WASM are pinned at 0.32.0 (`quickjs-emscripten-core`, `@jitl/quickjs-singlefile-browser-release-sync`, `@jitl/quickjs-ffi-types`) and incremental SHA-256 at `@noble/hashes` 1.8.0. Sources: https://github.com/justjake/quickjs-emscripten and https://github.com/paulmillr/noble-hashes. `ISOLATED-ENGINE-LICENSES.txt` holds the package notices; preserve them. Rebuild under `apps/desktop` from the exact npm lock:
```sh
node_modules/.bin/esbuild isolated-engine-entry.mjs --bundle --platform=browser --minify --format=iife --supported:template-literal=false --charset=ascii --legal-comments=inline --outfile=../../packages/field-notebook/vendor/isolated-engine.js
```
Prepend the complete notices from ISOLATED-ENGINE-LICENSES.txt as a `/*! ... */` comment. Guest code runs only through QuickJS, no `eval` in the host, no host functions or arbitrary DOM, and no module loader. 12 MiB QuickJS memory, 320 KiB stack, 200 ms CPU wall-clock interrupt, 100000-character code/output bounds; only explicitly selected UTF-8 files cross the boundary. The WASM runtime is created only when the owner clicks and confirms execution. No external files or assets are loaded at guest runtime. The native CSP remains restrictive; native environments blocking WASM must show an explicit error. Static HTML is independent of this feature.
