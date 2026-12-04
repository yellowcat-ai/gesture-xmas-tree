#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手势圣诞树定制生成器。

把一个基础主题的 HTML 预置成「打开即成品」的定制版：
祝福语、照片墙、背景音乐、配色全部在生成时写入，最终用户双击 start.bat
即可看到成品，无需再走设置页。

用法示例：
  python build.py \
      --theme gold \
      --greeting "Merry Christmas 2026" \
      --photos D:/img/a.jpg D:/img/b.jpg \
      --music D:/bgm/x.mp3 \
      --out D:/output/my-tree

依赖：仅标准库。图片尺寸用 Pillow（可选，缺失时按 1.0 处理，不影响运行）。
"""
import argparse
import base64
import html as html_mod
import json
import mimetypes
import shutil
import sys
from pathlib import Path

THEMES = {
    "gold": "dream-gold.html",
    "night": "dream.html",
    "classic": "classic.html",
    "ice": "ice.html",
}


def _image_size(path: Path):
    """用标准库读取 PNG/JPEG/GIF/WebP 尺寸，零依赖。"""
    with open(path, "rb") as f:
        head = f.read(32)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        w = int.from_bytes(head[16:20], "big")
        h = int.from_bytes(head[20:24], "big")
        return w, h
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return int.from_bytes(head[6:8], "little"), int.from_bytes(head[8:10], "little")
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        if head[12:16] == b"VP8X":
            w = int.from_bytes(head[24:27], "little") + 1
            h = int.from_bytes(head[27:30], "little") + 1
            return w, h
        if head[12:16] == b"VP8 ":
            return int.from_bytes(head[26:28], "little") & 0x3FFF, int.from_bytes(head[28:30], "little") & 0x3FFF
    if head[:2] == b"\xff\xd8":  # JPEG
        with open(path, "rb") as f:
            data = f.read()
        i = 2
        while i < len(data) - 9:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seglen = int.from_bytes(data[i + 2:i + 4], "big")
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h = int.from_bytes(data[i + 5:i + 7], "big")
                w = int.from_bytes(data[i + 7:i + 9], "big")
                return w, h
            i += 2 + seglen
    return None, None


def img_aspect(path: Path) -> float:
    try:
        w, h = _image_size(path)
        return w / h if w and h else 1.0
    except Exception:
        return 1.0


def to_data_uri(path: Path) -> str:
    data = path.read_bytes()
    mime = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def build(args):
    src_site = Path(args.site)
    out_dir = Path(args.out).resolve()
    theme_file = THEMES[args.theme]
    src_html = src_site / theme_file

    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(src_site, out_dir)

    # 复制首页以外的其他主题页可保留；把定制主题另存为 index.html 作为入口
    target = out_dir / theme_file
    text = target.read_text(encoding="utf-8")

    # 1) 祝福语：同时替换设置页输入框默认值与主标题
    greeting = html_mod.escape(args.greeting, quote=True)
    text = text.replace('placeholder="Merry Christmas" value="Merry Christmas"',
                        f'placeholder="Merry Christmas" value="{greeting}"')
    text = text.replace('<h1 id="main-title">Merry Christmas</h1>',
                        f'<h1 id="main-title">{greeting}</h1>')

    # 2) 照片：转成 data URI 数组，注入预置脚本
    photos = []
    for p in args.photos or []:
        pp = Path(p).resolve()
        if not pp.exists():
            print(f"[warn] 跳过不存在的照片: {pp}", file=sys.stderr)
            continue
        photos.append({"src": to_data_uri(pp), "aspect": img_aspect(pp)})

    # 3) 音乐：转 data URI
    music_uri = None
    if args.music:
        mp = Path(args.music).resolve()
        if mp.exists():
            music_uri = to_data_uri(mp)
        else:
            print(f"[warn] 音乐不存在: {mp}", file=sys.stderr)

    preset = {
        "photos": photos,
        "music": music_uri,
        "autoDemo": bool(args.auto_play),
    }

    inject = """
<script>
/* === 定制预置注入（由 build.py 生成，不要手改） === */
(function () {
    var PRESET = __PRESET_JSON__;
    function apply() {
        if (PRESET.photos && PRESET.photos.length && window.addPhotosToRunningScene) {
            window.addPhotosToRunningScene(PRESET.photos);
        }
        if (PRESET.music) {
            try {
                var audio = new Audio(PRESET.music);
                audio.loop = true;
                audio.volume = 0.5;
                audio.play().catch(function () {});
            } catch (e) {}
        }
        if (PRESET.autoDemo && window.activateInteraction) {
            window.activateInteraction();
        }
    }
    // 等 three 引擎起来后再贴图，最多等 6 秒
    var waited = 0;
    var timer = setInterval(function () {
        if (window.addPhotosToRunningScene || waited > 6000) {
            clearInterval(timer);
            setTimeout(apply, 300);
        }
        waited += 100;
    }, 100);
})();
</script>
""".replace("__PRESET_JSON__", json.dumps(preset, ensure_ascii=False))

    # 插到 </body> 前
    text = text.replace("</body>", inject + "\n</body>")

    # auto_play：追加 ?demo=1 由 start 脚本带参数，这里改写首页入口为直达主题
    index = out_dir / "index.html"
    index.write_text(text, encoding="utf-8")

    # 让 start.bat 直接打开定制入口，并把 demo 开关写进 URL
    for bat_name in ["start.bat"]:
        bat = out_dir / bat_name
        if bat.exists():
            b = bat.read_text(encoding="utf-8", errors="ignore")
            b = b.replace("http://127.0.0.1:8777/", "http://127.0.0.1:8777/?demo=1")
            bat.write_text(b, encoding="utf-8")

    print(f"[ok] 生成完成: {index}")
    print(f"     主题={args.theme}  祝福语={args.greeting}  照片={len(photos)} 张  音乐={'有' if music_uri else '无'}")


def main():
    ap = argparse.ArgumentParser(description="手势圣诞树定制生成器")
    ap.add_argument("--site", default=str(Path(__file__).resolve().parent.parent / "assets" / "site"),
                    help="基础 site 目录")
    ap.add_argument("--theme", choices=list(THEMES), default="gold", help="配色主题")
    ap.add_argument("--greeting", default="Merry Christmas", help="祝福语（≤25 字）")
    ap.add_argument("--photos", nargs="*", default=[], help="照片路径，可多张")
    ap.add_argument("--music", default=None, help="背景音乐路径")
    ap.add_argument("--auto-play", action="store_true", help="打开即自动进入（跳过设置页）")
    ap.add_argument("--out", required=True, help="输出目录")
    args = ap.parse_args()
    build(args)


if __name__ == "__main__":
    main()
