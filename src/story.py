# -*- coding: utf-8 -*-
"""DATA SHIFT —— 第一幕全部文本。

**唯一来源**：`docs/DATA_SHIFT_第一幕英文文案.md`（2026-11-14 从工作区 `游戏设计方案/` 搬进仓库）。
这里是从那份文件**逐字抄下来**的：不要改写、不要翻译、不要新增台词、不要给角色起名字。
要改文案，先改那份文件，再同步这里。

译名（定死）：Sequencer / the Altar / the Dark / the Anomaly / the grey / a stain /
the plain / the old man / the red ones / erosion。

中文译文**不在这里**：见 `story_zh.py`（状态永远存本文件的英文，渲染时由 `lang.T()` 取译文）。
"""

# ==== 0. 幕 ====

ACT_TITLE = "ACT 1 \u2014 END"
ACT2_TITLE = "ACT 2 \u2014 END"
ACT3_TITLE = "ACT 3 \u2014 END"
ACT4_TITLE = "ACT 4 \u2014 END"
ACT5_TITLE = "ACT 5 \u2014 END"

# ==== 1. 系统提示（全大写，只留按键 / 道具 / 行动指令）====

TUTORIAL_MOVE = "[W] UP    [S] DOWN    [A] LEFT    [D] RIGHT"
TUTORIAL_SHIFT = "TRY [SHIFT]"

# ==== 教程三步（2026-11-27 新增 C3）====
# 旧版走进老者范围就直接放行，玩家平均 8 秒「毕业」、只学了走路（模拟实测见工作日志）。
# 现在走 → 照 → 写各完成一次才进自由探索，这三条是顶部目标条上的「第 N 步」。
TUT_STEP1 = "STEP 1 \u00b7 GO TO THE OLD MAN  [T]"
TUT_STEP2 = "STEP 2 \u00b7 LIGHT THE GROUND  [SHIFT]"
TUT_STEP3 = "STEP 3 \u00b7 [SHIFT] TO LIGHT THE GREY, THEN [J]"
# 第四、五步（2026-11-28 新增）：玩家一直不懂「为什么会有脏格」，那就让他在教程里亲手犯一次。
TUT_STEP4 = "STEP 4 \u00b7 [J] ON A WHITE CELL IN THE ALTAR"
TUT_STEP5 = "STEP 5 \u00b7 A STAIN.  [K] TO CLEAR IT"
TUT_STAIN_TIP = "NO GREY = A STAIN.  [K] TO CLEAR IT"   # 第四步犯完错，顶部条上解释「为什么」
TUT_TALK_FIRST = "GO TALK TO HIM  [T]"                  # 逃出教程 / 涂满了还没说话：过不了关的原因
PROMPT_CALL = "PRESS [T] TO TALK"
PROMPT_WRITE = "PRESS [J] TO WRITE HERE"   # 第一次站在灰域上：J 从来没被教过（2026-11-14 补）
PROMPT_PICK = "PRESS [B] TO PICK UP"
TRY_SWORD = "TRY [U] TO SWING"          # 第二幕收尾捡到剑：给一段练习时间
HINT_CLEAR = "[K] TO CLEAR IT."            # 第一次涂脏格时教 K（从旧 STAIN_WARNING 拆出，按键相关保留）
HINT_WAVE2 = "%d LEFT.  TWO CORNERS."      # （旧文案，第一幕改板块制后不再用）
HINT_BOARD = "%d LEFT.  ANOTHER SLAB."     # 合并一块板块后：还剩多少格
STEP_INTO_ALTAR = "STEP INTO THE ALTAR"
HINT_FORMAT_BROKEN = "A LINE IS BROKEN.  [J] TO PUT IT BACK"   # 第三幕：老者写的格式格被吃掉
HINT_HELP_OLDMAN = "[H] TO HELP HIM"                     # 第三幕：老者倒下，按住 H 四秒救他
HINT_FILL_REST = "%d LEFT.  FILL THEM."                      # 第三幕：格式写完但整张码还差格
HINT_FORMAT_HOLD = "FORMAT CELLS:  HOLD [J]"                 # 第三幕：格式格要按住才写得动（2026-11-13）
# 界丝（第二幕起，贯穿始终）
HINT_THREAD_PICK = "PRESS [B] TO TAKE THE THREAD"            # 站到固定黑点旁：拾取界丝
HINT_THREAD_FULL = "BAG FULL.  NO ROOM FOR THE THREAD."      # 背包满：放不下
HINT_THREAD_EMPTY = "NO THREAD.  WAIT FOR THE ALTAR."        # 没界丝：等圣坛生产
HINT_THREAD_CAST = "[I] TO SPAN THE GAP"                     # 站在裂缝旁：搭通道
HINT_SWEEP = "HOLD [J] TO SWEEP \u2014 THE GREY, NOT THE BLIND"   # 第四幕：按住 J 扫灰域，盲格不写
HINT_TOLERANCE = "ERRORS %d / %d \u2014 IT ONLY NEEDS TO READ"      # 第五幕：错误压进容量就能被读出来

