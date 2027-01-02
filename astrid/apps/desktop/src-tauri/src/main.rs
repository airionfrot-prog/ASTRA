use std::{io::{BufReader, BufRead, Write}, process::{Child, ChildStdout, Command, Stdio}, sync::Mutex};
use serde_json::Value;

struct Core {
    child: Child,
    reader: BufReader<ChildStdout>,
}

impl Drop for Core {
    fn drop(&mut self) {
        drop(self.child.stdin.take());
        let _ = self.child.wait();
    }
}

#[tauri::command]
fn calendar(request: Value, state: tauri::State<'_, Mutex<Core>>) -> Result<Value, String> {
    let failure = "Нет связи с ядром. Проверьте запуск Python и занятость демопрофиля.";
    let mut core = state.lock().map_err(|_| failure)?;
    let line = request.to_string();
    if line.len() > 1_099_998 { return Err("Слишком большой запрос".into()); }
    let input = core.child.stdin.as_mut().ok_or(failure)?;
    writeln!(input, "{}", line).map_err(|_| failure)?;
    let mut response = String::new();
    core.reader.read_line(&mut response).map_err(|_| failure)?;
    serde_json::from_str(&response).map_err(|_| failure.to_owned())
}

fn main() {
    // Source-tree build only. A packaged sidecar is required for distribution.
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().nth(3).unwrap();
    // Do not share browser-local draft storage with a different SQLite
    // profile even when the owner launches the source-tree EXE directly.
    let explicit = std::env::var_os("ASTRID_DATA_DIR").filter(|p| !p.is_empty());
    let review = std::env::var_os("ASTRID_REVIEW").as_deref() == Some(std::ffi::OsStr::new("1"));
    let profile = match explicit {
        Some(p) => {
            let chosen = std::path::PathBuf::from(p);
            if review || !chosen.is_absolute() { panic!("Choose one absolute ASTRID profile, not review mode plus an owner profile"); }
            chosen
        }
        None => if review { root.join(".demo/review") } else { root.join(".demo") },
    };
    if cfg!(target_os = "windows") {
        // Microsoft WebView2 environment contract, set before creating the
        // WebView. No previous WebView data is moved or copied.
        std::env::set_var("WEBVIEW2_USER_DATA_FOLDER", profile.join("webview2"));
    }

    let bundled = std::env::var_os("USERPROFILE").map(|home| {
        std::path::PathBuf::from(home)
            .join(".cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe")
    });
    let python = std::env::var_os("ASTRID_PYTHON")
        .or_else(|| bundled.filter(|path| path.is_file()).map(|path| path.into_os_string()))
        .unwrap_or_else(|| "python".into());
    let mut child = Command::new(python)
        .current_dir(root).args(["-m","core.api.desktop"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().expect("Python");
    let reader = BufReader::new(child.stdout.take().unwrap());
    tauri::Builder::default()
        .manage(Mutex::new(Core { child, reader }))
        .invoke_handler(tauri::generate_handler![calendar])
        .run(tauri::generate_context!()).expect("ASTRID");
}
