use std::{
    collections::HashSet,
    fs::{self, File, OpenOptions},
    io::{self, Read, Write},
    path::{Path, PathBuf},
};

const MAX_FILES: usize = 25_000;
const MAX_BYTES: u64 = 3 * 1024 * 1024 * 1024;

pub fn game_id(id: &str) -> Result<&str, String> {
    match id {
        "wukong-tiger" | "3d-fps" => Ok(id),
        _ => Err("不支持的游戏".into()),
    }
}

pub fn safe_path(name: &str) -> Option<PathBuf> {
    if name.is_empty() || name.len() > 768 {
        return None;
    }
    let mut path = PathBuf::new();
    for part in name.split('/') {
        let stem = part.split('.').next()?.to_ascii_uppercase();
        if part.is_empty()
            || part == "."
            || part == ".."
            || part.len() > 240
            || part.starts_with(' ')
            || part.ends_with(['.', ' '])
            || part
                .chars()
                .any(|c| c.is_control() || "\\:*?\"<>|".contains(c))
            || matches!(
                stem.trim_end(),
                "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$"
            )
            || ["COM", "LPT"].iter().any(|s| {
                stem.trim_end().strip_prefix(s).is_some_and(|n| {
                    matches!(
                        n,
                        "0" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9" | "¹" | "²" | "³"
                    )
                })
            })
        {
            return None;
        }
        path.push(part);
    }
    Some(path)
}

fn invalid(message: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

pub fn unpack(zip_path: &Path, output: &Path, id: &str) -> io::Result<()> {
    let mut zip = zip::ZipArchive::new(File::open(zip_path)?)?;
    if zip.len() > MAX_FILES {
        return Err(invalid("文件数量超过 25,000"));
    }
    let manifest = {
        let member = zip.by_name("tvpack.json")?;
        if member.size() > 16_384 {
            return Err(invalid("清单过大"));
        }
        serde_json::from_reader::<_, serde_json::Value>(member.take(16_385))?
    };
    if manifest["id"] != id || manifest["version"] != 1 || manifest["quality"] != "original" {
        return Err(invalid("ZIP 不是这款游戏对应的第 1 版原版包"));
    }
    let mut seen = HashSet::new();
    let mut total = 0;
    for i in 0..zip.len() {
        let mut entry = zip.by_index(i)?;
        let name = entry.name().strip_suffix('/').unwrap_or(entry.name());
        let path = safe_path(name).ok_or_else(|| invalid("ZIP 包含不支持的路径"))?;
        let mode = entry.unix_mode().unwrap_or(0) & 0o170000;
        if !seen.insert(name.to_lowercase()) || !matches!(mode, 0 | 0o100000 | 0o040000) {
            return Err(invalid("ZIP 包含重复路径或不支持的文件类型"));
        }
        let to = output.join(path);
        if entry.is_dir() {
            fs::create_dir_all(to)?;
        } else {
            if entry.size() > MAX_BYTES - total {
                return Err(invalid("展开后超过 3 GiB"));
            }
            fs::create_dir_all(to.parent().ok_or_else(|| invalid("无效目录"))?)?;
            let file = OpenOptions::new().write(true).create_new(true).open(to)?;
            let declared = entry.size();
            let mut writer = io::BufWriter::new(file);
            let copied = io::copy(
                &mut Read::by_ref(&mut entry).take(declared + 1),
                &mut writer,
            )?;
            writer.flush()?;
            if copied != declared {
                return Err(invalid("ZIP 文件大小与清单不符"));
            }
            total += copied;
        }
    }
    if !output.join("index.html").is_file() || output.join("index.html").metadata()?.len() == 0 {
        return Err(invalid("ZIP 根目录缺少 index.html"));
    }
    Ok(())
}

pub fn installed(root: &Path) -> Option<PathBuf> {
    ["active", "previous"]
        .into_iter()
        .map(|name| root.join(name))
        .find(|path| path.join("index.html").is_file())
}

// Calls serialized by the launcher. A bad ZIP never touches an active install.
pub fn install(input: &Path, root: &Path, id: &str) -> io::Result<()> {
    fs::create_dir_all(root)?;
    let stage = tempfile::Builder::new()
        .prefix(".stage-")
        .tempdir_in(root)?;
    unpack(input, stage.path(), id)?;
    let active = root.join("active");
    let previous = root.join("previous");
    if active.is_dir() {
        if previous.is_dir() {
            fs::remove_dir_all(&previous)?;
        }
        fs::rename(&active, &previous)?;
    }
    fs::rename(stage.path(), &active)?;
    // Do not report a working install as failed if cleanup is blocked.
    let _ = fs::remove_dir_all(previous);
    Ok(())
}
