# -*- coding: utf-8 -*-
"""界面绘制：所有 draw_* 都在这里，第一个参数是 Game 实例。

改界面不用翻游戏逻辑，改逻辑也不会碰画法。只读 Game 的属性，不修改任何游戏状态。

布局（逻辑画布 1360×1000）：
    0~840     世界（30×30 生成环，正中 25×25 主网格，圣坛是中间 21×21）
    840~1360  状态面板（血量 / 进度 / 脏格 / 红怪数；捡到道具后再出 4 格物品栏与 21×21 进度图）
    12~48     顶部 HUD  ·  830~900 内心独白  ·  918 键位与提示  ·  940~ 系统消息
"""

import math
import re
from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:            # 只为 IDE 补全与类型检查，运行时不执行，不会造成循环 import
    from src.game import Game

from src import sprites, story
from src.lang import T, TK
from src.config import (
    BOARD_PUSH, BOARDS,
    BAG_SLOTS, CELL, CLEAR_WAVE_WIDTH, C_ACCENT, C_ALTAR, C_BG, C_BG_GRID, C_CELL_BLACK,
    C_BAG_SLOT, C_CELL_LINE, C_CELL_WHITE, C_DIM, C_ERASING, C_ITEM,
    C_MONSTER, C_MUST,
    C_OUTLINE, C_PURPLE, C_YELLOW, C_GREEN, C_MIRAGE, C_CORE, C_CORE_BROKEN,
    C_OLDMAN, C_PANEL, C_PANEL_LINE, C_RING,
    C_BOX, C_PAPER, C_TEXT, C_WARN,
    C_THREAD, C_THREAD_DIM, C_THREAD_GLOW,
    DIRTY, DARK_MODULE, DARK_MODULE_LEAD, DLG_BOTTOM, DLG_BOX, DLG_CPS, DLG_FONT, DLG_LINE_H,
    DLG_MIN_ROWS, DLG_PAD,
    ERASE_CAST, ERASING, FORMAT_HOLD_TIME, GRID_N, SCAN_TIME,
    GRID_ORIGIN, GRID_PX, HEALTH_LOW, HEALTH_MAX, HEALTH_WARN, HINT_Y, HUD_X, HUD_Y,
    INTRO_FALL, INTRO_PRINT, INTRO_SHOW,
    INTRO_TOTAL, MIRAGE_ALPHA_MAX, MIRAGE_FADE, MIRAGE_RADIUS, MONO_CPS,
    MONO_FADE_IN, MONO_FADE_OUT, MONO_FONT, MONO_LINE_H, MONO_MAX_ROWS,
    PANEL_H, PANEL_PAD, PANEL_W, PANEL_X, PANEL_Y,
    OLDMAN_HP, OLDMAN_REVIVE_TIME, SPAWN_ORIGIN,
    SPAWN_PX, STAIN_LIMIT, SWORD_RANGE, SWORD_SWING_TIME, TARGET_N, TOAST_LIFT,
    TARGET_OFFSET, THREAT_Y, TIME_SLOW_CD, DASH_CD, DECOY_CD, VALID, WHITE, WINDOW_H, WINDOW_W,
    TEACH_TIME, TEACH_FADE_IN, TEACH_FADE_OUT, TEACH_PULSE_HZ, TEACH_LOOP,
    TEACH_PLATE_W, TEACH_PLATE_H, TEACH_DEMO_CELL, AWAKEN_DESC_W
)
from src.grid import cell_center, cell_to_rect, target_rect
from src.qr import ERROR_TOLERANCE, finder_cores

PLAY_W = PANEL_X             # 左侧世界区域的宽度
PANEL_INNER = PANEL_W - PANEL_PAD * 2


# ==== 开始页 ====
#
# 开始页不放任何「玩法解释」，只做三件事：
#   1. 背景是一张**正在被写出来的真码**（和圣坛同一个生成器），一眼看出这游戏在干什么；
#   2. 标题有一道扫描带慢慢扫过、偶尔错位一帧，像一行被读坏的数据；
#   3. 按键说明做成键帽（[J] DARK 而不是「[J] 制造黑域」一大串字）。
# 所有文字都用已有文案，没有新台词。

TITLE_CELL = 26                                  # 背景水印每格像素（21×26 = 546）
TITLE_CODE_Y = 428                               # 水印中心（下缘 701，正好让开键帽那一行）
TITLE_GROW = 1.7                                 # 「写出来」用多久（秒）
# 标题下那行小字。原来写的是「ACT 1」—— 但这一页是**整局**的封面（五幕、也包含通关后回到这里），
# 标幕号既多余又不对。留空 = 不画；想放一句副标题就改这里。
TITLE_SUB = ""
TITLE_LANG_Y = 664
HINT_TOP_Y = 84                                  # 系统提示放在「圣坛上面」这一条线上（2026-12-01 作者：底部容易漏）                               # 封面上的语言按钮（2026-11-30：从暂停菜单挪过来）
C_RULE = (72, 104, 140)                          # 标题下那条细线（比面板线亮一档，才看得见）
C_CODE_FAR = (26, 42, 62)                        # 水印墨色：只比底色亮一点，是纹理不是图案
C_CODE_NEAR = (58, 88, 124)                      # 扫描带经过时被点亮的墨色

_TITLE_CACHE = {}


def _title_code():
    """开始页背景那张码：**就是本局要复原的那一张**（作者 2026-11-14 定）。

    以前是「每次启动现抽一张、和这一局的码无关」（2026-11-12 的结论）；
    内容固定成 `config.QR_CONTENT` 之后，封面 / 棋盘 / 终幕那张卡是同一张码 ——
    于是宣传图、预告、截图里那张码，扫出来和玩家结局扫出来的是**同一句话**。

    用真码而不是随机点阵，是因为三个定位图案一眼就能认出「这是个码」，
    和游戏里那座圣坛是同一个东西。进程内缓存是必须的 —— 每帧现算会掉帧。
    """
    mat = _TITLE_CACHE.get("code")
    if mat is None:
        from src import qr                        # 延迟导入：只有开始页需要
        mat, _ = qr.generate_target()             # 内容固定，所以每局每启动都一样
        _TITLE_CACHE["code"] = mat
    return mat


def _title_scanlines():
    """CRT 细横纹：一次性画好再整张贴，逐行现画会掉帧。"""
    surf = _TITLE_CACHE.get("lines")
    if surf is None:
        surf = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        for y in range(0, WINDOW_H, 3):
            pygame.draw.line(surf, (0, 0, 0, 26), (0, y), (WINDOW_W, y))
        _TITLE_CACHE["lines"] = surf
    return surf


def _draw_title_code(g: "Game", s, t):
    """背景水印：从左上往右下逐格「写」出来，写完之后有一道扫描带反复扫过。"""
    mat = _title_code()
    full = TARGET_N * TITLE_CELL
    x0 = (WINDOW_W - full) // 2
    y0 = TITLE_CODE_Y - full // 2
    grow = min(1.0, t / TITLE_GROW)              # 0 → 1：写出来的进度
    band = (t * 0.16) % 1.0 * full               # 扫描带在纸上自上而下走
    for r in range(TARGET_N):
        row = mat[r]
        y = y0 + r * TITLE_CELL
        near_band = abs(y - y0 - band) < TITLE_CELL * 1.4
        delay = r / (TARGET_N - 1)               # 行延迟：一行一行往下写
        for c in range(TARGET_N):
            if not row[c]:
                continue
            if grow * 1.12 < delay + c * 0.004:  # 同一行里从左往右再拖一点
                continue
            k = 0.5 + 0.5 * math.sin(t * 1.2 - (r + c) * 0.28)   # 呼吸
            col = tuple(int(C_CODE_FAR[i] + (C_CODE_NEAR[i] - C_CODE_FAR[i]) * (0.35 * k)) for i in range(3))
            if near_band:
                col = tuple(min(255, v + 16) for v in col)
            s.fill(col, pygame.Rect(x0 + c * TITLE_CELL, y, TITLE_CELL, TITLE_CELL))


def _title_word(g: "Game"):
    """标题的三张图（主字 / 青色残影 / 暗影），只渲染一次。

    「DATA」白、「SHIFT」青：一个词两种色，从标题就把「数据」和「移位」分开，
    也比整行纯白更像这个世界的字。
    """
    imgs = _TITLE_CACHE.get("word")
    if imgs is None:
        parts = (("DATA", C_TEXT), ("SHIFT", C_ACCENT))
        gap = g.f_big.size(" ")[0]
        widths = [g.f_big.size(w)[0] for w, _ in parts]
        size = (sum(widths) + gap * (len(parts) - 1), g.f_big.get_height())
        main = pygame.Surface(size, pygame.SRCALPHA)
        ghost = pygame.Surface(size, pygame.SRCALPHA)
        shadow = pygame.Surface(size, pygame.SRCALPHA)
        x = 0
        for (word, color), w in zip(parts, widths):
            main.blit(g.f_big.render(word, True, color), (x, 0))
            ghost.blit(g.f_big.render(word, True, C_ACCENT), (x, 0))
            shadow.blit(g.f_big.render(word, True, (6, 10, 18)), (x, 0))
            x += w + gap
        imgs = (main, ghost, shadow)
        _TITLE_CACHE["word"] = imgs
    return imgs


def title_lang_rects(g):
    """封面上两个语言按钮的矩形：`[("en", rect), ("zh", rect)]`。

    绘制和点击共用这一份布局，改位置只改 `TITLE_LANG_Y`。
    每个标签用**它自己那套字体**渲染（英文的自带字体没有中文字形）。
    """
    opts = (("en", "ENGLISH"), ("zh", "中文"))
    pad, gap = 30, 16
    widths = [g.font_in(code).size(label)[0] + pad for code, label in opts]
    total = sum(widths) + gap
    x = (WINDOW_W - total) // 2
    out = []
    for (code, label), w in zip(opts, widths):
        out.append((code, pygame.Rect(x, TITLE_LANG_Y - 17, w, 34)))
        x += w + gap
    return out


