#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一键自动构建：把用户丢过来的照片/音频自动识别并生成可展示的圣诞树网页。

设计目标：用户只管把素材放进一个文件夹（或直接给出若干文件路径），
不需要指定哪个是照片、哪个是音乐、祝福语是什么，脚本自动完成：
  1. 递归扫描素材，按扩展名分类照片 / 音频
  2. 从 --greeting 或素材文件夹名推断祝福语
  3. 调用 build.py 生成定制版
  4. 启动本地静态服务，输出可访问的 URL

用法：
  # 方式 A：给一个素材文件夹
  python autobuild.py --input D:/素材 --out D:/output/tree

  # 方式 B：直接给一堆文件路径
  python autobuild.py --input D:/img/a.jpg D:/img/b.jpg D:/bgm/x.mp3 --out D:/output/tree

  # 指定祝福语和主题
  python autobuild.py --input D:/素材 --greeting "新婚快乐" --theme ice --out D:/output/tree
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as builder

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}
VIDEO_EXTS = {".mp4", ".mov", ".webm"}


def collect(inputs):
    """把输入（文件/目录）展开成照片、音频、视频三类文件列表。"""
    photos, audios, videos = [], [], []
    for raw in inputs:
        p = Path(raw).resolve()
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if not f.is_file():
                    continue
                ext = f.suffix.lower()
                if ext in IMAGE_EXTS:
                    photos.append(f)
                elif ext in AUDIO_EXTS:
                    audios.append(f)
                elif ext in VIDEO_EXTS:
                    videos.append(f)
        elif p.is_file():
            ext = p.suffix.lower()
            if ext in IMAGE_EXTS:
                photos.append(p)
            elif ext in AUDIO_EXTS:
                audios.append(p)
            elif ext in VIDEO_EXTS:
                videos.append(p)
    return photos, audios, videos


def guess_greeting(folder_name, explicit):
    if explicit:
        return explicit
    # 文件夹名形如 "给小美的新婚祝福" 时，尝试提取 "_" "-" 之后或整个名字
    name = folder_name.strip()
    name = re.sub(r"[_\-]+", " ", name).strip()
    return name if name and name != "素材" else "Merry Christmas"


def main():
    ap = argparse.ArgumentParser(description="自动识别素材并生成手势圣诞树网页")
    ap.add_argument("--input", nargs="+", required=True,
                    help="素材文件夹或文件列表（照片/音频）")
    ap.add_argument("--greeting", default=None, help="祝福语，缺省时从文件夹名推断")
    ap.add_argument("--theme", choices=list(builder.THEMES), default="gold", help="配色主题")
    ap.add_argument("--out", required=True, help="输出目录（成品网页）")
    ap.add_argument("--site", default=None, help="模板 site 目录，缺省用 skill 内置")
    ap.add_argument("--no-demo", action="store_true",
                    help="不跳过设置页（默认打开即进入成品）")
    args = ap.parse_args()

    photos, audios, videos = collect(args.input)

    print("[scan] 识别到素材：")
    print(f"       照片 {len(photos)} 张")
    for p in photos[:12]:
        print(f"         - {p.name}")
    if len(photos) > 12:
        print(f"         ... 另有 {len(photos) - 12} 张")
    print(f"       音频 {len(audios)} 个")
    for a in audios[:6]:
        print(f"         - {a.name}")
    if videos:
        print(f"       视频 {len(videos)} 个（网页版不支持视频，已忽略）")

    if not photos and not audios:
        print("[error] 未找到任何照片或音频，请检查 --input 路径", file=sys.stderr)
        sys.exit(2)

    # 祝福语：显式 > 文件夹名推断
    first_input = Path(args.input[0]).resolve()
    folder_name = first_input.name if first_input.is_dir() else first_input.parent.name
    greeting = guess_greeting(folder_name, args.greeting)

    site = args.site or str(Path(__file__).resolve().parent.parent / "assets" / "site")

    print(f"[build] 主题={args.theme}  祝福语={greeting}")
    builder.build(type("Args", (), {
        "site": site,
        "theme": args.theme,
        "greeting": greeting,
        "photos": [str(p) for p in photos],
        "music": str(audios[0]) if audios else None,
        "auto_play": not args.no_demo,
        "out": args.out,
    })())

    out = Path(args.out).resolve()
    url = f"http://127.0.0.1:8777/?demo=1" if not args.no_demo else "http://127.0.0.1:8777/"
    print("[done] 成品目录:", out)
    print("[done] 启动展示：在该目录执行 `python -m http.server 8777` 后访问")
    print("[done] 访问地址:", url)


if __name__ == "__main__":
    main()
