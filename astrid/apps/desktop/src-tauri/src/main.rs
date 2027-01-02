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
    // Packaged release is self-contained and never falls back to PATH, an author
    // cache, or the build tree. The installer does not select/import old data.
    let exe = std::env::current_exe().expect("Current executable");
    let install = exe.parent().expect("Executable directory");
    let marker = install.join("ASTRID_RELEASE.json");
    let packaged = marker.is_file();
    let root = if packaged { install.join("app") } else { std::path::Path::new(env!("CARGO_MANIFEST_DIR")).ancestors().nth(3).unwrap().to_path_buf() };
    if !root.join("core/api/desktop.py").is_file() { panic!("ASTRID core files missing; use a complete verified release or source tree"); }
    let explicit = std::env::var_os("ASTRID_DATA_DIR").filter(|p| !p.is_empty());
    let review = std::env::var_os("ASTRID_REVIEW").as_deref() == Some(std::ffi::OsStr::new("1"));
    let profile = match explicit {
        Some(p) => {
            let chosen = std::path::PathBuf::from(p);
            if review || !chosen.is_absolute() { panic!("Choose one absolute ASTRID profile, not review mode plus an owner profile"); }
            chosen
        }
        None if packaged => {
            if review { panic!("Review mode is for the source tree only"); }
            let raw = std::fs::read(&marker).expect("Release manifest");
            if raw.len() > 8 * 1024 * 1024 { panic!("Release manifest limit"); }
            let m: Value = serde_json::from_slice(&raw).expect("Release manifest JSON");
            if m.get("schema").and_then(Value::as_str) != Some("astrid-release-v1") || m.get("platform").and_then(Value::as_str) != Some("windows-x64") { panic!("Invalid release manifest"); }
            let version = m.get("version").and_then(Value::as_str).expect("Release version");
            let commit = m.get("sourceCommit").and_then(Value::as_str).expect("Source commit");
            if version.is_empty() || version.len() > 80 || !version.as_bytes()[0].is_ascii_digit() || !version.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'.' || c == b'-') || commit.len() != 40 || !commit.bytes().all(|c| c.is_ascii_hexdigit()) { panic!("Invalid release identity"); }
            let local = std::env::var_os("LOCALAPPDATA").map(std::path::PathBuf::from).filter(|p| p.is_absolute()).expect("LOCALAPPDATA is missing");
            // Every release gets a separate fresh default profile. Migration /
            // rollback uses an explicitly selected verified copy, never in-place.
            local.join("ASTRID").join("profiles").join(format!("{}-{}", version, &commit[..12]))
        }
        None => if review { root.join(".demo/review") } else { root.join(".demo") },
    };
    if cfg!(target_os = "windows") { std::env::set_var("WEBVIEW2_USER_DATA_FOLDER", profile.join("webview2")); }
    let python = if packaged {
        let sidecar = install.join("runtime/python.exe");
        if !sidecar.is_file() || !install.join("runtime/python312._pth").is_file() { panic!("Verified release sidecar is incomplete"); }
        sidecar.into_os_string()
    } else {
        std::env::var_os("ASTRID_PYTHON").unwrap_or_else(|| "python".into())
    };
    let mut command = Command::new(python);
    command.current_dir(&root);
    if packaged {
        command.args(["-B", "-I"]);
        command.env_remove("PYTHONHOME").env_remove("PYTHONPATH").env("ASTRID_DATA_DIR", &profile);
    }
    let mut child = command.args(["-m","core.api.desktop"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().expect("Python sidecar");
    let reader = BufReader::new(child.stdout.take().unwrap());
    tauri::Builder::default()
        .manage(Mutex::new(Core { child, reader }))
        .invoke_handler(tauri::generate_handler![calendar])
        .run(tauri::generate_context!()).expect("ASTRID");
}
