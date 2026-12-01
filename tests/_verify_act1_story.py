# -*- coding: utf-8 -*-
"""步骤 8~11 验收：开场碎码 / 教程链 / 老者赶怪 / 双支线对话。

全部用真实键位事件推进，不直接改状态（除了摆位置）。

2026-11-28 设计变更（作者定）：教程第 1 步改成**出生后就去跟老者说话**。
  · 开场「老者赶走两只红怪」的演出从「教程结束」提前到**出生时**（他台词里会提到这件事）
  · `PRESS [T] TO TALK` 不再要求先照过一次灰域；第一幕以前根本没把这个气泡画出来（已修）
  · 他说完告别句就走；教程剩下的 照/写/写错/擦 由玩家独自完成，全部做完才进空档/开战
"""

import pygame

from _act1_common import go_to_oldman, auto_mono, check, finish, new_game, reveal_once, shot
from src.config import (
    PLAYER_START_CELL,
    C_CELL_WHITE, C_OLDMAN, CALL_RANGE_PX,
    DLG_BOX, DLG_LINE_H, GRID_N,
    DLG_LAST_MIN_SHOW, MIRAGE_RADIUS, SC_D, SC_ENTER, SC_ESC, SC_J, SC_K, SC_T, SC_W,
    WHITE
)
from src import story
from src.grid import cell_center, cell_to_rect

TITLE = "STEP 8~11 · INTRO / TUTORIAL / OLD MAN / DIALOGUE"


def ev(sc):
    return pygame.event.Event(pygame.KEYDOWN, key=0, scancode=sc)


def run(g, secs):
    """推进时间。心声会冻住世界，所以每帧先替玩家按一下回车（见 `_act1_common.auto_mono`）。"""
    for _ in range(max(1, int(secs * 60))):
        auto_mono(g)
        g.update(1 / 60)
        g.draw()


def put(g, cell):
    g.player.cell = cell
    g.player.pos.update(cell_center(*cell))


def px(g, r, c):
    return g.canvas.get_at(cell_to_rect(r, c).center)[:3]


def finish_dialog(g, limit=400):
    """一路按回车走完整段对话（每句先补完字再翻页）。"""
    for _ in range(limit):
        if g.dlg_lines is None:
            break
        g.dlg_t = 99.0
        g.handle_event(ev(SC_ENTER))
        run(g, 0.05)


g = new_game()

# ================= 步骤 8 · 碎码 → 只剩脚下 =================
check("进游戏先播开场动画", g.state == "INTRO" and g.intro_t > 0, "%.2f" % g.intro_t)
run(g, 1.0)
check("开场 1 秒：整张码已铺出（还没碎）", (not g.burst_done) and g.intro_t > 0)
shot(g, "11_intro_code.png")

run(g, 0.7)
check("1.7 秒：码已经震碎成碎片", g.burst_done and len(g.debris) > 0, "%d 片" % len(g.debris))

run(g, 1.5)
check("3.1 秒后进入教程相位", g.state == "TUTORIAL", g.state)
check("紧接着显示 M1 独白", g.mono_text == story.M1, repr(g.mono_text))
check("出生就提示走路键位", g.prompt_text == story.TUTORIAL_MOVE, repr(g.prompt_text))
check("醒着的时候不画碎片", not g.debris)
g.draw()
pr, pc = g.player.cell
# ⚠️ 只在**已接回的板块**里取格子：没接回的板块被推开 1 格画在别处，
# 用它的规范坐标取像素会取到缝里（背景色），测的就不是「格子白不白」了。
far = [(r, c) for r in range(2, 23) for c in range(2, 23)
       if max(abs(r - pr), abs(c - pc)) > MIRAGE_RADIUS and g.target[r - 2][c - 2] == 1
       and g.board.in_altar(r, c)]
