#!/usr/bin/env python3
"""Locally build one Android TV import ZIP from a verified, user-supplied original."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
PIN = "ad05d6e3513b5a8def704a288629d8474de1e676"
RUNTIME_ANIMATION = "public/assets/anims/fp_rifle_anims.json"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_file(root, rel):
    cursor = root
    for part in Path(rel).parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError(f"原版目录含符号链接：{rel}")
    if not cursor.is_file():
        raise ValueError(f"缺少完整原版文件：{rel}")
    return cursor


def verified(root):
    expected = json.loads((HERE / "upstream-sha256.json").read_text())
    safe_file(root, RUNTIME_ANIMATION)
    for rel, digest in expected.items():
        if sha(safe_file(root, rel)) != digest:
            raise ValueError(f"原版文件与固定版本不符：{rel}")
    return expected


def execute(argv, cwd):
    subprocess.run(argv, cwd=cwd, check=True)


def build(source, output):
    if output.exists() or output.is_symlink():
        raise ValueError(f"拒绝覆盖现有文件：{output}")
    if output.suffix.lower() != ".zip":
        raise ValueError("输出必须是 .zip")
    expected = verified(source)
    # Copy only the pinned files, not untracked files, optional authoring
    # ZIPs, credentials, Git history, or existing node_modules.
    with tempfile.TemporaryDirectory(prefix="ironline-tv-") as temp:
        work = Path(temp)
        for rel in expected:
            dest = work / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / rel, dest)
        execute(["patch", "-p1", "--fuzz=0", "--batch", "--forward", "-i", str(HERE / "tv.patch")], work)
        shutil.copyfile(HERE / "TVInput.js", work / "src/core/TVInput.js")
        shutil.copyfile(HERE / "tv-ironline.css", work / "src/ui/tv-ironline.css")
        execute(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--cache", str(work / ".npm-cache")], work)
        execute(["npm", "run", "build"], work)
        dist = work / "dist"
        safe_file(dist, "index.html")
        # Vite only copies public files. Prove every shipped original resource
        # is still there byte-for-byte before labeling the package original.
        for rel, digest in expected.items():
            if rel.startswith("public/"):
                actual = safe_file(dist, rel.removeprefix("public/"))
                if sha(actual) != digest:
                    raise ValueError(f"构建改变了原始资源：{rel}")
        shutil.copyfile(work / "LICENSE", dist / "LICENSE.ironline.txt")
        manifest = {"id": "3d-fps", "version": 1, "quality": "original", "upstream": PIN}
        (dist / "tvpack.json").write_text(json.dumps(manifest, separators=(",", ":")) + "\n")
        # Same filesystem as output; file appears only after ZIP CRC validation.
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".ironline-tv-", dir=output.parent) as staging:
            archive = Path(staging) / output.name
            with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as out:
                for path in sorted(dist.rglob("*")):
                    if path.is_file():
                        out.write(path, path.relative_to(dist).as_posix())
            with zipfile.ZipFile(archive) as out:
                if out.testzip() is not None:
                    raise ValueError("ZIP CRC 校验失败")
            # Hard linking gives no-clobber semantics even if another import finishes
            # after the first preflight check.
            output.hardlink_to(archive)
    return output


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path, help=f"本地完整原版工作树，固定版本 {PIN}")
    cli.add_argument("output", type=Path, help="新 ZIP 路径；不会覆盖")
    cli.add_argument("--confirm-rights", action="store_true", help="确认拥有此处原始资源的合法本地使用权")
    cli.add_argument("--check-only", action="store_true", help="只检查原版完整性，不下载依赖或生成 ZIP")
    args = cli.parse_args()
    if not args.confirm_rights:
        cli.error("仅在有原版资产合法本地使用权时使用 --confirm-rights")
    try:
        source = args.original.resolve(strict=True)
        if args.check_only:
            print(f"原版 SHA-256 检查通过：{len(verified(source))} 个构建输入")
        else:
            output = args.output.absolute()
            print(f"电视导入 ZIP（仅供本地使用）：{build(source, output)}")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        cli.exit(1, f"构建未完成：{error}\n")


if __name__ == "__main__":
    main()
