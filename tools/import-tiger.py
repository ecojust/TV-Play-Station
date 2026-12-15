#!/usr/bin/env python3
"""Create an offline Android TV pack from a locally authorized upstream checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZIP_STORED

HERE = Path(__file__).resolve().parent / "tiger"
MANIFEST = json.loads((HERE / "upstream-files.json").read_text(encoding="utf-8"))


def checked_file(root, name):
    path = root / name
    if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root):
        raise ValueError(f"缺少文件或路径不是普通本地文件：{name}")
    return path


def verify(root):
    problems = []
    for name, spec in MANIFEST["files"].items():
        try:
            path = checked_file(root, name)
            if path.stat().st_size != spec["size"]:
                raise ValueError(f"{name}：体积不符，可能是 Git LFS 占位或错误版本")
            with path.open("rb") as handle:
                if "sha256" in spec:
                    actual = hashlib.file_digest(handle, "sha256").hexdigest()
                    expected = spec["sha256"]
                else:
                    digest = hashlib.sha1(f"blob {spec['size']}\0".encode())
                    for data in iter(lambda: handle.read(1024 * 1024), b""):
                        digest.update(data)
                    actual, expected = digest.hexdigest(), spec["git"]
            if actual != expected:
                raise ValueError(f"{name}：与固定原版校验不符")
        except (OSError, ValueError) as exc:
            problems.append(str(exc))
    if problems:
        raise ValueError("不能打包原画质版本：\n  " + "\n  ".join(problems[:12]) +
                         (f"\n  另有 {len(problems)-12} 项" if len(problems) > 12 else ""))


def dependencies(root):
    specs = {
        "three": ("0.186.1", ("build", "examples/jsm", "LICENSE")),
        "three-mesh-bvh": ("0.9.16", ("src", "LICENSE")),
    }
    for name, (version, includes) in specs.items():
        base = root / "node_modules" / name
        pkg = checked_file(root, f"node_modules/{name}/package.json")
        if json.loads(pkg.read_text(encoding="utf-8"))["version"] != version:
            raise ValueError(f"{name} 必须是上游锁定的版本 {version}")
        for part in includes:
            src = base / part
            candidates = sorted(src.rglob("*")) if src.is_dir() else [src]
            for path in candidates:
                if path.is_dir() and not path.is_symlink():
                    continue
                checked_file(root, path.relative_to(root).as_posix())
                yield path, "vendor/" + name + "/" + path.relative_to(base).as_posix()
    for name in [
        "three/build/three.module.js", "three/build/three.webgpu.js", "three/build/three.tsl.js",
        "three/examples/jsm/libs/basis/basis_transcoder.js",
        "three/examples/jsm/libs/basis/basis_transcoder.wasm",
        "three-mesh-bvh/src/index.js",
    ]:
        checked_file(root, f"node_modules/{name}")


def replace_once(s, expected, new):
    if s.count(expected) != 1:
        raise ValueError("上游源码版本与补丁不符")
    return s.replace(expected, new, 1)


def patch(name, data):
    if name == "src/main.js":
        data = 'import { attachTigerTv } from "./tiger-tv.js";\n' + data
        data = replace_once(data, 'const local = !(await hasServerAssets());\n    if (local) await this.pickAssetFolder();\n    this.quality = local ? "low" : await this.chooseQuality();',
                            'if (!(await hasServerAssets())) throw new Error("请重新导入完整的原画质游戏包");\n    this.quality = "high";')
        data = replace_once(data, '      if (this.touch) { this.touch.layout(); this.touch.enterFullscreen(); } else this.input.lockPointer();',
                            '      // Android TV uses gamepad look; pointer lock is unnecessary.')
        data = replace_once(data, '    if (!this.touch) this.input.lockPointer();',
                            '    // Do not request pointer lock on restart in the TV edition.')
        data = replace_once(data, '    $("#loading").addEventListener("click", start);',
                            '    this.tvStart = start;\n    $("#loading").addEventListener("click", start);')
        data = replace_once(data, 'const game = new Game();',
                            'let game;\ntry { game = new Game(); } catch (err) {\n'
                            '  document.querySelector("#load-text").textContent = "无法启动 WebGL 2，请检查电视系统 WebView 与 GPU 支持。";\n'
                            '  console.error(err);\n}\nif (game) {\nattachTigerTv(game);')
        data = data.split('  if (game.quality !== "high") return;\n', 1)[0] + '});\n}\n'
        return data
    if name == "src/assets.js":
        data = replace_once(data, '.detectSupport(renderer) : null;', '.setWorkerLimit(2).detectSupport(renderer) : null;')
        data = replace_once(data, 'b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), path.replace',
                            '(b.byteOffset === 0 && b.byteLength === b.buffer.byteLength ? b.buffer : b.slice().buffer), path.replace')
        first = data.index('  const [bytes] = await Promise.all(')
        last = data.index('  const files = Object.fromEntries', first)
        return data[:first] + """  // A television may have little RAM; fetch and parse one original GLB at a time.
  // This changes loading, not scene fidelity or the original asset bytes.
  let parsed;
  try {
    await MeshoptDecoder.ready;
    parsed = await mapConcurrent(keys, 1, async (k) => {
      const path = url(k), bytes = await fetchOne(k);
      if (path.endsWith(".glb")) return asGltf(bytes, path);
      if (path.endsWith(".json")) return asJson(bytes);
      if (path.endsWith(".webp")) return createImageBitmap(new Blob([bytes], { type: "image/webp" }));
      return bytes;
    });
  } finally {
    ktx2?.dispose();
  }
