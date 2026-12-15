use std::{
    fs::{self, File},
    io::{Read, Write},
    net::TcpStream,
    path::Path,
    time::Duration,
};
use tv_play_station::{packs, server::GameServer};
use zip::{write::SimpleFileOptions, ZipWriter};

fn archive(path: &Path, id: &str, html: &str) {
    let mut zip = ZipWriter::new(File::create(path).unwrap());
    zip.start_file("tvpack.json", SimpleFileOptions::default())
        .unwrap();
    write!(
        zip,
        "{{\"id\":\"{id}\",\"version\":1,\"quality\":\"original\"}}"
    )
    .unwrap();
    zip.start_file("index.html", SimpleFileOptions::default())
        .unwrap();
    zip.write_all(html.as_bytes()).unwrap();
    zip.start_file("assets/demo.glb", SimpleFileOptions::default())
        .unwrap();
    zip.write_all(b"0123456789").unwrap();
    zip.finish().unwrap();
}

#[test]
fn imports_updates_and_preserves_existing_on_failure() {
    let tmp = tempfile::tempdir().unwrap();
    let input = tmp.path().join("one.zip");
    let root = tmp.path().join("games");
    archive(&input, "wukong-tiger", "one");
    packs::install(&input, &root, "wukong-tiger").unwrap();
    assert!(packs::install(&input, &root, "3d-fps").is_err());
    let current =
        || fs::read_to_string(packs::installed(&root).unwrap().join("index.html")).unwrap();
    assert_eq!(current(), "one");
    archive(&input, "wukong-tiger", "");
    assert!(packs::install(&input, &root, "wukong-tiger").is_err());
    assert_eq!(current(), "one");
    archive(&input, "wukong-tiger", "two");
    packs::install(&input, &root, "wukong-tiger").unwrap();
    assert_eq!(current(), "two");
}

#[test]
fn rejects_ambiguous_archive_file_names() {
    for name in [
        "",
        "assets//demo",
        "assets/CON.txt",
        "file:other",
        "file. ",
        "file\\other",
    ] {
        assert!(packs::safe_path(name).is_none(), "{name}");
    }
    assert!(packs::safe_path("assets/卧虎寺/arena.glb").is_some());
}

fn request(server: &GameServer, path: &str, headers: &str) -> String {
    let host = server.origin.trim_start_matches("http://");
    let mut stream = TcpStream::connect(host).unwrap();
    stream
        .set_read_timeout(Some(Duration::from_secs(4)))
        .unwrap();
    write!(
        stream,
        "GET {path} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n{headers}\r\n"
    )
    .unwrap();
    let mut response = String::new();
    stream.read_to_string(&mut response).unwrap();
    response
}

#[test]
fn serves_only_current_game_and_streams_ranges() {
    let tmp = tempfile::tempdir().unwrap();
    let input = tmp.path().join("pack.zip");
    let root = tmp.path().join("game");
    archive(&input, "3d-fps", "<h1>Practice</h1>");
    packs::install(&input, &root, "3d-fps").unwrap();
    let server =
        GameServer::start(packs::installed(&root).unwrap().canonicalize().unwrap()).unwrap();
    assert!(request(&server, "/index.html", "").starts_with("HTTP/1.1 404"));
    let index = request(&server, &format!("{}index.html", server.prefix), "");
    assert!(index.ends_with("<h1>Practice</h1>"));
    let glb = format!("{}assets/demo.glb", server.prefix);
    let part = request(&server, &glb, "Range: bytes=3-5\r\n");
    assert!(part.starts_with("HTTP/1.1 206"));
    assert!(part.ends_with("345"));
    assert!(request(&server, &glb, "Range: bytes=-2\r\n").ends_with("89"));
    assert!(request(&server, &glb, "Range: bytes=31-32\r\n").starts_with("HTTP/1.1 416"));
}

#[test]
fn optional_real_original_packs() {
    for (var, id) in [
        ("TVPLAY_TEST_TIGER_ZIP", "wukong-tiger"),
        ("TVPLAY_TEST_IRONLINE_ZIP", "3d-fps"),
    ] {
        if let Some(input) = std::env::var_os(var) {
            let work = tempfile::tempdir().unwrap();
            packs::install(Path::new(&input), work.path(), id).unwrap();
            let server = GameServer::start(
                packs::installed(work.path())
                    .unwrap()
                    .canonicalize()
                    .unwrap(),
            )
            .unwrap();
            assert!(
                request(&server, &format!("{}index.html", server.prefix), "")
                    .starts_with("HTTP/1.1 200")
            );
            println!("{id}: original ZIP imported and entry served");
        }
    }
}