# ==== 第一幕上手兜底（2026-11-27 新增）====
# 真人试玩反馈「不知道怎么玩」：目标只存在于右侧面板的「DARK 0 / 34」里，玩家不会自己把它
# 翻译成「补完这块石板」；灰域 5 秒就褪，全游戏没有一句字说过；卡住时也没有任何兜底。
# 三条都只补**事实**，不加新玩法、不改规则。
FILL_SLAB = "FILL THIS SLAB  %d LEFT"          # 第一幕常驻目标（世界区顶部中间）
FADE_TIP = "It fades. Write while it's lit."   # 第一次照出灰域后 5.5 秒、还没写下第一笔时
STUCK_TIP = "[SHIFT] TO LOOK.  STAND ON THE GREY, THEN [J]."   # 第一幕卡住 20 秒，只说一次

# ==== 道具（2026-11-16 作者定：每幕一个新，固定字母键）====
HINT_TIME_SLOW = "[E] TO HOLD THEM STILL"                          # 第二幕：时停
HINT_DASH = "[Q] TO DASH"                                          # 第三幕：冲刺
HINT_DECOY = "[F] TO LAY A DECOY"                                  # 第四幕：诱饵

# ==== 2. 内心独白（不打断操作）====
# 2026-11-12：原「叙事型系统提示」都搬到这里，变成码序使的嘀咕（增强代入感）。
# 除了上面那几条按键 / 道具 / 行动指令，别再用全大写系统提示「念」这些。

M1 = "Who am I?\nWhere is this?"
M2 = "What is this thing under my feet?"
M3 = "Why you two?"
# 第一幕第一波清完之后的一句（2026-11-14 拆两波）：老者交代过「每写完一部分，圣坛会护你一会儿」
A1_WAVE = "One corner holds.\nIt pushed them back."
A1_MERGE = "The edge is whole again."      # 合并一句（飘字，不冻世界）
# 第一幕老者走后、开战前：教玩家「照出三个定位图案 + 固定黑点 → 复原 → 合并板块去下一块」（心声，冻世界）
# 注：第一幕只涂 3 个定位图案 + 1 个暗模块（=100 格）；定时图案是第二幕才加的，这里不提以免误导。
A1_GUIDE = ("The Anomaly shows three finder squares and one fixed dark dot. Restore them all.\n"
            "Restore a slab, and it joins to the next — only a whole slab opens the way.")

# 这些是「从系统提示改成心声」的嘀咕（2026-11-12 作者要求），正常大小写：
MONO_STAIN = "That one failed. It's just a stain."          # 涂错成脏格
MONO_FIRST = "That one held."                                # 第一次涂对（和 MONO_STAIN 对称）
MONO_BLIND = "I can't see it. I should look first."          # 没照出灰域就落笔
MONO_EMPTY = "Nothing here yet."                             # 照了，但这个位置此刻没有可写的东西
MONO_INCOMING = "They're coming back."                       # 红怪来袭（第一幕开战）
MONO_PURPLE_IN = "Something else is moving."                 # 紫怪第一次进场
MONO_HIT = "Agh! It bit me."                                 # 被红怪咬
MONO_STAIN_HURT = "Too many stains... it's taking a toll."   # 脏格超标开始扣血
MONO_PURPLE_HIT = "So it wants me instead."                   # 坛内没黑域，紫怪转来扑人

