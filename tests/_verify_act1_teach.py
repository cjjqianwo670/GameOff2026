# -*- coding: utf-8 -*-
"""步骤 3.5 验收：两个**原本没人教**的动作 —— Shift 照灰、J 落笔（2026-11-14 补）。

背景：Shift 只在教程里出现过一次（`TRY [SHIFT]`），而 **J 从头到尾没被任何演出教过** ——
屏幕上只有底部一行小字 `[J] DARK` 和 HUD 的 `DARK 0/33`。这份脚本锁住三条新契约：

    1. 还没按过 Shift 时，开场那一小片灰**不褪**（邀请不会自己消失）
    2. 站在亮着的灰域上 → 提示 `PRESS [J] TO WRITE HERE`（走开就收，不是一次性弹窗）
    3. 第一笔涂对 → 一句确认 + 从此不再教

2026-11-28 设计变更：教程第 1 步改成「走过去跟老者说话」，所以下面分成两段：
  · 操作本身（走/照/写/写错/擦）在「还没说话」时也照常能学（教程不锁死操作）
  · 但教程**放行**必须等这一段对话走完（`talked`），否则玩家会绕过他直接涂满石板
"""
import pygame

from _act1_common import (auto_mono, check, fill_must, finish, go_to_oldman, new_game,
                          reveal_once, shot)
from src import story
from src.config import PLAYER_START_CELL, SC_ENTER, SC_J, SC_K, SC_T
from src.grid import cell_center

TITLE = "STEP 3.5 · TEACHING: TALK / SHIFT / J"


def ev(sc):
    return pygame.event.Event(pygame.KEYDOWN, key=0, scancode=sc)


def run(g, secs):
    for _ in range(max(1, int(secs * 60))):
        auto_mono(g)
        g.update(1 / 60)


def put(g, cell):
    g.player.cell = cell
    g.player.pos.update(cell_center(*cell))


def lit_count(g):
    return sum(1 for r in range(25) for c in range(25) if g.board.reveal[r][c] > 0)


g = new_game()
run(g, 3.4)                                     # 开场动画 + M1（auto_mono 会把 M1 关掉）
check("醒来在教程相位", g.state == "TUTORIAL", g.state)
check("一睁眼脚下就有灰", lit_count(g) > 0, "%d 格" % lit_count(g))

# --- 1) 不按 Shift：那片灰不能自己散掉；第 1 步是「去找他」而不是 Shift ---
run(g, 12.0)                                    # 远超过 MIRAGE_FADE=5 秒（前 ~4 秒被开场演出占掉）
check("还没按过 Shift：开场那片灰一直留着（不褪）", lit_count(g) > 0, "%d 格" % lit_count(g))
check("还没跟老者说过话：不催 Shift（第 1 步是走过去找他）",
      g.prompt_text != story.TUTORIAL_SHIFT and not g.talked, repr(g.prompt_text))

# --- 2) 第一次照出灰域（对话之前也能照，操作不被对话锁住）---
g.handle_event(ev(225))
auto_mono(g, 5)
check("第一次照出灰域 → M2", g.mono_last == story.M2 or g.mono_text == story.M2,
      repr((g.mono_last or g.mono_text)[:20]))
check("照出灰域后仍在教程（还差第一笔 + 跟老者说话）",
      g.state == "TUTORIAL" and not g.taught_write, "%s / taught_write=%s" % (g.state, g.taught_write))

# --- 3) 站在灰上 → 教 J ---
put(g, PLAYER_START_CELL)
g.board.reveal_around(*PLAYER_START_CELL)
run(g, 0.15)
check("站在亮着的灰域上：提示按 J", g.prompt_text == story.PROMPT_WRITE, repr(g.prompt_text))
check("这时候还没教完（taught_write=False）", not g.taught_write)
shot(g, "26_teach_write.png")

