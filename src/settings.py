# -*- coding: utf-8 -*-
"""玩家设置（目前只有语言）。

桌面版写 `~/.data_shift.json`；网页版（pygbag）走 `localStorage`。
**所有 IO 都包在 try 里**：只读目录、沙箱、网页沙箱都可能失败 —— 设置存不下来也绝不能
拖垮游戏，最差就是「这次选的语言，下次忘了」。

测试用环境变量 `DATA_SHIFT_SETTINGS` 指到临时文件（见 `tests/_act1_common.py`），
不会碰真实的 home 目录。
"""

import json
import os
import sys

_FILENAME = ".data_shift.json"
_KEY = "lang"
_LANGS = ("en", "zh")
_WEB_KEY = "data_shift_lang"


def _path():
    """设置文件路径；网页版返回 None（那边用 localStorage）。"""
    override = os.environ.get("DATA_SHIFT_SETTINGS")
    if override:
        return override
    if sys.platform == "emscripten":
        return None
    try:
        return os.path.join(os.path.expanduser("~"), _FILENAME)
    except Exception:
        return None


def load_lang():
    """上次选的语言（`"en"` / `"zh"`）；没有 / 读不出来 → None。"""
    try:
        if sys.platform == "emscripten":
            import platform as web_platform      # pygbag 注入的 window
            value = web_platform.window.localStorage.getItem(_WEB_KEY)
            return value if value in _LANGS else None
        path = _path()
        if not path or not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as fh:
            value = json.load(fh).get(_KEY)
        return value if value in _LANGS else None
    except Exception:
        return None


def save_lang(code):
    """记住语言。失败就静默放弃（不能因为存不了设置就崩）。"""
    if code not in _LANGS:
        return
    try:
        if sys.platform == "emscripten":
            import platform as web_platform
            web_platform.window.localStorage.setItem(_WEB_KEY, code)
            return
        path = _path()
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({_KEY: code}, fh)
    except Exception:
        pass