# ==== 3. 红怪的狠话 ====

THREAT = "WE WILL BE BACK FOR BOTH OF YOU."

# ==== 4. 对话 ====

OLD_MAN = "OLD MAN"
SEQUENCER = "SEQUENCER"

# 5.1 对话一 · 坛内呼喊（13 句）
DIALOG_ONE = [
    (OLD_MAN, "You\u2014 you're a Sequencer, aren't you? I've waited so long. These creatures are a "
              "plague. They ruin my work, and sometimes they come for me."),
    (SEQUENCER, "Sequencer? Me? I only just got here. I don't even know what that is."),
    (OLD_MAN, "You've felt it, haven't you. The Anomaly under your feet, when you stand on the Altar. "
              "That's what this place is. The Altar. Only a Sequencer can call the Anomaly. I can see it "
              "on you, clear as day. You just don't know your own hands yet."),
    (SEQUENCER, "I don't understand."),
    (OLD_MAN, "I didn't either, at first. I was like you. But my predecessor told me one thing: a "
              "Sequencer only survives by finishing the rite."),
    (SEQUENCER, "..."),
    (OLD_MAN, "You saw me drive off those two red ones. They used to be Sequencers. Then they turned into this, and I don't know why. I "
              "don't know who went first. All I know is they hate this place now \u2014 they tear up the "
              "Dark on the Altar, and when there's no Dark left, they come for whoever can still make it."),
    (SEQUENCER, "Will that happen to us? What do we do?"),
    (OLD_MAN, "Finish the rite. That's all I know. I never managed it. I meant to do it with you \u2014 "
              "but I can barely call the Anomaly anymore. The writing I still remember, but I can't see "
              "what to write. I don't know why."),
    (OLD_MAN, "Anyway. I chased them off. They'll be back. It's yours now \u2014 you've got something in "
              "you. I'll go look outside, see if there's anything left that can help us."),
    (SEQUENCER, "Me?"),
    (OLD_MAN, "Trust it. A Sequencer can hold off the erosion. Every part of the rite you finish, the "
              "Altar shields you for a while."),
    (SEQUENCER, "...All right."),
]

# 5.2 对话二 · 坛外呼喊（前 8 句，之后汇合到对话一的第 5 句）
DIALOG_TWO = [
    (SEQUENCER, "Excuse me \u2014 where is this? And what were those two red things?"),
    (OLD_MAN, "I can't tell you. I haven't been here long myself. Doesn't look like anywhere meant for "
              "living. Those two keep tearing up the Dark I make. One of them came at me, so I drove them "
              "off. Maybe they saw you."),
    (OLD_MAN, "...Who are you?"),
    (SEQUENCER, "I don't know. I don't know my own name. I only know something strange happens here \u2014 "
                "under my feet, sometimes."),
    (OLD_MAN, "The Dark? Do you get the Anomaly, when you stand on the Altar?"),
    (SEQUENCER, "I don't know what that means. But it sounds... close."),
    (OLD_MAN, "Then you're a Sequencer. That's why they ran from you and not from me."),
    (SEQUENCER, "I don't understand."),
]

# 汇合点：对话一的第 5 句（下标 4，从 `I didn't either, at first...` 开始）
MERGE_INDEX = 4

# 5.3 老者离开前最后一句（`If I can.` 单独一行）
LEAVE_LINE = (OLD_MAN,
              "One more thing. It's not only the red ones out here \u2014 I've heard there are other lost "
              "ones. Watch yourself. I'll come back as soon as I can.\nIf I can.")

# ==== 5. 道具说明（拾取后显示）====

ITEM_BAG = "BAG \u2014 you can carry what you find."
ITEM_MAP = "MAP \u2014 out past the edge. A second altar, still holding a code."
ITEM_SWORD = "SWORD \u2014 the last Sequencer left it. He never finished."   # 第二幕结束的奖励：前任码序使留下（2026-11-18 定）


