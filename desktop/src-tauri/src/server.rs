use std::{
    fs::File,
    io::{self, Read, Seek, SeekFrom},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    thread,
    time::Duration,
};
use tiny_http::{Header, Method, Request, Response, Server, StatusCode};

pub struct GameServer {
    pub origin: String,
    pub prefix: String,
    stop: Arc<AtomicBool>,
}

impl Drop for GameServer {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}

impl GameServer {
    pub fn start(root: PathBuf) -> Result<Self, String> {
        let server = Server::http("127.0.0.1:0").map_err(|e| e.to_string())?;
        let host = server.server_addr().to_string();
        let origin = format!("http://{host}");
        let prefix = format!("/{}/", uuid::Uuid::new_v4().simple());
        let (path, stop) = (prefix.clone(), Arc::new(AtomicBool::new(false)));
        let stopped = Arc::clone(&stop);
        thread::Builder::new()
            .name("game-assets".into())
            .spawn(move || {
                while !stopped.load(Ordering::Relaxed) {
                    if let Ok(Some(req)) = server.recv_timeout(Duration::from_millis(100)) {
                        serve(req, &root, &path, &host);
                    }
                }
            })
            .map_err(|e| e.to_string())?;
        Ok(Self {
            origin,
            prefix,
            stop,
        })
    }

    pub fn url(&self) -> String {
        format!("{}{}index.html", self.origin, self.prefix)
    }
}

fn header(name: &str, value: &str) -> Header {
    Header::from_bytes(name.as_bytes(), value.as_bytes()).expect("valid header")
}

fn request_header<'a>(req: &'a Request, name: &'static str) -> Option<&'a str> {
    req.headers()
        .iter()
        .find(|h| h.field.equiv(name))
        .map(|h| h.value.as_str())
}

fn range(raw: &str, size: u64) -> Option<(u64, u64)> {
    if size == 0 {
        return None;
    }
    let (start, end) = raw.strip_prefix("bytes=")?.split_once('-')?;
    let (a, b) = if start.is_empty() {
        let tail = end.parse::<u64>().ok()?.min(size);
        (size - tail, size - 1)
    } else {
        (
            start.parse().ok()?,
            if end.is_empty() {
                size - 1
            } else {
                end.parse::<u64>().ok()?.min(size - 1)
            },
        )
    };
    (a <= b).then_some((a, b))
}

fn serve(req: Request, root: &Path, prefix: &str, host: &str) {
    let response = |status| Response::empty(StatusCode(status));
    if !matches!(req.method(), Method::Get | Method::Head)
        || request_header(&req, "Host") != Some(host)
    {
        let _ = req.respond(response(403));
        return;
    }
    let raw = req.url().split('?').next().unwrap_or_default();
    let target = raw
        .strip_prefix(prefix)
        .and_then(|part| {
            percent_encoding::percent_decode_str(part)
                .decode_utf8()
                .ok()
        })
        .and_then(|part| crate::packs::safe_path(&part))
        .and_then(|part| {
            let p = root.join(part);
            let canonical = p.canonicalize().ok()?;
            if !canonical.starts_with(root) || !canonical.is_file() {
                return None;
            }
            File::open(canonical).ok().map(|f| (p, f))
        });
    let Some((path, mut file)) = target else {
        let _ = req.respond(response(404));
        return;
    };
    let Ok(meta) = file.metadata() else {
        let _ = req.respond(response(404));
        return;
    };
    let size = meta.len();
    let mut headers = vec![
        header("Content-Type", mime_guess::from_path(&path).first_or_octet_stream().as_ref()),
        header("X-Content-Type-Options", "nosniff"),
        header("Referrer-Policy", "no-referrer"),
        header("Accept-Ranges", "bytes"),
        header("Content-Security-Policy", "default-src 'self' blob: data:; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; style-src 'self' 'unsafe-inline'; connect-src 'self' blob: data:; object-src 'none'; frame-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'none'"),
    ];
    let (status, length) = if let Some(raw) = request_header(&req, "Range") {
        let Some((a, b)) = range(raw, size) else {
            let _ = req.respond(
                response(416).with_header(header("Content-Range", &format!("bytes */{size}"))),
            );
            return;
        };
        if file.seek(SeekFrom::Start(a)).is_err() {
            let _ = req.respond(response(500));
            return;
        }
        headers.push(header("Content-Range", &format!("bytes {a}-{b}/{size}")));
        (206, b - a + 1)
    } else {
        (200, size)
    };
    let _ = req.respond(Response::new(
        StatusCode(status),
        headers,
        file.take(length),
        Some(length as usize),
        None,
    ));
}

pub fn canonical_root(root: PathBuf) -> io::Result<PathBuf> {
    root.canonicalize()
}