far = far[len(far) // 2]
check("5×5 之外的格子是纯白（灰码没有整张淡入）", px(g, *far) == C_CELL_WHITE, str(px(g, *far)))
shot(g, "12_wake_footprint.png")

# ================= 步骤 9 · 开场演出：出生时老者赶走两只红怪 =================
# 2026-11-28：演出提前到出生。先关掉 M1，再让演出自己走。
run(g, 0.1)
check("（准备）演出还没播完", not g.opening_done)
check("教程第 1 步不是 Shift（还没跟他说话）",
      g.prompt_text != story.TUTORIAL_SHIFT and not g.talked, repr(g.prompt_text))
check("老者站在圣坛外（不在任何一块石板上）", not g.board.in_altar(*g.oldman.cell),
      str(g.oldman.cell))
check("老者一开始朝上（背对玩家，面朝圣坛）", g.oldman.facing == 0, "%d" % g.oldman.facing)

run(g, 0.6)
check("开场 0.6 秒：两只红怪进场", len(g.scene_reds) == 2, "%d" % len(g.scene_reds))
run(g, 1.2)
check("老者挥起拐杖", g.oldman.staff_t > 0, "%.2f" % g.oldman.staff_t)
check("红怪放狠话", g.threat_t > 0, "%.2f" % g.threat_t)
shot(g, "13_threat.png")

run(g, 3.0)
check("红怪逃走并消失", len(g.scene_reds) == 0, "%d" % len(g.scene_reds))
check("逃走之后显示 M3", g.mono_last == story.M3, repr(g.mono_last))
check("老者转回身朝向圣坛", g.oldman.facing == 1, "%d" % g.oldman.facing)

run(g, 0.2)                                     # 关掉 M3
check("演出播完 → opening_done", g.opening_done)

# ================= 步骤 10 · 对话 = 教程第 1 步 =================
# 2026-11-28：不再要求先按过 Shift。走近就该出现 PRESS [T]（第一幕以前这条根本没画出来）。
check("（准备）还没照过一次灰域", not g.looked and not g.reveal_used)
put(g, (12, 12))
run(g, 0.1)
check("离得远时不显示呼喊提示", g.prompt_text != story.PROMPT_CALL, repr(g.prompt_text))

go_to_oldman(g)
run(g, 0.1)
check("进交流范围 → PRESS [T] TO TALK", g.prompt_text == story.PROMPT_CALL, repr(g.prompt_text))
# 2026-11-28 修复：第一幕这条提示以前既不在顶栏、也被 `_draw_bottom` 的分支挡掉 —— 从来没画出来过。
g.draw()
bx = int(g.oldman.pos.x)
by = int(g.oldman.pos.y) - 42
bubble = [g.canvas.get_at((bx, by + dy))[:3] for dy in (-4, 0, 4)]
check("第一幕：老者头顶真的画出 [T] TALK 气泡", any(p == C_CELL_WHITE for p in bubble),
      str(bubble))
check("距离在呼喊范围内", g.oldman_dist() <= CALL_RANGE_PX, "%.0f" % g.oldman_dist())
g.handle_event(ev(SC_T))
check("坛内按 T 开始对话", g.state == "DIALOG" and g.dlg_lines is not None)
check("对话结束回到教程（不是自由探索）", g.dlg_back == "TUTORIAL", g.dlg_back)
check("坛内支线 13 句 + 最后一句 = 14", len(g.dlg_lines) == 14, "%d" % len(g.dlg_lines))
# 2026-11-14：第一幕圣坛还裂着，他**不跑上来**（跑上来＝站到码上）。就地转身说话。
check("圣坛还裂着：老者就地开口（不跑过来）", g.dlg_phase == "talk", g.dlg_phase)
run(g, 2.0)
check("跑到位后开始说话", g.dlg_phase == "talk", g.dlg_phase)
check("第一句是 OLD MAN", g.dlg_lines[0][0] == story.OLD_MAN)

# 对话期间不能走动、不能涂
cell0 = g.player.cell
board0 = [row[:] for row in g.board.state]
g.input.held.add(SC_D)
run(g, 0.6)
g.input.held.clear()
check("对话期间不能移动", g.player.cell == cell0, "%s -> %s" % (cell0, g.player.cell))
g.input.held.add(SC_J)
run(g, 0.3)
g.input.held.clear()
check("对话期间不能涂", g.board.state == board0, "棋盘在对话里被改动了")

# 每句都放得下（折行行数 ≤ 4）
from src.ui import dialog_lines  # noqa: E402
box_lines = (DLG_BOX[3] - 56) // DLG_LINE_H
over = []
for i in range(len(g.dlg_lines)):
    g.dlg_i = i
    lines, _ = dialog_lines(g)
    if len(lines) > box_lines:
        over.append((i + 1, len(lines)))
check("每句台词折行后都放得进对话框（≤%d 行）" % box_lines, not over, str(over))
g.dlg_i = 0
shot(g, "14_dialog_one.png")

# Esc 不再直接关对话，而是弹暂停菜单（2026-11-17）；再按 Esc 继续回到对话，不会卡死
g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=0, scancode=SC_ESC))
check("对话中按 Esc 弹出暂停菜单（不会卡死）", g.state == "PAUSE" and g.pause_prev == "DIALOG", g.state)
g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=0, scancode=SC_ESC))
check("暂停菜单里再按 Esc 继续 → 回到对话", g.state == "DIALOG", g.state)

