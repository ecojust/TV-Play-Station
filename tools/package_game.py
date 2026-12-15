#!/usr/bin/env python3
"""Create one original-quality game ZIP for TV Play Station's import screen."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

TOOLS = Path(__file__).resolve().parent
MAX_EXPANDED = 3 * 1024**3
MAX_ENTRIES = 25_000
GAMES = ("wukong-tiger", "3d-fps")


def command(game: str, source: Path, artifact: Path) -> list[str]:
    if game == "wukong-tiger":
        return [sys.executable, str(TOOLS / "import-tiger.py"), "--source", str(source),
                "--output", str(artifact), "--confirm-local-rights"]
    if game == "3d-fps":
        return [sys.executable, str(TOOLS / "ironline" / "build-pack.py"),
                str(source), str(artifact), "--confirm-rights"]
    raise ValueError(f"未知游戏：{game}")


def validate(artifact: Path, game: str) -> tuple[int, int]:
    with ZipFile(artifact) as archive:
        entries = archive.infolist()
        expanded = sum(info.file_size for info in entries)
        if len(entries) > MAX_ENTRIES or expanded > MAX_EXPANDED:
            raise ValueError("超出电视壳安装上限：25,000 项或展开后 3 GiB")
        names = set()
        for info in entries:
            name = info.filename.rstrip("/")
            if (len(name) > 1024 or any(c in name for c in ("\\", ":", "\x00")) or
                    any(not part or part in {".", ".."} for part in name.split("/"))):
                raise ValueError(f"ZIP 路径不符合电视壳要求：{name!r}")
            if name in names:
                raise ValueError(f"有重名 ZIP 项：{name!r}")
            names.add(name)
        manifest = archive.getinfo("tvpack.json")
        index = archive.getinfo("index.html")
        if manifest.file_size > 16_384 or not (0 < index.file_size <= 8 * 1024**2):
            raise ValueError("ZIP 根入口或清单体积无效")
        pack = json.loads(archive.read(manifest))
        if (not isinstance(pack, dict) or pack.get("id") != game or
                type(pack.get("version")) is not int or pack["version"] != 1 or
                pack.get("quality") != "original" or pack.get("entry", "index.html") != "index.html"):
            raise ValueError("ZIP 根清单与所选游戏或原画质配置不匹配")
        bad = archive.testzip()
        if bad is not None:
            raise ValueError(f"ZIP 校验失败：{bad!r}")
        return len(entries), expanded


def main() -> int:
    parser = argparse.ArgumentParser(description="为 TV Play Station 打包一款原画质游戏；生成的 ZIP 可直接导入 APK。")
    parser.add_argument("game", choices=GAMES, help="游戏 ID")
    parser.add_argument("--source", type=Path, required=True, help="本机完整原版目录，不是 Toy 轻量版")
    parser.add_argument("--output", type=Path, help="目标 ZIP；默认 out/<游戏ID>-tv-original.zip")
    parser.add_argument("--confirm-local-rights", action="store_true", help="确认有权在本机和电视本地使用原始素材")
    args = parser.parse_args()
    if not args.confirm_local_rights:
        parser.error("必须加 --confirm-local-rights，确认有权在本地使用原始素材")
    output = (args.output or Path("out") / f"{args.game}-tv-original.zip").expanduser().absolute()
    source = args.source.expanduser().resolve()
    if not source.is_dir():
        parser.error(f"找不到原版目录：{source}")
    if output.suffix.lower() != ".zip":
        parser.error("--output 必须以 .zip 结尾")
    if os.path.lexists(output):
        parser.error(f"目标文件已存在，不会覆盖：{output}")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".tvpack-", dir=output.parent) as tmp:
            staged = Path(tmp) / "game.zip"
            subprocess.run(command(args.game, source, staged), check=True)
            count, expanded = validate(staged, args.game)
            # Same-volume atomically published ZIP; never overwrite an existing user file.
            os.link(staged, output)
        print(f"可直接导入：{output}")
        print(f"{count:,} 项，压缩包 {output.stat().st_size:,} B，展开 {expanded:,} B。")
    except subprocess.CalledProcessError as exc:
        print(f"原版打包失败（退出码 {exc.returncode}）。请查看上方报错。未覆盖目标文件。", file=sys.stderr)
        return 1
    except (OSError, BadZipFile, KeyError, RuntimeError, ValueError) as exc:
        print(f"生成失败：{exc}。如果输出在 USB 上，请先输出到电脑本地磁盘，再复制 ZIP。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