# --- 4) 走开 → 提示自己收掉 ---
put(g, (0, 0))
run(g, 0.1)
check("走到没有灰的地方：提示收掉", g.prompt_text != story.PROMPT_WRITE, repr(g.prompt_text))

# --- 5) 回来按下 J：第一笔 ---
put(g, PLAYER_START_CELL)
g.board.reveal_around(*PLAYER_START_CELL)
g.input.held.add(SC_J)
run(g, 0.1)
g.input.held.clear()
check("第一笔落对了", g.board.progress() == 1, "%d" % g.board.progress())
check("第一笔之后标记为「教完」", g.taught_write)
check("第一笔给一句确认", g.toasts and g.toasts[-1][0] == story.MONO_FIRST,
      repr(g.toasts[-1][0] if g.toasts else None))
check("提示随之收掉", g.prompt_text != story.PROMPT_WRITE, repr(g.prompt_text))
check("写完仍在教程（还差「写错」这一课）", g.state == "TUTORIAL" and not g.stain_demoed,
      "%s / demoed=%s" % (g.state, g.stain_demoed))
put(g, (16, 5))                                  # 圣坛里、没照过的白格
g.input.held.add(SC_J)
run(g, 0.1)
g.input.held.clear()
check("在没灰的白格上落笔 → 脏格（示范）", g.stain_demoed and g.board.stains == 1,
      "demoed=%s / stains=%d" % (g.stain_demoed, g.board.stains))
g.input.held.add(SC_K)
run(g, 0.1)
g.input.held.clear()
check("按 K 擦掉示范脏格", g.stain_erased, "erased=%s" % g.stain_erased)
check("示范犯的错不计进脏格额度", g.board.stains == 0, "%d" % g.board.stains)
check("操作都学会了，但还没跟老者说话 → 仍在教程",
      g.state == "TUTORIAL" and not g.talked, "%s / talked=%s" % (g.state, g.talked))

# --- 5.5) 补上教程第 1 步：走过去跟他说完那段话 ---
go_to_oldman(g)
run(g, 0.2)
check("靠近老者：头顶气泡提示 PRESS [T] TO TALK（不用先照灰）",
      g.prompt_text == story.PROMPT_CALL, repr(g.prompt_text))
g.handle_event(ev(SC_T))
run(g, 0.1)
check("教程里按 T 也能开对话", g.state == "DIALOG" and g.dlg_back == "TUTORIAL", g.state)
for _ in range(400):
    if g.dlg_lines is None:
        break
    g.dlg_t = 99.0
    g.handle_event(ev(SC_ENTER))
    run(g, 0.05)
check("说完他就离场（教程第 1 步完成）", g.talked and g.oldman.leaving,
      "talked=%s leaving=%s" % (g.talked, g.oldman.leaving))
check("五步齐 → 进入自由探索", g.state == "FREE_ROAM", g.state)

# --- 6) 教完之后不再打扰 ---
put(g, (PLAYER_START_CELL[0], PLAYER_START_CELL[1] + 1))
g.board.reveal_around(PLAYER_START_CELL[0], PLAYER_START_CELL[1] + 1)
run(g, 0.15)
check("教完之后：站在灰上也不再提示", g.prompt_text != story.PROMPT_WRITE, repr(g.prompt_text))

# --- 7) 涂脏格（没照过）不能算「学会」 ---
g2 = new_game()
run(g2, 3.4)
g2.enter_free_roam()
put(g2, (14, 4))                                # BL 内非必涂格：这里第一幕没有灰
g2.input.held.add(SC_J)
run(g2, 0.1)
g2.input.held.clear()
check("盲涂出脏格不算学会", not g2.taught_write and g2.board.stains > 0,
      "%s / 脏格 %d" % (g2.taught_write, g2.board.stains))