# --- 走完整段对话 → 老者离场，教程继续 ---
finish_dialog(g)
check("说完 → 老者开始离场", g.oldman.leaving, "leaving=%s" % g.oldman.leaving)
check("教程第 1 步完成（talked）", g.talked)
check("说完回到教程相位（没被踢进自由探索）", g.state == "TUTORIAL", g.state)
run(g, 4.0)                                     # 他往画面外走
check("他走远之后：教程继续教 Shift", g.prompt_text == story.TUTORIAL_SHIFT, repr(g.prompt_text))
check("他走远之后：不再显示 PRESS [T]", g.prompt_text != story.PROMPT_CALL, repr(g.prompt_text))

# --- 坛外呼喊（对话二）在第一幕已经走不到了（2026-11-14 板块制）---
# 圣坛还裂着的时候玩家**只能站在自己那块板块上**（`can_stand` 判 `fractured()`）：
# 坛外平地和没接回的板子都站不上去。所以「站在坛外喊他 → 他先转身 → 走近再说」这条支线
# 在第一幕不可达（代码留着，第 3~5 幕的坛外站位还要用）。
# 这里锁死那个前提：**能走的地方只有已接回的板块**。
g2 = new_game()
run(g2, 3.4)
g2.enter_free_roam()
open_cells = {(r, c) for r in range(25) for c in range(25) if g2.board.in_altar(r, c)}
leak = [(r, c) for r in range(25) for c in range(25)
        if g2.board.can_stand(r, c) and (r, c) not in open_cells]
check("第一幕：坛外平地 / 没接回的板子都不能站（能走的只有已接回的板块）",
      not leak, str(leak[:4]))

# --- 教程剩余步骤做完 → 直接进空档（他人已经走了）---
put(g, PLAYER_START_CELL)
g.handle_event(ev(225))                          # 照
auto_mono(g, 5)
check("照过一次灰域", g.looked)
put(g, PLAYER_START_CELL)
g.board.reveal_around(*PLAYER_START_CELL)
g.input.held.add(SC_J)
run(g, 0.1)
g.input.held.clear()
check("写下第一笔", g.taught_write)
put(g, (16, 5))
g.input.held.add(SC_J)
run(g, 0.1)
g.input.held.clear()
check("写错一格（脏格示范）", g.stain_demoed)
put(g, (16, 5))
g.input.held.add(SC_K)
run(g, 0.1)
g.input.held.clear()
check("擦掉 → 五步齐", g.stain_erased)
run(g, 0.3)
check("教程结束（他人已走）→ 直接进空档", g.state == "GAP", g.state)
check("检查点打在「老者离开那一刻」", g.checkpoint is not None)

