# -*- coding: utf-8 -*-
"""构建网页版（pygbag）到 `web_build/build/web`。

做的事情：
  1. 组装一个干净的 staging 目录（`web_build/`）：`src/` + `web/main.py`；
  2. **预渲染音频**：sfx 与 7 段背景循环导出成 22050Hz 单声道 wav
     （浏览器里现算要慢 5~15 倍，切幕会卡）；
  3. 调用 pygbag 打包成 WebAssembly。

用法（仓库根目录）：
    .venv/Scripts/python.exe build_web.py
产物：
    web_build/build/web/index.html   ← 用任意静态服务器打开
"""

import array
import importlib.util
import os
import shutil
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
STAGE = os.path.join(ROOT, "web_build")
CDN_CACHE = os.path.join(ROOT, "web_cdn")
sys.path.insert(0, ROOT)

from src import sfx                                   # noqa: E402

CDN_BASE = "https://pygame-web.github.io/cdn/"
CDN_ROOT = "/assets-runtime/"      # 站内自托管根路径（改名可顺便绕开旧缓存）
CDN_FILES = (
    "0.9.3/pythons.js",
    "0.9.3/empty.html",
    "0.9.3/empty.ogg",
    "0.9.3/cpythonrc.py",
    "0.9.3/cpython312/main.js",
    "0.9.3/cpython312/main.data",
    "0.9.3/cpython312/main.wasm",
    "vtx.js",
    "vt/xterm.css",
    "vt/xterm.js",
    "vt/xterm-addon-image.js",
    "index-0.9.3-cp312.json",
    "cp312/pygame_ce-2.5.7-cp312-cp312-wasm32_bi_emscripten.whl",
)

try:
    import imageio_ffmpeg                             # 构建期依赖：只用来转 OGG
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:                                     # pragma: no cover - 构建机提示
    FFMPEG = None

APP_W, APP_H = 1088, 800


def write_ogg(path, pcm, rate):
    """原始 PCM → OGG(Vorbis)。pygbag 明确拒绝 wav（`--disable-sound-format-error` 只是绕过检查）。"""
    if not FFMPEG:
        raise SystemExit("缺少 imageio-ffmpeg：先运行 pip install imageio-ffmpeg")
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "s16le",
           "-ar", str(rate), "-ac", "1", "-i", "pipe:0",
           "-c:a", "libvorbis", "-q:a", "4", path]
    subprocess.run(cmd, input=pcm, check=True)


def half_rate(pcm):
    """44100 → 22050：隔点取样。体积减半，这批音效/环境音听不出差别。"""
    src = array.array("h")
    src.frombytes(pcm)
    return array.array("h", src[::2]).tobytes()


def build_audio(dst):
    os.makedirs(dst, exist_ok=True)
    rate = sfx.WEB_RATE
    for name in sfx.SOUNDS:
        write_ogg(os.path.join(dst, "sfx_%s.ogg" % name), half_rate(sfx.build_pcm(name)), rate)
    for name in sfx.MUSIC_TRACKS:
        write_ogg(os.path.join(dst, "music_%s.ogg" % name), half_rate(sfx.build_music(name)), rate)
    total = sum(os.path.getsize(os.path.join(dst, f)) for f in os.listdir(dst))
    print("audio: %d files, %.1f MB" % (len(os.listdir(dst)), total / 1048576.0))


