#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{
    path::PathBuf,
    sync::{
        atomic::{AtomicBool, Ordering},
        Mutex,
    },
};
use tauri::{Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder};
use tauri_plugin_dialog::DialogExt;
use tv_play_station::{
    packs,
    server::{canonical_root, GameServer},
};

#[derive(Default)]
struct State {
    busy: AtomicBool,
    active: Mutex<Option<GameServer>>,
}

struct Busy<'a>(&'a AtomicBool);
impl Drop for Busy<'_> {
    fn drop(&mut self) {
        self.0.store(false, Ordering::Release);
    }
}

fn guard(state: &State) -> Result<Busy<'_>, String> {
    state
        .busy
        .compare_exchange(false, true, Ordering::Acquire, Ordering::Relaxed)
        .map(|_| Busy(&state.busy))
        .map_err(|_| "请等待当前操作完成".into())
}
fn require_library(window: &WebviewWindow) -> Result<(), String> {
    if window.label() == "main" {
        Ok(())
    } else {
        Err("仅游戏库可执行此操作".into())
    }
}
fn directory(app: &tauri::AppHandle, game: &str) -> Result<PathBuf, String> {
    let id = packs::game_id(game)?;
    app.path()
        .app_local_data_dir()
        .map(|base| base.join("games").join(id))
        .map_err(|e| e.to_string())
}

#[tauri::command]
fn installed(window: WebviewWindow, app: tauri::AppHandle, game: String) -> Result<bool, String> {
    require_library(&window)?;
    Ok(packs::installed(&directory(&app, &game)?).is_some())
}

#[tauri::command]
async fn import_game(
    window: WebviewWindow,
    app: tauri::AppHandle,
    game: String,
) -> Result<bool, String> {
    require_library(&window)?;
    let state = app.state::<State>();
    let _busy = guard(&state)?;
    if app.get_webview_window("game").is_some() {
        return Err("请先退出当前游戏".into());
    }
    let dst = directory(&app, &game)?;
    let dialog_app = app.clone();
    tauri::async_runtime::spawn_blocking(move || {
        let Some(file) = dialog_app
            .dialog()
            .file()
            .add_filter("游戏 ZIP", &["zip"])
            .blocking_pick_file()
        else {
            return Ok(false);
        };
        let input = file.into_path().map_err(|e| e.to_string())?;
        packs::install(&input, &dst, &game).map_err(|e| format!("导入失败：{e}"))?;
        Ok(true)
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command]
async fn launch_game(
    window: WebviewWindow,
    app: tauri::AppHandle,
    game: String,
) -> Result<(), String> {
    require_library(&window)?;
    let state = app.state::<State>();
    let _busy = guard(&state)?;
    if app.get_webview_window("game").is_some() {
        return Err("游戏已经启动".into());
    }
    let root = packs::installed(&directory(&app, &game)?).ok_or("请先导入这款游戏的 ZIP")?;
    let server = GameServer::start(canonical_root(root).map_err(|e| e.to_string())?)?;
    let url: tauri::Url = server
        .url()
        .parse::<tauri::Url>()
        .map_err(|e| e.to_string())?;
    let origin = url.origin();
    let prefix = server.prefix.clone();
    let back = format!("{prefix}__tvplay_return");
    let js_path = serde_json::to_string(&back).map_err(|e| e.to_string())?;
    let script = format!("if (self === top && location.origin === '{}') Object.defineProperty(window, 'TVHost', {{value: Object.freeze({{exitGame: () => location.assign({js_path})}})}});", server.origin);
    let reopen = app.clone();
    let exit = app.clone();
    *state.active.lock().map_err(|e| e.to_string())? = Some(server);
    let builder = WebviewWindowBuilder::new(&app, "game", WebviewUrl::External(url));
    // This WebView builder option is only available on Windows.
    #[cfg(target_os = "windows")]
    let builder = builder.drag_and_drop(false);
    let game_window = builder
        .title(if game == "wukong-tiger" {
            "虎先锋"
        } else {
            "IRONLINE"
        })
        .inner_size(1280.0, 720.0)
        .min_inner_size(640.0, 400.0)
        .visible(false)
        .initialization_script(&script)
        .on_navigation(move |url| {
            if url.origin() != origin || !url.path().starts_with(&prefix) {
                return false;
            }
            if url.path() == back {
                let handle = exit.clone();
                let _ = exit.run_on_main_thread(move || {
                    if let Some(window) = handle.get_webview_window("game") {
                        let _ = window.close();
                    }
                });
                return false;
            }
            true
        })
        .on_new_window(|_, _| tauri::webview::NewWindowResponse::Deny)
        .build();
    let game_window = match game_window {
        Ok(w) => w,
        Err(e) => {
            if let Ok(mut active) = state.active.lock() {
                active.take();
            }
            return Err(e.to_string());
        }
    };
    game_window.on_window_event(move |event| {
        if matches!(event, tauri::WindowEvent::Destroyed) {
            if let Ok(mut active) = reopen.state::<State>().active.lock() {
                active.take();
            }
            if let Some(library) = reopen.get_webview_window("main") {
                let _ = library.show();
                let _ = library.set_focus();
            }
        }
    });
    if let Err(err) = game_window.show() {
        let _ = game_window.close();
        return Err(err.to_string());
    }
    let _ = game_window.set_focus();
    let _ = window.hide();
    Ok(())
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(State::default())
        .invoke_handler(tauri::generate_handler![
            installed,
            import_game,
            launch_game
        ])
        .run(tauri::generate_context!())
        .expect("TV Play Station failed to start");
}