run(g, 10.2)
check("空档 10 秒后红怪来袭", g.state == "BATTLE", g.state)

# --- 最后一句：必须再按一次回车，老者才走（2026-11-11 改）---
# 这一段走「跳过教程、直接在自由探索里喊他」的老路径（`opening_done` 手工置位）。
g4 = new_game()
run(g4, 3.4)
g4.opening_done = True
g4.enter_free_roam()
reveal_once(g4)
go_to_oldman(g4)
run(g4, 0.1)
g4.handle_event(ev(SC_T))
run(g4, 1.8)                                   # 等他跑过来、进 talk
check("（准备）坛内对话已开始", g4.state == "DIALOG", g4.state)
last = len(g4.dlg_lines) - 1
for _ in range(300):                           # 翻到最后一句话
    if g4.dlg_lines is None or (g4.dlg_i == last and not g4.dlg_typing()):
        break
    g4.handle_event(ev(SC_ENTER))
    run(g4, 0.03)
check("翻到最后一句话（%s）" % story.LEAVE_LINE[1].split("\n")[-1],
      g4.dlg_i == last, "%d/%d" % (g4.dlg_i, last))
check("最后一句已打完", not g4.dlg_typing())

run(g4, 3.0)
check("最后一句打完 3 秒：对话框还在（不再自动离开）", g4.state == "DIALOG", g4.state)
check("最后一句打完 3 秒：老者还没走", not g4.oldman.leaving)
run(g4, 5.0)
check("再等 5 秒也还在（只有回车才走）", g4.state == "DIALOG" and not g4.oldman.leaving,
      "%s leaving=%s" % (g4.state, g4.oldman.leaving))
shot(g4, "16_last_line_wait.png")

g4.handle_event(ev(SC_ENTER))
check("这一下回车 → 老者才开始离开", g4.state == "FREE_ROAM" and g4.oldman.leaving,
      "%s leaving=%s" % (g4.state, g4.oldman.leaving))


# --- 连按回车不能把最后一句跳过去（2026-11-11 修）---
g5 = new_game()
run(g5, 3.4)
g5.opening_done = True
g5.enter_free_roam()
reveal_once(g5)
go_to_oldman(g5)
run(g5, 0.1)
g5.handle_event(ev(SC_T))
run(g5, 1.8)
last5 = len(g5.dlg_lines) - 1
for _ in range(200):                            # 一路按到最后一句（每按一次只走 2 帧，模拟手快）
    if g5.dlg_lines is None or g5.dlg_i == last5:
        break
    g5.handle_event(ev(SC_ENTER))
    run(g5, 0.03)
check("（准备）已经在最后一句", g5.dlg_i == last5, "%d/%d" % (g5.dlg_i, last5))
for _ in range(5):                              # 立刻再连按 5 次
    g5.handle_event(ev(SC_ENTER))
    run(g5, 0.02)
check("连按 5 次也跳不过最后一句（对话框还在、老者没走）",
      g5.state == "DIALOG" and not g5.oldman.leaving,
      "%s leaving=%s" % (g5.state, g5.oldman.leaving))
check("最后一句至少显示了 %.1fs" % DLG_LAST_MIN_SHOW,
      g5.dlg_show_t > 0.05, "%.2fs" % g5.dlg_show_t)
run(g5, DLG_LAST_MIN_SHOW + 0.2)                # 停留够了再按才走
g5.handle_event(ev(SC_ENTER))
check("停留够之后再按 → 老者离开", g5.oldman.leaving, "%s leaving=%s" % (g5.state, g5.oldman.leaving))