def branch(on_altar):
    """坛内呼喊 → 对话一；坛外呼喊 → 对话二 + 汇合点之后的对话一。"""
    if on_altar:
        return list(DIALOG_ONE)
    return list(DIALOG_TWO) + list(DIALOG_ONE[MERGE_INDEX:])


# ==== 第二幕（2026-11-11 新增，草稿见 DATA_SHIFT_第二幕英文文案.md）====
# 第二幕没有对话：老者没回来，场上没有第二个人。
# 2026-11-16：紫怪从第二幕延后到第四幕，所以这一幕只剩红怪（咬核心→板块分离），
# 紫怪的登场介绍（A4_PURPLE / A4_M2）挪到第四幕去了。绿怪（清 3×3）在第二幕低频登场。

A2_M1 = ("The old man hasn't come back.\nThe three corners are still here.\n"
         "Something between them is missing.")
A2_M2 = "Two lines.\nThey run between the corners.\nI never looked there."
A2_GREEN = "That one's green.\nIt eats a whole patch."        # 绿怪第一次进场（清 3×3）

# ==== 界丝（BOUND-THREAD）的三句（2026-11-24 新增）====
# 作者：「目前游戏里面没有讲述界丝的来历和作用」—— 此前界丝只有四句操作提示
# （`HINT_THREAD_*`），玩家知道要按 I，但不知道这根丝是什么、从哪来、凭什么架得住裂缝。
# 写法跟着第二幕的调子：短句、不解释原理、不煽情，只让他看见什么就说什么。
A2_THREAD_BORN = ("The altar grew a thread.\n"
                  "One at a time, on the dark dot.")
A2_THREAD_PICK = ("It's the altar's own material.\n"
                  "It knows it's broken.\n"
                  "I can pull it across a gap.")
A2_THREAD_BRIDGE = "It won't hold long."      # 第一次搭成通道：飘字（不停世界，玩家正在走）

# 道具解锁（2026-11-16 作者定：每幕一个新）
A2_TIMESLOW = "I can make the pattern hold them still."       # 第二幕：时停
A3_DASH = "I can cross the lines in one step."                # 第三幕：冲刺
A4_DECOY = "A false cell. Let them chase it."                 # 第四幕：诱饵

# 天赋觉醒横幅（2026-11-16：屏幕中央大横幅，比飘字更醒目，不冻世界）
# 2026-11-29 作者：「四个技能介绍的太简单，玩家很容易没弄明白这个技能的作用」——
# 每一项多一句**效果说明**（带真实数值：持续 / 减速 / 冷却 / 格数 / 次数），
# 由 `ui._draw_awaken()` 折行画在名字下面；改 config 的数值时记得同步这几句。
AWAKEN = {
    "timeslow": ("TIME SLOW", "[E]",
                 "EVERY MONSTER MOVES 70% SLOWER FOR 3s.\n20s COOLDOWN."),
    "dash": ("DASH", "[Q]",
             "STEP 3 CELLS THE WAY YOU FACE.\nSTOPS AT WALLS AND GAPS.  5s COOLDOWN."),
    "decoy": ("DECOY", "[F]",
              "A FAKE CELL THAT LURES MONSTERS AWAY FROM YOU.\n"
              "PUT IT ON A WHITE CELL IN THE ALTAR.\n"
              "LASTS 10s OR 4 HITS.  25s COOLDOWN."),
}

# 按键教学动画（2026-11-20）：键帽文本 + 右侧短标签，画法在 ui.py。
# 元组 = (短标签, 键帽文本)；E/Q/F 三技能走觉醒横幅（AWAKEN），不在此列。
TEACH = {
    "move":    ("MOVE",    "WASD"),
    "shift":   ("ANOMALY", "SHIFT"),
    "write":   ("DARK",    "J"),
    "erase":   ("ERASE",   "K"),
    "pick":    ("PICK UP", "B"),
    "bridge":  ("SPAN",    "I"),
    "sword":   ("SWORD",   "U"),
    "revive":  ("HELP",    "H"),
    "sweep":   ("SWEEP",   "HOLD J"),
    "holdfmt": ("HOLD",    "HOLD J"),
}

