# -*- coding: utf-8 -*-
"""第二圣坛验收（2026-11-25）：第五幕之后把老者的码补完。

这一幕没有怪、没有侵蚀、没有脏格：
    2026-12-01 起：坛上一格黑都不留，整张码 230 格都要玩家自己涂（骨架也不例外）。
"""

import pygame

from _act1_common import auto_mono, check, finish, new_game, paint_ok, shot, skip_intro
from src import qr, story
from src.config import C_PAPER, C_WARN, GRID_N, OLD_MAN_CODE, SC_K, SCAN_TIME, VALID, WHITE
from src.grid import cell_center

TITLE = "ACT 6 · THE SECOND ALTAR"
ENTER = 40


def ev(sc):
    return pygame.event.Event(pygame.KEYDOWN, key=0, scancode=sc)


def run(g, secs):
    for _ in range(max(1, int(secs * 60))):
        auto_mono(g)
        g.update(1 / 60)


def put(g, cell):
    g.player.cell = cell
    g.player.pos.update(cell_center(*cell))


def drive_to(g, state, limit=4000):
    for _ in range(limit):
        auto_mono(g)
        g.update(1 / 60)
        if g.state == state:
            return True
    return False


# ==================== 1. 从第五幕结局页进第二圣坛 ====================
g = new_game()
skip_intro(g)
g.act = 5
g.state = "END"
g.handle_event(ev(ENTER))
check("第五幕结局页回车 → 第二圣坛", g.state == "ALTAR2" and g.act == 6,
      "%s / %d" % (g.state, g.act))
check("目标码 = 老者的码（HE REMEMBERS YOU）", g.target == qr.make_qr(OLD_MAN_CODE),
      repr(g.qr_content))
check("结局字幕用的内容换成老者的码", g.qr_content == OLD_MAN_CODE, repr(g.qr_content))

check("坛上一格黑都不留（整张码都要自己涂）",
      all(g.board.state[r][c] == WHITE for r in range(GRID_N) for c in range(GRID_N)
          if (r, c) in g.must) and not any(g.board.state[r][c] == VALID
                                           for r in range(GRID_N) for c in range(GRID_N)))
check("整张码 230 格都进 must", len(g.must) == 230, "%d" % len(g.must))
check("开场进度 0 / 230", g.board.progress() == 0, "%d" % g.board.progress())
# 2026-12-01：进第二圣坛先「翻一次地图」（作者选的 B 方案），读完就收
check("进第二圣坛：地图卡片打开", g.map_card, str(g.map_card))
g.draw()
paper = sum(1 for x in range(360, 480, 3) for y in range(300, 420, 3)
            if g.screen.get_at((x, y))[:3] == C_PAPER)
check("...卡片真的画出来了（中央一片纸色）", paper > 200, "%d 个纸色像素" % paper)

# ==================== 2. 没有威胁 ====================
run(g, 3.0)
check("...收掉开场心声后卡片也收了（不挡操作）", not g.map_card, str(g.map_card))
check("第二圣坛没有怪", not g.monsters and not g.purples and not g.greens,
      "%d / %d / %d" % (len(g.monsters), len(g.purples), len(g.greens)))
check("不掉血", g.health == 100, "%d" % g.health)
check("不产界丝", not g.thread_on_cell)
shot(g, "60_altar2_arrival.png")

# 没有预置骨架之后，第一格也要自己写；但第二圣坛仍然不许 K（只会擦出污渍）
skel_cell = sorted(g.must)[0]
put(g, skel_cell)
g.hold_paint(1 / 60)
check("没有预置骨架：第一格也要自己写", g.board.state[skel_cell[0]][skel_cell[1]] == VALID,
      "%d" % g.board.state[skel_cell[0]][skel_cell[1]])

# ==================== 3. 老者的码：照不出来，但地图上记着（2026-12-01 设计） ====================
# 异象只能照**自己的**码；第二圣坛是他的码 —— 靠地图记着，数据区一直亮，照着写就行。
r, c = sorted(g.must)[0]
put(g, (r, c))
run(g, 0.1)                                     # 让 update() 把「地图的光」刷上来
check("地图记着他的码：数据区一直亮着", g.board.reveal[r][c] > 0, "%.1f" % g.board.reveal[r][c])
g.hold_paint(1 / 60)
check("不用按 Shift 也能写（地图上记着）",
      g.board.state[r][c] == VALID and g.board.stains == 0,
      "%d / %d" % (g.board.state[r][c], g.board.stains))
lit0 = sum(1 for rr in range(GRID_N) for cc in range(GRID_N) if g.board.reveal[rr][cc] > 0)
g.cast_anomaly()
lit1 = sum(1 for rr in range(GRID_N) for cc in range(GRID_N) if g.board.reveal[rr][cc] > 0)
check("第二圣坛按 Shift：一格都照不出来", lit1 == lit0, "%d -> %d" % (lit0, lit1))
check("...给的是「不是我的码」那句",
      g.hint_text == story.ACT6_SHIFT_REFUSE and g.hint_t > 0, repr(g.hint_text))
g.draw()
warn = sum(1 for x in range(260, 580, 2) for y in range(55, 116, 2)
           if g.screen.get_at((x, y))[:3] == C_WARN)
check("提示画在圣坛上方（y≈84），不在底部", warn > 20, "%d 个警示色像素" % warn)

# ==================== 4. 写满 → 扫描 → 老者回来 ====================
for (rr, cc) in sorted(g.must):
    paint_ok(g, rr, cc)
check("整张码 230 格填满", g.board.progress() == 230, "%d" % g.board.progress())
g.update(1 / 60)
check("写满 → 开始扫描", g.state == "ALTAR2_SCAN", g.state)

for _ in range(int(SCAN_TIME * 60) + 60):
    g.update(1 / 60)
    if g.state == "ALTAR2_BACK":
        break
check("扫描完 → 老者回来", g.state == "ALTAR2_BACK"
      and g.oldman is not None and not g.oldman.gone, str(g.state))
check("...他说的是那句告别", g.mono_text == story.ACT6_BACK, repr(g.mono_text))
check("...此时血还是满的", g.health == 100, "%d" % g.health)

for _ in range(20):
    auto_mono(g)
    g.update(1 / 60)
    if g.state == "END":
        break
check("说完 → 结局页", g.state == "END", g.state)
check("...标题是 THE END", g.banner_text == story.ACT6_END_TITLE, repr(g.banner_text))
check("...读出来的是他的码", g.end_line == story.END_LINE % OLD_MAN_CODE, repr(g.end_line))
shot(g, "62_altar2_end.png")
g.handle_event(ev(ENTER))
check("...回车回标题", g.state == "TITLE", g.state)
g.handle_event(ev(ENTER))
check("重新开局：上一局的结局字幕清空", g.end_line == "", repr(g.end_line))

finish(TITLE)