""" + data[last:]
    if name == "src/touch.js":
        return replace_once(data, '  return q != null ? q !== "0" : matchMedia("(pointer: coarse)").matches;',
                            '  return false; // TV edition: navigation and gameplay use the controller.')
    return data


def build(root, output):
    verify(root)
    deps = list(dependencies(root))
    if output.exists():
        raise ValueError(f"输出已存在，不覆盖：{output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".tiger-", delete=False) as temporary:
        scratch = Path(temporary.name)
    try:
        with ZipFile(scratch, "w", compression=ZIP_STORED) as package:
            for name in MANIFEST["files"]:
                path = checked_file(root, name)
                if name in ("src/main.js", "src/touch.js", "src/assets.js"):
                    package.writestr(name, patch(name, path.read_text(encoding="utf-8")))
                else:
                    package.write(path, name)
            for path, archive_name in deps:
                package.write(path, archive_name)
            package.write(HERE / "tiger-tv.js", "src/tiger-tv.js")
            package.writestr("tvpack.json", json.dumps({
                "id": "wukong-tiger", "version": 1, "quality": "original",
                "title": "卧虎寺 · 虎先锋（原画质）",
                "upstream": MANIFEST["commit"], "entry": "index.html",
            }, ensure_ascii=False))
            package.writestr("ORIGINAL-ASSET-NOTICE.txt",
                             "Fan project by anxiangsir. Original assets, characters and music belong to Game Science.\n"
                             "Local authorized copy only. Do not redistribute.\n"
                             f"Upstream: https://github.com/anxiangsir/wukong-tiger-engine/tree/{MANIFEST['commit']}\n")
        with ZipFile(scratch) as package:
            bad = package.testzip()
            if bad:
                raise ValueError("写入后 ZIP 校验失败：" + bad)
        if output.exists():
            raise ValueError(f"输出已存在，不覆盖：{output}")
        # Atomically create the final output; never clobber an existing package.
        output.hardlink_to(scratch)
    finally:
        scratch.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", required=True, type=Path, help="包含原画质资源和锁定依赖的本地上游目录")
    p.add_argument("--output", required=True, type=Path, help="新建 ZIP，不覆盖现有文件")
    p.add_argument("--confirm-local-rights", action="store_true", help="确认有权在电视上本地使用这些素材")
    a = p.parse_args()
    if not a.confirm_local_rights:
        p.error("需确认有权本地使用素材：--confirm-local-rights")
    if a.output.suffix.lower() != ".zip":
        p.error("--output 必须是 ZIP 文件")
    try:
        build(a.source.resolve(strict=True), a.output.absolute())
    except (OSError, ValueError) as exc:
        p.exit(1, f"{exc}\n")
    print(f"原画质电视包：{a.output} ({a.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
