#!/usr/bin/env python3
"""Create original-quality game ZIPs for TV Play Station’s import screen."""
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
SOURCE_NAMES = {"wukong-tiger": "wukong-tiger-engine", "3d-fps": "3d-fps"}
GAMES = tuple(SOURCE_NAMES)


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



def package(jobs: list[tuple[str, Path, Path]]) -> list[tuple[Path, int, int]]:
    """Validate every package before publishing the first output."""
    if not jobs:
        raise ValueError("没有可打包的游戏")
    parent = jobs[0][2].parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".tvpack-", dir=parent) as tmp:
        verified = []
        for game, original, final in jobs:
            staged = Path(tmp) / f"{game}.zip"
            subprocess.run(command(game, original, staged), check=True)
            count, expanded = validate(staged, game)
            verified.append((staged, final, count, expanded))
        linked = []
        try:
            for staged, final, _, _ in verified:
                os.link(staged, final)
                linked.append((staged, final))
        except OSError:
            # Remove only this run's own output when another output could not be linked.
            for staged, final in reversed(linked):
                try:
                    if os.path.samefile(staged, final):
                        final.unlink()
                except OSError:
                    pass
            raise
    return [(final, count, expanded) for _, final, count, expanded in verified]


def jobs_for(args: argparse.Namespace) -> list[tuple[str, Path, Path]]:
    if args.game == "all":
        if args.source or args.output:
            raise ValueError("all 不使用 --source 或 --output，请用 --source-root 和 --output-dir")
        root = args.source_root.expanduser() if args.source_root else None
        overrides = {"wukong-tiger": args.wukong_source, "3d-fps": args.ironline_source}
        if root is None and not all(overrides.values()):
            raise ValueError("all 需要 --source-root，或同时提供 --wukong-source 和 --ironline-source")
        out = (args.output_dir or Path("out")).expanduser().absolute()
        paths = [(game, overrides[game] or root / SOURCE_NAMES[game], out / f"{game}-tv-original.zip")
                 for game in GAMES]
    else:
        if args.source_root or args.wukong_source or args.ironline_source or args.output_dir:
            raise ValueError("单款打包请用 --source 和可选的 --output")
        if not args.source:
            raise ValueError("单款打包需要 --source")
        output = (args.output or Path("out") / f"{args.game}-tv-original.zip").expanduser().absolute()
        paths = [(args.game, args.source, output)]

    jobs = [(game, source.expanduser().resolve(), output) for game, source, output in paths]
    for game, source, output in jobs:
        if not source.is_dir():
            raise ValueError(f"{game} 找不到原版目录：{source}")
        if output.suffix.lower() != ".zip":
            raise ValueError("--output 必须以 .zip 结尾")
        if os.path.lexists(output):
            raise ValueError(f"目标文件已存在，不会覆盖：{output}。请换一个输出目录或文件名。")
    return jobs


def main() -> int:
    parser = argparse.ArgumentParser(description="为 TV Play Station 打包单款或全部原画质游戏；每款输出独立 ZIP。")
    parser.add_argument("game", choices=(*GAMES, "all"), help="游戏 ID，或 all")
    parser.add_argument("--source", type=Path, help="单款的本机完整原版目录，不是 Toy 轻量版")
    parser.add_argument("--output", type=Path, help="单款目标 ZIP；默认 out/<游戏ID>-tv-original.zip")
    parser.add_argument("--source-root", type=Path, help="all：包含 wukong-tiger-engine 和 3d-fps 的父目录")
    parser.add_argument("--wukong-source", type=Path, help="all：可单独指定虎先锋原版目录")
    parser.add_argument("--ironline-source", type=Path, help="all：可单独指定 IRONLINE 原版目录")
    parser.add_argument("--output-dir", type=Path, help="all：ZIP 输出目录，默认 out/")
    parser.add_argument("--confirm-local-rights", action="store_true", help="确认有权在本机和电视本地使用原始素材")
    args = parser.parse_args()
    if not args.confirm_local_rights:
        parser.error("必须加 --confirm-local-rights，确认有权在本地使用原始素材")
    try:
        jobs = jobs_for(args)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    try:
        for output, count, expanded in package(jobs):
            print(f"可直接导入：{output}")
            print(f"{count:,} 项，压缩包 {output.stat().st_size:,} B，展开 {expanded:,} B。")
    except subprocess.CalledProcessError as exc:
        print(f"原版打包失败（退出码 {exc.returncode}）。请查看上方报错。未覆盖目标文件。", file=sys.stderr)
        return 1
    except (OSError, BadZipFile, KeyError, RuntimeError, ValueError) as exc:
        print(f"生成失败：{exc}。若输出在 USB 上，请先输出到电脑本地磁盘，再复制 ZIP。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