def vendor_segno():
    """segno 是纯 Python：放进 `src/` 随包分发，并把 web 包里的 `import segno` 改掉。

    不能保留顶层 `import segno`：pygbag 的导入钩子看到它就去 PyPI 现装
    （还会拉一串构建依赖，既慢又依赖公网）。改成 `from src import segno` 后纯走本地包。
    """
    spec = importlib.util.find_spec("segno")
    if spec is None:
        raise SystemExit("缺少 segno：先在 .venv 里 pip install segno")
    shutil.copytree(os.path.dirname(spec.origin), os.path.join(STAGE, "src", "segno"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # segno/__init__ 会 import writers，而 writers 依赖 xml.sax（pygbag 的 wasm 标准库没有）。
    # 游戏只调 segno.make 拿矩阵，从不写 SVG/PNG，摘掉 writers 不影响。
    init = os.path.join(STAGE, "src", "segno", "__init__.py")
    text = open(init, encoding="utf-8").read()
    if "from . import writers, utils" not in text:
        raise SystemExit("segno/__init__.py 的写法变了，打包脚本需要同步更新")
    open(init, "w", encoding="utf-8").write(
        text.replace("from . import writers, utils", "from . import utils", 1))
    qr = os.path.join(STAGE, "src", "qr.py")
    src_text = open(qr, encoding="utf-8").read()
    if "\nimport segno" not in src_text:
        raise SystemExit("src/qr.py 里没找到 `import segno`，打包脚本需要同步更新")
    open(qr, "w", encoding="utf-8").write(
        src_text.replace("\nimport segno", "\nfrom src import segno", 1))
    print("segno: vendored into src/ (import rewritten)")


def bundle_cdn(out_dir):
    """把 pygbag 运行时和 pygame wheel 搬进站点，不再依赖 GitHub Pages。

    为什么必须这么做：页面原本从 `pygame-web.github.io` 拉 wasm / Python / pygame wheel，
    国内网络访问 GitHub Pages 经常超时，玩家会一直停在 Loading。

    做法：运行时文件先下载到本地缓存 `web_cdn/`（仅构建时用），再复制到站内
    `CDN_ROOT` 目录；index.html、包索引 JSON、vtx.js、pythons.js 里的绝对 CDN 基址
    全部改成站内绝对路径。用绝对路径而不是相对路径，是因为运行时会拼出
    `.../0.9.3/../vt/xterm.js` 这样的 ES module 说明符，相对写法会直接解析失败。
    """
    sub_dir = CDN_ROOT.strip("/")
    os.makedirs(CDN_CACHE, exist_ok=True)
    for rel in CDN_FILES:
        cached = os.path.join(CDN_CACHE, rel.replace("/", os.sep))
        if not os.path.exists(cached):
            os.makedirs(os.path.dirname(cached), exist_ok=True)
            print("cdn fetch:", rel)
            urllib.request.urlretrieve(CDN_BASE + rel, cached)
        dst = os.path.join(out_dir, sub_dir, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(cached, dst)

    index = os.path.join(out_dir, "index.html")
    text = open(index, encoding="utf-8").read()
    text = (text.replace(CDN_BASE, CDN_ROOT)
                .replace(CDN_ROOT + "0.9.3//", CDN_ROOT + "0.9.3/"))
    open(index, "w", encoding="utf-8").write(text)

    pkg = os.path.join(out_dir, sub_dir, "index-0.9.3-cp312.json")
    data = open(pkg, encoding="utf-8").read().replace(CDN_BASE, CDN_ROOT)
    open(pkg, "w", encoding="utf-8").write(data)

    # 切到后台标签页 / 最小化时挂起 WebAudio。
    # 不挂起的话：浏览器只降频 requestAnimationFrame，音频图照常输出，
    # 玩家切走（甚至只是最小化窗口）后背景音乐还会一直响。
    visibility = (
        '    <script type="application/javascript">\n'
        "    // 页面不可见就挂起声音，回到前台再恢复（切走/最小化后不再有背景音乐）\n"
        '    document.addEventListener("visibilitychange", function () {\n'
        "        var ctx = window.__dsAudioCtx;\n"
        "        if (!ctx) return;\n"
        '        if (document.hidden) { ctx.suspend(); } else { ctx.resume(); }\n'
        "    });\n"
        "    </script>\n"
    )
    if "</head>" not in text:
        raise SystemExit("index.html 里没有 </head>，打包脚本需要同步更新")
    text = text.replace("</head>", visibility + "</head>", 1)
    open(index, "w", encoding="utf-8").write(text)

    # vtx.js / pythons.js 里还硬编码着包索引与 wheel 的 CDN 地址，一并改写
    for rel in ("vtx.js", os.path.join("0.9.3", "pythons.js")):
        p = os.path.join(out_dir, sub_dir, rel)
        s = open(p, encoding="utf-8").read()
        if CDN_BASE in s:
            open(p, "w", encoding="utf-8").write(s.replace(CDN_BASE, CDN_ROOT))

    # 光改 config.cdn 还不够：wasm 运行时里的包索引地址 `PKG_BASE_DEFAULT` 是硬编码的
    # GitHub Pages 地址，唯一能覆盖它的是 `PYGPI` 环境变量
    # （见 pygbag/support/cross/aio/pep0723.py 的 async_repos）。
    # Emscripten 的 ENV 默认是空对象、也没有 JS 侧入口，直接把默认值填进去。
    main_js = os.path.join(out_dir, sub_dir, "0.9.3", "cpython312", "main.js")
    js = open(main_js, encoding="utf-8").read()
    if "var ENV={};" not in js:
        raise SystemExit("main.js 的 ENV 初始化写法变了，打包脚本需要同步更新")
    # 顺带把 WebAudio 上下文暴露到 window：页面切到后台时要靠它挂起声音
    hook = 'if(!SDL.audioContext)throw"Web Audio API is not available!";'
    if js.count(hook) != 1:
        raise SystemExit("main.js 的音频初始化写法变了，打包脚本需要同步更新")
    js = js.replace("var ENV={};", 'var ENV={"PYGPI":"%s"};' % CDN_ROOT, 1)
    js = js.replace(hook, hook + "window.__dsAudioCtx=SDL.audioContext;", 1)
    open(main_js, "w", encoding="utf-8").write(js)

    total = sum(os.path.getsize(os.path.join(dp, f))
                for dp, _, fs in os.walk(os.path.join(out_dir, sub_dir)) for f in fs)
    print("cdn: self-hosted at %s, %.1f MB" % (CDN_ROOT, total / 1048576.0))


def main():
    if os.path.isdir(STAGE):
        shutil.rmtree(STAGE)

    shutil.copytree(os.path.join(ROOT, "src"), os.path.join(STAGE, "src"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copy2(os.path.join(ROOT, "web", "main.py"), os.path.join(STAGE, "main.py"))
    vendor_segno()
    build_audio(os.path.join(STAGE, "src", "assets", "audio"))

    cmd = [sys.executable, "-m", "pygbag", "--build",
           "--width", str(APP_W), "--height", str(APP_H),
           "--title", "DATA SHIFT", "--ume_block", "0",
           "main.py"]
    print(" ".join(cmd))
    subprocess.run(cmd, cwd=STAGE, check=True)
    out_dir = os.path.join(STAGE, "build", "web")
    bundle_cdn(out_dir)
    print("web build ->", out_dir)


if __name__ == "__main__":
    main()