# ================= 防死胡同：教程不该把人锁住 =================
# 1) 一路往上走会被板块边界挡住；走满 5 秒也只是「学会走路」，第 1 步仍是去找老者
g3 = new_game()
run(g3, 3.4)
check("醒来在教程相位", g3.state == "TUTORIAL", g3.state)
g3.input.held.add(SC_W)
run(g3, 6.0)
g3.input.held.clear()
# 2026-11-14：圣坛还裂着的时候**走不出自己那块板子**（`can_stand` 判 `fractured()`）——
# 往上会被 BL 的顶沿挡住，站在板子的最上一行，而不是跑到坛外去。
check("一路往上会被板块边界挡住（留在 BL 里）", g3.board.in_altar(*g3.player.cell),
      str(g3.player.cell))
check("…而且停在 BL 的顶沿（走不动了）", g3.player.cell[0] == 13, str(g3.player.cell))
check("走满 5 秒 → 只算学会走路，教程仍停在第 1 步（去找老者）",
      g3.state == "TUTORIAL" and not g3.talked and g3.prompt_text != story.TUTORIAL_SHIFT,
      "%s / %r" % (g3.state, g3.prompt_text))
run(g3, 61.0)
check("教程 60 秒兜底放行（不把人锁死）", g3.state == "FREE_ROAM", g3.state)
# 往右走一段，确认在板块内是能自由移动的
before = g3.player.cell
g3.input.held.add(SC_D)
run(g3, 1.0)
g3.input.held.clear()
check("在板块内能正常走（往右挪了几格）", g3.player.cell[1] > before[1],
      "%s → %s" % (before, g3.player.cell))

# 2) 在坛外连按 Shift：前两次没反应，第三次放行
g4 = new_game()
run(g4, 3.4)
put(g4, (0, 0))
g4.handle_event(ev(225))
run(g4, 0.05)
check("坛外按一次 Shift 什么也没有（设计如此）", g4.state == "TUTORIAL", g4.state)
for _ in range(3):
    g4.handle_event(ev(225))
    run(g4, 0.05)
check("坛外连按三次 → 放行，不再卡在教程", g4.state == "FREE_ROAM", g4.state)

# ================= 对话要面对面（2026-11-29） =================
# 作者：正常对话应该面对面，但原来玩家站在哪儿按 T 就在哪儿开聊。现在先自动走过去。
g9 = new_game()
run(g9, 3.4)
g9.opening_done = True                           # 跳过开场演出（这一段只测走近）
g9.enter_free_roam()
put(g9, (14, 5))                                 # 老者右边 3 格，仍在 CALL_RANGE_PX 内
g9.handle_event(ev(SC_T))
check("站远了按 T：先进「走近」相位", g9.state == "DIALOG" and g9.dlg_phase == "approach",
      "%s / %s" % (g9.state, g9.dlg_phase))
run(g9, 1.2)
check("自己走到老者面前（他右边一格）", g9.player.cell == (14, 2), str(g9.player.cell))
check("两人面对面：玩家朝左、老者朝右",
      g9.player.facing == 2 and g9.oldman.facing == 3,
      "%d / %d" % (g9.player.facing, g9.oldman.facing))
check("走到位才开口", g9.dlg_phase == "talk", g9.dlg_phase)

# ================= 老者：必须从第一帧就在画布上 =================
def has_color(g, pos, color, r=12):
    cx, cy = int(pos[0]), int(pos[1])
    return any(g.canvas.get_at((cx + dx, cy + dy))[:3] == color
               for dx in range(-r, r + 1, 2) for dy in range(-r, r + 1, 2))


g5 = new_game()
g5.draw()
check("开场第 0 帧：老者已经在画布上",
      has_color(g5, g5.oldman.pos, C_OLDMAN))

run(g5, 3.4)                                   # 进教程
check("教程阶段老者还在（不是某个相位才画出来）",
      g5.state == "TUTORIAL"
      and has_color(g5, g5.oldman.pos, C_OLDMAN), g5.state)

finish(TITLE)