def _draw_title_word(g: "Game", s, t):
    """标题：暗影托底 → 两道错位青色残影（每 2.6 秒抖一下）→ 主字 → 一条扫描线扫过。"""
    main, ghost, shadow = _title_word(g)
    rect = main.get_rect(center=(WINDOW_W // 2, 326))

    shadow.set_alpha(170)                          # 把白字从码纹里「抬」起来
    s.blit(shadow, rect.move(0, 3))

    phase = t % 2.6
    jitter = int(6 * math.sin(phase * 62)) if phase < 0.13 else 0   # 偶尔错位一帧
    for dx, alpha in ((-5 - jitter, 95), (5 + jitter, 65)):
        ghost.set_alpha(alpha)
        s.blit(ghost, rect.move(dx, 0))
    s.blit(main, rect)

    # 扫描线：一条亮线从头往下走，走出标题就从头再来
    span = rect.height + 30
    sy = rect.top - 15 + int((t * 120) % span)
    line = pygame.Surface((rect.width + 60, 3), pygame.SRCALPHA)
    line.fill((*C_ACCENT, 70))
    s.blit(line, (rect.left - 30, sy))


def _draw_title_rule(s):
    """标题下面那条细线：中间一颗小菱形，两边各一段。"""
    cx, y = WINDOW_W // 2, 398
    for left, right in ((cx - 220, cx - 16), (cx + 16, cx + 220)):
        pygame.draw.line(s, C_RULE, (left, y), (right, y))
        pygame.draw.line(s, C_RULE, (left, y + 1), (right, y + 1))
    pygame.draw.polygon(s, C_ACCENT, [(cx, y - 5), (cx + 5, y), (cx, y + 5), (cx - 5, y)])


def _keycap(s, g: "Game", key, x, cy, color=C_ACCENT):
    """一颗键帽：暗底 + 一像素边 + 底沿一道亮边（看着有厚度）。返回右边缘 x。"""
    img = g.f_small.render(key, True, color)
    box = pygame.Rect(x, cy - 14, img.get_width() + 18, 28)
    s.fill(C_CELL_BLACK, box)
    pygame.draw.rect(s, C_PANEL_LINE, box, 1)
    pygame.draw.line(s, C_CODE_NEAR, (box.left + 1, box.bottom - 1), (box.right - 2, box.bottom - 1))
    s.blit(img, img.get_rect(center=box.center))
    return box.right


def _draw_call_bubble(g: "Game", s, ox, oy):
    """T 呼叫提示：老者头顶一个小的对话气泡，里面是键帽 [T] + CALL 标签。

    比原来那句荧光大字轻得多：白底气泡 + 黑键帽 + 短标签，像场景里的元素
    而不是 UI 横幅。`bob` 让它轻微上下浮，不至于死贴在那儿。
    """
    key_img = g.f_small.render("T", True, C_ACCENT)
    key_w = key_img.get_width() + 18                  # 与 _keycap 的键帽宽一致
    label = g.f_small.render(T("TALK"), True, C_CELL_BLACK)
    pad_x, pad_y, gap = 10, 6, 8
    bw = pad_x + key_w + gap + label.get_width() + pad_x
    bh = 28 + pad_y * 2

    bob = int(2 * math.sin(g.anim_t * 2.4))           # 轻微上下浮

    bubble = pygame.Rect(0, 0, bw, bh)
    bubble.center = (ox, oy - 42 + bob)
    # 贴近边缘时夹在窗口内，避免气泡出界
    bubble.left = max(bubble.left, 6)
    bubble.right = min(bubble.right, WINDOW_W - 6)
    bubble.top = max(bubble.top, 6)

    # 尾巴：白色小三角，尖端指向老者头顶
    tx = min(max(ox, bubble.left + 8), bubble.right - 8)
    pygame.draw.polygon(s, C_CELL_WHITE,
                        [(tx - 4, bubble.bottom - 1), (tx + 4, bubble.bottom - 1), (tx, bubble.bottom + 5)])

    # 气泡主体
    pygame.draw.rect(s, C_CELL_WHITE, bubble, border_radius=8)
    pygame.draw.rect(s, C_CELL_LINE, bubble, 1, border_radius=8)

    # 键帽 [T] + 标签 CALL
    right = _keycap(s, g, "T", bubble.left + pad_x, bubble.centery, color=C_ACCENT)
    s.blit(label, label.get_rect(midleft=(right + gap, bubble.centery)))


def _draw_title_enter(g: "Game", s, t):
    """进场提示：一个呼吸的框（不硬闪），右边一颗跟着闪的光标。"""
    label = g.f_main.render(T("PRESS ENTER TO START"), True, C_TEXT)
    box = pygame.Rect(0, 0, label.get_width() + 56, 46)
    box.center = (WINDOW_W // 2, 596)
    k = 0.5 + 0.5 * math.sin(t * 2.4)                    # 0 → 1 呼吸
    s.fill(C_CELL_BLACK, box)
    pygame.draw.rect(s, C_ACCENT if k > 0.45 else C_PANEL_LINE, box, 1)
    s.blit(label, label.get_rect(center=(box.centerx - 7, box.centery)))
    if int(t * 2.2) % 2 == 0:                            # 闪烁光标
        s.fill(C_ACCENT, pygame.Rect(box.right - 27, box.centery - 9, 3, 18))


def _draw_title_controls(g: "Game", s, cy):
    """键位说明：键帽 + 右侧一列短词，一行排开。"""
    items = (("WASD", "MOVE"), ("SHIFT", "ANOMALY"), ("J", "DARK"), ("K", "ERASE"))
    gap_key, gap_group = 12, 38
    spans = [(g.f_small.size(k)[0] + 18, g.f_main.size(T(v))[0]) for k, v in items]
    total = sum(kw + gap_key + lw for kw, lw in spans) + gap_group * (len(items) - 1)
    x = (WINDOW_W - total) // 2
    for (key, label), (kw, lw) in zip(items, spans):
        right = _keycap(s, g, key, x, cy)
        img = g.f_main.render(T(label), True, C_TEXT)
        s.blit(img, img.get_rect(midleft=(right + gap_key, cy)))
        x = right + gap_key + lw + gap_group


def draw_title(g: "Game"):
    s = g.screen
    t = g.menu_t                                   # TITLE 里一直在走，回来重开会重播
    s.fill(C_BG)
    for x in range(0, WINDOW_W, CELL):
        pygame.draw.line(s, C_BG_GRID, (x, 0), (x, WINDOW_H))
    for y in range(0, WINDOW_H, CELL):
        pygame.draw.line(s, C_BG_GRID, (0, y), (WINDOW_W, y))

    _draw_title_code(g, s, t)
    s.blit(_title_scanlines(), (0, 0))              # CRT 细横纹：把水印压回背景层

    _draw_title_word(g, s, t)
    _draw_title_rule(s)
    if TITLE_SUB:                                    # 副标题：留空就什么都不画
        center_txt(g, TITLE_SUB, (WINDOW_W // 2, 436), g.f_main, C_ERASING)

    _draw_title_enter(g, s, t)
    for code, rect in title_lang_rects(g):           # 语言：当前那个描边 + 亮色
        cur = (g.lang == code)
        s.fill(C_CELL_BLACK, rect)
        pygame.draw.rect(s, C_ACCENT if cur else C_PANEL_LINE, rect, 1)
        label = "ENGLISH" if code == "en" else "中文"
        img = g.font_in(code).render(label, True, C_ACCENT if cur else C_DIM)
        s.blit(img, img.get_rect(center=rect.center))
    _draw_title_controls(g, s, 720)

    center_txt(g, T("ESC: QUIT      F1: DEBUG"), (WINDOW_W // 2, 838), g.f_small, C_DIM)

    # 四角括号：把整块画面框住，暗示「你现在看到的也是一块被读出来的东西」
    m, L = 34, 46
    for (px, py, dx, dy) in ((m, m, 1, 1), (WINDOW_W - m, m, -1, 1),
                            (m, WINDOW_H - m, 1, -1), (WINDOW_W - m, WINDOW_H - m, -1, -1)):
        pygame.draw.line(s, C_PANEL_LINE, (px, py), (px + L * dx, py), 2)
        pygame.draw.line(s, C_PANEL_LINE, (px, py), (px, py + L * dy), 2)


# ==== 世界 ====

def draw_world(g: "Game"):
    s = g.screen
    b = g.board
    s.fill(C_BG)

    for x in range(0, PLAY_W, CELL):
        pygame.draw.line(s, C_BG_GRID, (x, 0), (x, WINDOW_H))
    for y in range(0, WINDOW_H, CELL):
        pygame.draw.line(s, C_BG_GRID, (0, y), (PLAY_W, y))

    draw_dashed_rect(s, pygame.Rect(SPAWN_ORIGIN, (SPAWN_PX, SPAWN_PX)), color=C_RING)
    _draw_boards(g, s, g.board)

    # ---- 开场：完整码铺出 → 碎 → 只剩脚下一小片 ----
    in_intro = g.intro_t > 0
    if in_intro:
        if not g.burst_done:
            _draw_intro_code(g, s)
        elif g.hint_alpha > 0:
            _draw_ghost(g, s)                 # 只剩脚下 5×5 那一小片
    else:
        _draw_mirage(g, s)

    # 绿框：本轮必涂格。照出来才看得见
    for (r, c) in b.must:
        if b.revealed(r, c):
            pygame.draw.rect(s, C_MUST, _cell_screen_rect(b, r, c), 2)

    if g.act >= 5 and g.state in ("BATTLE", "SCAN"):
        _draw_error_blocks(g, s)

    _draw_board_lines(g, s, g.board)
    _draw_crack_shadow(g, s, g.board)

    # 格子状态（都跟着所属板块的推开偏移走，否则会脱离石板）
    for r in range(GRID_N):
        srow = b.state[r]
        for c in range(GRID_N):
            st = srow[c]
            if st == VALID:
                s.fill(C_CELL_BLACK, _cell_screen_rect(b, r, c))
            elif st == DIRTY:
                s.blit(g.stain_tile, _cell_screen_rect(b, r, c).topleft)
            elif st == ERASING:
                rect = _cell_screen_rect(b, r, c)
                s.fill(C_ERASING, rect)
                k = 1.0 - b.erase_t[r][c] / ERASE_CAST
                inset = int(CELL * 0.5 * (1.0 - k))
                if inset > 0:
                    s.fill(C_CELL_WHITE, rect.inflate(-2 * inset, -2 * inset))
    for (r, c) in b.flash:
        kind = b.flash_kind.get((r, c))
        surf = {"purple": g.flash_surf_purple, "scribe": g.flash_surf_scribe}.get(kind, g.flash_surf)
        s.blit(surf, _cell_screen_rect(b, r, c).topleft)

    _draw_core_marks(g, s)
    _draw_thread(g, s)                      # 界丝黑点 + 跨缝通道

    # 圣坛边框：平时暗框；清屏阶段跟着光脉动
    frame = (target_rect() if getattr(g, "intro_t", 0) > 0 else altar_rect(b)).inflate(6, 6)
    if g.state in ("CLEAR", "REWARD"):
        k = (math.cos(g.glow_t * 6.0) + 1.0) * 0.5
        pygame.draw.rect(s, mix(C_ALTAR, C_ACCENT, k), frame, 3)
    else:
        pygame.draw.rect(s, C_ALTAR, frame, 2)

    # 清屏的圆形波 / 奖励阶段的光扩散（都裁在世界区域内）
    if g.wave_r > 0 and g.state == "CLEAR":
        old = s.get_clip()
        s.set_clip(pygame.Rect(0, 0, PLAY_W, WINDOW_H))
        pygame.draw.circle(s, C_ACCENT, frame.center, int(g.wave_r), CLEAR_WAVE_WIDTH)
        s.set_clip(old)
    if g.state == "REWARD" and g.reward_phase == "spread":
        _draw_spread(g, s)

    # 道具
    for it in g.items:
        _draw_item(g, s, it)

    # 红怪（战斗单位 + 过场里的两只）
    for r in g.scene_reds:
        sprites.draw_red(s, r.pos.x, r.pos.y, r.radius, g.anim_t, r.phase,
                         look=g.player.pos if g.player else None)
    for m in g.monsters:
        look = cell_center(*m.target) if m.target is not None else (
            g.player.pos if g.player is not None else None)
        mx, my = _pos_screen(b, m.pos)
        sprites.draw_red(s, mx, my, m.radius, g.anim_t, m.phase,
                         hunting=(m.mode == "hunt"), look=look,
                         glow=g.red_glow, base=m.color,
                         dark=sprites._mix(m.color, C_CELL_BLACK, 0.52))

    # 第三幕的黄怪：同一套画法，黄色。盯上玩家（挨过打）时才套环
    for y in g.yellows:
        look = g.oldman.pos if (g.oldman is not None and not g.oldman.down) else g.player.pos
        yx, yy = _pos_screen(b, y.pos)
        sprites.draw_red(s, yx, yy, y.radius, g.anim_t, y.phase,
                         hunting=y.hunting, look=look, glow=g.red_glow, base=y.color,
                         dark=sprites._mix(y.color, C_CELL_BLACK, 0.52),
                         ring=sprites._mix(y.color, (255, 255, 255), 0.45))

    # 第四幕的紫怪：同样的画法，换一套色（它不追人，只盯着线）
    for pu in g.purples:
        look = cell_center(*pu.target) if pu.target is not None else (
            g.player.pos if g.player is not None else None)
        ux, uy = _pos_screen(b, pu.pos)
        sprites.draw_red(s, ux, uy, pu.radius, g.anim_t, pu.phase,
                         hunting=False, look=look, glow=g.red_glow, base=pu.color,
                         dark=sprites._mix(pu.color, C_CELL_BLACK, 0.50))

    # 第二幕的绿怪：同样的画法，绿色（吃一片 3×3，体型比红怪大）
    for gr in g.greens:
        look = cell_center(*gr.target) if gr.target is not None else (
            g.player.pos if g.player is not None else None)
        gx, gy = _pos_screen(b, gr.pos)
        sprites.draw_red(s, gx, gy, gr.radius, g.anim_t, gr.phase,
                         hunting=(gr.mode == "hunt"), look=look, glow=g.red_glow,
                         base=gr.color, dark=sprites._mix(gr.color, C_CELL_BLACK, 0.52))

    # 诱饵：一个假黑格方块 + 头顶血条（2026-11-16 升级成有血量的独立实体）
    for dc in g.decoys:
        if dc.dead:
            continue
        px, py = _cell_screen_center(b, *dc.cell)
        # 方块本体（比普通格子更「实」，一眼认出是诱饵）
        pygame.draw.rect(s, C_GREEN, pygame.Rect(px - 11, py - 11, 22, 22), border_radius=3)
        pygame.draw.rect(s, C_CELL_BLACK, pygame.Rect(px - 11, py - 11, 22, 22), 1, border_radius=3)
        # 头顶血条：宽 24、高 4，红底 + 剩余绿
        bar_w = 24
        frac = dc.hp / float(dc.max_hp)
        bx = px - bar_w // 2
        by = py - 20
        pygame.draw.rect(s, C_CELL_BLACK, pygame.Rect(bx, by, bar_w, 4))
        pygame.draw.rect(s, C_GREEN, pygame.Rect(bx, by, int(bar_w * frac), 4))

    # 老者同理：他从第一帧就站在那儿（只有走了以后才不画）
    if g.oldman is not None and not g.oldman.gone:
        _draw_oldman(g, s)

    # 开场动画期间不画玩家（角色会浮在碎码中间）
    if not in_intro:
        draw_player(g, s)

    if g.state in ("SCAN", "ALTAR2_SCAN"):            # 收尾：一束光把码读出去
        _draw_scan(g, s)

    _draw_toasts(g, s)                               # 嘀咕：飘在头顶，不挡、不冻世界

    # 碎片画在最上层：先炸开、再被吸回脚下（塌完就只剩那一片灰）
    if g.debris:
        _draw_debris(g, s)

    # 威胁台词（红怪的狠话）
    if g.threat_t > 0:
        _draw_threat(g, s)


def _board_rect(b, name):
    """一块板块在屏幕上的矩形。**没接回来的会被推开 1 格**（`config.BOARD_PUSH`）。

    这就是「裂缝」的全部实现：缝不是格子，是两块被推开的板块之间空出来的那一条底色。
    所以裂着的圣坛占 23×23，拼好了才是 21×21 —— 面积真的变小，不是画个黑线糊过去。
    """
    r0, c0, r1, c1 = BOARDS[name]
    pdy, pdx = BOARD_PUSH[name]
    f = b.push_frac(name)                                   # 1 = 还推着，0 = 已归位
    dy, dx = int(pdy * f * CELL), int(pdx * f * CELL)
    oy, ox = TARGET_OFFSET
    return pygame.Rect(GRID_ORIGIN[0] + (ox + c0) * CELL + dx,
                       GRID_ORIGIN[1] + (oy + r0) * CELL + dy,
                       (c1 - c0 + 1) * CELL, (r1 - r0 + 1) * CELL)


def altar_rect(b):
    """整座圣坛当前占的矩形：四块（含被推开的那几块）的并集。

    全拼好时它就等于 21×21 的 `target_rect()`；还裂着时更大。圣坛边框照着它画。
    """
    r = None
    for name in BOARDS:
        rr = _board_rect(b, name)
        r = rr if r is None else r.union(rr)
    return r


def _cell_screen_center(b, r, c):
    """格子 (r, c) 的**视觉**屏幕坐标（含所属板块被推开的那一格偏移）。

    逻辑上格子永远是格心（`cell_center`），但板块分离时整块被推开 1 格，
    所以画界丝通道得用这里的坐标，否则通道会短一截、连不到对面板块。
    """
    cx, cy = cell_center(r, c)
    name = b.board_of(r, c)
    if name is not None:
        pdy, pdx = BOARD_PUSH[name]
        f = b.push_frac(name)
        cx += int(pdx * f * CELL)
        cy += int(pdy * f * CELL)
    return cx, cy


def _cell_screen_rect(b, r, c):
    """格子 (r, c) 的**视觉**矩形（含板块推开偏移）。

    所有「站在板块上的格子内容」（黑域、脏格、必须格、鬼影、核心标记等）都得用这里画，
    否则板块分离时它们会脱离石板、悬浮在虚空里（2026-11-17 修）。
    """
    cx, cy = _cell_screen_center(b, r, c)
    return pygame.Rect(int(cx - CELL // 2), int(cy - CELL // 2), CELL, CELL)


def _pos_screen(b, pos):
    """把逻辑屏幕坐标（`cell_center` 系）转成视觉屏幕坐标（加所属板块推开偏移）。

    怪物 / 界丝这些用连续 `pos`（可能是格间）画的，就用它按「最近的格」查偏移。
    """
    r = int(round((pos.y - GRID_ORIGIN[1] - CELL // 2) / CELL))
    c = int(round((pos.x - GRID_ORIGIN[0] - CELL // 2) / CELL))
    name = b.board_of(r, c)
    if name is None:
        return pos.x, pos.y
    pdy, pdx = BOARD_PUSH[name]
    f = b.push_frac(name)
    return pos.x + int(pdx * f * CELL), pos.y + int(pdy * f * CELL)


def _draw_boards(g, s, b):
    """圣坛的底面：**四个板块**（2026-11-14 第一幕重做）。

    四块**都是白石板**（作者 2026-11-14 定：不要做成蓝的）。裂着和拼好的区别只有两件事：
    没接回来的**被推开一格**（于是中间空出一条底色 —— 那就是裂缝），以及踩不上去。
    缝里没有格子，所以玩家踩不到一个不存在的地方。
    """
    # 开场那一拍，码是**完整的**（碎是后面的事）：先铺回一整块 21×21，别让四块石板提前露出来。
    if getattr(g, "intro_t", 0) > 0:
        s.fill(C_CELL_WHITE, target_rect())
        return
    # ⚠️ 故意**不铺满**整个 25×25：石板之间那条空出来的地方要露出世界底面的暗格，
    # 那才是「缝」—— 底下的地面从裂口里透出来。铺满了就只是一块深色而已（第一版就是这样）。
    # 四块**都是白石板**（2026-11-14 作者定）：裂着还是拼好，石头的颜色不变，
    # 变的只有「能不能踩上去」和那条缝。所以这里不再按开/关分色。
    for name in BOARDS:
        s.fill(C_CELL_WHITE, _board_rect(b, name))


def _open_qr(b, tr, tc):
    """QR 坐标的这一格是不是「能写的圣坛」（在某块已接回的板块里）。"""
    if not (0 <= tr < TARGET_N and 0 <= tc < TARGET_N):
        return False
    for name, (r0, c0, r1, c1) in BOARDS.items():
        if r0 <= tr <= r1 and c0 <= tc <= c1:
            return name in b.open_boards
    return False


def _draw_crack_shadow(g, s, b):
    """缝的暗边：石板朝着缝的那一侧压一道内阴影。

    只有 1 格宽的缝在深蓝底上很容易被看成「两条线」；压了阴影之后它是**坑** ——
    石板的边缘往下沉，光从上打过来，边缘自然是最暗的。
    """
    if getattr(g, "intro_t", 0) > 0:                        # 开场不画缝：那时候码是整的
        return
    dark = (8, 13, 22)
    t = 3
    for name, (r0, c0, r1, c1) in BOARDS.items():
        rect = _board_rect(b, name)
        sides = {
            "top": [(r0 - 1, c) for c in range(c0, c1 + 1)],
            "bottom": [(r1 + 1, c) for c in range(c0, c1 + 1)],
            "left": [(r, c0 - 1) for r in range(r0, r1 + 1)],
            "right": [(r, c1 + 1) for r in range(r0, r1 + 1)],
        }
        for side, cells in sides.items():
            inner = [(r, c) for (r, c) in cells if 0 <= r < TARGET_N and 0 <= c < TARGET_N]
            if inner and all(_open_qr(b, r, c) for (r, c) in inner):
                continue                                # 这一侧紧贴着另一块接回来的石板：无缝
            if side == "top":
                s.fill(dark, pygame.Rect(rect.left, rect.top, rect.width, t))
            elif side == "bottom":
                s.fill(dark, pygame.Rect(rect.left, rect.bottom - t, rect.width, t))
            elif side == "left":
                s.fill(dark, pygame.Rect(rect.left, rect.top, t, rect.height))
            else:
                s.fill(dark, pygame.Rect(rect.right - t, rect.top, t, rect.height))


def _draw_board_lines(g, s, b):
    """网格线只画在板块内部（缝里没有线 —— 那不是格子）。"""
    if getattr(g, "intro_t", 0) > 0:                        # 开场：整张码是完整的
        for i in range(TARGET_N + 1):
            x = GRID_ORIGIN[0] + (TARGET_OFFSET[1] + i) * CELL
            y = GRID_ORIGIN[1] + (TARGET_OFFSET[0] + i) * CELL
            pygame.draw.line(s, C_CELL_LINE, (x, GRID_ORIGIN[1] + TARGET_OFFSET[0] * CELL),
                             (x, GRID_ORIGIN[1] + (TARGET_OFFSET[0] + TARGET_N) * CELL))
            pygame.draw.line(s, C_CELL_LINE, (GRID_ORIGIN[0] + TARGET_OFFSET[1] * CELL, y),
                             (GRID_ORIGIN[0] + (TARGET_OFFSET[1] + TARGET_N) * CELL, y))
        return
    for name, (r0, c0, r1, c1) in BOARDS.items():
        rect = _board_rect(b, name)
        col = C_CELL_LINE
        for i in range(c1 - c0 + 2):
            x = rect.left + i * CELL
            pygame.draw.line(s, col, (x, rect.top), (x, rect.bottom))
        for j in range(r1 - r0 + 2):
            y = rect.top + j * CELL
            pygame.draw.line(s, col, (rect.left, y), (rect.right, y))


def _draw_core_marks(g, s):
    """第二幕起：三块定位图案的「核心」（中心 3×3）各画一个淡色四角标记。

    用途是让玩家一眼知道「这 9 格是要守住的」—— 核心被怪物破坏（哪怕 1 格），
    整块板块就分离。核心完好的板子用 `C_CORE` 淡蓝；正在分离的板子用 `C_CORE_BROKEN`
    红、并随动画呼吸闪烁，把「这里出事了」拍在脸上。
    """
    if g.act < 2 or g.state not in ("BATTLE", "SCAN", "A2_OPEN"):
        return
    for name, cells in finder_cores().items():
        broken = name in g.board.detached
        col = C_CORE_BROKEN if broken else C_CORE
        if broken:                                   # 分离中：呼吸闪烁，别让玩家看漏
            k = 0.5 + 0.5 * math.sin(g.anim_t * 6.0)
            col = tuple(int(a + (b - a) * k) for a, b in zip(C_CORE_BROKEN, (255, 255, 255)))
        for (r, c) in cells:
            rect = _cell_screen_rect(g.board, r, c).inflate(-5, -5)
            pygame.draw.rect(s, col, rect, 2)


def _draw_thread(g, s):
    """界丝：固定黑点（暗模块）上停着一根淡青细丝；活动通道画成一条跨缝的丝线。

    黑点只在第二幕起有界丝（`g.thread_on_cell`）；通道是 `g.thread_bridge` 里那两格的连线。
    """
    if g.act < 2:
        return
    # 黑点上的界丝：一根细丝 + 一圈淡光，微微上下浮（呼吸感）
    r, c = g.board.thread_cell()
    px, py = _cell_screen_center(g.board, r, c)
    if g.thread_on_cell:
        bob = math.sin(g.anim_t * 3.0) * 2.0
        cx, cy = px, py + bob
        glow = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*C_THREAD, 60), (CELL // 2, CELL // 2), CELL // 2)
        s.blit(glow, (cx - CELL // 2, cy - CELL // 2))
        pygame.draw.line(s, C_THREAD, (cx - 8, cy), (cx + 8, cy), 2)
        pygame.draw.circle(s, C_THREAD_GLOW, (int(cx), int(cy)), 3)
    else:
        # 还没长出来：一个很淡的暗点提示「这里会长东西」
        pygame.draw.circle(s, C_THREAD_DIM, (px, py), 2)
    # 活动通道：一块彩色长方形「桥板」，横跨整条缝，两端踩在各自板块上
    if g.thread_bridge is not None:
        (r0, c0), (r1, c1) = g.thread_bridge["cells"]
        x0, y0 = _cell_screen_center(g.board, r0, c0)
        x1, y1 = _cell_screen_center(g.board, r1, c1)
        # 通道必须**轴对齐**（玩家只能上下左右走）：跨垂直缝就水平，跨水平缝就垂直。
        # 板块是斜向推开的（比如 BL 往左下），但通道只取「沿缝方向」的那个分量，
        # 忽略垂直方向的多余偏移，否则通道会跟着斜。
        if r0 == r1:                       # 左右相邻 → 垂直缝 → 通道水平
            y0 = y1 = (y0 + y1) / 2
        else:                              # 上下相邻 → 水平缝 → 通道垂直
            x0 = x1 = (x0 + x1) / 2
        _draw_bridge_plank(s, x0, y0, x1, y1)


def _draw_bridge_plank(s, x0, y0, x1, y1):
    """界丝通道：一块长方形彩色桥板，从起点格中心铺到对面格中心。

    宽度约一格（`CELL - 8`），长度随两端视觉距离（缝越宽桥越长）。
    用两层：暗底描边 + 淡青亮面 + 中央一条高光丝，看起来是「铺出来的通道」而不是一根线。
    """
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    if length < 1.0:
        return
    ux, uy = dx / length, dy / length          # 通道方向单位向量
    nx, ny = -uy, ux                           # 法向（垂直方向）
    half_w = (CELL - 8) / 2.0                  # 半宽

    # 四个角（沿通道方向的首尾 + 垂直方向的两侧）
    corners = [
        (x0 + nx * half_w, y0 + ny * half_w),
        (x1 + nx * half_w, y1 + ny * half_w),
        (x1 - nx * half_w, y1 - ny * half_w),
        (x0 - nx * half_w, y0 - ny * half_w),
    ]
    # 暗底（描边 + 桥板暗面）
    pygame.draw.polygon(s, C_THREAD_DIM, corners)
    # 亮面：往里收 2px，露出暗边当描边
    inner = [
        (x0 + nx * (half_w - 2), y0 + ny * (half_w - 2)),
        (x1 + nx * (half_w - 2), y1 + ny * (half_w - 2)),
        (x1 - nx * (half_w - 2), y1 - ny * (half_w - 2)),
        (x0 - nx * (half_w - 2), y0 - ny * (half_w - 2)),
    ]
    pygame.draw.polygon(s, (*C_THREAD, 180), inner)
    # 中央一条高光丝：沿通道方向的一根亮线
    pygame.draw.line(s, C_THREAD_GLOW, (x0, y0), (x1, y1), 2)
    # 两端各一个小圆点，标出「接在哪两块板上」
    pygame.draw.circle(s, C_THREAD_GLOW, (int(x0), int(y0)), 3)
    pygame.draw.circle(s, C_THREAD_GLOW, (int(x1), int(y1)), 3)


def _draw_error_blocks(g, s):
    """第五幕：把「坏掉的码字」标出来（红框）。

    没有这个标记，玩家面对一堆随机图案根本不知道哪块坏了、该修哪块 ——
    而这一幕的全部玩法就是「决定放弃哪几块」，所以必须让他看得见。
    """
    for mods in g.cw_modules.values():
        bad = [(r, c, dark) for (r, c, dark) in mods
               if ((g.board.state[r][c] != VALID) if dark else (g.board.state[r][c] != WHITE))]
        if not bad:
            continue
        for (r, c, dark) in bad:
            _damage_cell(s, cell_to_rect(r, c))


_DAMAGE_WASH = None


def _damage_cell(s, rect, size=6):
    """坏格：一层淡红水洗 + 四角 2px 角标。

    只画细边在 1x 下几乎看不见（试过 1px 四角，截图里要盯才找得到）；
    整圈 2px 红框又太吵，会和绿框（必涂格）抢。淡红水洗 + 角标是这两者中间那档：
    一眼扫得到，但不至于像 UI 弹窗。
    """
    global _DAMAGE_WASH
    if _DAMAGE_WASH is None:
        _DAMAGE_WASH = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        _DAMAGE_WASH.fill((*C_MONSTER, 44))
    s.blit(_DAMAGE_WASH, rect.topleft)
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    for (px, py, dx, dy) in ((x, y, 1, 1), (x + w - 2, y, -1, 1),
                             (x, y + h - 2, 1, -1), (x + w - 2, y + h - 2, -1, -1)):
        pygame.draw.line(s, C_MONSTER, (px, py), (px + dx * size, py), 2)
        pygame.draw.line(s, C_MONSTER, (px, py), (px, py + dy * size), 2)


def _draw_toasts(g, s):
    """嘀咕：玩家头顶上方的一行小字，2 秒淡掉。

    为什么不做成框（作者 2026-11-14）：框占半屏，一次涂错就挡住要涂的那片；
    而且它一出现世界就得停。反馈类不需要仪式感，需要的是**看得见、又不碍事**。
    所以：贴着头顶、带 1px 暗描边（白格上也读得清）、不做背景板。
    """
    if not g.toasts:
        return
    px, py = _cell_screen_center(g.board, *g.player.cell)
    top = GRID_ORIGIN[1] + 12
    for i, (text, t, life, who) in enumerate(g.toasts):
        fade = min(1.0, t / 0.12, max(0.0, (life - t) / 0.5))
        if fade <= 0.02:
            continue
        col = C_OLDMAN if who == story.OLD_MAN else C_ACCENT
        lines = [ln for ln in T(text).split("\n") if ln.strip()]
        if not lines:
            continue
        block_h = len(lines) * 18
        y0 = py - TOAST_LIFT - i * 22 - block_h
        if y0 < top:                                 # 贴着上边：改画到脚下，别顶进 HUD
            y0 = py + 26 + i * 22
        for k, line in enumerate(lines):
            img = g.f_small.render(line, True, col)
            sh = g.f_small.render(line, True, C_CELL_BLACK)
            rect = img.get_rect(center=(px, y0 + 9 + k * 18))
            rect.x = max(GRID_ORIGIN[0] + 6,
                         min(rect.x, GRID_ORIGIN[0] + GRID_PX - rect.w - 6))
            img.set_alpha(int(255 * fade))
            sh.set_alpha(int(200 * fade))
            s.blit(sh, (rect.x + 1, rect.y + 1))
            s.blit(img, rect)


def _draw_scan(g, s):
    """扫描束：从上往下把整张码读一遍。

    已经扫过的部分压一层冷光（"读过了"），前沿是一道亮线。
    这是全游戏唯一一次「光从上往下走」—— 清屏波是从中心往外扩，两者不会混。
    """
    rect = target_rect()
    k = min(1.0, g.scan_t / float(SCAN_TIME)) if SCAN_TIME > 0 else 1.0
    y = rect.top + int(rect.height * k)
    if k > 0:
        band = pygame.Surface((rect.width, max(1, y - rect.top)), pygame.SRCALPHA)
        band.fill((*C_ACCENT, 26))
        s.blit(band, (rect.left, rect.top))
    pygame.draw.line(s, C_ACCENT, (rect.left, y), (rect.right, y), 3)
    halo = pygame.Surface((rect.width, 10), pygame.SRCALPHA)
    halo.fill((*C_ACCENT, 70))
    s.blit(halo, (rect.left, y - 5))


def _intro_glitch(tr, tc, t, rate=34):
    """颤动阶段的 bit flip：每帧约 3% 的模块闪白。

    用坐标 + 时间的哈希，不存状态 —— 这样抖动是「这一格这一刻该不该闪」，
    而不是一串要维护的随机数；也让同一帧重画（截图 / 测试）结果一致。
    """
    h = (tr * 73856093) ^ (tc * 19349663) ^ (int(t * 40.0) * 83492791)
    return (h & 1023) < rate


def _draw_intro_code(g, s):
    """开场前 1.5 秒：一条扫描线从上往下把整张码印出来，印完开始颤。"""
    t = INTRO_TOTAL - g.intro_t
    orr, occ = TARGET_OFFSET
    if t < DARK_MODULE_LEAD:                     # 第一拍：暗模块先单独亮一下
        dr, dc = DARK_MODULE
        s.fill(C_CELL_BLACK, cell_to_rect(orr + dr, occ + dc))
        return

    span = max(0.01, INTRO_PRINT - DARK_MODULE_LEAD)
    p = min(1.0, (t - DARK_MODULE_LEAD) / span)
    front = p * (TARGET_N + 1.0)                 # 印到第几行（浮点；末尾稍微超扫，保证印满）
    shaking = g.shake_t > 0
    for tr in range(TARGET_N):
        if tr > front:
            break
        row = g.target[tr]
        for tc in range(TARGET_N):
            if not row[tc]:
                continue
            if shaking and _intro_glitch(tr, tc, t):
                continue                         # 颤动：这一格这一帧闪白
            s.fill(C_CELL_BLACK, cell_to_rect(orr + tr, occ + tc))

    if p < 1.0:                                  # 还在印：扫描线 + 上方一层光晕
        rows = min(front, TARGET_N - 1.0)
        y = int(GRID_ORIGIN[1] + (occ + rows + 1.0) * CELL)
        x0 = GRID_ORIGIN[0] + occ * CELL
        w = TARGET_N * CELL
        halo = pygame.Surface((w, 18), pygame.SRCALPHA)
        halo.fill((*C_ACCENT, 46))
        s.blit(halo, (x0, y - 18))
        s.fill(C_ACCENT, pygame.Rect(x0, y - 1, w, 3))


def _debris_col(k):
    """碎片在这一刻的颜色：黑（the Dark）→ 灰（异象那个灰）→ 白（底色）。

    塌陷途中变灰是关键：这样「码碎了」和「异象亮着」是同一种颜色语言，
    碎片收完，脚下那片灰就接上了。
    """
    if k <= 0.55:
        a, b, u = C_CELL_BLACK, C_MIRAGE, k / 0.55
    else:
        a, b, u = C_MIRAGE, C_CELL_WHITE, (k - 0.55) / 0.45
    return tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))


def _draw_debris(g, s):
    """塌陷：冲击环 + 白闪 + 缩小的碎片。

    ⚠️ 全部裁在**棋盘矩形**里：碎片和冲击环跑出圣坛边界会糊到右侧面板和褐色背景上，
    看起来像 bug 而不是「炸开」。裁掉之后，这一下就只发生在「地上那张码」的范围里。
    """
    k = min(1.0, max(0.0, (INTRO_TOTAL - g.intro_t - INTRO_SHOW) / INTRO_FALL))
    cx, cy = getattr(g, "burst_center", (WINDOW_W / 2.0, WINDOW_H / 2.0))
    old_clip = s.get_clip()
    s.set_clip(pygame.Rect(GRID_ORIGIN, (GRID_PX, GRID_PX)))

    if k < 0.08:                                  # 炸开那一下的白闪（4 帧）
        a = int(120 * (1.0 - k / 0.08))
        flash = pygame.Surface((TARGET_N * CELL, TARGET_N * CELL), pygame.SRCALPHA)
        flash.fill((255, 255, 255, a))
        s.blit(flash, (GRID_ORIGIN[0] + TARGET_OFFSET[1] * CELL,
                       GRID_ORIGIN[1] + TARGET_OFFSET[0] * CELL))
    if k < 0.45:                                  # 冲击环：从脚下荡出去，前 45% 散完
        u = k / 0.45
        col = tuple(int(C_ACCENT[i] + (C_CELL_WHITE[i] - C_ACCENT[i]) * u) for i in range(3))
        pygame.draw.circle(s, col, (int(cx), int(cy)), int(60 + 620 * u), 2)

    for d in g.debris:
        scale = d[4] if len(d) > 4 else 1.0
        dk = d[5] if len(d) > 5 else 0.0
        size = max(2, int(CELL * scale))
        rect = pygame.Rect(int(d[0] - size / 2.0), int(d[1] - size / 2.0), size, size)
        s.fill(_debris_col(dk), rect)
    s.set_clip(old_clip)


def _draw_ghost(g, s):
    """灰码淡入：**只画脚下 5×5**（醒来时只剩这一小片）。"""
    b = g.board
    g.ghost.set_alpha(g.hint_alpha)
    orr, occ = TARGET_OFFSET
    pr, pc = g.player.cell
    for tr in range(TARGET_N):
        row = g.target[tr]
        for tc in range(TARGET_N):
            if not row[tc]:
                continue
            r, c = orr + tr, occ + tc
            if b.state[r][c] != 0:
                continue
            if max(abs(r - pr), abs(c - pc)) > MIRAGE_RADIUS:
                continue
            s.blit(g.ghost, cell_to_rect(r, c).topleft)


def _draw_mirage(g, s):
    """异象灰域：只画「照出来了、该黑、还是白」的格子，越接近 5 秒越淡。"""
    b = g.board
    for r in range(GRID_N):
        for c in range(GRID_N):
            if not b.revealed(r, c):
                continue
            k = b.reveal[r][c] / MIRAGE_FADE
            g.mirage_tile.set_alpha(int(MIRAGE_ALPHA_MAX * k))
            s.blit(g.mirage_tile, cell_to_rect(r, c).topleft)


def _draw_oldman(g, s):
    om = g.oldman
    if g.act >= 3 and om.down:                       # 第三幕：他被打倒了
        _draw_revive_ring(g, s, om)                  # 环先画，压在身体底下
        sprites.draw_oldman_down(s, om, g.anim_t)
        _draw_revive_hint(g, s, om)                  # [H] 最后画，盖在最上面
        return
    sprites.draw_oldman(s, om, g.anim_t)
    if g.act == 3:                                   # 只有第三幕他会挨咬；第四幕没人咬他，别画假血条
        _draw_oldman_hp(g, s, om)


def _draw_oldman_hp(g, s, om):
    """他头顶一根细血条。**只有第三幕有** —— 前两幕他打不到，画出来只是噪音。"""
    if om.hurt_t > 0:                                # 被咬那一下整体泛红（加色，不遮住他）
        s.fill((70, 0, 18), pygame.Rect(int(om.pos.x) - 14, int(om.pos.y) - 12, 28, 26),
               special_flags=pygame.BLEND_RGB_ADD)
    w, h = 34, 5
    box = pygame.Rect(int(om.pos.x) - w // 2, int(om.pos.y) - 26, w, h)
    frac = max(0.0, om.hp / float(OLDMAN_HP))
    col = C_MONSTER if frac <= 0.3 else C_OLDMAN
    s.fill(C_CELL_BLACK, box)
    s.fill(col, pygame.Rect(box.x + 1, box.y + 1, max(0, int((w - 2) * frac)), h - 2))
    pygame.draw.rect(s, C_OUTLINE, box, 1)


def _draw_revive_ring(g, s, om):
    """他倒下时脚下那圈：平时是一圈暗环，按住 H 的时候按进度长出青色弧。"""
    r = 20
    cx, cy = int(om.pos.x), int(om.pos.y) + 2
    box = pygame.Rect(cx - r, cy - r, r * 2, r * 2)
    pygame.draw.circle(s, C_PANEL_LINE, (cx, cy), r, 2)
    frac = g.revive_t / float(OLDMAN_REVIVE_TIME) if OLDMAN_REVIVE_TIME > 0 else 0.0
    if frac > 0:
        pygame.draw.arc(s, C_ACCENT, box, math.radians(90), math.radians(90 + 360 * min(frac, 1.0)), 3)


def _draw_revive_hint(g, s, om):
    """头顶的 [H]：闪一下再暗一下，别做成一直亮着的常驻 UI。"""
    cx, cy = int(om.pos.x), int(om.pos.y) - 32
    if cy < GRID_ORIGIN[1] + 12:                     # 他在最上面那一行：提示改画到脚下
        cy = int(om.pos.y) + 44
    k = (math.sin(g.anim_t * 3.4) + 1.0) * 0.5
    img = g.f_main.render("[H]", True, C_TEXT if k > 0.45 else C_OLDMAN)
    s.blit(img, img.get_rect(center=(cx, cy)))


def _draw_item(g, s, it):
    rise = int((1.0 - it.t) * 22)
    sprites.draw_item(s, it.kind, it.pos.x, it.pos.y, g.anim_t, rise)
    # 小标签压在道具上方：图标已经认得出，但第一幕需要玩家一眼知道「这是 BAG / MAP / SWORD」
    label = {"bag": "BAG", "map": "MAP", "sword": "SWORD"}.get(it.kind, "")
    img = g.f_tiny.render(T(label), True, C_ITEM)
    s.blit(img, img.get_rect(center=(int(it.pos.x), int(it.pos.y) + rise - 23)))


def _draw_threat(g, s):
    """红怪的狠话：屏幕中央偏上，全大写、猩红。"""
    img = g.f_mid.render(T(story.THREAT), True, C_MONSTER)
    rect = img.get_rect(center=(PLAY_W // 2, THREAT_Y)).inflate(56, 24)
    plate = pygame.Surface(rect.size, pygame.SRCALPHA)
    plate.fill((0, 0, 0, 150))
    s.blit(plate, rect.topleft)
    s.blit(img, img.get_rect(center=rect.center))


def _draw_spread(g, s):
    """奖励收尾：圣坛的光扩散到整个世界。"""
    old = s.get_clip()
    s.set_clip(pygame.Rect(0, 0, PLAY_W, WINDOW_H))
    cx, cy = target_rect().center
    r = int(g.spread_r)
    g.spread_surf.fill((0, 0, 0, 0))
    pygame.draw.circle(g.spread_surf, (*C_ACCENT, 54), (cx, cy), r)
    pygame.draw.circle(g.spread_surf, (*C_ACCENT, 220), (cx, cy), r, 4)
    s.blit(g.spread_surf, (0, 0))
    s.set_clip(old)


def draw_player(g: "Game", s):
    p = g.player
    # 对话前「自己走过去」那段也要迈步：不然人是一格一格瞬移，像被闪过去（2026-11-29）
    moving = g.input.dir4() is not None or (g.state == "DIALOG" and g.dlg_phase == "approach")
    # 玩家站在分离板块上时，视觉上要跟着板块一起被推开（否则悬浮在虚空里）
    px, py = _cell_screen_center(g.board, *p.cell)
    sprites.draw_sequencer(s, px, py, p.facing, g.anim_t, moving,
                           glow=g.glow, has_bag=g.has_bag,
                           has_sword=g.has_sword,
                           swing=(g.swing_t / SWORD_SWING_TIME) if g.swing_t > 0 else 0.0)
    if g.swing_t > 0 and g.has_sword:                # 挥剑：身前一道弧，很快消失（没剑不画）
        _draw_swing(g, s)
    if g.fill_t > 0:                                 # 按住 J 写格式格：脚下长出一圈进度
        _draw_fill_ring(g, s, pygame.Vector2(px, py))


def _draw_fill_ring(g, s, pos):
    """格式信息要「按住」才写得动 —— 这一圈就是他正在写的那一笔。

    用和救人（`_draw_revive_ring`）同一套语言：暗环打底，青色弧按进度长。
    没有它玩家会以为按键坏了（普通格明明一点就成）。
    """
    r = 16
    cx, cy = int(pos.x), int(pos.y) + 12             # 落在脚下一圈，上半圈压在袍子上
    box = pygame.Rect(cx - r, cy - r, r * 2, r * 2)
    pygame.draw.circle(s, mix(C_ACCENT, C_CELL_BLACK, 0.45), (cx, cy), r, 2)
    frac = min(1.0, g.fill_t / float(FORMAT_HOLD_TIME)) if FORMAT_HOLD_TIME > 0 else 1.0
    # 从**脚底**往两侧对称长：像水位上涨，也避开脸和手
    half = math.pi * frac
    foot = math.pi * 1.5
    pygame.draw.arc(s, C_ACCENT, box, foot - half, foot, 2)
    pygame.draw.arc(s, C_ACCENT, box, foot, foot + half, 2)


def _draw_swing(g: "Game", s):
    """挥砍的弧：朝面向那边甩出去，随 swing_t 变淡。"""
    p = g.player
    k = g.swing_t / SWORD_SWING_TIME if SWORD_SWING_TIME > 0 else 0.0
    # pygame.draw.arc 是数学角（0 右 / 90 上 / -90 下 / 180 左），
    # 与 sprites._draw_sword_arm 里 cos/sin 直接算屏幕坐标（90=下）相反，上下别写反。
    ang = {0: 90, 1: -90, 2: 180, 3: 0}[p.facing]
    r = SWORD_RANGE * (0.7 + 0.3 * (1.0 - k))
    cx, cy = _cell_screen_center(g.board, *p.cell)
    a0 = math.radians(ang - 42)
    a1 = math.radians(ang + 42)
    box = pygame.Rect(cx - r, cy - r, r * 2, r * 2)
    col = C_TEXT if k > 0.5 else C_ERASING
    pygame.draw.arc(s, col, box, min(a0, a1), max(a0, a1), 3)


def draw_dashed_rect(s, rect, dash=12, color=C_CELL_LINE):
    for x in range(rect.left, rect.right, dash * 2):
        x2 = min(x + dash, rect.right)
        pygame.draw.line(s, color, (x, rect.top), (x2, rect.top))
        pygame.draw.line(s, color, (x, rect.bottom), (x2, rect.bottom))
    for y in range(rect.top, rect.bottom, dash * 2):
        y2 = min(y + dash, rect.bottom)
        pygame.draw.line(s, color, (rect.left, y), (rect.left, y2))
        pygame.draw.line(s, color, (rect.right, y), (rect.right, y2))

# ==== HUD / 右侧面板 ====


def txt(g: "Game", text, pos, font, color, right=False):
    img = font.render(text, True, color)
    g.screen.blit(img, img.get_rect(topright=pos) if right else img.get_rect(topleft=pos))


def center_txt(g: "Game", text, pos, font, color):
    img = font.render(text, True, color)
    g.screen.blit(img, img.get_rect(center=pos))


def mix(a, b, k):
    return (int(a[0] + (b[0] - a[0]) * k),
            int(a[1] + (b[1] - a[1]) * k),
            int(a[2] + (b[2] - a[2]) * k))


def draw_bar(g: "Game", rect, frac, color, back=(12, 20, 32)):
    s = g.screen
    s.fill(back, rect)
    w = int(rect.w * max(0.0, min(1.0, frac)))
    if w > 0:
        s.fill(color, pygame.Rect(rect.x, rect.y, w, rect.h))
    pygame.draw.rect(s, C_PANEL_LINE, rect, 1)


def _draw_objective(g: "Game"):
    """第一幕的「看这里」：进度 / 灰域会褪 / 卡住提示，**都用同一块位置**。

    没有它，玩家只能从右侧面板的「黑域 0 / 34」自己反推「我要把这整块补满」——
    2026-11-27 真人试玩反馈「不知道怎么玩」。第一次放在窗口顶边，反馈「位置太偏，注意不到」，
    所以挪到圣坛上沿之上（y=84）、加底板、用主字号；三条教学消息轮流占用这一块，
    玩家的眼睛只需要盯一个地方，不用在屏幕四角找字。
    """
    if g.act != 1 or g.state in ("DEAD", "END"):
        return
    # 第一幕的**所有**提醒只用这一块：系统提示 > 操作提示 > 灰域会褪 > 教程步骤 > 进度。
    # 2026-11-27 作者反馈：顶部「还差 34 格」+ 底部「试试 [SHIFT]」一上一下，眼睛来回跑很累。
    if g.hint_t > 0 and g.hint_text:
        text, col = T(g.hint_text), C_WARN
    elif g.prompt_text and g.prompt_text != story.PROMPT_CALL:
        # 呼喊提示本身是老者头顶的气泡（贴着角色），不在这条上重复
        text, col = T(g.prompt_text), C_ACCENT
    elif g.fade_tip_t > 0:                                   # 第一次照出灰域：灰会褪
        text, col = T(story.FADE_TIP), C_ACCENT
    elif g.state == "FREE_ROAM" and not g.talked:
        # 60 秒兜底逃出教程（或任何没说过话就到了这里的情况）：过不了关的原因说清楚
        text, col = T(story.TUT_TALK_FIRST), C_ACCENT
    elif g.state == "TUTORIAL":                              # 教程五步：说话 → 照 → 写 → 写错 → 擦掉
        if not g.talked:
            step = 1
        elif not g.looked:
            step = 2
        elif not g.taught_write:
            step = 3
        elif not g.stain_demoed:
            step = 4
        else:
            step = 5
        text = T((story.TUT_STEP1, story.TUT_STEP2, story.TUT_STEP3,
                  story.TUT_STEP4, story.TUT_STEP5)[step - 1])
        col = C_TEXT
    else:
        owed = len(g.must) - g.board.progress()
        if owed <= 0:
            return
        text = T("FILL THIS SLAB  %d LEFT" % owed)
        col = C_ACCENT if g.obj_flash_t > 0 else C_TEXT
    img = g.f_main.render(text, True, col)
    pad_x, pad_y = 20, 7
    plate = pygame.Rect(0, 0, img.get_width() + pad_x * 2, img.get_height() + pad_y * 2)
    plate.center = (PLAY_W // 2, 84)
    veil = pygame.Surface(plate.size, pygame.SRCALPHA)
    veil.fill((8, 14, 22, 180))
    g.screen.blit(veil, plate.topleft)
    pygame.draw.rect(g.screen, C_PANEL_LINE, plate, 1, border_radius=8)
    g.screen.blit(img, img.get_rect(center=plate.center))


def draw_hud(g: "Game"):
    s = g.screen
    b = g.board

    _draw_objective(g)

    # ---- 顶部 ----
    txt(g, T("ALTAR II") if g.act >= 6 else T("ACT %d" % g.act),
        (HUD_X, HUD_Y + 2), g.f_main, C_TEXT)
    if g.state in ("BATTLE", "CLEAR", "REWARD", "DEAD"):
        txt(g, T("TIME %02d:%02d" % (int(g.elapsed) // 60, int(g.elapsed) % 60)),
            (PLAY_W - 24, HUD_Y + 6), g.f_small, C_DIM, right=True)
    txt(g, T("[ESC] MENU"), (WINDOW_W - 24, HUD_Y + 6), g.f_small, C_DIM, right=True)

    # ---- 右侧面板 ----
    panel = pygame.Rect(PANEL_X, PANEL_Y, PANEL_W, PANEL_H)
    s.fill(C_PANEL, panel)
    pygame.draw.rect(s, C_PANEL_LINE, panel, 1)
    x = PANEL_X + PANEL_PAD

    hp = g.health
    # 三档：正常青绿 / 60% 以下转黄（预警）/ 35% 以下转红（快死了）。
    # 原来只有 30% 一档，玩家在 55% 时看到的还是「一切正常」的青绿 —— 太晚。
    if hp <= HEALTH_LOW:
        hp_col = C_MONSTER
    elif hp <= HEALTH_WARN:
        hp_col = C_WARN
    else:
        hp_col = C_ACCENT
    txt(g, T("HEALTH"), (x, 96), g.f_small, C_DIM)
    txt(g, "%d%%" % hp, (x + PANEL_INNER, 92), g.f_panel, hp_col, right=True)
    draw_bar(g, pygame.Rect(x, 126, PANEL_INNER, 24), hp / float(HEALTH_MAX), hp_col)

    done = b.progress()
    total = len(b.must) or 1
    if g.act >= 6:                                    # 第二圣坛：只报还差几格
        txt(g, T("DARK"), (x, 196), g.f_small, C_DIM)
        txt(g, "%d / %d" % (done, total), (x + PANEL_INNER, 192), g.f_panel, C_TEXT, right=True)
        draw_bar(g, pygame.Rect(x, 226, PANEL_INNER, 18), done / float(total), C_TEXT)
        txt(g, T("NO MONSTERS"), (x, 280), g.f_small, C_ACCENT)
        txt(g, T("IT READS WHEN IT IS WHOLE"), (x, 312), g.f_small, C_DIM)
        pygame.draw.line(s, C_PANEL_LINE, (x, 396), (x + PANEL_INNER, 396))
        if g.has_bag:
            _draw_bag(g, s, x, 412)
        _draw_abilities(g, s, x, 590)
        _draw_bottom(g, s)
        return
    if g.act >= 5:                                    # 第五幕：唯一的数字是「错了几块」
        eff = g.act5_errors()
        fr = g.frame_broken()
        col = C_MONSTER if (fr or eff > ERROR_TOLERANCE) else C_ACCENT
        txt(g, T("FRAME") if fr else T("ERRORS"), (x, 196), g.f_small,
            C_MONSTER if fr else C_DIM)
        txt(g, ("%d" % fr) if fr else ("%d / %d" % (eff, ERROR_TOLERANCE)),
            (x + PANEL_INNER, 192), g.f_panel, col, right=True)
        draw_bar(g, pygame.Rect(x, 226, PANEL_INNER, 18),
                 min(1.0, eff / float(ERROR_TOLERANCE + 1)), col)
        if fr:
            # 第五幕他在场：骨架归他，玩家不用管这一头 —— 所以别写「坏了」，
            # 写「他在补」。同一行字承担「现在为什么还不能读」的解释。
            txt(g, T("HE'S ON THE FRAME") if (g.oldman is not None and not g.oldman.gone)
                else T("THE FRAME IS BROKEN"), (x, 252), g.f_small, C_MONSTER)
        else:
            txt(g, T("IT READS AT %d OR LESS" % ERROR_TOLERANCE), (x, 252), g.f_small, C_DIM)
        # 第五幕没有脏格（第四幕起「盲格跳过」），这一行不画。
        txt(g, T("RED ON FIELD"), (x, 340), g.f_small, C_DIM)
        txt(g, str(len(g.monsters)), (x + PANEL_INNER, 336), g.f_panel,
            C_MONSTER if g.monsters else C_TEXT, right=True)
        txt(g, T("PURPLE ON FIELD"), (x, 372), g.f_small, C_DIM)
        txt(g, str(len(g.purples)), (x + PANEL_INNER, 368), g.f_panel,
            C_PURPLE if g.purples else C_TEXT, right=True)
        pygame.draw.line(s, C_PANEL_LINE, (x, 396), (x + PANEL_INNER, 396))
        if g.has_bag:
            _draw_bag(g, s, x, 412)
        _draw_abilities(g, s, x, 590)
        _draw_bottom(g, s)
        return
    # 第三幕：老者把格式信息写完之后，剩下的格**全是玩家自己欠的** —— 这时候只报「还差几格」，
    # 报 x/y 玩家看不出该干嘛（HUD 上 121/126 和 10/126 一样没用）。
    owe = max(0, total - done)
    awaiting_fill = g.act == 3 and g.scribe_done_said and owe > 0   # 只有第三幕是他写你欠
    txt(g, T("FILL") if awaiting_fill else T("DARK"), (x, 196), g.f_small,
        C_MONSTER if awaiting_fill else C_DIM)
    txt(g, ("%d" % owe) if awaiting_fill else ("%d / %d" % (done, total)),
        (x + PANEL_INNER, 192), g.f_panel, C_MONSTER if awaiting_fill else C_TEXT, right=True)
    draw_bar(g, pygame.Rect(x, 226, PANEL_INNER, 18), done / float(total),
             C_MONSTER if awaiting_fill else C_TEXT)

    # 脏格：本幕**累计**涂错格数，擦掉不减；超过额度就转红（那时每次扣血）
    # 第四幕起「按住 J 只扫灰域、盲格跳过」，已不再产生脏格（A4_NO_STAIN），
    # 这一行从第四幕起永远是 0 / 10 —— 只在还讲这条规则的前三幕显示。
    stains = b.stains
    if g.act <= 3:
        st_col = C_MONSTER if stains > STAIN_LIMIT else (C_WARN if stains > STAIN_LIMIT * 0.7 else C_TEXT)
        txt(g, T("STAINS"), (x, 280), g.f_small, C_DIM)
        txt(g, "%d / %d" % (stains, STAIN_LIMIT), (x + PANEL_INNER, 276), g.f_panel, st_col, right=True)

    txt(g, T("RED ON FIELD"), (x, 340), g.f_small, C_DIM)
    txt(g, str(len(g.monsters)), (x + PANEL_INNER, 336), g.f_panel,
        C_MONSTER if g.monsters else C_TEXT, right=True)

    # 第三幕的追兵是**黄怪**（它们冲着老者来），紫怪 2026-11-16 起延后到第四幕才刷。
    # 这里原来写 `act >= 2` 挂紫怪，第三幕会一直显示「场上紫怪 0」，而真正的黄怪没地方显示。
    if g.act == 3:
        txt(g, T("YELLOW ON FIELD"), (x, 372), g.f_small, C_DIM)
        txt(g, str(len(g.yellows)), (x + PANEL_INNER, 368), g.f_panel,
            C_YELLOW if g.yellows else C_TEXT, right=True)
    elif g.act >= 4:
        txt(g, T("PURPLE ON FIELD"), (x, 372), g.f_small, C_DIM)
        txt(g, str(len(g.purples)), (x + PANEL_INNER, 368), g.f_panel,
            C_PURPLE if g.purples else C_TEXT, right=True)

    pygame.draw.line(s, C_PANEL_LINE, (x, 396), (x + PANEL_INNER, 396))

    if g.has_bag:
        _draw_bag(g, s, x, 412)

    _draw_abilities(g, s, x, 590)

    _draw_bottom(g, s)


def _draw_bottom(g, s):
    """底部那一层：键位表 / 心声 / 系统提示。第五幕的 HUD 提前 return，所以抽出来复用。"""
    # ---- 底部：键位 + 提示 + 系统消息 ----
    if g.state == "DIALOG":
        pass                                    # 对话框自带 ENTER 提示，底部别再摆键位表
    elif g.state == "TUTORIAL":
        # 教程期的提醒**只在顶部那一块**（`_draw_objective`）：第一步/第二步/第三步连按键一起写，
        # 底部再来一句「试试 [SHIFT]」就是同一句话说两遍（2026-11-27 作者要求合并）。
        pass
    elif g.state != "SCAN":                     # 扫描时世界只剩那一束光，别摆键位
        # 常驻键位表（C6：关键键别只弹一次，错过就卡住）
        keys = T("[WASD] MOVE   [SHIFT] ANOMALY   [J] DARK   [K] ERASE   [T] TALK")
        if g.act >= 6:                          # 第二圣坛：只有走、看、写；骨架不许擦
            keys = T("[WASD] MOVE   [SHIFT] ANOMALY   [J] DARK")
        elif g.act >= 5:                        # 第五幕：只修，不再有"扫"的新东西
            keys = T("[WASD] MOVE   [SHIFT] ANOMALY   [J] DARK   [K] ERASE")
        elif g.act >= 4:                        # 第四幕换动词：按住 J 扫灰域
            keys = T("[WASD] MOVE   [SHIFT] ANOMALY   HOLD [J] SWEEP   [K] ERASE")
        if g.act < 6:                           # 第二圣坛不再挂剑 / 界丝 / 技能键
            if g.act >= 3 and g.has_sword:
                keys += T("   [U] SWORD")      # 第三幕才有剑，别在前两幕挂着让人按
            if g.act >= 2:
                keys += T("   [I] BRIDGE")     # 第二幕起：界丝搭跨缝通道
            # 道具（2026-11-16）：每幕解锁一个，键位随解锁追加
            if g.has_time_slow:
                keys += T("   [E] HOLD")
            if g.has_dash:
                keys += T("   [Q] DASH")
            if g.has_decoy:
                keys += T("   [F] DECOY")
        txt(g, keys, (HUD_X, HINT_Y), g.f_small, C_ERASING)

    # 操作提示：**不挂在上面的状态分支里** —— 教程相位（`TUTORIAL`）也要画老者头顶的 T 气泡。
    # 2026-11-28 前这两层各自的判断（`g.act != 1` + 只在非 TUTORIAL 分支）叠在一起，
    # 让第一幕的 `PRESS [T] TO TALK` 从来没被画出来过。
    if g.prompt_text and g.state != "SCAN" and not (g.mono_hold or g.mono_t > 0):
        # 第一幕的操作提示在顶部目标条上（一个地方看），这里只管第二幕之后的；
        # 但「呼喊提示」例外：它是老者头顶的气泡，第一幕 / 教程里也要画。
        # 心声在播时不画操作提示：此刻世界冻着、按什么都没用，而提示会压在心声框上
        # （第一次按 Shift 必定同时触发 M2 和「按 J 在这里写」，叠在一起像渲染坏了）。
        if g.prompt_text == story.PROMPT_CALL and g.oldman is not None and not g.oldman.gone:
            # T 呼叫提示：老者头顶一个小的对话气泡（键帽 [T] + CALL）
            _draw_call_bubble(g, s, int(g.oldman.pos.x), int(g.oldman.pos.y))
        elif g.act != 1:
            # 其他操作提示（PRESS [J] / [B] 之类）：棋盘下方居中
            center_txt(g, T(g.prompt_text), (PLAY_W // 2, HINT_Y - 100), g.f_prompt, C_ACCENT)

    # 心声：暂停中（mono_hold）时 mono_t 是 0，所以两个条件都要认
    if g.mono_text and (g.mono_hold or g.mono_t > 0):
        _draw_monologue(g, s)

    if g.hint_t > 0 and g.hint_text and g.act != 1 and not g.map_card:   # 翻地图时不叠提示
        # 第一幕的系统提示统一画在顶部目标条（_draw_objective），底部不再重复。
        # 卡住提示也走那里，这里一并跳过。
        _draw_hint(g, s)

    _draw_awaken(g, s)
    _draw_teach_anim(g, s)

    if g.debug:
        txt(g, "FPS %d  CELL %d,%d  QR %s  STATE %s  WAVE %.0f  LAST SC %d" % (
            int(round(1.0 / max(g._last_dt, 1e-4))), g.player.cell[0], g.player.cell[1],
            g.qr_content, g.state, g.wave_r, g.last_sc),
            (HUD_X, HUD_Y + 30), g.f_small, C_DIM)


_BAG_ICON_CACHE = {}


def _bag_icon(kind):
    """物品栏格子里的图标：预生成 2 倍（最近邻，保持像素感），别每帧现画。"""
    surf = _BAG_ICON_CACHE.get(kind)
    if surf is None:
        tmp = pygame.Surface((48, 48), pygame.SRCALPHA)
        sprites.draw_item(tmp, kind, 24, 24, glow=False)
        surf = pygame.transform.scale(tmp, (96, 96))
        _BAG_ICON_CACHE[kind] = surf
    return surf


def _draw_bag(g, s, x, y):
    txt(g, T("BAG"), (x, y), g.f_small, C_DIM)
    cols, rows = 4, 1
    gap = 12
    w = (PANEL_INNER - gap * (cols - 1)) // cols
    h = 62
    # 背包是「容器」，它本身不占格子；格子里放的是包里的东西
    inside = []
    if g.has_map:
        inside.append("map")               # 第一幕收尾拿到的收藏品
    if g.has_sword:
        inside.append("sword")             # 第二幕收尾拿到的
    if getattr(g, "thread_count", 0) > 0:
        inside.append("thread")            # 界丝：堆叠占一格，数量画在格子里
    for i in range(min(BAG_SLOTS, cols * rows)):
        r, c = divmod(i, cols)
        rect = pygame.Rect(x + c * (w + gap), y + 26 + r * (h + 10), w, h)
        s.fill(C_BAG_SLOT, rect)
        pygame.draw.rect(s, C_PANEL_LINE, rect, 1, border_radius=4)
        if i < len(inside):                       # 2 倍图标（预生成），格子才不显得空
            kind = inside[i]
            if kind == "thread":
                _draw_thread_icon(g, s, rect, g.thread_count)
            else:
                icon = _bag_icon(kind)
                s.blit(icon, icon.get_rect(center=rect.center))


def _draw_thread_icon(g, s, rect, count):
    """界丝的背包图标：一根淡青丝线 + 右下角数量。"""
    cx, cy = rect.centerx, rect.centery
    pygame.draw.line(s, C_THREAD, (cx - 12, cy + 6), (cx + 12, cy - 6), 3)
    pygame.draw.circle(s, C_THREAD_GLOW, (cx - 12, cy + 6), 3)
    pygame.draw.circle(s, C_THREAD_GLOW, (cx + 12, cy - 6), 3)
    # 数量标在格子右下角
    num = g.f_small.render(str(count), True, C_THREAD_GLOW)
    s.blit(num, (rect.right - num.get_width() - 3, rect.bottom - num.get_height() - 2))


def _draw_abilities(g, s, x, y):
    """技能区（物品栏下方）：3 个技能图标 + 键位 + 名称 + CD 遮罩。

    2026-11-29：解锁时那句觉醒横幅会飘走，玩家打起来就忘了哪个键是什么 ——
    所以槽位左上角常驻按键、底部常驻名称（和 `story.AWAKEN` 同一套名字，不再另写字）。
    """
    txt(g, T("ABILITIES"), (x, y), g.f_small, C_DIM)
    cols = 3
    gap = 14
    w = (PANEL_INNER - gap * (cols - 1)) // cols
    h = 86
    keys = ("E", "Q", "F")
    # 每个技能：kind / 是否解锁 / 冷却进度(0~1) / 剩余数量
    abilities = [
        ("timeslow", g.has_time_slow, _cd_frac(g.time_slow_cd, TIME_SLOW_CD), None),
        ("dash", g.has_dash, _cd_frac(g.dash_cd, DASH_CD), None),
        ("decoy", g.has_decoy, _cd_frac(g.decoy_cd, DECOY_CD), None),
    ]
    for i, (kind, unlocked, cd, count) in enumerate(abilities):
        rect = pygame.Rect(x + i * (w + gap), y + 26, w, h)
        s.fill(C_BAG_SLOT, rect)
        pygame.draw.rect(s, C_PANEL_LINE, rect, 1, border_radius=4)
        if not unlocked:
            continue
        # 图标（略偏上，给底部名称留位置）
        sprites.draw_ability_icon(s, kind, rect.centerx, rect.y + 36)
        # 冷却遮罩：从底部往上盖，cd 剩余越多遮得越多（先盖，再画键位/名称，免得文字也被压暗）
        if cd is not None and cd > 0:
            mask_h = int(rect.height * cd)
            mask = pygame.Rect(rect.x, rect.y + rect.height - mask_h, rect.width, mask_h)
            shade = pygame.Surface((mask.width, mask.height), pygame.SRCALPHA)
            shade.fill((10, 16, 26, 150))
            s.blit(shade, mask)
        # 左上角：按键（常驻，好记）
        key_im = g.f_tiny.render(keys[i], True, C_ACCENT)
        s.blit(key_im, (rect.x + 6, rect.y + 3))
        # 底部：技能名（和觉醒横幅同名）
        name = g.f_tiny.render(T(story.AWAKEN[kind][0]), True, C_DIM)
        s.blit(name, name.get_rect(midbottom=(rect.centerx, rect.bottom - 5)))
        # 一次性道具：右上角标数量
        if count is not None:
            num = g.f_panel.render(str(count), True, C_TEXT)
            s.blit(num, (rect.right - num.get_width() - 4, rect.y + 2))


def _cd_frac(cd, total):
    """冷却剩余比例 0~1（0 = 冷却完毕）。"""
    if cd is None or cd <= 0:
        return 0.0
    return max(0.0, min(1.0, cd / float(total)))


def _reveal(lines, n):
    """打字机：按字符数截断折好的行，返回 (可见行, 是否还在打)。"""
    out = []
    for ln in lines:
        if n <= 0:
            break
        out.append(ln[:n])
        n -= len(ln)
    return out, n > 0


def _wrap_paragraphs(font, text, max_w):
    """按 \\n 分段折行：`If I can.` 这种要单独成行的得保住。"""
    out = []
    for para in text.split("\n"):
        out.extend(wrap_text(font, para, max_w))
    return out


_MONO_BUF = {}


def _mono_buf(size):
    """心声淡入淡出用的离屏纸（按尺寸复用，别每帧新建 Surface）。"""
    surf = _MONO_BUF.get(size)
    if surf is None:
        surf = pygame.Surface(size, pygame.SRCALPHA)
        _MONO_BUF[size] = surf
    else:
        surf.fill((0, 0, 0, 0))
    return surf


def _speech_box(s, g, box, name, who, solid_tab=True):
    """对话与心声共用的骨架：实心底 + 一像素边 + 四角括号 + 骑在上沿的名牌。

    `solid_tab=False` 时名牌改成空心描边（字用强调色）—— 心声用它：
    同一个框、同一个名牌位置，但一眼看得出「这是心里说的，不是开口说的」。
    """
    s.fill(C_BOX, box)                        # 实心：半透明会把底下的白格透出来，显得脏
    pygame.draw.rect(s, C_PANEL_LINE, box, 1)
    _corner_brackets(s, box, 20, who)
    img = g.f_dlg_name.render(T(name), True, who if not solid_tab else (8, 10, 14))
    tab = pygame.Rect(box.x + DLG_PAD, box.y - 17, img.get_width() + 32, 34)
    if solid_tab:
        s.fill(who, tab)
    else:
        s.fill(C_BOX, tab)
        pygame.draw.rect(s, who, tab, 1)
    s.blit(img, img.get_rect(center=tab.center))


def mono_lines(g):
    """折好的心声行（字号比对话大一号，折行宽度按对话框内宽算）。"""
    return _wrap_paragraphs(g.f_mono, T(g.mono_text), DLG_BOX[2] - DLG_PAD * 2)


MONO_TOP_PAD = 44                 # 正文第一行距框顶（2~3 行时）
MONO_TOP_PAD_TIGHT = 30           # 4 行时收窄，把 14px 让给最后一行（否则会压到底部的 ENTER）


def mono_rows(g):
    """这一句心声会占几行（下限 2，上限 `MONO_MAX_ROWS`）。"""
    return max(DLG_MIN_ROWS, min(MONO_MAX_ROWS, len(mono_lines(g))))


def mono_box(g):
    """心声明框的矩形：和对话框同宽同底边，高度按这句的行数缩（最少 2 行，最多 4 行）。

    测试也用它取样 —— 手写坐标迟早和渲染错开一格。

    2026-11-24：上限从 3 提到 4。原来 3 行封顶，`A1_GUIDE`（第一幕开战前的引导）和
    `A5_M1`（第五幕「它吃的不是格子，是格子里说的话」）都折成 4 行，第 4 行直接掉到框外、
    压在 ENTER 提示上。高度用 MONO_LINE_H 自己算：`DLG_BOX[3]`(264) 是按对话 48px 行高定的，
    拿来卡 54px 的心声正好差一截。
    """
    h = mono_rows(g) * MONO_LINE_H + 64
    return pygame.Rect(DLG_BOX[0], DLG_BOTTOM - h, DLG_BOX[2], h)


def mono_text_top(g, box):
    """正文第一行的 y。4 行时上边距收窄；中文末行会压到「回车」时整段上移。

    2026-11-30 作者截图：中文「我是谁？/这里是什么地方？」（2 行）的末行和左下「回车」
    叠在一起 —— 英文字高 27、中文 48，2 行时中文会多溢出约 21px 到提示上。
    和 `draw_dialog` 同一套做法：只把整段上移刚好够的那一点，框高和行高都不动。
    """
    rows = mono_rows(g)
    pad = MONO_TOP_PAD_TIGHT if rows >= MONO_MAX_ROWS else MONO_TOP_PAD
    top = box.y + pad
    hint_top = box.bottom - 18 - g.f_small.get_height()
    last_bottom = top + max(0, rows - 1) * MONO_LINE_H + g.f_mono.get_height()
    if last_bottom > hint_top - 6:
        top -= last_bottom - hint_top + 6
    return top


def _mono_paint(g, s, box, vis, typing, done=False, blink=True):
    """把「心声框」画到 s 上（box 可以是屏幕坐标，也可以是离屏纸的本地坐标）。

    名牌默认是码序使（青）；老者说话时是暖米色 —— 同一套框区分「我在想」和「他在说」。
    """
    who = getattr(g, "mono_who", "") or story.SEQUENCER
    col = C_OLDMAN if who == story.OLD_MAN else C_ACCENT
    _speech_box(s, g, box, who, col, solid_tab=False)
    top = mono_text_top(g, box)
    for i, ln in enumerate(vis):
        s.blit(g.f_mono.render(ln, True, C_TEXT), (box.x + DLG_PAD, top + i * MONO_LINE_H))
    if typing and vis:                        # 打字光标（和对话同一个位置算法）
        last = vis[-1]
        cx = box.x + DLG_PAD + g.f_mono.size(last)[0] + 4
        cy = top + (len(vis) - 1) * MONO_LINE_H + 8
        s.fill(C_ACCENT, pygame.Rect(cx, cy, 10, MONO_FONT - 12))
    if not done:
        return
    # 字打完了：底部两角给「按回车继续」——世界是停着的，必须让玩家知道怎么走
    hint = g.f_small.render(T("ENTER"), True, C_ACCENT if blink else C_DIM)
    s.blit(hint, hint.get_rect(bottomleft=(box.x + DLG_PAD, box.bottom - 18)))
    if blink:
        ax, ay = box.right - 52, box.bottom - 34
        pygame.draw.polygon(s, C_ACCENT, [(ax, ay), (ax + 16, ay), (ax + 8, ay + 12)])
    tag = g.f_tiny.render(T("PAUSED"), True, C_DIM)
    s.blit(tag, (box.right - tag.get_width() - DLG_PAD, box.y + 12))


def _draw_monologue(g, s):
    """心声：和老者对话**同一套框**，但**整个世界是停住的**，直到玩家按回车。

    作者 2026-11-12：原来它会自己淡走、而世界照常跑 —— 玩家涂错一格，心声挡住半屏、
    怪还在打他，看不清也躲不掉。现在停下来，读完再走（见 `Game.say`）。

    和对话的三处不同照旧：名牌空心描边、进出淡入淡出、**必须按回车**才继续。
    """
    if not g.mono_text or not (g.mono_hold or g.mono_t > 0):
        return
    lines = mono_lines(g)
    total = sum(len(ln) for ln in lines)
    shown = min(total, int(max(0.0, g.mono_elapsed) * MONO_CPS))
    vis, typing = _reveal(lines, shown)
    box = mono_box(g)
    done = g.mono_elapsed >= g.mono_type_time

    # 淡入用「出现多久」，淡出用「关闭后还剩多久」（暂停期间 mono_t 一直是 0）
    alpha = 1.0
    if g.mono_elapsed < MONO_FADE_IN:
        alpha = g.mono_elapsed / MONO_FADE_IN
    if not g.mono_hold:
        alpha = min(alpha, g.mono_t / MONO_FADE_OUT)
    alpha = max(0, min(255, int(255 * alpha)))
    if alpha >= 255:
        _mono_paint(g, s, box, vis, typing, done, int(g.anim_t * 3) % 2 == 0)
        return
    buf = _mono_buf(box.size)
    _mono_paint(g, buf, pygame.Rect(0, 0, box.w, box.h), vis, typing, done,
                int(g.anim_t * 3) % 2 == 0)
    buf.set_alpha(alpha)
    s.blit(buf, box.topleft)


def draw_map_card(g):
    """进第二圣坛时翻开的地图：他的码（2026-12-01 作者选 B 方案）。

    只在开场那句心声（`ACT6_M1`）还挂着的时候画 —— `Game.map_card` 由 `start_act6()` 置位，
    心声一收就清掉。所以它是一张**过场卡片**，不是常驻 UI；玩家看完按回车，棋盘接手。
    """
    s = g.screen
    veil = pygame.Surface((PLAY_W, WINDOW_H), pygame.SRCALPHA)
    veil.fill((0, 0, 0, 175))
    s.blit(veil, (0, 0))

    mat = g.target
    n = len(mat)
    quiet = 4
    side = 336
    module = side // (n + quiet * 2)
    cap_h = 64                                   # 卡片底部留一条白边写说明（别让它压到底下的心声框）
    card = pygame.Surface((side, side + cap_h))
    card.fill(C_PAPER)
    for r in range(n):
        for c in range(n):
            if mat[r][c]:
                card.fill(C_CELL_BLACK, ((c + quiet) * module, (r + quiet) * module,
                                         module, module))
    sub = g.f_small.render(T(story.MAP_CARD_SUB), True, C_CELL_BLACK)
    card.blit(sub, sub.get_rect(center=(side // 2, side + cap_h // 2)))
    x = (PLAY_W - side) // 2
    y = 262
    s.blit(card, (x, y))
    pygame.draw.rect(s, C_ACCENT, (x - 1, y - 1, side + 2, side + cap_h + 2), 1)

    center_txt(g, T(story.MAP_CARD_TITLE), (PLAY_W // 2, y - 30), g.f_main, C_ACCENT)


def _draw_hint(g, s):
    """系统提示：和第一幕的目标条**同一条线**（圣坛上沿之上 y=84）。

    2026-12-01 作者：「像这种话就都放在圣坛上面吧，下面很容易注意不到」。
    原来是画在屏幕最底部（`HINT_Y + 56`），第二圣坛那种静止画面里几乎看不见。
    """
    lines = T(g.hint_text).split("\n")
    imgs = [g.f_main.render(ln, True, C_WARN) for ln in lines]
    bw = max(im.get_width() for im in imgs) + 48
    bh = 16 + 30 * len(imgs)
    plate = pygame.Rect(0, 0, bw, bh)
    plate.center = (PLAY_W // 2, HINT_TOP_Y)
    veil = pygame.Surface(plate.size, pygame.SRCALPHA)
    veil.fill((8, 14, 22, 180))
    s.blit(veil, plate.topleft)
    pygame.draw.rect(s, C_WARN, plate, 1, border_radius=8)
    for i, im in enumerate(imgs):
        s.blit(im, im.get_rect(center=(plate.centerx, plate.top + 15 + 30 * i)))


def _draw_awaken(g, s):
    """天赋觉醒横幅：图标 + 名字 + 按键 + **效果说明**，淡入淡出，不冻世界。

    2026-11-29 作者：「四个技能介绍的太简单，玩家很容易没弄明白这个技能的作用」。
    原来这里只有名字和 `AWAKENED [E]`，玩家看完仍然不知道「按下去会发生什么」——
    现在 `story.AWAKEN` 每项带一句效果说明（含真实数值），在这里折行画在按键下面。
    """
    if g.awaken_t <= 0 or not g.awaken_kind:
        return
    entry = story.AWAKEN.get(g.awaken_kind, ("", "", ""))
    name, key = entry[0], entry[1]
    desc = entry[2] if len(entry) > 2 else ""
    # 淡入（前 0.3s）与淡出（后 0.5s）的 alpha
    t = g.awaken_total - g.awaken_t
    alpha = int(255 * min(1.0, t / 0.3, g.awaken_t / 0.5))

    cx = PLAY_W // 2
    icon_r = 26

    label = g.f_big.render(T(name), True, C_TEXT)
    key_im = g.f_mid.render(T("AWAKENED  ") + key, True, C_ACCENT)
    desc_ims = []
    for para in T(desc).split("\n"):
        if not para.strip():
            continue
        for ln in wrap_text(g.f_main, para, AWAKEN_DESC_W):
            desc_ims.append(g.f_main.render(ln, True, C_DIM))

    pad, gap = 20, 8
    h_desc = sum(im.get_height() + 4 for im in desc_ims) if desc_ims else 0
    text_h = label.get_height() + gap + key_im.get_height()
    if desc_ims:
        text_h += gap + h_desc
    text_w = max([label.get_width(), key_im.get_width()] + [im.get_width() for im in desc_ims])
    bw = icon_r * 2 + 24 + text_w + 40
    bh = max(icon_r * 2 + 32, text_h) + pad * 2
    plate = pygame.Rect(0, 0, bw, bh)
    # 抬高，底边压在 596 以上：开场那几句心声 / 对话框占 604~884，别被横幅盖住
    plate.center = (cx, max(200, 596 - bh // 2))

    surf = pygame.Surface((bw, bh), pygame.SRCALPHA)
    pygame.draw.rect(surf, (10, 16, 26, 220), surf.get_rect(), border_radius=12)
    pygame.draw.rect(surf, C_PANEL_LINE, surf.get_rect(), 1, border_radius=12)
    # 图标：左边圆底，垂直居中
    icx = 14 + icon_r
    pygame.draw.circle(surf, C_BAG_SLOT, (icx, bh // 2), icon_r + 4)
    pygame.draw.circle(surf, C_PANEL_LINE, (icx, bh // 2), icon_r + 4, 1)
    # 图标脉冲（2026-11-20）：呼吸光环，让觉醒横幅的图标动起来
    k = 0.5 + 0.5 * math.sin((g.awaken_total - g.awaken_t) * 2 * math.pi * TEACH_PULSE_HZ)
    pygame.draw.circle(surf, (*C_ACCENT, int(90 * k)), (icx, bh // 2), icon_r + 7 + int(3 * k), 1)
    sprites.draw_ability_icon(surf, g.awaken_kind, icx, bh // 2)
    # 文字：名字 / 按键 / 效果说明，整块垂直居中于图标右侧
    tx = icon_r * 2 + 28
    ty = (bh - text_h) // 2
    surf.blit(label, (tx, ty))
    surf.blit(key_im, (tx, ty + label.get_height() + gap))
    dy = ty + label.get_height() + gap + key_im.get_height() + gap
    for im in desc_ims:
        surf.blit(im, (tx, dy))
        dy += im.get_height() + 4

    surf.set_alpha(alpha)
    s.blit(surf, plate)


def _draw_teach_anim(g, s):
    """按键教学动画：独立窗口，顶部键帽 + 下方码序者角色演示。纯叠加，不冻世界。"""
    if g.teach_t <= 0 or not g.teach_kind:
        return
    label, key = story.TEACH.get(g.teach_kind, ("", ""))
    if not key:
        return
    key = TK(key)                                   # 真键名不动，`HOLD J` → `按住 J`
    tl = g.teach_total - g.teach_t                  # 已播时长（本地时间）
    alpha = int(255 * min(1.0, tl / TEACH_FADE_IN, g.teach_t / TEACH_FADE_OUT))
    if alpha <= 0:
        return

    bw, bh = TEACH_PLATE_W, TEACH_PLATE_H
    plate = pygame.Rect(0, 0, bw, bh)
    plate.center = (PLAY_W // 2, WINDOW_H // 2)     # 世界区正中央

    surf = pygame.Surface((bw, bh), pygame.SRCALPHA)
    pygame.draw.rect(surf, (10, 16, 26, 232), surf.get_rect(), border_radius=12)
    pygame.draw.rect(surf, C_PANEL_LINE, surf.get_rect(), 1, border_radius=12)

    # 顶部：键帽 + 标签
    k = 0.5 + 0.5 * math.sin(tl * 2 * math.pi * TEACH_PULSE_HZ)
    key_img = g.f_small.render(key, True, C_ACCENT)
    kw = key_img.get_width() + 18
    key_box = pygame.Rect(18, 20, kw, 28)
    pygame.draw.circle(surf, (*C_ACCENT, int(60 * k)), (key_box.centerx, 34), 20 + int(4 * k))
    right = _keycap(surf, g, key, 18, 34, color=C_ACCENT)
    img = g.f_main.render(T(label), True, C_TEXT)
    surf.blit(img, img.get_rect(midleft=(right + 14, 34)))

    # 舞台：码序者角色演示区
    stage = pygame.Rect(16, 64, bw - 32, bh - 64 - 14)
    _teach_effect(surf, g.teach_kind, stage, tl)

    surf.set_alpha(alpha)
    s.blit(surf, plate)


def _teach_effect(surf, kind, rect, tl):
    """按键教学动画的舞台：3 个格子 + 一个码序者角色演示该按键的动作。"""
    cw = TEACH_DEMO_CELL
    p = (tl % TEACH_LOOP) / TEACH_LOOP              # 0→1 循环

    # 3 个格子横排，居中于舞台；角色脚踩在格子顶边
    stage_w = 3 * cw
    sx = rect.centerx - stage_w // 2
    gy = rect.bottom - cw
    cells = []
    for i in range(3):
        cr = pygame.Rect(sx + i * cw, gy, cw, cw)
        cells.append(cr)
        pygame.draw.rect(surf, C_CELL_WHITE, cr)
        pygame.draw.rect(surf, C_CELL_LINE, cr, 1)
    cy = gy - 10                                    # 角色站姿：脚落在格子上

    if kind == "move":
        f = min(1.0, p / 0.6)
        x = cells[0].centerx + int((cells[2].centerx - cells[0].centerx) * f)
        sprites.draw_sequencer(surf, x, cy, facing=3, t=tl, moving=f < 1.0)
    elif kind == "shift":
        sprites.draw_sequencer(surf, cells[1].centerx, cy, facing=1, t=tl)
        # 扩散照出灰域：光圈从角色脚下向外扫，格子被扫到时点亮成灰，再整体淡出
        cx_mid = cells[1].centerx
        max_r = cw * 1.5 + 6
        if p < 0.55:
            radius = int(4 + (p / 0.55) * (max_r - 4))   # 0→扩散到盖住三格
            fade = 1.0
        else:
            radius = int(max_r)
            fade = max(0.0, 1.0 - (p - 0.55) / 0.45)     # 0.55→1 灰域淡出
        for cr in cells:
            if abs(cr.centerx - cx_mid) <= radius:
                shade = pygame.Surface((cw, cw), pygame.SRCALPHA)
                shade.fill((*C_MIRAGE, int(120 * fade)))
                surf.blit(shade, cr)
                pygame.draw.rect(surf, C_CELL_LINE, cr, 1)
        pygame.draw.circle(surf, C_ACCENT, (cx_mid, cy), radius, 1)
    elif kind == "write":
        sprites.draw_sequencer(surf, cells[1].centerx, cy, facing=1, t=tl)
        frac = min(1.0, p / 0.5)
        fill = pygame.Rect(cells[1].x, cells[1].bottom - int(cw * frac), cw, int(cw * frac))
        pygame.draw.rect(surf, C_CELL_BLACK, fill)
        pygame.draw.rect(surf, C_CELL_LINE, cells[1], 1)
    elif kind == "erase":
        sprites.draw_sequencer(surf, cells[1].centerx, cy, facing=1, t=tl)
        if p < 0.3:
            pygame.draw.rect(surf, C_CELL_BLACK, cells[1])
            pygame.draw.line(surf, C_ERASING, cells[1].topleft, cells[1].bottomright, 2)
            pygame.draw.line(surf, C_ERASING, cells[1].topright, cells[1].bottomleft, 2)
        elif p < 0.6:
            pygame.draw.rect(surf, C_CELL_WHITE, cells[1])
            pygame.draw.line(surf, C_ERASING, cells[1].topleft, cells[1].bottomright, 2)
            pygame.draw.line(surf, C_ERASING, cells[1].topright, cells[1].bottomleft, 2)
        else:
            pygame.draw.rect(surf, C_CELL_WHITE, cells[1])
        pygame.draw.rect(surf, C_CELL_LINE, cells[1], 1)
    elif kind == "pick":
        sprites.draw_sequencer(surf, cells[1].centerx, cy, facing=1, t=tl)
        y = gy - int(22 * min(1.0, p / 0.5))
        sq = pygame.Rect(0, 0, 8, 8)
        sq.center = (cells[1].centerx, y)
        pygame.draw.rect(surf, C_ITEM, sq)
    elif kind == "bridge":
        sprites.draw_sequencer(surf, cells[0].centerx, cy, facing=3, t=tl)
        f = min(1.0, p / 0.6)
        x2 = cells[0].centerx + int((cells[2].centerx - cells[0].centerx) * f)
        pygame.draw.line(surf, C_THREAD, (cells[0].centerx, gy - 2), (x2, gy - 2), 2)
    elif kind == "sword":
        swing = max(0.0, 1.0 - min(1.0, p / 0.6))
        sprites.draw_sequencer(surf, cells[1].centerx, cy, facing=3, t=tl, has_sword=True, swing=swing)
    elif kind == "revive":
        sprites.draw_sequencer(surf, cells[0].centerx, cy, facing=3, t=tl)
        pygame.draw.circle(surf, C_PANEL_LINE, cells[2].center, cw // 2 - 2, 2)
        pygame.draw.arc(surf, C_ACCENT, cells[2].inflate(-4, -4),
                        -math.pi / 2, -math.pi / 2 + 2 * math.pi * p, 2)
    elif kind == "sweep":
        f = min(1.0, p / 0.8)
        swept = min(2, int(f * 3))
        for i in range(swept + 1):
            pygame.draw.rect(surf, C_CELL_BLACK, cells[i])
            pygame.draw.rect(surf, C_CELL_LINE, cells[i], 1)
        x = cells[0].centerx + int((cells[2].centerx - cells[0].centerx) * f)
        sprites.draw_sequencer(surf, x, cy, facing=3, t=tl, moving=True)
    elif kind == "holdfmt":
        sprites.draw_sequencer(surf, cells[1].centerx, cy, facing=1, t=tl)
        if p < 0.8:
            f = p / 0.8
            fill = pygame.Rect(cells[1].x + 3, cells[1].bottom - 3 - int((cw - 6) * f),
                               cw - 6, int((cw - 6) * f))
            pygame.draw.rect(surf, C_ACCENT, fill)
        else:
            pygame.draw.rect(surf, C_CELL_BLACK, cells[1])
        pygame.draw.rect(surf, C_CELL_LINE, cells[1], 1)


# ==== 对话框 ====

_NO_LINE_START = "。，、；：！？）》」』】…—"
_NO_LINE_END = "（《「『【"
_CJK_TOKEN = re.compile(
    r"[\u3400-\u4dbf\u4e00-\u9fff]"
    r"|[\u3000-\u303f\uff00-\uffef]"
    r"|[^\s\u3400-\u4dbf\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+")


def wrap_text(font, text, max_w):
    """折行。纯 ASCII 走原来的「按空格断行」；含中文时按字/词折，并做最小避头尾。

    英文版面必须和改前逐字一致，所以 ASCII 分支原样保留；中文没有空格，
    直接把整句当一个「单词」会溢出，所以走 CJK 分支：
      · 中文一字一个 token，英文/数字/URL 连续段当一个不可分 token；
      · 行首不放 。，、！？：；」』）】… ，行尾不留 「『（【（挤进上一行或挪到下一行）。
    """
    if text.isascii():
        lines, cur = [], ""
        for word in text.split(" "):
            t = (cur + " " + word).strip()
            if cur and font.size(t)[0] > max_w:
                lines.append(cur)
                cur = word
            else:
                cur = t
        if cur:
            lines.append(cur)
        return lines

    tokens = _CJK_TOKEN.findall(text)
    lines, cur = [], ""
    for tok in tokens:
        if not cur:
            cur = tok
            continue
        if font.size(cur + tok)[0] <= max_w:
            cur += tok
            continue
        if tok[0] in _NO_LINE_START:            # 避头：标点挂在行尾（允许略出框）
            lines.append(cur + tok)
            cur = ""
            continue
        while len(cur) > 1 and cur[-1] in _NO_LINE_END:   # 避尾：开括号挪到下一行
            tok = cur[-1] + tok
            cur = cur[:-1]
        lines.append(cur)
        cur = tok
    if cur:
        lines.append(cur)
    return lines


def dialog_lines(g):
    """当前这句台词折行之后的结果（测试也用它，保证「放得下」是算出来的）。"""
    if not g.dlg_lines:
        return [], ""
    speaker, text = g.dlg_lines[g.dlg_i]
    x, y, w, h = DLG_BOX
    return _wrap_paragraphs(g.f_dlg, T(text), w - DLG_PAD * 2), speaker


def dialog_char_total(g):
    lines, _ = dialog_lines(g)
    return sum(len(ln) for ln in lines)


def dlg_box_lines():
    """对话框里能吃几行字（测试用它断言「都放得下」）。"""
    return (DLG_BOX[3] - 64) // DLG_LINE_H


def _corner_brackets(s, rect, size, color, width=2):
    """四角括号：比一整圈边框轻，像被「标出来」而不是「装起来」。"""
    x, y, w, h = rect
    for cx, cy, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
        pygame.draw.line(s, color, (cx, cy), (cx + dx * size, cy), width)
        pygame.draw.line(s, color, (cx, cy), (cx, cy + dy * size), width)


def draw_dialog(g):
    if not g.dlg_lines or g.dlg_phase == "run":
        return
    s = g.screen
    lines, speaker = dialog_lines(g)
    x, _, w, hmax = DLG_BOX
    # 框底不动，高度跟着这一句的行数缩：短句不留一大片空，长句最多 4 行
    rows = max(DLG_MIN_ROWS, min(dlg_box_lines(), len(lines)))
    h = min(hmax, rows * DLG_LINE_H + 64)
    box = pygame.Rect(x, DLG_BOTTOM - h, w, h)
    who = C_OLDMAN if speaker == story.OLD_MAN else C_ACCENT

    _speech_box(s, g, box, speaker, who)    # 和心声共用的那套框（这里实心名牌）

    # 正文：按**整句**的行数做垂直居中，打字过程中版面不跳
    total = sum(len(ln) for ln in lines)
    shown = min(total, int(g.dlg_t * DLG_CPS))
    vis, typing = _reveal(lines, shown)
    top = box.y + 44
    # 一行字占满 4 行时，末行会压到左下「回车」提示（中文实测 12px、英文 10px）。
    # 整段上移刚好够的那一点，框高和行高都不动；3 行及以下不会触发，版面照旧。
    hint_top = box.bottom - 18 - g.f_small.get_height()
    last_bottom = top + max(0, len(lines) - 1) * DLG_LINE_H + g.f_dlg.get_height()
    if last_bottom > hint_top - 10:
        top -= last_bottom - hint_top + 10
    for i, ln in enumerate(vis):
        s.blit(g.f_dlg.render(ln, True, C_TEXT), (box.x + DLG_PAD, top + i * DLG_LINE_H))
    if typing and vis:
        last = vis[-1]
        cx = box.x + DLG_PAD + g.f_dlg.size(last)[0] + 4
        cy = top + (len(vis) - 1) * DLG_LINE_H + 8
        s.fill(who, pygame.Rect(cx, cy, 10, DLG_FONT - 10))
    elif int(g.dlg_t * 3) % 2 == 0:
        # 打完了：右下角闪一个「继续」
        ax, ay = box.right - 52, box.bottom - 34
        pygame.draw.polygon(s, who, [(ax, ay), (ax + 16, ay), (ax + 8, ay + 12)])

    hint = g.f_small.render(T("ENTER"), True, C_DIM)
    s.blit(hint, hint.get_rect(bottomleft=(box.x + DLG_PAD, box.bottom - 18)))


# ==== 覆盖层 ====

def draw_dead(g: "Game"):
    s = g.screen
    veil = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
    veil.fill((0, 0, 0, 200))
    s.blit(veil, (0, 0))
    center_txt(g, T("SEQUENCER DOWN"), (WINDOW_W // 2, 430), g.f_mid, C_MONSTER)
    center_txt(g, T("THE ALTAR WILL TAKE YOU BACK"), (WINDOW_W // 2, 500), g.f_main, C_TEXT)
    if int(g.menu_t * 2.0) % 2 == 0:
        center_txt(g, T("CLICK OR PRESS ENTER"), (WINDOW_W // 2, 580), g.f_main, C_ERASING)


def draw_end(g: "Game"):
    s = g.screen
    if g.act >= 5:
        # 终幕直接盖成纯底：那张**干净**的码是唯一主角。
        # 试过 188 / 210 / 246 三档遮罩，棋盘和 HUD 总会从底下透出来 ——
        # 屏幕上同时有两张码，视觉上就是在打架（虽然卡上那张照样能扫）。
        # 因为整屏都归它了，排版也改成**整窗居中**（PLAY_W//2 会偏到左边）。
        s.fill(C_BG)
        _draw_clean_code(g, s)
        cx = WINDOW_W // 2
        # 中文字形比英文字高得多：结局页的大字/副标题/回车各让一档，不然会叠在一起
        if g.lang == "zh":
            y_banner, y_line, y_enter, y_hint = 600, 674, 736, 786
        else:
            y_banner, y_line, y_enter, y_hint = 604, 660, 722, 774
        center_txt(g, T(g.banner_text), (cx, y_banner), g.f_end, C_TEXT)
        if getattr(g, "end_line", ""):
            center_txt(g, T(g.end_line), (cx, y_line), g.f_mid, C_ACCENT)
        # 脚注：这张码是**真的要拿手机扫**的。放在 PRESS ENTER 下面当小字，
        # 不抢那张码的戏，但让「扫它」这个动作有机会被想到。
        center_txt(g, T(story.END_HINT), (cx, y_hint), g.f_small, C_DIM)
        if int(g.menu_t * 2.0) % 2 == 0:
            center_txt(g, T("PRESS ENTER"), (cx, y_enter), g.f_main, C_ERASING)
        return
    # 幕末压暗：**只压世界，不把 HUD 一起黑掉**。
    # 原来是一张盖满整屏的 216 遮罩，右侧面板连数字都看不见 —— 第一眼像游戏卡死了。
    # 现在世界照旧压满（幕结束，舞台暗下来），状态面板只压一档，留得住最后的数字。
    veil = pygame.Surface((PLAY_W, WINDOW_H), pygame.SRCALPHA)
    veil.fill((0, 0, 0, 216))
    s.blit(veil, (0, 0))
    side = pygame.Surface((WINDOW_W - PLAY_W, WINDOW_H), pygame.SRCALPHA)
    side.fill((0, 0, 0, 96))                         # 96 ≈ 留 62% 亮度
    s.blit(side, (PLAY_W, 0))
    if g.lang == "zh":
        y_banner, y_line, y_enter = 462, 545, 612
    else:
        y_banner, y_line, y_enter = WINDOW_H // 2 - 30, WINDOW_H // 2 + 30, WINDOW_H // 2 + 90
    center_txt(g, T(g.banner_text), (PLAY_W // 2, y_banner), g.f_end, C_TEXT)
    if getattr(g, "end_line", ""):                   # 结局副标题：这张码到底写了什么
        center_txt(g, T(g.end_line), (PLAY_W // 2, y_line), g.f_mid, C_ACCENT)
    if int(g.menu_t * 2.0) % 2 == 0:
        center_txt(g, T("PRESS ENTER"), (PLAY_W // 2, y_enter), g.f_main, C_ERASING)


PAUSE_OPTIONS = ("CONTINUE", "RESTART ACT", "QUIT TO TITLE")   # 语言已移到封面（2026-11-30）


def _pause_label(g: "Game", i):
    """暂停菜单第 i 项的文字。语言不在这里了（2026-11-30 移到封面）。"""
    return T(PAUSE_OPTIONS[i])


def draw_pause(g: "Game"):
    """ESC 暂停菜单：半透明遮罩盖住世界，中央三项（语言在封面选），W/S 或方向键切换、回车确认。"""
    s = g.screen
    veil = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
    veil.fill((0, 0, 0, 180))
    s.blit(veil, (0, 0))

    cx = WINDOW_W // 2
    center_txt(g, T("PAUSED"), (cx, 350), g.f_big, C_TEXT)

    for i in range(len(PAUSE_OPTIONS)):
        y = 452 + i * 66
        sel = (i == g.pause_sel)
        col = C_ACCENT if sel else C_DIM
        # 选中项：左侧一个指示箭头 + 高亮文字
        if sel:
            pygame.draw.polygon(s, C_ACCENT, [(cx - 150, y - 8), (cx - 138, y), (cx - 150, y + 8)])
        center_txt(g, _pause_label(g, i), (cx, y), g.f_mid, col)

    center_txt(g, T("[W/S] SELECT    [ENTER] CONFIRM    [ESC] RESUME"),
               (cx, 720), g.f_small, C_DIM)


END_CODE_MODULE = 12           # 终幕那张码每格多少像素（≥6 才好扫，12 是整屏的观感上限）
END_CODE_QUIET = 4             # 静区格数（QR 规范下限，别减）


def _end_code_rect(g):
    """终幕那张卡的位置和尺寸。**画和测试都用它** —— 两边各算一遍迟早会走偏。"""
    n = len(g.target)
    side = (n + END_CODE_QUIET * 2) * END_CODE_MODULE
    return WINDOW_W // 2 - side // 2, 200, side


def _draw_clean_code(g, s, module=END_CODE_MODULE, quiet=END_CODE_QUIET):
    """终幕那张「能扫」的码：**没有网格线、有静区、纸是白的**。

    棋盘上的那张码是「你在写的东西」，带格子、带绿框、带光晕 —— 手机扫不出来。
    所以结局另画一张印刷版：21×21 + 四周 4 格静区（QR 规范要求，少了扫不出），
    底色用暖白（和 C_TEXT 同色），模块用近黑。这张是「你写出来的东西在现实里的样子」。

    它也是全游戏唯一一个**出了屏幕还有用**的东西：玩家可以拿手机扫自己的结局。
    """
    mat = g.target
    n = len(mat)
    x0, y0, side = _end_code_rect(g)
    module = side // (n + quiet * 2)                 # 由 rect 反推，别让两个地方各算一遍
    card = pygame.Surface((side, side))
    card.fill(C_PAPER)
    for r in range(n):
        for c in range(n):
            if mat[r][c]:
                card.fill(C_CELL_BLACK, ((c + quiet) * module, (r + quiet) * module,
                                         module, module))
    s.blit(card, (x0, y0))
    pygame.draw.rect(s, C_ACCENT, (x0 - 1, y0 - 1, side + 2, side + 2), 1)


def make_stain_tile():
    """脏黑的样子：黑底 + 白色斜条。必须和「纯黑的有效黑域」一眼可分。"""
    surf = pygame.Surface((CELL, CELL))
    surf.fill(C_CELL_BLACK)
    for i in range(-CELL, CELL * 2, 10):
        pygame.draw.line(surf, (226, 226, 232), (i, 0), (i + CELL, CELL), 4)
    return surf