# 核心被破坏 / 修复（2026-11-15 作者定的「核心」机制）
CORE_BROKEN = "The core broke.\nThat slab is loose."          # 板块分离（飘字）
CORE_FIXED = "The core holds.\nThe slab is whole again."      # 补满核心、板块合回（飘字）



# ==== 第三幕（2026-11-12 新增，草稿见 DATA_SHIFT_第三幕英文文案.md）====
# 老者回来了，带回「怎么读这张码」，替码序使写整副骨架（定位+定时+暗模块+格式，2026-11-19 起）；追兵（黄怪，M2）随后就到。
#
# 能力设定（2026-11-15 作者定，解决「他没能力了为什么还能写」的矛盾）：
#   · 「召唤异象（照灰域）」是码序者独有的天赋，也是唯一在衰退的能力
#   · 「写黑域」是照着灰域落笔的机械活，谁都能做
#   · 老者写了几十年，把「召唤异象」的感知力烧到几乎没了 —— 还能写，但看不见该写哪
#   · 所以第三幕他只能写「背得下来的」整副骨架（定位/定时/暗模块/格式都是固定结构，异象照不出来），
#     数据区要现照现写，那是码序使（玩家）的活。第一幕台词已按此埋下伏笔。

DIALOG_THREE = [
    (OLD_MAN, "I found another Altar. Out past the edge. Fallen in \u2014 but the code on it still reads."),
    (SEQUENCER, "You can read it?"),
    (OLD_MAN, "Not the code. What reads it. Every code carries a short note telling you how to read the "
              "rest. Two lines, running out from the corners."),
    (SEQUENCER, "I've never seen anything there."),
    (OLD_MAN, "You wouldn't. It doesn't glow, and the Anomaly won't show it. It took me years to learn "
              "where to look. You've had an hour."),
    (OLD_MAN, "At your speed you'd be at it all night. I'll write it. I know the order."),
    (SEQUENCER, "Then what do I do?"),
    (OLD_MAN, "Keep them off me. And keep what you've already written \u2014 they'll take that too."),
    (SEQUENCER, "Who?"),
    (OLD_MAN, "Behind me."),
    (OLD_MAN, "Yellow ones. They guard what's left of the old Altar. I read the half-sentence off it "
              "before it fell \u2014 they've been after me since."),
    (SEQUENCER, "They're coming."),
    (OLD_MAN, "They're already here. Don't let them reach the lines."),
]

A3_M1 = ("He writes without looking down.\nI still can't see the lines.")
A3_M2 = "It's eating what he wrote."                       # 第一次格式格被怪吃掉
A3_M3 = "The corners line up.\nThe rest is only pattern."  # 清屏前最后一格写完

# 第三幕 M2：黄怪 / 老者倒下与救援
A3_Y1 = "That one isn't going for the code.\nIt's going for him."   # 第一只黄怪进场
A3_DOWN = "He's down.\nI have to get to him."                        # 老者倒下
A3_UP = "Up. Come on. Up."                                           # ⚠️ 暂未使用：救援中说台词会冻住世界，
                                                                  # 反而救不起来（见 Game.update_revive）
A3_UP_MAN = "Still here. Keep going."                              # 他站起来之后自己回一句
A3_STAGGER = "Ah\u2014 hold on. I lost the line."                   # 第一次被咬断（笔停在半空）
A3_READ = "That\u2019s the reading. The rest is yours."             # 整副骨架写完：剩下的归玩家


# ==== 第四幕（2026-11-14 新增）====
# 骨架齐了，剩下的是「内容」：数据区没有结构可讲，只能一格一格填。
# 所以这一幕不引入新角色、不引入新图案 —— 它换的是**动词**（按住 J 扫），
# 文案只负责把「他走了，读法留下来了」和「它不想让我把句子写完」这两句交代清楚。
# 2026-11-16：紫怪从第二幕**延后到这里**首次登场（A4_PURPLE 介绍它），清行的痛感由 A4_M2 接。

A4_M1 = ("He came back.\nHe keeps the frame. I keep the words.\n"
         "The frame is everyone's. The words are only mine.")   # 末行 2026-11-18 补：数据区=专属、骨架=通用