# --- 8) 对话是教程第 1 步：不用先照灰就能喊他（2026-11-28 设计变更）---
# 旧契约是「必须先照过一次灰域才给 PRESS [T]」。现在反过来：先说话，再学照。
g3 = new_game()
run(g3, 7.0)                                    # 等开场演出（赶怪 + M3）真的播完
check("（准备）没照过灰域", not g3.looked and not g3.reveal_used)
go_to_oldman(g3)
run(g3, 0.1)
check("还没照过灰域：靠近也会提示 PRESS [T]",
      g3.prompt_text == story.PROMPT_CALL, repr(g3.prompt_text))
g3.handle_event(ev(SC_T))
run(g3, 0.2)
check("还没照过灰域：按 T 能开对话", g3.state == "DIALOG", g3.state)

# --- 9) 远处不给 T 气泡（提示只在呼喊范围内出现）---
g6 = new_game()
run(g6, 7.0)                                    # 等开场演出真的播完
put(g6, (12, 18))                               # 圣坛右下角，离老者很远
run(g6, 0.1)
check("离老者很远：不给 PRESS [T]",
      g6.prompt_text != story.PROMPT_CALL, repr(g6.prompt_text))
put(g6, PLAYER_START_CELL)
check("（准备）在出生点真的照一次", reveal_once(g6))
run(g6, 0.1)
check("照到之后：远处也不会冒出 TRY [SHIFT] 以外的东西",
      g6.prompt_text != story.PROMPT_CALL, repr(g6.prompt_text))

# --- 10) 说过一次就不再喊（他已经走了）---
check("（准备）跟老者说完整段话", True)
go_to_oldman(g6)
run(g6, 0.1)
g6.handle_event(ev(SC_T))
run(g6, 0.1)
for _ in range(400):
    if g6.dlg_lines is None:
        break
    g6.dlg_t = 99.0
    g6.handle_event(ev(SC_ENTER))
    run(g6, 0.05)
run(g6, 4.0)                                    # 他走出画面
check("说完、且他走远之后：不再显示 PRESS [T]",
      g6.prompt_text != story.PROMPT_CALL and g6.talked, repr(g6.prompt_text))

# --- 11) 没说过话时，涂满第一块板也不放行（2026-11-28 的通关闸门）---
# 旧版第一幕的完成判定覆盖所有可涂相位：玩家照着「还差 34 格」涂满就直接进下一幕，对话被跳过。
g8 = new_game()
run(g8, 7.0)                                    # 等开场演出播完
fill_must(g8)
run(g8, 0.2)
check("没跟老者说话：涂满 34 格也停在教程（对话不会被跳过）",
      g8.board.is_complete() and g8.state == "TUTORIAL" and not g8.talked,
      "%s / complete=%s / talked=%s" % (g8.state, g8.board.is_complete(), g8.talked))
check("涂满但没说话：顶部提示「去跟他说句话」",
      g8.hint_text == story.TUT_TALK_FIRST, repr(g8.hint_text))
g8.enter_free_roam()                             # 60 秒兜底会走到这里
run(g8, 0.2)
check("逃到自由探索也不放行（清屏仍要求说过话）",
      g8.board.is_complete() and not g8.talked and g8.state != "CLEAR",
      "%s / talked=%s" % (g8.state, g8.talked))

# --- 12) 学过的东西不该每一幕重教一遍（2026-11-14 审计）---
g7 = new_game()
run(g7, 3.4)
check("（准备）第一幕照过灰域", reveal_once(g7))
g7.taught_write = True                           # 假装已经写下过第一笔
g7.start_act2()                                  # 进第二幕（会走 _begin_act 的公共复位）
run(g7, 0.2)
check("第二幕：不再重新教 Shift", g7.prompt_text != story.TUTORIAL_SHIFT, repr(g7.prompt_text))
check("第二幕：looked / taught_write 都保留", g7.looked and g7.taught_write,
      "%s / %s" % (g7.looked, g7.taught_write))
check("第二幕：must_all 跟着幕更新（不是停在第一幕的 100）",
      len(g7.must_all) == len(g7.must) == 106, "%d / %d" % (len(g7.must_all), len(g7.must)))

finish(TITLE)