# 第四幕起脏格不再有（2026-11-20）：前三幕「闭眼写=脏格扣血」是教学期的纠错，
# 这一幕换成「扫灰域、盲格跳过」—— 主角已学会先看清再落笔，惩罚自然退场。
# 呼应第一幕 MONO_BLIND「I should look first」，是同一句的成长闭环。
A4_NO_STAIN = "No more stains. I've learned to look first."
A4_PURPLE = "That's not one of the red ones.\nIt's slower. It's looking at the lines."  # 紫怪首次进场
A4_M2 = "It didn't take one cell.\nIt took the whole line."        # 第一次被紫怪清行
A4_M3 = "Almost.\nDon't stop now."                                 # 剩下不到 15 格


# ==== 第五幕（2026-11-14 新增）====
# 码被侵蚀掉几块。玩家第一次知道「这张码允许你错」—— 不是补完，是**够用**。

A5_M1 = ("It's not eating the cells.\nIt's eating what they say.\n"
         "Not all of it. Never all of it.\n"
         "If I don't remember in time... it's gone.")   # 2026-11-18：末行补「侵蚀=我自己的遗忘」
A5_M2 = "Three blocks.\nThat's all it needs."                     # 第一次错误数 ≤ 容量（备用）
A5_M3 = "Enough.\nLet it read."                                   # 进入扫描
A5_FRAME = "The frame.\nLet him have it."                           # 骨架第一次被清坏：他管这一头（只一次）
END_LINE = "IT READS:  %s"                                         # 结局页副标题：把这张码的内容念出来
# 结局页脚注（2026-11-22 新增）：整条彩蛋链的第一跳是「拿手机扫屏幕上这张码」，
# 但游戏里从来没有一个字提过这件事 —— 玩家不一定想得到扫自己的屏幕。
# 这句话只做一件事：让那个动作变得可能被想到。语气保持全大写、不解释。
END_HINT = "SCAN IT WITH YOUR PHONE."

# ==== 第五幕尾声 · 老者消失（2026-11-18 新增）====
# 码读出来了，记录的是码序者。老者记不住自己的数据区，于是「这张码里没有他」——
# 他会消失，但不会变成怪物，因为还有人记得他。这是他最后一段话，逐句推进。
EPILOGUE = [
    "You finished it.\nYou won't be forgotten.",
    "Me \u2014 I couldn't keep my own data.\nI'll be forgotten.\nBut not like them. Not one of them.",
    "And you'll remember me.\nSo it's all right.",
    "Goodbye, child.",
]
# 老者消失后，码序使的收尾独白：回应「你还记得我」，也为「把他也写下来」埋下彩蛋伏笔。
EPILOGUE_LAST = "I'll remember.\nI'll write it down somewhere."
# 全游戏最后一句：这张码 / 这一切，记的是「你来过」—— 主角失忆，码替它记住了它存在过。
# 原主角码内容「YOU WERE HERE」（2026-11-19 已改成 URL），这句情感落点移到独白收尾。
EPILOGUE_FINAL = "You were here."

# ==== 第二圣坛（2026-11-25 新增）：把老者的码补全 ====
# 第五幕结局页按回车 → 传送到第二圣坛（无怪）。骨架已经在那儿，缺的是数据区。
ACT6_M1 = ("The map has his words.\n"
           "Maybe I can use them to bring him back.")
# 扫描读完、老者重新出现时他说的一句
ACT6_BACK = "You wrote it down.\nSo I wasn't forgotten."
ACT6_SHIFT_REFUSE = "THIS ISN'T MY CODE \u2014 THE MAP HAS IT"   # 第二圣坛按 Shift（底部提示条）
MAP_CARD_TITLE = "THE MAP"                                        # 进第二圣坛时翻开的地图卡片
MAP_CARD_SUB = "HIS CODE \u2014 EVERY CELL OF IT"
# 第二圣坛通关后的结局页标题
ACT6_END_TITLE = "THE END"


def act_title(act):
    """第 N 幕的结束字幕。"""
    if act >= 5:
        return ACT5_TITLE
    if act >= 4:
        return ACT4_TITLE
    if act >= 3:
        return ACT3_TITLE
    return ACT2_TITLE if act >= 2 else ACT_TITLE
