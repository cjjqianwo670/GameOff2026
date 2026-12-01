# -*- coding: utf-8 -*-
"""游戏主类：状态机、每帧更新、输入分发。

只管「规则」：画法在 ui.py，数值在 config.py，台词在 story.py。

第一幕（含剧情层）的相位：
    TITLE
      └ INTRO      碎码动画 → 只剩脚下 5×5 → M1
        └ TUTORIAL 提示走路 → 移动满 5 秒 → 提示 Shift → 第一次照出灰域 → M2
          └ FREE_ROAM  老者驱赶两只红怪（狠话 → M3）；可选看死怪 / 道具；靠近按 T 呼喊
            └ DIALOG   回车逐句；坛内 / 坛外两条支线在指定句汇合
              └ GAP    老者离开 → 10 秒空档（**检查点打在这里**）
                └ BATTLE  红怪来袭：涂满 100 格
                  └ CLEAR   圣坛发光 → 走进圣坛 → 圆形波清场
                    └ REWARD  BAG 浮出 → 按 B 拾取 → 光扩散
                      └ END  ACT 1 — END
    战斗相位血量归零 → DEAD → 回到 GAP 起点
"""

import math
import os
import random
import sys

import pygame

from src import assets, lang, settings, sfx, story
from src.board import Board
from src.config import (
    BANNER_TIME, BOARDS, BOARD_ORDER, CALL_RANGE_PX, CELL, CLEAR_WAVE_HOLD, CLEAR_WAVE_SPEED, C_BG, C_MIRAGE, C_MONSTER, C_OLDMAN,
    AWAKEN_TIME,
    C_PLAYER, C_PURPLE, CLOSE_RANGE_PX, DEBRIS_ANGLE, DEBRIS_DEATH, DEBRIS_DRAG, DEBRIS_SHRINK,
    DEBRIS_POP, DEBRIS_PULL, DEBRIS_PULL_EASE, DEBRIS_UP, FPS,
    GAP_SECONDS, GRID_N, HEALTH_MAX, HINT_TIME, STUCK_TIP_SECONDS, HIT_DAMAGE, INTRO_FADE, INTRO_FALL, INTRO_SHOW, MIRAGE_ALPHA_MAX,
    CLEAR_GLOW_TIME, MINI_WAVE_REACH, DLG_CPS, DLG_FONT, DLG_LAST_MIN_SHOW, DLG_NAME_FONT, INTRO_TOTAL,
    ITEM_PICK_RANGE,
    ITEM_RISE_TIME, MONO_CPS, MONO_FADE_OUT, MONO_FONT, MONO_REPEAT_GAP, MONOLOGUE_TIME, OLDMAN_CELL,
    TOAST_GAP, TOAST_MAX, TOAST_TIME,
    OLDMAN_BLAST_RADIUS, OLDMAN_HP, OLDMAN_REVIVE_HP,
    OLDMAN_REVIVE_RANGE, OLDMAN_REVIVE_TIME, PROMPT_FONT,
    OLDMAN_CELL_ACT1, OLDMAN_LEAVE_SPEED, OLDMAN_RUN_SPEED, DIALOG_STEP_TIME, OLD_MAN_CODE, PLAYER_GLOW_R, PLAYER_START_CELL, RED_RADIUS,
    RED_SPAWN_ACCEL, RED_SPAWN_ACCEL_PERIOD, RED_SPAWN_PER_MIN,
    RED_SPD_JITTER,
    GREEN_FIRST_DELAY, GREEN_HIT_DAMAGE, GREEN_SPAWN_PER_MIN, GREEN_SPEED,
    TIME_SLOW_DURATION, TIME_SLOW_FACTOR, TIME_SLOW_CD, DASH_DIST, DASH_CD, DECOY_LIFE, DECOY_HP, DECOY_CD,
    RED_SPEED, REWARD_DELAY, REWARD_WAIT, SWORD_TRY_SECONDS, SWORD_AFTER_TRY, SC_B, SC_ENTER, SC_ESC, SC_F1, SC_J, SC_K, SC_KP_ENTER,
    SC_H, SC_I, SC_Q, SC_E, SC_F, SC_LEFT, SC_RIGHT, SC_M, SC_SHIFT, SC_SPACE, SC_T, SC_U, SC_UP, SC_DOWN, SC_W, SC_S, SHAKE_LEAD, SHAKE_SEQ, SHAKE_STEP, SPAWN_ORIGIN,
    SPAWN_PX,
    SCRIBE_FLASH, SCRIBE_PAUSE, SCRIBE_WALK_SPEED, FORMAT_HOLD_TIME, SPREAD_TIME, STAIN_DAMAGE, STAIN_LIMIT,
    SWORD_CD, SWORD_KNOCKBACK_SPEED, SWORD_KNOCKBACK_TIME, SWORD_RANGE, SWORD_SWING_TIME, TARGET_N,
    TARGET_OFFSET,
    DIRTY, MIRAGE_FADE, THREAT_TIME, VALID, WHITE, YELLOW_BITE_DAMAGE, YELLOW_FIRST_DELAY, YELLOW_PLAYER_DAMAGE,
    YELLOW_MAX, YELLOW_SPAWN_PER_MIN,
    ANOMALY_MISS_LIMIT, TUTORIAL_MOVE_SECONDS, TUTORIAL_MAX_SECONDS, WINDOW_H, WINDOW_W,
    A2_OPEN_SECONDS, PURPLE_FIRST_DELAY, PURPLE_HIT_DAMAGE,
    PURPLE_SPAWN_PER_MIN_ACT4,
    MIRAGE_RADIUS_ACT4, ALMOST_OWE, ERODE_BLOCKS, PURPLE_SPAWN_PER_MIN_ACT5, SCAN_TIME,
    ERODE_EVERY, ERODE_CAP, OLDMAN_REPAIR_PAUSE,
    THREAD_SPAWN_INTERVAL, THREAD_MAX, THREAD_BRIDGE_CAST, THREAD_BRIDGE_LIFE, THREAD_PICK_RANGE,
    TEACH_TIME, TEACH_GAP,
    MASTER_VOLUME, SFX_VOLUME, MUSIC_VOLUME, MUSIC_FADE_MS
)
from src.entities import Decoy, GreenOne, Item, Monster, OldMan, Player, PurpleOne, SceneRed, YellowOne
from src.grid import altar_center, cell_center
from src.input_state import InputState
from src.qr import (ERROR_TOLERANCE, core_board_of, finder_cores, format_dark_cells, generate_target,
                    make_qr, module_table, required_cells, structural_black_cells)
from src.ui import (PAUSE_OPTIONS, dialog_char_total, draw_dead, draw_dialog, draw_end, draw_hud, draw_map_card, title_lang_rects,
                    draw_pause, draw_title, draw_world, make_stain_tile)

WEB = sys.platform == "emscripten"      # pygbag / WebAssembly：音频改读预渲染 wav

# 可移动 / 可涂的相位
MOVE_STATES = ("TUTORIAL", "FREE_ROAM", "GAP", "BATTLE", "CLEAR", "REWARD", "A2_OPEN", "ALTAR2")
PAINT_STATES = ("TUTORIAL", "FREE_ROAM", "GAP", "BATTLE", "A2_OPEN", "ALTAR2")

# ==== 音效（可选：设备开不出来就静音，绝不拖垮游戏）====


class _Audio:
    """把 sfx.py 合成的 PCM 包成 pygame.mixer.Sound，按名播放。

    sfx 是 16-bit **单声道**，所以 mixer 优先锁成单声道；设备只给立体声时，
    按实际声道数把 PCM 补成双声道，否则会被交错播放、时长腰斩、音色失真
    （2026-11-24 实测 paint 0.05s 只剩 0.025s）。
    mixer 初始化失败（无声卡 / 权限）时静默降级为 no-op，游戏照常跑。
    """

    def __init__(self):
        self.enabled = False
        self.muted = False
        self._channels = 1
        self._sounds = {}
        self._music_sounds = {}
        self._music_ch = []
        self._music_active = None
        self._music_name = None
        self._music_volume = MASTER_VOLUME * MUSIC_VOLUME
        self._ducked = False
        # 测试用 dummy 驱动：反正不出声，别花时间合成 12 秒的音乐
        self._dummy = os.environ.get("SDL_AUDIODRIVER") == "dummy"
        self._web = WEB
        rate = sfx.WEB_RATE if WEB else sfx.RATE      # 网页版用构建时导出的 22050Hz wav
        try:
            init = pygame.mixer.get_init()
            if init != (rate, -16, 1):
                if init is not None:
                    pygame.mixer.quit()          # 设备已被 pygame.init() 开成立体声：重开
                try:
                    # 优先锁死采样率 / 16-bit / 单声道，和资源完全一致
                    pygame.mixer.init(frequency=rate, size=-16, channels=1,
                                      buffer=512, allowedchanges=0)
                except pygame.error:
                    # 少数声卡只给立体声：频率和位深仍锁住，声道按实际值补数据
                    pygame.mixer.init(frequency=rate, size=-16, channels=1,
                                      buffer=512,
                                      allowedchanges=pygame.AUDIO_ALLOW_CHANNELS_CHANGE)
            self._channels = pygame.mixer.get_init()[2]
            vol = MASTER_VOLUME * SFX_VOLUME
            for name in sfx.SOUNDS:
                if WEB:
                    # 浏览器里现算太慢：读构建时导出的 ogg
                    s = pygame.mixer.Sound(assets.path("assets", "audio", "sfx_%s.ogg" % name))
                else:
                    pcm = sfx.to_channels(sfx.build_pcm(name), self._channels)
                    s = pygame.mixer.Sound(buffer=pcm)
                s.set_volume(vol)
                self._sounds[name] = s
            # 音乐独占 0/1 两条通道，音效永远抢不到它们
            pygame.mixer.set_reserved(2)
            self._music_ch = [pygame.mixer.Channel(0), pygame.mixer.Channel(1)]
            self.enabled = True
        except Exception:
            self.enabled = False
            self._sounds = {}
            self._music_ch = []

    def play(self, name):
        if not self.enabled or self.muted:
            return
        s = self._sounds.get(name)
        if s is not None:
            s.play()

    # ---- 背景音乐（2026-11-24）----
    def _music_sound(self, name):
        s = self._music_sounds.get(name)
        if s is None:
            if WEB:
                s = pygame.mixer.Sound(assets.path("assets", "audio", "music_%s.ogg" % name))
            else:
                pcm = sfx.to_channels(sfx.build_music(name), self._channels)
                s = pygame.mixer.Sound(buffer=pcm)
            self._music_sounds[name] = s
        return s

    def play_music(self, name):
        """换背景音乐（交叉淡化）。同名重复调用直接忽略。"""
        if name == self._music_name:
            return
        self._music_name = name
        if not self.enabled or not self._music_ch or self._dummy:
            return
        try:
            sound = self._music_sound(name)
            if self._music_active is self._music_ch[0]:
                new = self._music_ch[1]
            else:
                new = self._music_ch[0]
            if self._music_active is not None:
                self._music_active.fadeout(MUSIC_FADE_MS)
            vol = 0.0 if self.muted else self._music_volume * (0.3 if self._ducked else 1.0)
            new.set_volume(vol)
            new.play(sound, loops=-1, fade_ms=MUSIC_FADE_MS)
            self._music_active = new
        except Exception:
            self._music_active = None

    def stop_music(self, fade_ms=MUSIC_FADE_MS):
        self._music_name = None
        if self._music_active is None:
            return
        try:
            self._music_active.fadeout(fade_ms)
        except Exception:
            pass
        self._music_active = None

    def set_muted(self, muted):
        self.muted = muted
        vol = 0.0 if muted else self._music_volume * (0.3 if self._ducked else 1.0)
        for ch in self._music_ch:
            try:
                ch.set_volume(vol)
            except Exception:
                pass

    def update(self, ducked=False):
        """每帧调一次：暂停时把音乐压到 30%，不打断音效。

        只在状态切换时改音量 —— 每帧 set_volume 会打断 `fade_ms` 的淡入。
        """
        if self.muted or self._music_active is None or ducked == self._ducked:
            return
        self._ducked = ducked
        try:
            self._music_active.set_volume(self._music_volume * (0.3 if ducked else 1.0))
        except Exception:
            pass


# ==== 游戏主类 ====


class Game:
    def __init__(self, window, load_settings=True):
        self.window = window
        self.canvas = pygame.Surface((WINDOW_W, WINDOW_H))
        self.screen = self.canvas
        self.scale = window.get_width() / float(WINDOW_W)
        self.needs_scale = window.get_width() != WINDOW_W
        self.input = InputState()
        self.running = True
        self.debug = False
        self.last_sc = -1
        self._last_dt = 1.0 / FPS
        self.audio = _Audio()

        # 字体只建一次（中英两套）：切换语言时只换 `f_xxx` 指向的对象，
        # ui.py 里 100+ 处 `g.f_xxx` 的绘制代码一行都不用改。
        self.lang = lang.LANG
        self._font_sets = {"en": self._make_fonts(None)}   # 中文那套第一次切过去才建（省启动时间）
        self.apply_fonts(self.lang)
        if load_settings:                                  # 上次选的语言（桌面写盘 / 网页 localStorage）
            saved = settings.load_lang()
            if saved and saved != self.lang:
                self.set_language(saved, remember=False)

        # 复用贴图（每帧新建 Surface 会掉帧）
        self.mirage_tile = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        self.mirage_tile.fill(C_MIRAGE)
        self.ghost = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        self.ghost.fill((*C_MIRAGE, 255))
        self.glow = pygame.Surface((PLAYER_GLOW_R * 2, PLAYER_GLOW_R * 2), pygame.SRCALPHA)
        pygame.draw.circle(self.glow, (*C_PLAYER, 42), (PLAYER_GLOW_R, PLAYER_GLOW_R), PLAYER_GLOW_R)
        # 红怪身下的一圈暗红光：贴图里现画会掉帧，预生成一张
        self.red_glow = pygame.Surface((RED_RADIUS * 2 + 20, RED_RADIUS * 2 + 20), pygame.SRCALPHA)
        pygame.draw.circle(self.red_glow, (*C_MONSTER, 22),
                           (RED_RADIUS + 10, RED_RADIUS + 10), RED_RADIUS + 5)
        self.flash_surf = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        self.flash_surf.fill((*C_MONSTER, 120))
        self.flash_surf_purple = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        self.flash_surf_purple.fill((*C_PURPLE, 130))
        # 第三幕：老者落笔的暖色闪光（和「被咬红」「被清紫」区分开 —— 这是好事发生）
        self.flash_surf_scribe = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
        self.flash_surf_scribe.fill((*C_OLDMAN, 110))
        self.stain_tile = make_stain_tile()
        self.shake_buf = pygame.Surface((WINDOW_W, WINDOW_H))
        self.spread_surf = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)

        # --- 状态 ---
        self.state = "TITLE"
        self.menu_t = 0.0
        self.audio.play_music("title")        # 标题页环境音
        # 暂停菜单：当前高亮项 0继续 / 1语言 / 2重开本幕 / 3退出
        self.pause_sel = 0
        self.pause_prev = ""                   # 暂停菜单：进菜单前的状态（继续时回去）
        self.epilogue_i = 0                    # 第五幕尾声：老者告别说到第几句
        self.rng = random.Random()
        self.target = []
        self.qr_content = ""
        self.must = set()
        self.cw_modules = {}                          # 第五幕：码字编号 → [(r, c, 该黑吗)]
        self.fn_modules = []                          # 第五幕：骨架格 [(r, c, 该黑吗)]
        self.scan_t = 0.0
        self.erode_t = 0.0
        self.end_line = ""                            # 结局页副标题（读出来的内容）
        self.board = None
        self.player = None
        self.oldman = None
        self.oldman_turned = False
        self.call_armed = False                       # T 呼叫提示已激活：靠近老者后保持到对话开始
        self.opening_done = False                     # 第一幕开场「老者赶走两只红怪」已经播完
        self.talked = False                           # 第一幕：跟老者说过话（教程第 1 步）
        self.dlg_back = "FREE_ROAM"                   # 对话结束后回到哪个相位
        self.has_sword = False                        # 第二幕收尾拿到（M2 才能用）
        self.sword_practice = False                   # 第二幕收尾捡到剑：这一段是「练剑时间」
        self.sword_tried = False                      # 这一段里有没有挥过（挥了就早一点收尾）
        self.sword_try_t = None                       # 第一次挥剑的时刻（reward_t）
        # 道具（2026-11-16 作者定：每幕一个新，固定字母键）
        self.has_time_slow = False                    # 时停(E)：第二幕解锁
        self.has_dash = False                         # 冲刺(Q)：第三幕解锁
        self.has_decoy = False                        # 诱饵(F)：第四幕解锁（CD 技能，2026-11-19）
        self.time_slow_t = 0.0                        # 时停剩余时长（>0 正在生效）
        self.time_slow_cd = 0.0                       # 时停冷却
        self.dash_cd = 0.0                            # 冲刺冷却
        self.decoy_cd = 0.0                           # 诱饵冷却
        self.decoys = []                              # 场上还活着的诱饵
        self.dlg_after = None                         # 对话结束之后去哪（第三幕说完就开打）
        # 第三幕：老者替你写格式信息
        self.format_cells = set()                     # 本幕该黑的格式格（主网格坐标）
        self.format_seen = set()                      # 已经写黑过的 → 用来发现「又被吃掉了」
        self.format_warned = False
        self.scribe_cells = []                        # 他负责写的骨架格清单（测试用）
        self.scribe_scope = set()                     # 他负责写的骨架格集合（第三幕，2026-11-19 起不限于格式信息）
        self.scribe_target = None                     # 当前锁定的那一格（写完就清空，下一帧重挑）
        self.scribe_i = 0                             # **累计写过几格**（只增，给测试看「他在干活」）
        self.scribe_done_said = False                 # 「读通了，剩下归你」说过没有
        self.stagger_said = False                     # 「被咬断」那句说过没有
        self.scribe_t = 0.0
        self.scribe_writing = False                   # False=在走 / True=站定了准备落笔
        self.scribe_said = False
        self.fill_t = 0.0                             # 按住 J 写格式格的进度（0 → FORMAT_HOLD_TIME）
        self.fill_cell = None                         # 这个进度属于哪一格（换格就从 0 数）
        self.hold_said = False                        # 「格式格要按住」教过一次没有
        self.almost_said = False                      # 第四幕「快写完了」那句说过没有
        # 第四幕：老者回来补骨架（定位/定时/格式/暗模块），数据区他一格不碰
        self.repair_cells = set()
        self.repair_target = None
        self.repair_writing = False
        self.repair_t = 0.0
        self.repair_i = 0
        self.frame_said = False                       # 第五幕「骨架归他」那句说过没有
        # 第三幕 M2：黄怪 / 老者倒下与救援 / 挥剑
        self.yellows = []
        self.yellow_t = 0.0
        self.yellow_spawned = 0
        self.revive_t = 0.0                           # 按住 H 的累计时间（0 → OLDMAN_REVIVE_TIME）
        self.down_said = False
        self.swing_t = 0.0                            # 挥砍的视觉残留
        self.sword_cd = 0.0
        # 界丝（BOUND-THREAD，第二幕起贯穿始终）
        self.thread_count = 0                         # 背包里的界丝数量（堆叠占 1 格）
        self.thread_spawn_t = THREAD_SPAWN_INTERVAL   # 黑点生产计时
        self.thread_on_cell = False                   # 固定黑点上是否停着一根（不取走就停产）
        self.thread_bridge = None                     # 活动通道 {"cells":[...], "t":剩余秒}
        self.thread_cast_t = 0.0                      # 按 I 搭通道的读条进度
        self.health = HEALTH_MAX
        self.monsters = []
        self.claims = {}
        self.scene_reds = []

        self.act = 1                                 # 第几幕（第二幕复用同一个棋盘）
        self.purples = []                            # 第四幕的紫怪（the purple one）
        self.purple_t = 0.0                          # 距离上一只紫怪的计时
        self.purple_spawned = 0                      # 本幕已经来过几只（首只要 8 秒）
        self.greens = []                             # 第二幕的绿怪（the green one）
        self.green_t = 0.0                           # 距离上一只绿怪的计时
        self.green_spawned = 0                       # 本幕已经来过几只（首只 12 秒）
        self.open_t = 0.0                            # 第二幕开场的计时
        self.anim_t = 0.0                            # 只给贴图动画用（呼吸 / 触须 / 光标闪）
        self.elapsed = 0.0
        # 第一幕不放怪（2026-11-14 作者定）：合并四块是纯解谜，战斗留给第二幕
        self.spawn_rate = 0.0 if self.act == 1 else RED_SPAWN_PER_MIN
        self.spawn_acc = 0.0
        self.accel_step = 0
        self.checkpoint = None

        # 开场动画
        self.intro_t = 0.0
        self.debris = []
        self.shake_t = 0.0
        self.shake_started = False
        self.shake_off = (0, 0)
        self.burst_done = False
        self.hint_alpha = 0

        # 文本通道
        self.mono_text = ""
        self.mono_t = 0.0
        self.mono_total = 0.0
        # 心声会**冻住整个世界**等回车（作者 2026-11-12）：
        #   mono_hold    True = 暂停中（update 直接 return，只走打字机）
        #   mono_elapsed 出现多久了（打字机 + 淡入）
        #   mono_type_time 这一句打完要多久
        #   mono_gap / mono_last 同句冷却：连续涂错只冻一次
        self.mono_hold = False
        self.mono_elapsed = 0.0
        self.mono_type_time = 0.0
        self.mono_gap = 0.0
        #   toasts 嘀咕（不冻世界的反馈）：[[文字, 活了多久, 寿命, 说话人], ...]
        self.toasts = []
        self.mumble_last = ""
        self.mumble_gap = 0.0
        self.mono_who = ""
        self.mono_last = ""
        self.hint_text = ""
        self.hint_t = 0.0
        self.prompt_text = ""
        self.threat_t = 0.0
        self.banner_text = ""
        self.banner_t = 0.0
        self.banner_total = 1.0
        self.awaken_kind = ""                 # 觉醒横幅：正在播的天赋图标 kind
        self.awaken_t = 0.0                   # 横幅剩余时长
        self.awaken_total = 1.0
        self.teach_kind = ""                  # 按键教学动画：正在播的 kind
        self.teach_t = 0.0                    # 剩余时长
        self.teach_total = 1.0
        self.teach_taught = set()             # 去重：每个 kind 整局只播一次
        self.teach_pending = ""               # 排队中：当前动画播完+间隔后再放
        self.teach_gap_t = 0.0                # 两条动画之间的间隔计时
        # 第一幕上手兜底（2026-11-27）：卡住提示
        self.stuck_t = 0.0                    # 距上一次写下黑域过了多久
        self.stuck_said = False
        self.talk_block_said = False    # 「涂满了但没跟老者说话」只提示一次
        self.obj_flash_t = 0.0                # 目标条「刚有进展」的强调色余晖
        self.fade_tip_t = 0.0                 # 「灰域会褪」在目标条上的停留时间

        # 教程
        self.move_time = 0.0
        self.last_cell = None
        self.reveal_used = False
        self.looked = False             # 「认真看过一次地面」：T 的提示要等它
        self.taught_write = False       # 第一笔落下去之前，一直教「站在灰上按 J」
        self.tut_t = 0.0                # 教程计时：站着不动的玩家也得收到提示
        self.tut_moved = False          # 教程第一步（走）是否已完成（2026-11-27 三步门槛）
        self.stain_demoed = False       # 教程里「故意写错一格」是否已经示范过（第四步）
        self.stain_erased = False       # 那格脏格是否已经擦掉（第五步）
        self.tut_stains0 = 0            # 示范前累计的脏格数：示范犯的错不算进额度
        self.anomaly_miss = 0
        self.stain_warned = False
        self.wipe_warned = False                     # 第二幕：第一次被清行的独白只放一次
        self.thread_born_said = False                # 界丝：第一次长出来 / 第一次捡起 / 第一次搭成
        self.thread_pick_said = False
        self.thread_bridge_said = False

        # 过场
        self.cs_t = 0.0
        self.cs_red_in = False
        self.cs_flee = False
        self.cs_m3 = False
        self.oldman_faced_altar = False

        # 对话
        self.dlg_lines = None
        self.dlg_i = 0
        self.dlg_t = 0.0
        self.dlg_phase = "talk"
        self.dlg_walk_to = None                        # 以 "approach" 相位走近的目标格（2026-11-29）
        self.dlg_run_t = 0.0
        self.dlg_hold = 0.0
        self.dlg_t = 0.0

        # 第一幕开场的各种计时 / 标记
        # 清屏 / 奖励
        self.clear_phase = None
        self.clear_t = 0.0
        self.wave_r = 0.0
        self.glow_t = 0.0
        self.items = []
        self.has_bag = False
        self.has_map = False
        self.map_card = False                         # 进第二圣坛时那一下「翻地图」的卡片（2026-12-01）
        self.reward_phase = None
        self.reward_t = 0.0
        self.spread_r = 0.0
        self.gap_t = 0.0

    # ---------- 开局 ----------
    def start_act(self):
        self.act = 1
        self.audio.play_music("act1")
        self.target, self.qr_content = generate_target(self.rng)
        self.must_all = required_cells(self.target, act=self.act)
        # 第一幕分两波（2026-11-14）：先写完自己醒来的那个角（左下定位图案 33 格）→ 一次清屏 →
        # 再写另外两个角 + 暗模块（67 格）。理由：100 格是全程最长的活，却压在玩家最不熟练的时候；
        # 拆开之后「清屏」这个爽点在第一幕就出现一次，而不是只在幕末。
        # 第一幕：圣坛是**四块分裂的**，只有左下（出生那块）通着。
        # 每复原一块，下一块就接回来（见 start_next_board()）——2026-11-14 重做。
        self.act1_wave = 1
        self.stuck_t = 0.0
        self.stuck_said = False
        self.talk_block_said = False    # 「涂满了但没跟老者说话」只提示一次
        self.obj_flash_t = 0.0
        self.fade_tip_t = 0.0
        self.boards_open = ["BL"] if self.act == 1 else None
        self.must = self.board_cells(BOARD_ORDER[0]) if self.act == 1 else set(self.must_all)
        self.board = Board(self.target, self.must, self.boards_open)
        self.player = Player()
        # 第一幕他站在玩家板块**下方的平地**上（不在任何一块石板上），面朝坛内（朝上）
        self.oldman = OldMan(OLDMAN_CELL_ACT1, facing=0)
        self.oldman_turned = False
        self.call_armed = False
        self.opening_done = False               # 开场演出在出生时播（2026-11-28）
        self.talked = False                     # 教程第 1 步：走过去跟他说句话
        self.dlg_back = "FREE_ROAM"
        self.health = HEALTH_MAX
        self.monsters = []
        self.purples = []
        self.purple_t = 0.0
        self.purple_spawned = 0
        self.greens = []
        self.green_t = 0.0
        self.green_spawned = 0
        self.open_t = 0.0
        self.claims = {}
        self.scene_reds = []
        self.elapsed = 0.0
        self.spawn_acc = 0.0
        # 第一幕不放怪（2026-11-14 作者定）：合并四块是纯解谜，战斗留给第二幕。
        # 相位机不动（GAP → BATTLE 照走），只是刷怪速率 0 —— update_battle 里 interval 直接算成无穷。
        self.spawn_rate = 0.0 if self.act == 1 else RED_SPAWN_PER_MIN
        self.accel_step = 0

        self.reset_mono()
        self.hint_text, self.hint_t = "", 0.0
        self.prompt_text = ""
        self.threat_t = 0.0
        self.banner_text, self.banner_t = "", 0.0
        self.awaken_kind = ""
        self.awaken_t = 0.0
        self.awaken_total = 1.0
        self.teach_kind = ""
        self.teach_t = 0.0
        self.teach_total = 1.0
        self.teach_taught = set()             # 完整重开才清空（换幕保留）
        self.teach_pending = ""
        self.teach_gap_t = 0.0

        self.move_time = 0.0
        self.last_cell = self.player.cell
        self.reveal_used = False
        self.looked = False             # 「认真看过一次地面」：T 的提示要等它
        self.taught_write = False       # 第一笔落下去之前，一直教「站在灰上按 J」
        self.tut_t = 0.0                # 教程计时：站着不动的玩家也得收到提示
        self.tut_moved = False          # 教程第一步（走）是否已完成（2026-11-27 三步门槛）
        self.stain_demoed = False       # 教程里「故意写错一格」是否已经示范过（第四步）
        self.stain_erased = False       # 那格脏格是否已经擦掉（第五步）
        self.tut_stains0 = 0            # 示范前累计的脏格数：示范犯的错不算进额度
        self.anomaly_miss = 0
        self.stain_warned = False
        self.wipe_warned = False
        self.thread_born_said = False
        self.thread_pick_said = False
        self.thread_bridge_said = False

        self.cs_t, self.cs_red_in, self.cs_flee, self.cs_m3 = 0.0, False, False, False
        self.oldman_faced_altar = False
        self.dlg_lines, self.dlg_i, self.dlg_hold = None, 0, 0.0
        self.dlg_show_t = 0.0
        self.dlg_phase = "talk"

        self.clear_phase, self.clear_t, self.wave_r, self.glow_t = None, 0.0, 0.0, 0.0
        self.mini_wave = False                       # 第一幕第一波那种「只放波、不放道具」的清屏
        self.items = []
        self.has_bag = self.has_map = self.has_sword = False
        self.end_line = ""                           # 上一局的结局副标题不能带进新一局（第二圣坛同样是结局页）
        self.has_time_slow = self.has_dash = self.has_decoy = False
        self.time_slow_t = self.time_slow_cd = 0.0
        self.dash_cd = self.decoy_cd = 0.0
        self.decoys = []
        self.format_cells = set()
        self.format_seen = set()
        self.format_warned = False
        self.scribe_cells = []
        self.scribe_scope = set()
        self.scribe_target = None
        self.scribe_i = 0
        self.scribe_t = 0.0
        self.scribe_writing = False
        self.scribe_said = False
        self.scribe_done_said = False
        self.fill_t = 0.0
        self.fill_cell = None
        self.hold_said = False
        self.almost_said = False
        self.taught_write = False
        self.looked = False
        self.call_armed = False
        self.tut_t = 0.0
        self.repair_cells = set()
        self.repair_target = None
        self.repair_writing = False
        self.repair_t = 0.0
        self.frame_said = False
        self.stagger_said = False
        self.dlg_after = None
        self.yellows = []
        self.yellow_t = 0.0
        self.yellow_spawned = 0
        self.revive_t = 0.0
        self.down_said = False
        self.swing_t = 0.0
        self.sword_cd = 0.0
        # 重开一局：界丝清空（第一幕没有界丝，第一幕结束才第一次产出）
        self.thread_count = 0
        self.thread_spawn_t = THREAD_SPAWN_INTERVAL
        self.thread_on_cell = False
        self.thread_bridge = None
        self.thread_cast_t = 0.0
        self.reward_phase, self.reward_t, self.spread_r = None, 0.0, 0.0
        self.gap_t = 0.0

        # 开场动画：完整码铺出 → 抖 → 碎成碎片 → 只剩脚下 5×5
        self.intro_t = INTRO_TOTAL
        self.debris = []
        self.burst_center = cell_center(*self.player.cell)   # 塌陷的收敛点：脚下，不是屏幕中心
        self.shake_t = 0.0
        self.shake_started = False
        self.shake_off = (0, 0)
        self.burst_done = False
        self.hint_alpha = 0

        self.state = "INTRO"
        self.input.clear()

    def board_cells(self, name):
        """某一块板块里**这一局该涂的格**（整幕必涂格 ∩ 这块板子）。

        第一幕按 BL → TL → TR → BR 逐块合进来，`must` 是**累加**的：
        34 → 67 → 100 → 100（右下没有定位图案，加进来 0 格）。
        """
        r0, c0, r1, c1 = BOARDS[name]
        orr, occ = TARGET_OFFSET
        out = set()
        for (r, c) in self.must_all:
            tr, tc = r - orr, c - occ
            if r0 <= tr <= r1 and c0 <= tc <= c1:
                out.add((r, c))
        return out

    def start_next_board(self):
        """下一块板块接回来：把 must 累加上去，回 BATTLE 继续写。

        顺序见 `BOARD_ORDER`（BL → TL → TR → BR）。右下角没有定位图案，
        所以最后一块加进来 0 格 —— 那一步不是"再写一轮"，而是**直接进终局清屏**。
        ⚠️ 每次合并都**重打检查点**：死在后面不该被踢回"什么都没写"。
        """
        self.act1_wave += 1
        name = BOARD_ORDER[self.act1_wave - 1]
        self.board.open_board(name)
        self.must |= self.board_cells(name)
        self.board.set_must(self.must)          # ⚠️ 必须同步给 Board：它才是判定用的那份
        owed = len(self.must) - self.board.progress()
        self.clear_phase = None
        self.clear_t = 0.0
        self.wave_r = 0.0
        self.spawn_acc = 0.0
        self.mini_wave = False
        if owed <= 0:                       # 右下：只是并进来，没有新活 → 直接进终局
            self.enter_clear()
            return
        self.state = "BATTLE"
        self.show_hint(story.HINT_BOARD % owed, 4.0)
        # 飘字，不是 say()：say 会冻住世界，而这一刻板块正在滑回原位（0.3s）——
        # 冻住的话那块石板会僵在半路（实测截图 47_slide0）。
        self.mumble(story.A1_MERGE)
        self.checkpoint = self.make_checkpoint()

    def next_act(self):
        """幕结束画面按下回车：1 → 2 → 3 → 4 → 5 → 第二圣坛；第二圣坛之后回标题。"""
        if self.act < 2:
            self.start_act2()
        elif self.act < 3:
            self.start_act3()
        elif self.act < 4:
            self.start_act4()
        elif self.act < 5:
            self.start_act5()
        elif self.act < 6:
            self.start_act6()
        else:
            self.state = "TITLE"
            self.menu_t = 0.0
            self.audio.play_music("title")
            self.input.clear()

    def _begin_act(self, act):
        # 第一幕结束之后圣坛是完整的：第 2~5 幕四块全通（第一幕是四块分裂的，见 start_act）
        self.board.open_boards = set(BOARDS)
        """开一幕时的**公共复位**（第二、三幕共用）。

        ⚠️ 这里不动 `must` / `state` / 老者 —— 每一幕的开场方式不一样，交给各自的 start_actN。
        ⚠️ 也**不要**重置 `has_bag` / `has_sword`：拿到的道具跨幕一直带着。
        """
        self.act = act
        self.health = HEALTH_MAX
        self.monsters = []
        self.purples = []
        self.greens = []
        self.claims.clear()
        self.scene_reds = []
        self.elapsed = 0.0
        self.spawn_acc = 0.0
        self.spawn_rate = RED_SPAWN_PER_MIN
        self.accel_step = 0
        self.purple_t = 0.0
        self.purple_spawned = 0
        self.green_t = 0.0
        self.green_spawned = 0
        self.wipe_warned = False
        self.hint_text, self.hint_t = "", 0.0
        self.prompt_text = ""
        self.threat_t = 0.0
        self.banner_text, self.banner_t = "", 0.0
        self.awaken_kind = ""
        self.awaken_t = 0.0
        self.awaken_total = 1.0
        self.teach_kind = ""
        self.teach_t = 0.0
        self.teach_total = 1.0
        self.teach_pending = ""
        self.teach_gap_t = 0.0
        # ⚠️ 这里不复位 teach_taught：Shift/J/K 只教一次，换幕不重教（同 taught_write/looked）
        self.items = []
        self.clear_phase, self.clear_t, self.wave_r, self.glow_t = None, 0.0, 0.0, 0.0
        self.reward_phase, self.reward_t, self.spread_r = None, 0.0, 0.0
        self.dlg_lines, self.dlg_after = None, None
        self.reset_mono()
        self.format_cells = set()
        self.format_seen = set()
        self.format_warned = False
        self.scribe_cells = []
        self.scribe_scope = set()
        self.scribe_target = None
        self.scribe_i = 0
        self.scribe_t = 0.0
        self.scribe_writing = False
        self.scribe_said = False
        self.scribe_done_said = False
        self.fill_t = 0.0
        self.fill_cell = None
        self.hold_said = False
        self.almost_said = False
        # ⚠️ 这里**故意不复位** taught_write / looked：Shift 和 J 只教一次，
        # 每一幕开头再把提示顶出来就是噪音（2026-11-14 审计发现）。只有 start_act（重开一局）才清。
        self.tut_t = 0.0
        self.repair_cells = set()
        self.repair_target = None
        self.repair_writing = False
        self.repair_t = 0.0
        self.frame_said = False
        self.stagger_said = False
        self.yellows = []
        self.yellow_t = 0.0
        self.yellow_spawned = 0
        self.revive_t = 0.0
        self.down_said = False
        self.swing_t = 0.0
        self.sword_cd = 0.0
        # 切幕：界丝的**数量**和**黑点上那根**跨幕保留（贯穿始终），但临时通道和读条中断
        self.thread_bridge = None
        self.thread_cast_t = 0.0
        if self.oldman is not None:                   # 默认他不在场，谁需要谁把他放回来
            self.oldman.gone = True
            self.oldman.leaving = False

        # ---- 道具：每幕解锁一个常驻能力，一次性消耗品每幕补 1（2026-11-16 作者定）----
        # 常驻能力进幕自动解锁，跨幕一直带着；一次性消耗品每幕开始补满 1 个。
        self.time_slow_t = 0.0
        self.time_slow_cd = 0.0
        self.dash_cd = 0.0
        self.decoy_cd = 0.0
        self.decoys = []
        if act >= 2:
            self.has_time_slow = True                 # 第二幕：时停(E)
        if act >= 3:
            self.has_dash = True                      # 第三幕：冲刺(Q)
        if act >= 4:
            self.has_decoy = True                     # 第四幕：诱饵(F)，CD 技能
        if act <= 5:
            self.audio.play_music("act%d" % act)      # 每幕一条环境循环（第二圣坛沿用尾声音乐）

    def start_act2(self):
        """第一幕结束 → 第二幕。

        **不清空棋盘**（作者定）：第一幕涂好的 100 格原地保留，本幕只多 6 格定时图案。
        所以这里不能重播碎码动画，只换必涂格集合 + 复位血量/怪物/计时。
        """
        self._begin_act(2)
        # 同一个 target、同一个 board：只把必涂格从 100 扩到 106
        self.must = required_cells(self.target, act=2)
        self.must_all = set(self.must)                   # 幕变了，must_all 也跟着幕走
        self.board.set_must(self.must)

        # 开场：一行独白，不打断操作；读完自动进战斗
        self.state = "A2_OPEN"
        self.open_t = 0.0
        self.say(story.A2_M1)
        self.mumble(story.A2_TIMESLOW)               # 心声：时停(E) 解锁
        self.show_awaken("timeslow")                 # 觉醒横幅：屏幕中央提醒按键
        self.audio.play("clear")                     # 复用圣坛低鸣：仪式又开始了
        self.checkpoint = self.make_checkpoint()

    def start_act3(self):
        """第二幕结束 → 第三幕：**老者回来了**，带回「怎么读这张码」。

        这一幕玩家**不写** —— 老者走过去一格一格写整副**骨架**（定位图案、定时图案、
        固定黑点、格式信息，2026-11-19 起）。玩家要做的是守住他：被怪吃掉的骨架格他会回头补，
        但格式格要玩家压住 J 才补得快（`SCRIBE_WALK_SPEED` / `SCRIBE_PAUSE`）。
        """
        self._begin_act(3)
        self.must = required_cells(self.target, act=3)   # 106 + 格式信息里该黑的 10~20 格
        self.must_all = set(self.must)
        self.board.set_must(self.must)

        # 他写的是**整副骨架**：定位图案 + 定时图案 + 固定黑点 + 格式信息（2026-11-19 起，
        # 作者要求不限于格式信息）。format_cells 单独留着：只有格式格玩家才要按住 J。
        self.format_cells = format_dark_cells(self.target)
        self.scribe_scope = structural_black_cells(self.target)
        self.scribe_cells = sorted(self.scribe_scope)

        # 老者回来，站在坛外老位置，这回面朝坛内
        self.oldman = OldMan(OLDMAN_CELL, facing=1)
        self.oldman_turned = True

        # 先说话，说完直接开打（`after="BATTLE"`，他这次不走了，所以 tail=False）
        self.start_dialog(story.DIALOG_THREE, tail=False, after="BATTLE")
        self.mumble(story.A3_DASH)                   # 心声：冲刺(Q) 解锁
        # 觉醒横幅等对话结束进战斗再弹（见 end_dialog），别在对话框期间白扣时长
        self.audio.play("clear")
        self.checkpoint = self.make_checkpoint()

    def start_act4(self):
        """第三幕结束 → 第四幕：**骨架齐了，剩下的是「内容」**。

        这一幕换动词：不再一格一格按 J，而是**按住 J 扫**（`sweep`）——
        走过照出来的灰域就自动制造黑域；没照过的格直接跳过（不写、也不算脏格）。
        所以压力从「手快不快」变成「照哪儿、怎么走」，而灰域 5 秒就褪，
        7×7 的窗口走完要 6.4 秒 —— 覆盖不完，必须取舍。

        数据区没有结构可讲（它就是这张码的内容），所以这一幕没有新图案 ——
        只有紫怪回潮（4 只/分，一次清一行）和照旧的红怪：**你写多快，它吃多快**。

        **老者回来了（作者 2026-11-14）**：他只补**骨架** —— 定位图案、定时图案、
        固定黑点（暗模块）、格式信息，数据区他一格都不碰。分工正好接第三幕：
        他懂结构，不懂内容。所以玩家可以安心扫数据区，碎片由他兜着。
        """
        self._begin_act(4)
        self.must = required_cells(self.target, act=4)    # 整张码的所有黑格 206~244
        self.must_all = set(self.must)
        self.board.set_must(self.must)

        # 他只负责这一批格（结构黑格），玩家负责数据区
        self.repair_cells = structural_black_cells(self.target)

        # 他回来，站在坛外老位置（和第三幕同一个位置、同一朝向）
        self.oldman = OldMan(OLDMAN_CELL, facing=1)
        self.oldman_turned = True

        self.state = "BATTLE"
        self.spawn_rate = RED_SPAWN_PER_MIN
        self.say(story.A4_M1)
        self.mumble(story.A4_DECOY)                  # 心声：诱饵(F) 解锁
        self.show_awaken("decoy")                    # 觉醒横幅
        self.show_hint(story.HINT_SWEEP, 6.0)
        self.show_teach_anim("sweep")
        self.mumble(story.A4_NO_STAIN)               # 心声：不再有脏格（成长闭环）
        self.audio.play("clear")
        self.checkpoint = self.make_checkpoint()

    def start_act5(self):
        """第四幕结束 → 第五幕：**读**。

        这一幕不涂新格。开场先被「侵蚀」掉几个**码字**（整块变白，`ERODE_BLOCKS=6`），
        玩家的活不是「把码补完」，而是**把错误压进容错容量**（`qr.ERROR_TOLERANCE = 3`）：
        3 个码字以内的错，纠错码自己能修回来，码就能被读出来。

        ⚠️ 容量按**码字**算：一格错也毁一个码字。所以「放弃一整块」和「错一格」代价一样，
        这才是这一幕要玩家做的判断 —— 不是再细心一点，是决定哪几块不要了。
        """
        self._begin_act(5)
        self.must = required_cells(self.target, act=4)    # 整张码（和第四幕同一套必涂格）
        self.must_all = set(self.must)
        self.board.set_must(self.must)
        self.cw_modules, self.fn_modules = module_table(self.target)

        # 老者也在场（作者 2026-11-14）：他**只补骨架** —— 定位图案、定时图案、
        # 暗模块、格式信息。这一幕紫怪清掉一整行时会连骨架一起清，
        # 而骨架坏一格就根本读不出来；他替你把这一头兜住，你才能专心压错误数。
        # 数据区（那 26 个码字）他一格不碰：那正是你要判断「放弃哪几块」的地方。
        self.repair_cells = structural_black_cells(self.target)
        self.oldman = OldMan(OLDMAN_CELL, facing=1)
        self.oldman_turned = True

        self.erode(ERODE_BLOCKS)                          # 侵蚀：挑几块整块抹掉
        self.erode_t = 0.0

        self.state = "BATTLE"
        self.spawn_rate = RED_SPAWN_PER_MIN
        self.say(story.A5_M1)
        self.audio.play("clear")
        self.checkpoint = self.make_checkpoint()

    def start_act6(self):
        """第五幕结局页 → **第二圣坛**（2026-11-25 作者定）。

        没有怪、没有侵蚀、没有脏格：唯一要做的事是把老者的码补完。
        **2026-12-01 作者定：坛上一格黑都不留，整张码（230 格）都要玩家自己涂。**
        （旧版预置了 124 格骨架、只补 106 格数据区；现在「骨架也要你写」。）
        """
        self._begin_act(6)
        self.target = make_qr(OLD_MAN_CODE)
        self.must_all = required_cells(self.target, act=4)      # 230 个黑格
        self.must = set(self.must_all)                          # 全都要写，没有预置骨架
        self.board = Board(self.target, self.must)
        self.board.set_must(self.must)

        self.repair_cells = set()
        self.oldman = None
        self.oldman_turned = False
        self.qr_content = OLD_MAN_CODE
        self.end_line = ""
        self.scan_t = 0.0
        self.thread_on_cell = False
        self.thread_spawn_t = 1e9                               # 第二圣坛不产界丝
        self.player.cell = (12, 12)
        self.player.pos.update(cell_center(12, 12))
        self.player.facing = 1
        self.state = "ALTAR2"
        self.spawn_rate = 0.0
        # 走到这里玩家早就会看、会写了：别再弹 TRY [SHIFT] / 第一次落笔的提示
        # （三个字段都在 __init__ / reset 里初始化为 False，见 L390-392）
        self.looked = True
        self.reveal_used = True
        self.taught_write = True
        self.audio.play_music("end")
        # 2026-12-01 作者：第二圣坛不要「按住 [J] 扫灰域」那条提示 —— 这里已经不看灰域了
        # （数据区由地图一直亮着），那句话只适合第四幕。
        self.say(story.ACT6_M1)
        self.map_card = True                             # 这句心声还挂着的时候，屏幕上是那张地图
        self.checkpoint = self.make_checkpoint()

    def enter_altar2_scan(self):
        """数据区写满：圣坛开始读老者的码。"""
        self.state = "ALTAR2_SCAN"
        self.scan_t = 0.0
        self.hint_text, self.hint_t = "", 0.0
        self.claims.clear()
        self.audio.play("clear")

    def update_altar2_scan(self, dt):
        self.scan_t += dt
        if self.scan_t < SCAN_TIME:
            return
        self.state = "ALTAR2_BACK"
        self.oldman = OldMan(OLDMAN_CELL, facing=1)             # 他回来了
        self.oldman_turned = True
        self.audio.play("staff")
        self.say(story.ACT6_BACK, who=story.OLD_MAN)

    def advance_altar2_back(self):
        """老者说完最后一句 → 结局页：这张码也能扫，读出来是 HE REMEMBERS YOU。"""
        self.state = "END"
        self.menu_t = 0.0
        self.show_banner(story.ACT6_END_TITLE, 999.0)
        self.end_line = story.END_LINE % self.qr_content

    def erode(self, n):
        """侵蚀 n 个码字：把它们该黑的格整块抹白（这就是这一幕开局的「欠账」）。

        只挑「黑格够多」的码字 —— 抹一个只有 2 格黑的码字，玩家看不出发生了什么，
        但 HUD 上照样 +1 错误，那是骗人。
        """
        n = min(n, max(0, ERODE_CAP - self.act5_errors()))   # 封顶在这儿，别指望调用方记得
        if n <= 0:
            return
        pools = [k for k, mods in self.cw_modules.items()
                 if sum(1 for (_, _, dark) in mods if dark) >= 4]
        if not pools:
            return
        # 只吃「还是好的」那些块：吃一块已经坏了的等于没吃，HUD 数字不动，玩家会以为卡了
        intact = [k for k in pools
                  if all((self.board.state[r][c] == VALID) if dark
                         else (self.board.state[r][c] == WHITE)
                         for (r, c, dark) in self.cw_modules[k])]
        for k in self.rng.sample(intact or pools, min(n, len(intact or pools))):
            for (r, c, dark) in self.cw_modules[k]:
                if dark:
                    self.board.state[r][c] = WHITE           # 只抹黑格：白格本来就是白的

    def tick_erode(self, dt):
        """侵蚀不会停：每 `ERODE_EVERY` 秒再吃掉一个码字，但**吃到 `ERODE_CAP` 就收手**。

        封顶的理由（2026-11-14 实测）：不封顶的话晾着不管 90 秒就坏到 23 块，
        玩家要修 20 块才够得着 3 —— 那不是难，是没有路。
        而且这一行也接上了 `A5_M1` 那句 `Never all of it`：它吃不完整张码。
        """
        self.erode_t += dt
        if self.erode_t >= ERODE_EVERY:
            self.erode_t = 0.0
            if self.act5_errors() < ERODE_CAP:
                self.erode(1)                        # 封顶由 erode() 自己保证
                self.audio.play("purple")

    def act5_errors(self):
        """现在有几个**码字**是坏的（第五幕的 HUD 数字，也是能不能读出来的唯一判据）。"""
        bad = 0
        for mods in self.cw_modules.values():
            for (r, c, dark) in mods:
                st = self.board.state[r][c]
                if (st != VALID) if dark else (st != WHITE):
                    bad += 1
                    break
        return bad

    def frame_broken(self):
        """骨架坏了几格（定位 / 定时 / 格式）。**一格都不能坏** —— 骨架坏了根本扫不到码。"""
        n = 0
        for (r, c, dark) in self.fn_modules:
            st = self.board.state[r][c]
            if (st != VALID) if dark else (st != WHITE):
                n += 1
        return n

    def enter_scan(self):
        """错误压进容量了：圣坛开始「读」这张码。

        ⚠️ 扫描**不清场**：怪被光定住不再动，但**侵蚀照吃**。
        所以「压到 3 块」不是终点 —— 得压住它 2.6 秒，让它读出来。
        """
        self.state = "SCAN"
        self.scan_t = 0.0
        self.hint_text, self.hint_t = "", 0.0
        self.claims.clear()
        self.audio.play("clear")
        self.say(story.A5_M3)

    def update_scan(self, dt):
        """扫描束从上往下走一遍：走完就进尾声（老者消失），之后才是结局页。

        ⚠️ 扫描期间**侵蚀暂停**（`tick_erode` 只在 `update_battle` 里走）。
        理由是公平：玩家看不见「还有几秒被侵蚀」，拿一个看不见的计时器去断他最后 2.6 秒，
        赢的时候只会觉得倒霉。难度全部放在「怎么把它压到 3 块」上。
        """
        self.scan_t += dt
        if self.scan_t < SCAN_TIME:
            return
        # 码读出来了，记录的是码序者。老者记不住自己的数据区 → 尾声：他告别、消失。
        self.state = "EPILOGUE"
        self.audio.play_music("end")              # 尾声：收束和弦
        self.epilogue_i = 1                       # 第一句已说，下一句是 EPILOGUE[1]
        self.menu_t = 0.0
        self.claims.clear()
        self.say(story.EPILOGUE[0], who=story.OLD_MAN)

    def advance_epilogue(self):
        """尾声推进：老者逐句告别 → 说完消失 → 主角收尾独白 → 「你来过」→ 进结局页。

        epilogue_i 的语义 = 「下一句该说第几句」：
          0~3 → 老者告别（EPILOGUE[0..3]）
          4   → 主角收尾独白（EPILOGUE_LAST）
          5   → 最后一句「You were here.」（EPILOGUE_FINAL）
          6   → 尾声结束，进结局页（END）
        """
        if self.epilogue_i < len(story.EPILOGUE):
            self.say(story.EPILOGUE[self.epilogue_i], who=story.OLD_MAN)
            self.epilogue_i += 1
        elif self.epilogue_i == len(story.EPILOGUE):
            # 告别说完：老者消失（这张码里没有他）
            if self.oldman is not None:
                self.oldman.gone = True
            self.epilogue_i += 1
            self.say(story.EPILOGUE_LAST)
        elif self.epilogue_i == len(story.EPILOGUE) + 1:
            # 主角收尾独白也说完：最后落点是「你来过」
            self.epilogue_i += 1
            self.say(story.EPILOGUE_FINAL)
        else:
            # 「你来过」也说完：进结局页
            self.state = "END"
            self.menu_t = 0.0
            self.show_banner(story.ACT5_TITLE, 999.0)
            self.end_line = story.END_LINE % self.qr_content

    def pick_repair_target(self):
        """挑下一个要补的结构格：离他最近的、该黑却是白的。全好了就返回 None。"""
        need = [(r, c) for (r, c) in self.repair_cells if self.board.state[r][c] == WHITE]
        if not need:
            return None
        om = self.oldman
        if om is None:
            return need[0]
        px, py = om.pos.x, om.pos.y
        return min(need, key=lambda rc: (cell_center(*rc)[0] - px) ** 2
                   + (cell_center(*rc)[1] - py) ** 2)

    def update_repair(self, dt):
        """第四、五幕：老者补**骨架**（定位图案 / 定时图案 / 暗模块 / 格式信息）。

        作者 2026-11-14：「老者帮忙制造黑域，但是他只能修复定位图案、定时图案、
        固定黑点以及格式信息」。所以数据区他一格都不碰 —— 那是玩家的活。
        走位和落笔沿用第三幕那套（走过去、站定、停 `OLDMAN_REPAIR_PAUSE` 再写），
        只是不再需要长按、也不会「写完就清屏」。
        """
        om = self.oldman
        if om is None or om.gone or om.down:
            return
        if self.repair_target is None:
            self.repair_target = self.pick_repair_target()
            self.repair_writing = False
            if self.repair_target is None:
                return
        r, c = self.repair_target
        if self.board.state[r][c] != WHITE:           # 玩家先补上了 / 又被清成别的
            self.repair_target = None
            self.repair_writing = False
            return
        if not self.repair_writing:
            if om.move_toward(cell_center(r, c), SCRIBE_WALK_SPEED, dt):
                self.repair_writing = True
                self.repair_t = 0.0
                om.face_to(pygame.Vector2(*cell_center(r, c)))
            return
        self.repair_t += dt
        if self.repair_t < OLDMAN_REPAIR_PAUSE:
            return
        self.board.state[r][c] = VALID
        self.board.flash[(r, c)] = SCRIBE_FLASH       # 暖色一闪：和第三幕他写的格一个样子
        self.board.flash_kind[(r, c)] = "scribe"
        self.audio.play("paint")
        self.repair_i += 1
        self.repair_target = None
        self.repair_writing = False

    def pick_scribe_target(self):
        """挑下一个要写的骨架格（定位/定时/暗模块/格式）：**离他最近的那一格白的**。

        2026-11-12 起他会**回头补**（被怪吃掉的骨架格就再涂一遍），所以这里不是
        「按清单走一遍」，而是**每写完一格就重新找一次**。
        全都黑了就返回 None —— 那一刻骨架写完了。
        """
        need = [(r, c) for (r, c) in self.scribe_scope if self.board.state[r][c] == WHITE]
        if not need:
            return None
        om = self.oldman
        if om is None:
            return need[0]
        px, py = om.pos.x, om.pos.y
        return min(need, key=lambda rc: (cell_center(*rc)[0] - px) ** 2 + (cell_center(*rc)[1] - py) ** 2)

    def update_scribe(self, dt):
        """第三幕：老者走过去，一格一格写整副骨架（定位/定时/暗模块/格式）。

        作者 2026-11-12 定的两条，缺任何一条这一幕都不成立：
          1. **他必须站到那一格上才落笔** —— 所以节奏由「路程」决定，不是由格数决定；
          2. **被咬一口就停手** `OLDMAN_STAGGER` 秒 —— 不加这条，实测玩家全程不动他也能很快写完，
             「守老者」就是个摆设。

        他会**回头补**被怪吃掉的骨架格（作者定的），所以没有「干完收工」这回事：
        只有「暂时没有白的格要写」，那一刻走 `on_scribe_idle()`。
        """
        self.check_format_broken()
        om = self.oldman
        if om is None or om.gone or om.down:          # 走了 / 倒下了就写不动了（第四幕他已离场）
            return

        if self.scribe_target is None:
            self.scribe_target = self.pick_scribe_target()
            self.scribe_writing = False
            if self.scribe_target is None:
                self.on_scribe_idle()
                return

        r, c = self.scribe_target
        if self.board.state[r][c] != WHITE:           # 玩家抢先涂了 / 已经被补上
            self.scribe_target = None
            self.scribe_writing = False
            return

        if not self.scribe_writing:
            if om.move_toward(cell_center(r, c), SCRIBE_WALK_SPEED, dt):
                self.scribe_writing = True            # 站定了
                self.scribe_t = 0.0
                om.face_to(pygame.Vector2(*cell_center(r, c)))
            return

        if om.stagger_t > 0:
            # 刚被咬：**这一笔写不下去**（进度归零，硬直过了重数），但他还能走 ——
            # 直接 return 会把他钉在原地，黄怪一多就是永久硬直（2026-11-12 踩过）
            self.scribe_t = 0.0
            return
        self.scribe_t += dt
        if self.scribe_t < SCRIBE_PAUSE:
            return

        self.board.state[r][c] = VALID
        self.board.flash[(r, c)] = SCRIBE_FLASH        # 暖色一闪：让玩家看见「是他写的」
        self.board.flash_kind[(r, c)] = "scribe"
        self.audio.play("paint")
        if not self.scribe_said:
            self.scribe_said = True
            self.say(story.A3_M1)
        self.scribe_i += 1                            # 累计写过几格（只增）
        self.scribe_target = None
        self.scribe_writing = False
        if self.board.is_complete():
            self.enter_clear()

    def on_scribe_idle(self):
        """骨架暂时写完了（没有白的骨架格要写）。

        他写的是整副骨架，写完就等于通关（`is_complete` → 清屏）。
        只喊一次「读通了」：不喊玩家会以为游戏卡了；每帧喊又太吵。
        """
        if not self.scribe_done_said:
            self.scribe_done_said = True
            self.say(story.A3_READ, 3.0, who=story.OLD_MAN)
            left = max(0, len(self.must) - self.board.progress())
            if left:
                self.show_hint(story.HINT_FILL_REST % left, 5.0)
        if self.board.is_complete():
            self.enter_clear()

    def check_format_broken(self):
        """格式信息被你之外的东西弄掉了？第一次给一句提示 + 一句心声。

        老者会回头补（骨架格他都管），但格式格要**按住 J** 才写得快，所以这句提示
        是告诉玩家「你可以自己去按住补」，别干等他慢吞吞走过去。
        """
        for cell in self.format_cells:
            if self.board.state[cell[0]][cell[1]] == VALID:
                self.format_seen.add(cell)
            elif cell in self.format_seen:
                self.format_seen.discard(cell)
                if not self.format_warned:
                    self.format_warned = True
                    self.show_hint(story.HINT_FORMAT_BROKEN, 3.0)
                    self.mumble(story.A3_M2)

    def update_a2_open(self, dt):
        self.open_t += dt
        if self.open_t >= A2_OPEN_SECONDS:
            self.start_battle()

    def start_gap(self):
        """老者离开那一刻 = 检查点。"""
        self.state = "GAP"
        self.gap_t = 0.0
        self.prompt_text = ""
        self.dlg_lines = None
        if self.oldman is not None:               # 他已经走了
            self.oldman.gone = True
            self.oldman.leaving = False
        self.checkpoint = self.make_checkpoint()
        # 第一幕老者走后：玩家常不知道该干什么，开战前先讲一句「用异象照出定时图案+固定黑点、
        # 复原了才能合并板块、去下一块」（心声，冻世界等回车）。
        self.say(story.A1_GUIDE)

    def make_checkpoint(self):
        return {
            "board": self.board.snapshot(),
            "health": self.health,
            "elapsed": self.elapsed,
            "spawn_rate": self.spawn_rate,
            "accel_step": self.accel_step,
            "act": self.act,
            "state": self.state,          # 第一幕回 GAP、第二幕回 A2_OPEN
            "must": set(self.must),
            "act1_wave": getattr(self, "act1_wave", 1),
            "bag": self.has_bag,          # 第一幕之后一直带着，回检查点不能丢
            "map": self.has_map,          # 第一幕收尾的收藏品：指向第二圣坛
            "sword": self.has_sword,      # 第二幕之后一直带着
            "thread": self.thread_count,  # 界丝数量：第二幕起贯穿始终，回检查点不能丢
            "time_slow": self.has_time_slow,   # 道具：跨检查点保留解锁状态
            "dash": self.has_dash,
            "decoy": self.has_decoy,          # 道具：跨检查点保留解锁状态
        }

    def restore_checkpoint(self):
        cp = self.checkpoint
        self.board.restore(cp["board"])
        self.act = cp.get("act", 1)
        if "must" in cp:
            self.must = set(cp["must"])
            self.board.set_must(self.must)
        self.act1_wave = cp.get("act1_wave", 1)
        self.health = cp["health"]
        self.elapsed = cp["elapsed"]
        self.spawn_rate = cp["spawn_rate"]
        self.accel_step = cp["accel_step"]
        for m in self.monsters:
            m.claim(self.claims)
        self.monsters.clear()
        self.purples.clear()
        self.greens.clear()
        self.purple_t = 0.0
        self.purple_spawned = 0
        self.green_t = 0.0
        self.green_spawned = 0
        self.claims.clear()
        self.scene_reds.clear()
        self.items.clear()
        # 按检查点恢复：第一幕的检查点在拿道具之前（False），第二幕在拿之后（True）
        self.has_bag = cp.get("bag", False)
        self.has_map = cp.get("map", False)
        self.has_sword = cp.get("sword", False)
        self.thread_count = cp.get("thread", 0)
        self.has_time_slow = cp.get("time_slow", False)
        self.has_dash = cp.get("dash", False)
        self.has_decoy = cp.get("decoy", False)
        self.time_slow_t = 0.0
        self.time_slow_cd = 0.0
        self.dash_cd = 0.0
        self.decoy_cd = 0.0
        self.decoys = []
        self.thread_bridge = None
        self.thread_cast_t = 0.0
        self.spawn_acc = 0.0
        self.swing_t = 0.0                               # 剑气是瞬态，别跟着检查点活下来
        self.sword_cd = 0.0
        self.player.reset()
        self.hint_text, self.hint_t = "", 0.0
        self.reset_mono()
        self.threat_t = 0.0
        self.clear_phase, self.clear_t, self.wave_r = None, 0.0, 0.0
        self.reward_phase, self.reward_t, self.spread_r = None, 0.0, 0.0
        self.dlg_lines = None
        if self.oldman is not None:
            # 第一、二幕回到检查点时他早就走了；第三幕他就在坛边，不能让他「消失」
            self.oldman.gone = self.act < 3
            self.oldman.leaving = False
        self.yellows.clear()
        self.yellow_t = 0.0
        self.revive_t = 0.0
        self.down_said = False
        if self.oldman is not None and self.act >= 3:
            self.oldman.hp = OLDMAN_HP                   # 回到本幕开头：他也满血站起来
            self.oldman.down = False
        self.scribe_cells = []                           # 检查点里没存写格进度，回来重排
        if self.act >= 3:
            self.scribe_cells = sorted(self.scribe_scope)
            self.scribe_target = None
            self.scribe_i = 0
            self.scribe_t = 0.0
            self.scribe_writing = False
            self.scribe_done_said = False
            self.stagger_said = False
            self.format_seen = set()
            self.format_warned = False
        self.state = cp.get("state", "GAP")
        self.gap_t = 0.0
        self.open_t = 0.0
        self.input.clear()
        self.audio.play_music("act%d" % min(self.act, 5))     # 回检查点：接回本幕的环境音

    # ---------- 文本通道 ----------
    def reset_mono(self):
        """把心声相关状态全部归零（重开 / 换幕 / 回检查点都要走它）。"""
        self.mono_text = ""
        self.mono_t = 0.0
        self.mono_total = 0.0
        self.mono_hold = False
        self.mono_elapsed = 0.0
        self.mono_type_time = 0.0
        self.mono_gap = 0.0
        self.toasts = []
        self.mumble_last = ""
        self.mumble_gap = 0.0

    def say(self, text, secs=MONOLOGUE_TIME, who=None):
        """内心独白 / NPC 说话：**整个世界静止**，直到玩家按回车（作者 2026-11-12 定）。

        `who` 不传就是码序使（青名牌）；传 `story.OLD_MAN` 就是老者（暖米色名牌）。
        2026-11-12 起老者也会在这套框里说话（被打断 / 被救起 / 写完），不用另开一套界面。

        改这个是因为原来它会自己淡走、而世界照常跑 —— 玩家涂错一格，心声挡住半屏、
        怪还在打他，看不清也躲不掉。现在停下来，玩家读完再走。

        改这个是因为原来它会自己淡走、而世界照常跑 —— 玩家涂错一格，心声挡住半屏、
        怪还在打他，看不清也躲不掉。现在停下来，玩家读完再走。

        - 同一句在 `MONO_REPEAT_GAP` 秒内不重复弹：连续涂错只冻一次。
        - `secs` 现在只用来算「打完这一句要多久」（字数 / MONO_CPS），
          寿命不再由它决定 —— 由玩家按几次回车决定。
        """
        if text == self.mono_last and self.mono_gap > 0 and not self.mono_hold:
            return                                   # 冷却期内，同一句不重复冻屏
        self.mono_text = text
        self.mono_total = secs
        self.mono_elapsed = 0.0
        self.mono_hold = True
        self.mono_t = 0.0
        self.mono_last = text
        self.mono_who = who or story.SEQUENCER
        chars = len(text.replace("\n", ""))
        self.mono_type_time = max(0.30, chars / float(MONO_CPS))

    def advance_monologue(self):
        """回车：**第一下把字补完，第二下关闭继续**（和老者对话同一套手感）。

        返回 True = 这次按键被心声吃掉了。
        """
        if not self.mono_hold:
            return False
        if self.mono_elapsed < self.mono_type_time:
            self.mono_elapsed = self.mono_type_time  # 字还没打完 → 一次补完
        else:
            self.mono_hold = False
            self.mono_t = MONO_FADE_OUT               # 开始淡出
            self.mono_gap = MONO_REPEAT_GAP           # 同句冷却从「关闭」那一刻算
        return True

    def mumble(self, text, secs=TOAST_TIME, who=None):
        """嘀咕：**不冻世界**的反馈，飘在他头顶上方一行，2 秒淡掉。

        为什么和 `say()` 分开（作者 2026-11-14）：
        原来所有心声都冻世界 + 等回车，可「涂错一格」「被咬一口」这种事一分钟要发生十几次，
        每次都停车读一句，玩起来像被不断打断。真正的问题从来是**遮挡**（框占半屏、怪还在打你），
        不是世界在动 —— 所以反馈类改成不遮不挡的飘字，叙事类（进幕、老者说话、倒下）仍然停。

        同一句 `TOAST_GAP` 秒内不重复；同时最多 `TOAST_MAX` 条（新的把最老的顶掉）。
        """
        if text == self.mumble_last and self.mumble_gap > 0:
            return
        self.mumble_last = text
        self.mumble_gap = TOAST_GAP
        self.toasts.append([text, 0.0, secs, who or story.SEQUENCER])
        while len(self.toasts) > TOAST_MAX:
            self.toasts.pop(0)

    def show_hint(self, text, secs=HINT_TIME):
        """系统提示：底部一条，全大写。"""
        self.hint_text = text
        self.hint_t = secs

    def show_banner(self, text, secs=BANNER_TIME):
        self.banner_text = text
        self.banner_t = secs
        self.banner_total = secs

    def show_awaken(self, kind, secs=None):
        """天赋觉醒横幅：图标 + 名字 + 按键 + 效果说明，不冻世界（时长见 AWAKEN_TIME）。"""
        if secs is None:
            secs = AWAKEN_TIME
        self.awaken_kind = kind
        self.awaken_t = secs
        self.awaken_total = secs

    def show_teach_anim(self, kind, secs=TEACH_TIME):
        """按键教学动画：独立窗口键帽 + 角色演示。每个 kind 整局只播一次；
        有动画在播或处于间隔期时不打断，改为排队等它播完再放。"""
        if kind in self.teach_taught:
            return
        if self.awaken_t > 0:
            # 觉醒横幅正在播：排队等它读完（否则两块浮层叠在屏幕中央）
            self.teach_pending = kind
            return
        if self.teach_t > 0 or self.teach_gap_t > 0:
            self.teach_pending = kind           # 不打断当前动画：排队
            return
        self.teach_taught.add(kind)
        self.teach_kind = kind
        self.teach_t = secs
        self.teach_total = secs

    # ---------- 事件 ----------
    def handle_event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.on_click(*self.mouse_xy())
            return
        if e.type != pygame.KEYDOWN:
            return

        sc = e.scancode
        self.last_sc = sc                             # F1 调试用：最后按下的 scancode
        if sc == SC_F1:
            self.debug = not self.debug
            return

        if sc == SC_M:                               # 静音开关（2026-11-24）
            self.audio.set_muted(not self.audio.muted)
            self.audio.play("ui")                    # 取消静音时能听到确认音
            self.show_hint("SOUND ON" if not self.audio.muted else "SOUND OFF", 1.4)
            return

        st = self.state

        # ---- 暂停菜单：世界冻结，只认上下/回车/ESC ----
        if st == "PAUSE":
            if sc in (SC_W, SC_UP):
                self.pause_sel = (self.pause_sel - 1) % len(PAUSE_OPTIONS)
                self.audio.play("ui")
            elif sc in (SC_S, SC_DOWN):
                self.pause_sel = (self.pause_sel + 1) % len(PAUSE_OPTIONS)
                self.audio.play("ui")
            elif sc in (SC_ENTER, SC_KP_ENTER, SC_SPACE):
                self._pause_confirm()
            elif sc == SC_ESC:
                self._pause_resume()
            return

        if sc == SC_ESC:
            if st == "TITLE":
                self.running = False                 # 主菜单：ESC 退出程序
            else:
                self._pause_open()                   # 游戏进行中：ESC 弹暂停菜单
            return

        if st == "TITLE":
            if sc in (SC_LEFT, SC_RIGHT):             # 封面选语言（2026-11-30）
                self.set_language("zh" if self.lang == "en" else "en")
                self.audio.play("ui")
            elif sc in (SC_ENTER, SC_KP_ENTER, SC_SPACE):
                self.start_act()
            return
        if st == "DEAD":
            if sc in (SC_ENTER, SC_KP_ENTER, SC_SPACE):
                self.restore_checkpoint()
            return
        if st == "END":
            if sc in (SC_ENTER, SC_KP_ENTER, SC_SPACE):
                self.next_act()
            return
        if st == "DIALOG":
            if sc in (SC_ENTER, SC_KP_ENTER):
                self.advance_dialog()
            return

        # 心声暂停中：世界停着，只认回车（继续）
        if self.mono_hold:
            if sc in (SC_ENTER, SC_KP_ENTER, SC_SPACE):
                # 尾声（EPILOGUE）：第一下补完字，第二下推进到下一句/收尾
                if st == "EPILOGUE" and self.mono_elapsed >= self.mono_type_time:
                    self.mono_hold = False
                    self.advance_epilogue()
                elif st == "ALTAR2_BACK" and self.mono_elapsed >= self.mono_type_time:
                    self.mono_hold = False
                    self.advance_altar2_back()
                else:
                    self.advance_monologue()
            return
        if st == "INTRO":
            return

        # ---- 以下都是可动相位 ----
        # 2026-11-30：第二幕收尾捡到剑之后，**当场**就能挥（原来要等到第三幕，玩家摸了没反应）
        if sc == SC_U and self.has_sword and (self.act >= 3 or st == "REWARD") \
                and (st in PAINT_STATES or st == "REWARD"):
            self.swing_sword()
        elif sc == SC_I and self.act >= 2 and st in PAINT_STATES:
            self.try_cast_bridge()          # 界丝：按 I 朝前方搭跨缝通道
        elif sc in SC_SHIFT:
            self.cast_anomaly()
        elif sc == SC_T and st in ("FREE_ROAM", "TUTORIAL"):
            self.try_call()
        elif sc == SC_B and st == "REWARD":
            self.try_pick()
        elif sc == SC_B and self.act >= 2 and st in PAINT_STATES:
            self.try_pick_thread()          # 界丝：站到固定黑点旁按 B 捡起来
        elif sc == SC_E and self.has_time_slow and st in PAINT_STATES:
            self.try_time_slow()            # 道具：时停
        elif sc == SC_Q and self.has_dash and st in PAINT_STATES:
            self.try_dash()                 # 道具：冲刺
        elif sc == SC_F and self.has_decoy and st in PAINT_STATES:
            self.try_decoy()                # 道具：诱饵（CD 技能）

    # ---------- 语言与字体（2026-11-25） ----------
    def _make_fonts(self, path):
        """按字体文件建一套 UI 字体。`path=None` = pygame 自带的 freesansbold（英文）。"""
        if path is None:
            def mk(size):
                return pygame.font.Font(None, size)
        else:
            def mk(size):
                return pygame.font.Font(path, size)
        zh = path is not None              # 中文字形更高更宽：HUD 小字和结局大字各收一档
        return {
            "f_small": mk(19 if zh else 21),
            "f_main": mk(27),
            "f_panel": mk(30),
            "f_mid": mk(46),
            "f_big": mk(104),
            "f_end": mk(76 if zh else 104),           # 结局页大字（单独一档，免得压住副标题）
            "f_tiny": mk(16 if zh else 18),           # 道具标签
            "f_dlg_name": mk(DLG_NAME_FONT),          # 对话名牌
            "f_dlg": mk(DLG_FONT),                    # 对话台词
            "f_mono": mk(MONO_FONT),                  # 内心独白
            "f_prompt": mk(PROMPT_FONT),              # 底部提示
        }

    def apply_fonts(self, code):
        """把某一套字体的对象挂回 `f_xxx` —— 绘制代码只认属性名，不关心是哪套。"""
        if code not in self._font_sets:
            self._font_sets[code] = self._make_fonts(lang.font_file())
        for name, font in self._font_sets[code].items():
            setattr(self, name, font)

    def font_in(self, code):
        """取某个语言的字体集（缺了才建，建好缓存；**不切换**当前语言）。

        封面的语言按钮要用「它自己那套字体」渲染自己的名字 —— 英文那套（pygame 自带）
        没有中文字形，直接拿 `f_main` 画「中文」会是两个方框。
        """
        if code not in self._font_sets:
            self._font_sets[code] = self._make_fonts(None if code == "en" else lang.font_file())
        return self._font_sets[code]["f_main"]

    def set_language(self, code, remember=True):
        """切换语言：换字体 + 让当前字幕按新语言重排。**状态里的英文原文不动。**"""
        if code == self.lang:
            return
        before = dialog_char_total(self) if getattr(self, "dlg_lines", None) else 0
        lang.set_lang(code)
        self.lang = code
        self.apply_fonts(code)
        after = dialog_char_total(self) if getattr(self, "dlg_lines", None) else 0
        if before and after:
            self.dlg_t *= after / float(before)      # 打字进度按字符数缩放，半句不会突然跳完
        if remember:
            settings.save_lang(code)                 # 记住选择：下次开局直接从这套语言起

    # ---------- 暂停菜单（ESC） ----------
    def _pause_open(self):
        """ESC：弹出暂停菜单，世界冻结。记下进来前的状态，「继续」时原样回去。"""
        self.pause_prev = self.state
        self.pause_sel = 0
        self.state = "PAUSE"
        self.input.clear()

    def _pause_resume(self):
        """继续游戏：回到暂停前的状态。"""
        self.state = self.pause_prev
        self.pause_prev = ""
        self.input.clear()

    def _pause_confirm(self):
        """暂停菜单按回车：执行当前高亮项。"""
        if self.pause_sel == 0:                    # 继续游戏
            self._pause_resume()
        elif self.pause_sel == 1:                  # 重新开始本幕
            self.pause_prev = ""
            if self.checkpoint is None:            # 还没到检查点（第一幕开场）→ 重开第一幕
                self.start_act()
            else:
                self.restore_checkpoint()
        else:                                      # 退出游戏 → 回标题页
            self.pause_prev = ""
            self.state = "TITLE"
            self.audio.play_music("title")
            self.input.clear()

    def on_click(self, x, y):
        if self.state == "TITLE":
            for code, rect in title_lang_rects(self):     # 点语言按钮只切语言，不开始游戏
                if rect.collidepoint(x, y):
                    self.set_language(code)
                    self.audio.play("ui")
                    return
            self.start_act()
        elif self.state == "DEAD":
            self.restore_checkpoint()
        elif self.state == "END":
            self.next_act()

    def mouse_xy(self):
        mx, my = pygame.mouse.get_pos()
        return int(mx / self.scale), int(my / self.scale)

    def shift_held(self):
        return any(self.input.down(sc) for sc in SC_SHIFT)

    # ---------- 更新 ----------
    def update(self, dt):
        self._last_dt = dt
        # 音乐每帧更新一次：暂停菜单里自动压低（世界冻结也要能听见它在）
        self.audio.update(ducked=self.state == "PAUSE")
        # 暂停菜单：世界彻底冻结（怪物、计时、贴图动画都不走），只走菜单自己的时基。
        if self.state == "PAUSE":
            self.menu_t += dt
            return
        # 心声暂停：整个世界静止（连贴图动画、怪物、碎屑都停），只走打字机。
        # 必须放在最前面 —— 放后面的话怪还在这一帧里打过你（作者 2026-11-12）。
        if self.mono_hold:
            self.mono_elapsed += dt
            return
        if self.map_card:
            self.map_card = False                        # 地图卡片只陪开场那句心声，收起就撤
        self.anim_t += dt                            # 贴图动画的时基：所有相位都在走
        st = self.state
        if st in ("TITLE", "DEAD", "END", "EPILOGUE"):
            self.menu_t += dt
            return

        # 挥剑的两个计时器：**所有活动相位**都要走。
        # 2026-12-01 修：原来只在 `act >= 3` 的 BATTLE 里衰减 —— 第二幕收尾的试剑窗口里
        # 挥一次就卡住：剑气不消失（swing_t 永远 > 0）、CD 永远不归零（只能挥一次）。
        if self.swing_t > 0:
            self.swing_t = max(0.0, self.swing_t - dt)
        if self.sword_cd > 0:
            self.sword_cd = max(0.0, self.sword_cd - dt)

        self.tick_timers(dt)

        if st == "ALTAR2":
            # 老者的码照不出来（cast_anomaly 拒绝），但地图上记着他的字：
            # 数据区一直保持「灰亮」，玩家照着写就行（2026-12-01）。
            for (r, c) in self.must:
                if self.board.reveal[r][c] < MIRAGE_FADE:
                    self.board.reveal[r][c] = MIRAGE_FADE

        if st == "INTRO":
            self.update_intro(dt)
            return
        if st == "DIALOG":
            self.update_dialog(dt)
            return

        if self.oldman is not None:
            self.oldman.update(dt)

        # 走动（CLEAR / REWARD 也要走：要走进圣坛、要走到道具旁）
        if st in MOVE_STATES:
            self.player.update(dt, self.input.dir4(), can_stand=self._can_stand,
                               buffered=self.input.pop_buffered_dir())
            self.note_move(dt)

        # 脚下涂改：按着 Shift 时涂不上去（异象和涂不能同时）
        if st in PAINT_STATES:
            if self.input.down(SC_J) and not self.shift_held():
                self.hold_paint(dt)
            elif self.input.down(SC_K) and self.act < 6:
                # 第二圣坛（act 6）仍然不许擦：它的格子要么是对的、要么是脏格，擦只会留下污渍。
                # （2026-12-01 去掉预置骨架后仍然保留这条：那张码不该有污渍。）
                self.fill_t = 0.0
                self.fill_cell = None
                rc = self.player.cell
                was_stain = self.board.state[rc[0]][rc[1]] == DIRTY
                if self.board.start_erase(*rc):
                    self.audio.play("erase")            # 抹除：收回的一声上滑
                    # 教程第五步：把第四步示范写出的那格脏格擦掉。
                    # 示范犯的错不计进脏格额度（`tut_stains0` 是学会第一笔时的基线）。
                    if was_stain and self.state == "TUTORIAL" and self.stain_demoed:
                        self.stain_erased = True
                        self.board.stains = self.tut_stains0
            else:
                self.fill_t = 0.0
                self.fill_cell = None

        self.board.update(dt)
        self.update_thread(dt)                 # 界丝生产 + 通道计时
        self.update_bridge_cast(dt)            # 搭通道读条
        self.update_decoys(dt)                 # 诱饵计时 / 到期清除

        if st == "TUTORIAL":
            self.update_tutorial(dt)
        elif st == "FREE_ROAM":
            self.update_roam(dt)
        elif st == "GAP":
            self.update_gap(dt)
        elif st == "A2_OPEN":
            self.update_a2_open(dt)
        elif st == "BATTLE":
            self.update_battle(dt)
        elif st == "CLEAR":
            self.update_clear(dt)
        elif st == "REWARD":
            self.update_reward(dt)
        elif st == "SCAN":
            self.update_scan(dt)
        elif st == "ALTAR2_SCAN":
            self.update_altar2_scan(dt)

        self.update_stuck_tip(dt)

        if st in PAINT_STATES:
            if st != "TUTORIAL":                 # 教程自己有一套提示顺序，别抢
                self.update_look_prompt()
            self.update_write_prompt()
        # 第一幕的完成判定要覆盖**所有能涂的相位**：第一块板子就在出生点脚下。
        # 2026-11-28 起对话是教程第 1 步：**任何相位**没跟老者说过话都不放行
        # （60 秒兜底逃到 `FREE_ROAM` 也一样），否则涂满 34 格又会把整段对话跳过去。
        # 第 2~5 幕仍然只在 BATTLE 里判（它们有自己的胜利条件，见 update_battle）。
        if self.act == 1 and st in PAINT_STATES and self.state != "CLEAR" \
                and self.board.is_complete():
            if not self.talked:
                # 石板满了却不放行：把原因说出来，别让玩家以为卡住了
                if not self.talk_block_said:
                    self.talk_block_said = True
                    self.show_hint(story.TUT_TALK_FIRST, 4.0)
            else:
                self.enter_clear()
        # 第二圣坛：数据区写满 → 扫描（这一幕没有怪，不存在中途被打断）
        if self.act == 6 and st == "ALTAR2" and self.board.is_complete():
            self.enter_altar2_scan()

    def tick_timers(self, dt):
        if self.mono_gap > 0:
            self.mono_gap = max(0.0, self.mono_gap - dt)
        if self.mumble_gap > 0:
            self.mumble_gap = max(0.0, self.mumble_gap - dt)
        if self.toasts:
            for t in self.toasts:
                t[1] += dt
            self.toasts = [t for t in self.toasts if t[1] < t[2]]
        if self.hint_t > 0:
            self.hint_t = max(0.0, self.hint_t - dt)
        if self.obj_flash_t > 0:
            self.obj_flash_t = max(0.0, self.obj_flash_t - dt)
        if self.fade_tip_t > 0:
            self.fade_tip_t = max(0.0, self.fade_tip_t - dt)
        if self.mono_t > 0:
            self.mono_t = max(0.0, self.mono_t - dt)
            if self.mono_t == 0.0 and not self.mono_hold:
                self.mono_text = ""               # 淡出结束：连文字一起收掉
        if self.threat_t > 0:
            self.threat_t = max(0.0, self.threat_t - dt)
        if self.banner_t > 0:
            self.banner_t = max(0.0, self.banner_t - dt)
        # 道具计时：时停剩余 / 冷却、冲刺冷却
        if self.time_slow_t > 0:
            self.time_slow_t = max(0.0, self.time_slow_t - dt)
        if self.time_slow_cd > 0:
            self.time_slow_cd = max(0.0, self.time_slow_cd - dt)
        if self.dash_cd > 0:
            self.dash_cd = max(0.0, self.dash_cd - dt)
        if self.decoy_cd > 0:
            self.decoy_cd = max(0.0, self.decoy_cd - dt)
        if self.awaken_t > 0:
            self.awaken_t = max(0.0, self.awaken_t - dt)
            # 觉醒横幅播完，才轮到被它挡住的按键教学（2026-11-29：两个都是屏幕中央的浮层，
            # 第四幕开局会同时触发，叠在一起谁也看不清）
            if (self.awaken_t <= 0 and self.teach_pending
                    and self.teach_t <= 0 and self.teach_gap_t <= 0):
                self.teach_taught.add(self.teach_pending)
                self.teach_kind = self.teach_pending
                self.teach_pending = ""
                self.teach_t = TEACH_TIME
                self.teach_total = TEACH_TIME
        if self.teach_t > 0:
            self.teach_t = max(0.0, self.teach_t - dt)
            if self.teach_t <= 0:
                self.teach_gap_t = TEACH_GAP    # 播完进入间隔期
        elif self.teach_gap_t > 0:
            self.teach_gap_t = max(0.0, self.teach_gap_t - dt)
            if self.teach_gap_t <= 0 and self.teach_pending:
                self.teach_taught.add(self.teach_pending)
                self.teach_kind = self.teach_pending
                self.teach_pending = ""
                self.teach_t = TEACH_TIME
                self.teach_total = TEACH_TIME

    def note_move(self, dt):
        """只有按着方向键在走才算「移动」。站着不动，计时一秒都不涨。"""
        if self.input.dir4() is not None:
            self.move_time += dt
            self.last_cell = self.player.cell

    # ---------- 开场动画 ----------
    def update_intro(self, dt):
        t = INTRO_TOTAL - self.intro_t
        self.intro_t -= dt

        if not self.shake_started and t >= INTRO_SHOW - SHAKE_STEP * SHAKE_LEAD:
            self.shake_t = SHAKE_STEP * len(SHAKE_SEQ)
            self.shake_started = True
        if not self.burst_done and t >= INTRO_SHOW:
            self.burst()
            self.burst_done = True

        if self.shake_t > 0:
            self.shake_t = max(0.0, self.shake_t - dt)
            total = SHAKE_STEP * len(SHAKE_SEQ)
            idx = int((total - self.shake_t) / SHAKE_STEP)
            self.shake_off = SHAKE_SEQ[min(idx, len(SHAKE_SEQ) - 1)]
        else:
            self.shake_off = (0, 0)

        # 塌陷：碎片被吸回脚下（k = 这一拍走了多少）
        if self.burst_done:
            k = min(1.0, max(0.0, (t - INTRO_SHOW) / INTRO_FALL))
            self._collapse_debris(dt, k)

        # 淡入只到「灰域最深」那一档，和醒来后脚下那一片无缝接上
        fade_start = INTRO_SHOW + INTRO_FALL
        if t >= fade_start:
            self.hint_alpha = int(MIRAGE_ALPHA_MAX * min(1.0, (t - fade_start) / INTRO_FADE))

        if self.intro_t <= 0:
            self.intro_t = 0.0
            self.debris.clear()
            self.shake_off = (0, 0)
            self.hint_alpha = 0
            self.enter_tutorial()

    def burst(self):
        """炸开：每一格变成一个**要被吸回去**的碎片。

        ⚠️ 收敛点是**玩家脚下**，不是屏幕中心（2026-11-14）。出生点挪到定位图案之后，
        从屏幕中心炸开会显得「我掉到了角落」；从脚下炸开再收回脚下，讲的是同一件事：
        这张码最后只剩你脚边那一小片。

        每个碎片存 `[x, y, vx, vy, scale, k]`，`max(CELL/2)` 是它的中心点。
        """
        orr, occ = TARGET_OFFSET
        pr, pc = self.player.cell
        cx, cy = cell_center(pr, pc)
        self.burst_center = (cx, cy)
        self.debris = []
        far = math.hypot(WINDOW_W / 2.0 - cx, WINDOW_H / 2.0 - cy) or 1.0
        for tr in range(TARGET_N):
            row = self.target[tr]
            for tc in range(TARGET_N):
                if not row[tc]:
                    continue
                x, y = cell_center(orr + tr, occ + tc)
                dx, dy = x - cx, y - cy
                d = math.hypot(dx, dy) or 1.0
                # 离得越远炸得越快：远处先散，近处先被吸回来，中间不会挤成一团
                speed = self.rng.uniform(*DEBRIS_POP) * (0.45 + 0.75 * d / far)
                ang = math.atan2(dy, dx) + self.rng.uniform(-DEBRIS_ANGLE, DEBRIS_ANGLE)
                self.debris.append([x, y, math.cos(ang) * speed,
                                    math.sin(ang) * speed - DEBRIS_UP,
                                    1.0, 0.0, self.rng.uniform(*DEBRIS_DEATH)])

    def _collapse_debris(self, dt, k):
        """塌陷每一帧：阻尼 + 向玩家的引力（越到后面吸得越狠）。

        每个碎片有自己的死亡尺寸（`d[6]`），缩到就消失 —— 所以这一批是**渐次**没的，
        不会在 k=1 那一帧整批凭空不见。
        """
        cx, cy = self.burst_center
        pull = DEBRIS_PULL * (k ** DEBRIS_PULL_EASE)
        drag = math.exp(-DEBRIS_DRAG * dt)
        alive = []
        for d in self.debris:
            d[2] *= drag
            d[3] *= drag
            dx, dy = cx - d[0], cy - d[1]
            dist = math.hypot(dx, dy) or 1.0
            if dist > 1.0:
                d[2] += dx / dist * pull * dt
                d[3] += dy / dist * pull * dt
            d[0] += d[2] * dt
            d[1] += d[3] * dt
            d[4] = max(0.0, 1.0 - (k / d[6]) ** DEBRIS_SHRINK)
            d[5] = k
            if dist > 3.0 and d[4] > 0.02:
                alive.append(d)
        self.debris = alive

    def enter_tutorial(self):
        self.state = "TUTORIAL"
        self.prompt_text = story.TUTORIAL_MOVE
        self.show_teach_anim("move")
        self.say(story.M1)
        # 醒来时只剩脚下这一小片灰：异象真的在，只是他还不知道为什么
        self.board.reveal_around(*self.player.cell)
        self.move_time = 0.0
        self.last_cell = self.player.cell
        self.tut_t = 0.0
        self.tut_moved = False
        self.stain_demoed = False
        self.stain_erased = False
        self.tut_stains0 = 0

    # ---------- 教程 ----------
    def tutorial_done(self):
        """五步都亲手做过：跟他说话、照、写、写错一次（脏格）、把它擦掉。"""
        return (self.talked and self.looked and self.taught_write
                and self.stain_demoed and self.stain_erased)

    def update_tutorial(self, dt):
        """教程 = 五步门槛（2026-11-27 三步 + 2026-11-28 加脏格/加对话）：**说 → 照 → 写 → 写错 → 擦掉**。

        2026-11-28 作者定：玩家刚出生就要被引导去跟老者说话 —— 之前对话排在教程之后，
        玩家照目标条把石板涂满就直接进了下一幕，整段对话被跳过（`PRESS [T]` 在第一幕
        也从来没画出来过）。现在「走过去跟他说句话」是教程第 1 步，也是这一整幕的前提：
          · 说：`talked`（走近按 T，对话走完最后一句回车；Esc 暂停不算，可以再喊）
          · 照：`looked`（真的照出灰域，空按不算）
          · 写：`taught_write`（第一笔黑域落下去）
          · 写错：`stain_demoed`（2026-11-28 作者要求：玩家不懂「为什么会有脏格」，让他亲手犯一次）
          · 擦掉：`stain_erased`（用 K 把那一格抹掉；示范犯的错不计进脏格额度）
        走路没有单独的门槛了：第 1 步本来就得走到他跟前，`tut_moved` 只用来决定先教 WASD。
        开场「老者赶走两只红怪」的演出也在这一步之前播（`update_opening_scene`）。
        兜底两条，绝不放人锁死：60 秒还没做完 → 直接放行；坛外连按 Shift 三次 → 同样放行
        （后者在 `cast_anomaly` 里）。
        """
        # 开场演出：出生时先让玩家看到「他赶走了那两只」（他台词里会提到）
        if not self.opening_done:
            self.update_opening_scene(dt)
            if not self.opening_done:
                return
        # 第 1 步说完，他就离场了；这一步离场和教程其余步骤并行
        if self.oldman is not None and self.oldman.leaving:
            self.update_oldman_leave(dt, then_gap=False)

        if self.tutorial_done():
            self.enter_free_roam()
            return
        # 还没亲手照过：开场那一小片灰**先别褪**。
        # 它会散，但玩家还没学会按 Shift 之前，散掉就等于「邀请消失了」（2026-11-14）。
        # 只续出生点那一片（不跟着人走）：跟着走的话玩家可以一路按住 J 不用学 Shift。
        if not self.reveal_used:
            self.board.reveal_around(*PLAYER_START_CELL)
        self.tut_t += dt
        if not self.tut_moved and (self.move_time >= TUTORIAL_MOVE_SECONDS or self.tut_t >= 6.0):
            self.tut_moved = True
        if self.tut_t >= TUTORIAL_MAX_SECONDS:
            self.enter_free_roam()
            return
        # 提示随步骤走。第三步（写）交给 `update_write_prompt`：站上亮着的灰格才提示 J。
        if not self.talked:
            # 第 1 步：走近了就先给气泡（T），没走近再教 WASD / 显示「STEP 1 · 去找他」。
            # ⚠️ 不能把气泡挂在 `tut_moved` 后面：走到他跟前时 move_time 常常还没满 5 秒。
            # ⚠️ 站在亮着的灰格上时把提示让给 `update_write_prompt`（它只在 prompt 为空时出手）。
            self.update_call_prompt()
            if self.prompt_text != story.PROMPT_CALL:
                if not self.tut_moved:
                    self.prompt_text = story.TUTORIAL_MOVE
                    self.show_teach_anim("move")
                else:
                    # 留空：站上灰格时由 `update_write_prompt` 接手说「按 J」，
                    # 否则顶部条显示「STEP 1 · 去找他」
                    self.prompt_text = ""
        elif not self.looked:
            if self.prompt_text != story.TUTORIAL_SHIFT:
                self.prompt_text = story.TUTORIAL_SHIFT
                self.show_teach_anim("shift")
        else:
            self.prompt_text = ""

    def mirage_radius(self):
        """这一幕的异象半径：第四幕给 7×7（扫街要覆盖），前三幕还是 5×5。"""
        return MIRAGE_RADIUS_ACT4 if self.act >= 4 else None

    def update_look_prompt(self):
        """还没照过一次灰域：**在任何位置**都提示 `TRY [SHIFT]`。

        2026-11-14 作者要求：这条提示不该挂在老者身上（之前只在呼喊范围内给，是错的）——
        玩家可以站在任意位置收到它，因为「照地面」这件事和老者没关系。
        TUTORIAL 里不接管：那一阶段有自己的顺序（先教走路、去找老者说话，再教 Shift）。
        第一幕还没跟老者说过话时也不接管：那时候第 1 步是「走过去找他」，
        在他旁边该显示的是气泡 `PRESS [T] TO TALK`，不能被这句盖掉（2026-11-28）。
        """
        if self.act == 1 and not self.talked:
            return
        if self.looked:
            if self.prompt_text == story.TUTORIAL_SHIFT:
                self.prompt_text = ""           # 照到了：这句立刻退场
            return
        self.prompt_text = story.TUTORIAL_SHIFT
        self.show_teach_anim("shift")           # 补动画：快速走向老者跳过教程时，这里兜底（去重只播一次）

    def update_write_prompt(self):
        """第一笔之前：站在亮着的灰域上就提示「按 J」。

        J 是全程唯一一个**没有被任何演出教过**的键（Shift 有 TRY [SHIFT]，T 有 PRESS [T] TO CALL OUT，
        B 有 PRESS [B] TO PICK UP）—— 玩家照出灰域之后，屏幕上只有 HUD 的 `DARK 0/33` 和底部一行小字。
        这条提示不是一次性弹窗：只要还没写下第一笔、脚下又是亮的，它就会一直在（走开就收），
        所以玩家怎么绕都绕不出提示范围，也不会刷屏。
        """
        if self.taught_write:
            return
        r, c = self.player.cell
        lit = self.board.reveal[r][c] > 0 and self.board.state[r][c] == WHITE
        if lit and not self.prompt_text:
            self.prompt_text = story.PROMPT_WRITE
            self.show_teach_anim("write")
        elif not lit and self.prompt_text == story.PROMPT_WRITE:
            self.prompt_text = ""

    def update_stuck_tip(self, dt):
        """第一幕「卡住」兜底：20 秒没新增黑域、屏上也没有任何话 → 教一次「照 → 站 → J」。

        2026-11-27 真人试玩反馈「不知道怎么玩」：照出灰域之后，玩家不知道要**走到灰格上**
        再按 J（站在白格上按 J 只会得到脏格），也不知道灰早就褪了。没有兜底的话他就一直站着，
        右侧面板的「0 / 34」也不会解释。只说一次；别的提示正在显示时不计时（那不算卡住）。
        """
        if self.act != 1 or self.stuck_said:
            return
        if self.state not in ("FREE_ROAM", "BATTLE"):
            return
        if len(self.must) - self.board.progress() <= 0:
            return
        if self.hint_t > 0 or self.prompt_text or self.mono_hold or self.teach_t > 0:
            self.stuck_t = 0.0
            return
        self.stuck_t += dt
        if self.stuck_t >= STUCK_TIP_SECONDS:
            self.stuck_said = True
            self.stuck_t = 0.0
            self.show_hint(story.STUCK_TIP, 5.0)

    def cast_anomaly(self):
        if self.state not in PAINT_STATES:
            return
        if self.state == "ALTAR2":
            # 2026-12-01 作者定：异象只能照**自己的**码。第二圣坛是老者的码，
            # 照不出来 —— 他的字记在地图上，照着地图写（数据区由地图一直亮着，见 update()）。
            # 用底部提示条而不是飘字：飘字压在格子上看不清。
            self.show_hint(story.ACT6_SHIFT_REFUSE, 3.0)
            return
        if self.input.down(SC_J):
            return                                      # 正在涂：按不动异象
        n = self.board.reveal_around(*self.player.cell, radius=self.mirage_radius())
        if n > 0:
            self.looked = True
            self.audio.play("anomaly")
            if not self.reveal_used:
                self.reveal_used = True
                # 灰域 5 秒就褪，可全游戏没有一句字说过（2026-11-27 真人试玩反馈）。
                # 第一次照出来就说。放在顶部目标条上（不是头顶飘字）—— 飘字太小，玩家会漏。
                self.fade_tip_t = 3.0
                self.say(story.M2)                      # 第一次真的照出灰域 → M2
                # 不再在这里 `enter_free_roam()`：2026-11-27 起要三步走 → 照 → 写。
                # 放行统一交给 `update_tutorial()`（三步齐 / 60 秒兜底）。
            return
        # 按了却什么都没照出来：坛外是平地（不给提示），坛内是「这一层还轮不到你写」。
        # 2026-11-14 起灰域只说真话，坛内也会有照不出东西的位置 —— 那就得给一句，
        # 否则玩家会以为 Shift 坏了。
        self.anomaly_miss += 1
        if self.state != "TUTORIAL" and self.board.in_altar(*self.player.cell):
            self.mumble(story.MONO_EMPTY)
        if self.state == "TUTORIAL" and self.anomaly_miss >= ANOMALY_MISS_LIMIT:
            self.enter_free_roam()

    def enter_free_roam(self):
        self.state = "FREE_ROAM"
        self.prompt_text = ""
        self.cs_t = 0.0
        self.cs_red_in = self.cs_flee = self.cs_m3 = False
        self.oldman_faced_altar = False

    # ---------- 自由探索 + 开场演出 ----------
    def update_roam(self, dt):
        # 1) 老者离开中：走到世界外就进空档
        if self.oldman is not None and self.oldman.leaving:
            self.update_oldman_leave(dt, then_gap=True)
            return

        # 2) 开场演出（2026-11-28 起在出生时就播；这里兜底「跳过教程」的路径）
        if not self.opening_done:
            self.update_opening_scene(dt)
        elif self.oldman is not None and self.oldman.gone:
            # 教程里已经把话说完了（他也走了）→ 直接进 10 秒空档
            self.start_gap()
            return

        # 3) 呼喊提示
        self.update_call_prompt()

    def update_opening_scene(self, dt):
        """出生时的开场：老者驱赶那两只红怪（0.4s 进场 → 1.6s 挥杖 → 3.4s 放狠话）。

        2026-11-28 作者定：这场戏从「教程结束进自由探索」**提前到出生**。
        教程第 1 步就是去跟他说话，而他台词里有一句 `You saw me drive off those two
        red ones.` —— 玩家必须真的先看到这件事，那句话才成立。
        """
        self.cs_t += dt
        t = self.cs_t
        ox, oy = self.oldman.pos.x, self.oldman.pos.y
        if not self.cs_red_in and t >= 0.4:
            self.cs_red_in = True
            # 红怪从老者**斜上方**冒出来逼近，而不是从天边一路飘下（2026-11-16 改）——
            # 原来在屏幕最顶端 (y=-50)，离老者 500 多 px，挥杖时它们还没到跟前，像「隔空赶怪」。
            self.scene_reds = [SceneRed((ox - 40, oy - 92), (0, 90.0)),
                               SceneRed((ox + 40, oy - 84), (0, 80.0))]
        if self.cs_red_in and not self.cs_flee:
            for r in self.scene_reds:
                r.update(dt, stop_y=oy - 52)
        if not self.cs_flee and t >= 1.6:
            self.cs_flee = True
            self.oldman.wave(0.9)
            self.audio.play("staff")                    # 老者挥杖：一下呼啸
            self.threat_t = THREAT_TIME
            for r in self.scene_reds:
                r.vel.update(0, -400.0)                 # 快一点飞出，赶在 M3（t=3.4）冻结世界前离场
        if self.cs_flee:
            for r in self.scene_reds:
                r.update(dt)
                if r.pos.y < -70:
                    r.gone = True
            self.scene_reds = [r for r in self.scene_reds if not r.gone]
            if not self.oldman_faced_altar:
                self.oldman_faced_altar = True
                self.oldman.facing = 1                   # 之后站在原地，朝向圣坛（往下）
        if not self.cs_m3 and t >= 3.4:
            self.cs_m3 = True
            self.say(story.M3)
        if self.cs_m3 and not self.scene_reds:
            self.opening_done = True                     # 演出播完（M3 也关掉了才算，见调用方）

    def update_oldman_leave(self, dt, then_gap=True):
        """老者离场：往**远离圣坛**的方向走出画面。

        用不上 `altar_center` 判断上下：第一幕他站在板块下方，就往下走
        （往上走会从整张码上穿过去 —— 2026-11-14）。
        `then_gap=True` → 走出画面后进 10 秒空档（自由探索里说完话的路径）；
        教程里他先走、玩家还要继续学 → `then_gap=False`，等教程结束再进空档。
        """
        up = self.oldman.pos.y < altar_center()[1]
        out_y = -80 if up else WINDOW_H + 80
        self.oldman.move_toward((self.oldman.pos.x, out_y), OLDMAN_LEAVE_SPEED, dt)
        if (up and self.oldman.pos.y <= -60) or (not up and self.oldman.pos.y >= WINDOW_H + 60):
            self.oldman.gone = True
            self.oldman.leaving = False
            if then_gap:
                self.start_gap()

    def dist(self, a, b):
        return math.hypot(a.x - b.x, a.y - b.y)

    def oldman_dist(self):
        return self.dist(self.player.pos, self.oldman.pos)

    def update_call_prompt(self):
        """第一幕：他还在场、还没跟他说过话 → 靠近给 `PRESS [T] TO TALK`。

        2026-11-28 设计变更：不再要求「先照过一次灰域」。对话现在是教程第 1 步，
        先照再谈的顺序会让玩家绕开他（旧版实测就是这么被跳过的）。
        """
        if (self.oldman is None or self.oldman.gone or self.oldman.leaving or self.talked):
            self.call_armed = False
            if self.prompt_text == story.PROMPT_CALL:
                self.prompt_text = ""
            return
        if self.call_armed:
            self.prompt_text = story.PROMPT_CALL        # 已激活：持续显示到对话开始
            return
        if self.oldman_dist() <= CALL_RANGE_PX:
            self.call_armed = True                      # 第一次靠近老者：激活提示
            self.prompt_text = story.PROMPT_CALL
        else:
            self.prompt_text = ""

    def try_call(self):
        if self.oldman is None or self.oldman.gone or self.oldman.leaving:
            return
        if not self.opening_done:
            return                                      # 开场演出还没播完：先看完他赶走那两只
        if self.talked:
            return                                      # 说过了：他正在离场，再按没意义
        d = self.oldman_dist()
        if d > CALL_RANGE_PX:
            return
        if self.board.in_altar(*self.player.cell):
            # 坛内呼喊：他看到脚下的异象，兴奋地跑过来
            self.oldman.face_to(self.player.pos)
            # ⚠️ 但第一幕（圣坛还裂着）**不跑上来**：他就站在玩家那块板子下面，
            # 跑上来等于站到码上（作者 2026-11-14：老者不在码序者的板块上）。
            # 而且他离板子边缘只有 2 格，本来就在跟前，跑这一步没有意义。
            run = not self.board.fractured()
            # 2026-11-29 作者定：对话要面对面。玩家无论站哪儿按 T，都先走到他面前（他右边一格）
            # 再开口；走过去这段用 `dlg_phase="approach"`，此时不收输入。
            target = (self.oldman.cell[0], self.oldman.cell[1] + 1)
            self.start_dialog(story.branch(True), run_over=run, back=self.state,
                              player_to=target)
        else:
            # 坛外喊：隔着距离喊，他只会转身（带着疑惑），得走近再喊一次；
            # 但已经贴到跟前了，就没必要让他先转个身——直接开口。
            if d > CLOSE_RANGE_PX:
                if not self.oldman_turned:
                    self.oldman_turned = True
                    self.oldman.face_to(self.player.pos)
                return
            self.start_dialog(story.branch(False), back=self.state)

    # ---------- 对话 ----------
    def start_dialog(self, lines, run_over=False, tail=True, after=None, back=None, player_to=None):
        """开一段对话。

        `tail=True`  → 末尾自动接第一幕那句 `LEAVE_LINE`（他说完就走）
        `tail=False` → 不接（第三幕他不走）
        `after`      → 说完去哪：None = 第一幕那套（老者离开 + 回到 `back`）；"BATTLE" = 直接开打
        `back`       → 说完回到哪个相位（第一幕教程里的对话是 "TUTORIAL"，其余默认 "FREE_ROAM"）
        """
        self.state = "DIALOG"
        self.dlg_back = back or "FREE_ROAM"
        self.call_armed = False                         # 对话开始：T 提示退场
        self.prompt_text = ""
        self.dlg_lines = list(lines) + ([story.LEAVE_LINE] if tail else [])
        self.dlg_after = after
        self.dlg_i = 0
        self.dlg_phase = "run" if run_over else "talk"
        # 2026-11-29：对话要面对面 —— 玩家不站在他面前时，先走过去再开口（`approach` 相位）
        self.dlg_walk_to = None
        if player_to is not None and not run_over:
            if tuple(self.player.cell) != tuple(player_to):
                self.dlg_walk_to = tuple(player_to)
                self.dlg_phase = "approach"
                self.dlg_step_t = 0.0            # 第一帧就迈第一步"
            else:
                self.face_each_other()
        self.dlg_run_t = 0.0
        self.dlg_hold = 0.0
        self.dlg_t = 0.0
        self.dlg_show_t = 0.0          # 这一句已经显示了多久（dlg_t 会被「补完」改成 99，不能兼用）
        self.prompt_text = ""
        self.reset_mono()                          # 开口说话时，心里那句立刻收掉（连暂停一起解）

    def face_each_other(self):
        """两人对着站：玩家朝老者，老者朝玩家（对话开始/走到的最后一帧都调一次）。"""
        if self.oldman is None:
            return
        dx = self.oldman.pos.x - self.player.pos.x
        dy = self.oldman.pos.y - self.player.pos.y
        self.player.facing = (1 if dy > 0 else 0) if abs(dy) > abs(dx) else (3 if dx > 0 else 2)
        self.oldman.face_to(self.player.pos)

    def update_dialog_approach(self, dt):
        """按 T 之后**一格一格**走到老者面前（和玩家自己走一样的节奏，带迈步动画）。

        ⚠️ 玩家是画在 `cell` 的中心（`ui.draw_player` 用 `p.cell`，不用 `p.pos`）——
        直接推 `pos` 是看不见的，只会在终点「闪」出来（2026-11-29 作者反馈「别闪过去」）。
        所以这里走格子：一步一格、间隔 `DIALOG_STEP_TIME`，`ui` 那边在 approach 相位传 moving。
        """
        if (self.player.cell[0], self.player.cell[1]) == tuple(self.dlg_walk_to):
            self.face_each_other()
            self.dlg_phase = "talk"
            return
        self.dlg_step_t -= dt
        if self.dlg_step_t > 0:
            return
        r, c = self.player.cell
        tr, tc = self.dlg_walk_to
        if c != tc:                                  # 先横（他站在同一行，实际只会走横）
            step = 1 if tc > c else -1
            self.player.facing = 3 if step > 0 else 2
            c += step
        else:
            step = 1 if tr > r else -1
            self.player.facing = 1 if step > 0 else 0
            r += step
        self.player.cell = (r, c)
        self.player.pos.update(cell_center(r, c))
        self.player.repeat = 0.0
        self.dlg_step_t = DIALOG_STEP_TIME
        if (r, c) == tuple(self.dlg_walk_to):
            self.face_each_other()
            self.dlg_phase = "talk"

    def update_dialog(self, dt):
        if self.dlg_phase == "approach":
            self.update_dialog_approach(dt)
            return
        if self.dlg_phase == "run":
            self.dlg_run_t += dt
            target = (self.player.pos.x - 34, self.player.pos.y)
            done = self.oldman.move_toward(target, OLDMAN_RUN_SPEED, dt)
            if done or self.dlg_run_t > 1.8:
                self.dlg_phase = "talk"
            return
        self.dlg_t += dt
        self.dlg_show_t += dt
        if self.dlg_hold > 0:
            self.dlg_hold = max(0.0, self.dlg_hold - dt)
            if self.dlg_hold <= 0:
                self.end_dialog()

    def dlg_typing(self):
        """这一句还没打完？"""
        from src.ui import dialog_char_total
        return self.dlg_t * DLG_CPS < dialog_char_total(self)

    def advance_dialog(self):
        if self.dlg_phase != "talk" or self.dlg_lines is None:
            return
        self.hint_t = 0.0
        if self.dlg_typing():
            self.dlg_t = 99.0                            # 先补完这一句，视觉小说的手感
            return
        # 最后一句：**等玩家再按一次回车**才让老者离开。
        # （原来是 `dlg_hold = 1.0` 自动走 —— 玩家还没看完 `If I can.` 人就没了）
        #
        # 必须在重置 dlg_t 之前判断：否则计时又被清零，条件永远成立，就再也走不了了。
        # 这一句刚显示出来的瞬间也不认按键 —— 玩家从上一句连按两下时，第二下会把
        # 最后一句一帧跳过去，看起来就像「最后一句被删掉了」。
        if self.dlg_i >= len(self.dlg_lines) - 1:
            if self.dlg_show_t >= DLG_LAST_MIN_SHOW:
                self.end_dialog()
            return

        self.dlg_t = 0.0
        self.dlg_show_t = 0.0
        self.dlg_i += 1
        self.audio.play("ui")                            # 翻页：极轻一声

    def end_dialog(self):
        self.dlg_lines = None
        self.prompt_text = ""
        after, self.dlg_after = self.dlg_after, None
        back, self.dlg_back = self.dlg_back or "FREE_ROAM", None
        if after == "BATTLE":                        # 第三幕：话说完了，它们也到了
            self.start_battle()
            if self.act == 3 and self.has_dash:
                self.show_awaken("dash")             # 冲刺觉醒横幅：进战斗才弹，别挡对话
            return
        # 第一幕：这段话就是教程第 1 步。说完他立刻离场（作者 2026-11-28 定）；
        # 教程剩下的 照/写/写错/擦 不需要他在场，所以回到进对话前的相位继续。
        if self.act == 1 and self.oldman is not None:
            self.talked = True
            self.oldman.leaving = True
        self.state = back

    def close_dialog(self):
        """Esc：收起对话框，回到说话前的相位（老者还在原地，可以再喊）。"""
        self.dlg_lines = None
        self.state = self.dlg_back or "FREE_ROAM"
        self.dlg_back = "FREE_ROAM"
        self.dlg_after = None
        self.dlg_hold = 0.0
        self.prompt_text = ""

    # ---------- 空档 ----------
    def start_battle(self):
        self.state = "BATTLE"
        self.elapsed = 0.0
        self.spawn_acc = 0.0
        self.purple_t = 0.0
        self.purple_spawned = 0
        self.green_t = 0.0
        self.green_spawned = 0
        # 第一幕「它们要来了」。第二幕起紫怪已延后（2026-11-16），紫怪登场介绍改由
        # `spawn_purple` 在第四幕首次进场时说（A4_PURPLE），这里不再提前喊。
        if self.act < 2:
            self.mumble(story.MONO_INCOMING)

    def update_gap(self, dt):
        self.gap_t += dt
        if self.gap_t >= GAP_SECONDS:
            self.start_battle()

    # ---------- 战斗 ----------
    def update_battle(self, dt):
        mdt = dt * (TIME_SLOW_FACTOR if self.time_slow_t > 0 else 1.0)   # 时停：怪物减速
        if self.act == 3:
            self.update_scribe(dt)                   # 他一直在写（写完这一格就清屏了）
            if self.state != "BATTLE":               # 刚写完最后一格 → 已经进 CLEAR
                return
        elif self.act >= 4:
            self.update_repair(dt)                   # 第四、五幕：他只补骨架，不碰数据区
        for m in self.monsters[:]:
            eaten = m.target                          # 先记下它锁定的那格：eat 后 target 还在，但保险起见在 update 前抓
            res = m.update(mdt, self.board, self.claims, self.player, self.decoys)
            if res != "alive":
                if res == "hit":
                    self.health = max(0, self.health - HIT_DAMAGE)
                    self.break_pen()                    # 被咬 → 手里的这一笔断了
                    self.audio.play("hurt")             # 被咬：下坠的一声
                    self.mumble(story.MONO_HIT)        # 掉血用飘字：不冻世界，血条 HUD 已经反映
                elif res == "eat":
                    self.audio.play("red_die")          # 吃掉了黑域，然后自毁
                    self.on_core_damaged(eaten)         # 核心被啃一格 → 板块分离
                elif isinstance(res, tuple) and res[0] == "decoy":
                    self.audio.play("red_die")          # 咬了诱饵一口，自毁
                self.monsters.remove(m)

        # ---- 第二幕起：绿怪（the green one，低频稀有）----
        if self.act >= 2:
            self.green_t += dt
            due = GREEN_FIRST_DELAY if self.green_spawned == 0 else 60.0 / max(GREEN_SPAWN_PER_MIN, 1e-6)
            if self.green_t >= due:
                self.green_t = 0.0
                self.green_spawned += 1
                self.spawn_green()
            for gr in self.greens[:]:
                res2 = gr.update(mdt, self.board, self.claims, self.player, self.decoys)
                if res2 != "alive":
                    if isinstance(res2, tuple):
                        if res2[0] == "wipe":           # 清了 3×3
                            self.audio.play("red_die")
                            # 擦到核心（哪怕 1 格）→ 板块分离（和红怪吃核心一致）
                            for cell in res2[1]:
                                if core_board_of(cell) is not None:
                                    self.on_core_damaged(cell)
                                    break
                        elif res2[0] == "hit":          # 没黑域 → 扑人
                            self.health = max(0, self.health - GREEN_HIT_DAMAGE)
                            self.break_pen()
                            self.audio.play("hurt")
                            self.mumble(story.MONO_HIT)
                        elif res2[0] == "decoy":        # 咬了诱饵一口
                            self.audio.play("red_die")
                    self.greens.remove(gr)

        # ---- 第四幕起：紫怪（the purple one）----
        # 2026-11-16 作者定：紫怪从第二幕**延后到第四幕**。第二幕只留红怪（专心学分离/补核心），
        # 第三幕专心黄怪+护老者；紫怪「清整条线」的威胁等到玩家熟悉了板块系统再上，才压得住。
        if self.act >= 4:
            self.purple_t += dt
            # 首只按 PURPLE_FIRST_DELAY，之后按各幕速率（第四幕 4 只/分、第五幕 3 只/分）
            rate = PURPLE_SPAWN_PER_MIN_ACT5 if self.act >= 5 else PURPLE_SPAWN_PER_MIN_ACT4
            due = PURPLE_FIRST_DELAY if self.purple_spawned == 0 else 60.0 / max(rate, 1e-6)
            if self.purple_t >= due:
                self.purple_t = 0.0
                self.purple_spawned += 1
                self.spawn_purple()
            for pu in self.purples[:]:
                res2 = pu.update(mdt, self.board, self.player, self.decoys)
                if res2 != "alive":
                    if isinstance(res2, tuple):
                        if res2[0] == "wipe":
                            self.on_line_wiped(res2[1], res2[2], res2[3])
                            self.on_line_core_damaged(res2[1], res2[2])   # 清行也可能碰到核心
                        elif res2[0] == "hit":          # 坛内没黑域 → 它扑人（P10）
                            self.health = max(0, self.health - PURPLE_HIT_DAMAGE)
                            self.break_pen()            # 被撞 → 这一笔也断
                            self.audio.play("hurt")
                            self.mumble(story.MONO_PURPLE_HIT)
                        elif res2[0] == "decoy":        # 咬了诱饵一口
                            self.audio.play("red_die")
                    self.purples.remove(pu)

        # 分离中的板块：核心补满了就滑回来
        self.update_core_reattach()
        self.claims.clear()          # 紫怪不占 claims，但清一下更稳

        # ---- 第三幕：黄怪（它们冲着老者来）+ 救他 ----
        if self.act >= 3:
            self.update_yellows(dt)
            self.update_revive(dt)

        self.elapsed += dt
        step = int(self.elapsed // RED_SPAWN_ACCEL_PERIOD)
        if step > self.accel_step:
            self.accel_step = step
            self.spawn_rate *= RED_SPAWN_ACCEL
        self.spawn_acc += dt
        interval = 60.0 / max(self.spawn_rate, 1e-6) if self.spawn_rate > 0 else float("inf")
        while self.spawn_acc >= interval:
            self.spawn_acc -= interval
            self.spawn_monster()

        if self.health <= 0:
            self.state = "DEAD"
            self.audio.stop_music()               # 死了就别继续播环境音
            self.menu_t = 0.0
            return
        # 第五幕：骨架完好 + 错误压进容错容量 → 码能读了。**先于「涂满了」判定** ——
        # 这一幕的胜利条件不是「补完」，是「够用」。
        if self.act >= 5:
            self.tick_erode(dt)
            if not self.frame_said and self.frame_broken() > 0:
                self.frame_said = True                   # 只一次：把「他管骨架」这件事说清
                self.mumble(story.A5_FRAME)
            if self.frame_broken() == 0 and self.act5_errors() <= ERROR_TOLERANCE:
                self.enter_scan()
                return
        # 第四幕：快写完了 —— 说一句，只一次（不然整幕静悄悄的，收尾没有情绪）
        if self.act == 4 and not self.almost_said:
            owe = len(self.must) - self.board.progress()
            if 0 < owe <= ALMOST_OWE:
                self.almost_said = True
                self.mumble(story.A4_M3)
        if self.board.is_complete():
            self.enter_clear()

    def needs_hold(self, r, c):
        """这一格要不要「按住」才写得动？—— 只有第三幕的**格式信息格**要。

        作者 2026-11-13：格式信息是这张码的读法本身，写起来比普通格慢得多；
        所以玩家补它也得压住 J 满 `FORMAT_HOLD_TIME`，不能像普通格那样一点就成。
        """
        return (self.act >= 3 and (r, c) in self.format_cells
                and self.board.state[r][c] == WHITE)

    def break_pen(self):
        """被怪咬一口 → 这一笔断了：正在**制造黑域**的那格进度作废，得重新按住 J。

        和老者被咬停笔（`OLDMAN_STAGGER`）是同一个道理 —— 挨打不该只掉血，
        否则「守」这件事就只对老头成立，对玩家自己没成本。
        """
        self.fill_t = 0.0
        self.fill_cell = None

    def hold_paint(self, dt):
        """按住 J 写字：普通格立即落笔，格式格要压满 `FORMAT_HOLD_TIME` 秒。

        **第四幕换成「扫」**（作者 2026-11-14）：按住 J 走过照出来的灰域就自动制造黑域，
        没照过的格**直接跳过** —— 不写、也不算脏格。于是盲涂在第四幕不是「罚」，是「白走」；
        压力从手速变成「照哪儿、怎么走」。

        进度**绑在这一格上**（`fill_cell`）：松手 / 走开 / 换格都从 0 重数。
        不绑的话会串味 —— 在 A 上按半秒、挪到 B 再按 0.3 秒就能把 B 写掉（实测踩过）。
        """
        r, c = self.player.cell
        if self.act >= 4:                               # 扫：只写灰域，灰域褪了就停手
            self.fill_t = 0.0
            self.fill_cell = None
            if self.board.reveal[r][c] > 0:
                self.paint_here()
            return
        if not self.needs_hold(r, c):
            self.fill_t = 0.0
            self.fill_cell = None
            self.paint_here()                           # 普通格：和以前一样，一按就成
            return
        if self.fill_cell != (r, c):                    # 换了一格：这一笔从头数
            self.fill_cell = (r, c)
            self.fill_t = 0.0
        if not self.hold_said:                          # 第一次碰到格式格：教一下「按住」
            self.hold_said = True
            self.show_hint(story.HINT_FORMAT_HOLD, 3.0)
            self.show_teach_anim("holdfmt")
        self.fill_t = min(FORMAT_HOLD_TIME, self.fill_t + dt)
        if self.fill_t >= FORMAT_HOLD_TIME:
            self.fill_t = 0.0
            self.fill_cell = None
            self.paint_here()

    def paint_here(self):
        r, c = self.player.cell
        res = self.board.paint(r, c)
        if res == "valid":
            self.audio.play("paint")                    # 落子：写对了
            self.stuck_t = 0.0                          # 有进展 → 「卡住」计时归零
            self.obj_flash_t = 0.7                      # 目标条闪一下强调色，让「还差几格」被看见
            if not self.taught_write:                   # 第一笔：给一句确认，然后不再教了
                self.taught_write = True
                self.tut_stains0 = self.board.stains    # 第四步「示范错误」的基线：它不从额度里扣
                self.prompt_text = ""
                self.mumble(story.MONO_FIRST)
            return
        if res == "dirty":
            self.audio.play("stain")                    # 落错：失谐的一声
            # 第四步（2026-11-28）：第一笔学会之后故意犯的这一次错，就是「脏格」这一课的示范。
            if self.state == "TUTORIAL" and self.taught_write and not self.stain_demoed:
                self.stain_demoed = True
            # 两种脏格，提示要分开：「看都没看清」和「涂错地方」不是一回事
            blind = (r, c) in self.board.must and self.board.reveal[r][c] <= 0
            if not self.stain_warned:                  # 第一次：教一下 K（按键教学，保留系统提示）
                self.stain_warned = True
                if self.state == "TUTORIAL" and self.taught_write:
                    # 教程第四步的「示范错误」：顺便把**为什么**说清楚（没灰就写 = 脏格）
                    self.show_hint(story.TUT_STAIN_TIP, 5.0)
                else:
                    self.show_hint(story.HINT_CLEAR, 3.0)
                self.show_teach_anim("erase")
            if blind:
                self.mumble(story.MONO_BLIND)          # 「还没看」→ 嘀咕（不冻世界）
            else:
                self.mumble(story.MONO_STAIN)          # 涂错成脏格 → 嘀咕「好像失败了」
            if self.board.stains > STAIN_LIMIT:
                # 额度用完之后的每一格脏格：一次外伤，不是判负
                self.health = max(0, self.health - STAIN_DAMAGE)
                self.audio.play("hurt")
                self.mumble(story.MONO_STAIN_HURT)     # 超标扣血 → 嘀咕
        elif res == "plain":
            self.audio.play("paint")                    # 平地诱饵也算「写下一格」

    # ---------- 第三幕：黄怪 / 倒下 / 救援 / 挥剑 ----------
    def update_yellows(self, dt):
        """黄怪从生成环进场，一路冲老者；被打一次就转火玩家（`YellowOne.update` 里判）。"""
        mdt = dt * (TIME_SLOW_FACTOR if self.time_slow_t > 0 else 1.0)   # 时停：黄怪也减速
        self.yellow_t += dt
        due = YELLOW_FIRST_DELAY if self.yellow_spawned == 0 else 60.0 / max(YELLOW_SPAWN_PER_MIN, 1e-6)
        # 只有第三幕会刷黄怪（2026-11-14 明确定死）：第四幕的追兵是紫怪 + 红怪，
        # 不然再加上「谁近咬谁」的黄怪，那一幕会同时有扫街、清行、咬人三件事，节奏就散了。
        if self.act == 3 and self.yellow_t >= due and len(self.yellows) < YELLOW_MAX:
            self.yellow_t = 0.0
            self.yellow_spawned += 1
            self.yellows.append(YellowOne(self.ring_spawn_pos()))
            self.audio.play("purple")                # 低音：和紫怪同一种「东西进场了」
            if self.yellow_spawned == 1:
                self.mumble(story.A3_Y1)

        for y in self.yellows[:]:
            res = y.update(mdt, self.oldman, self.player)
            if res == "bite_oldman":
                self.audio.play("hurt")
                if self.oldman is not None and self.oldman.bitten(YELLOW_BITE_DAMAGE):
                    self.on_oldman_down()
                elif not self.stagger_said:          # 第一次被咬断：他自己嘟囔一句（只一次，不然太吵）
                    self.stagger_said = True
                    self.mumble(story.A3_STAGGER, who=story.OLD_MAN)
            elif res == "bite_player":
                self.health = max(0, self.health - YELLOW_PLAYER_DAMAGE)
                self.break_pen()                     # 被黄怪咬：正在制造的黑域作废（作者 2026-11-13）
                self.audio.play("hurt")
                self.mumble(story.MONO_HIT)

    def on_oldman_down(self):
        """老者倒下：停笔、呼救、等玩家来救（作者定：站到他旁边按住 H 四秒）。"""
        self.revive_t = 0.0
        self.scribe_writing = False                  # 笔停在半空
        self.audio.play("wipe")
        self.show_hint(story.HINT_HELP_OLDMAN, 999.0)
        self.show_teach_anim("revive")
        if not self.down_said:
            self.down_said = True
            self.say(story.A3_DOWN, 3.0)

    def update_revive(self, dt):
        """按住 H 救人。松手会退一点（不是一键归零），但要满 4 秒他才起得来。"""
        om = self.oldman
        if om is None or not om.down:
            self.revive_t = 0.0
            return
        near = math.hypot(self.player.pos.x - om.pos.x, self.player.pos.y - om.pos.y) <= OLDMAN_REVIVE_RANGE
        if not (near and self.input.down(SC_H)):
            self.revive_t = max(0.0, self.revive_t - dt * 2.0)
            return
        # ⚠️ 这里**不能说台词**：心声会冻住世界，一说话 `revive_t` 就不涨了，
        # 玩家按着 H 反而救不起来（2026-11-12 踩过）。救起来之后老者的回应在下面。
        self.revive_t += dt
        if self.revive_t >= OLDMAN_REVIVE_TIME:
            self.revive_t = 0.0
            om.revive(OLDMAN_REVIVE_HP)
            self.audio.play("clear")
            self.hint_text, self.hint_t = "", 0.0
            self.mumble(story.A3_UP_MAN, who=story.OLD_MAN)     # 他自己回一句
            self.blast_yellows(om)

    def blast_yellows(self, om, radius=OLDMAN_BLAST_RADIUS):
        """他站起来的那一刻，把身边的黄怪震开。

        为什么要这一下（2026-11-12 实测）：没有它就是个死循环 ——
        他倒 → 玩家救起（50 血）→ 贴着他的黄怪立刻又咬 → 5 口又倒。2 分钟里倒下 40 次，
        格式信息一个字都写不出来。这一下把「救他」变成「换来一段清净」，
        而不是「白救」。也接得上第一幕：他当年是用光把红怪赶走的。
        """
        if om is None:
            return
        gone = 0
        keep = []
        for y in self.yellows:
            if math.hypot(y.pos.x - om.pos.x, y.pos.y - om.pos.y) <= radius:
                gone += 1
            else:
                keep.append(y)
        if gone:
            self.yellows = keep
            self.audio.play("red_die")

    def swing_sword(self):
        """挥剑：砍最近的**一只怪**（黄怪 / 红怪 / 紫怪都算）。

        伤害（作者 2026-11-12 定）：
          · **黄怪要两剑**（`YELLOW_HP=2`），挨了剑必然转火玩家，且被**击退**（沿玩家→怪方向推开）
          · **红怪 / 紫怪一剑就死** —— 它们没有 hp，是「抢格子」的单位，不是「打人」的单位，不参与击退
        挥空也有动作 + 声音，CD 照旧。
        """
        if self.sword_cd > 0:
            return
        if not self.sword_tried and self.sword_practice:
            self.sword_tried = True
            self.sword_try_t = self.reward_t
        self.sword_cd = SWORD_CD
        self.swing_t = SWORD_SWING_TIME
        self.audio.play("sword")

        px, py = self.player.pos.x, self.player.pos.y

        def near(pos, cur):
            d = math.hypot(pos.x - px, pos.y - py)
            return d if d <= SWORD_RANGE and (cur is None or d < cur) else None

        best_kind, best_obj, best_d = None, None, None
        for y in self.yellows:
            d = near(y.pos, best_d)
            if d is not None:
                best_kind, best_obj, best_d = "yellow", y, d
        for m in self.monsters:
            d = near(m.pos, best_d)
            if d is not None:
                best_kind, best_obj, best_d = "red", m, d
        for gr in self.greens:
            d = near(gr.pos, best_d)
            if d is not None:
                best_kind, best_obj, best_d = "green", gr, d
        for pu in self.purples:
            d = near(pu.pos, best_d)
            if d is not None:
                best_kind, best_obj, best_d = "purple", pu, d

        if best_obj is None:
            return                                       # 挥空

        if best_kind == "yellow":
            # 挥剑击退：沿「玩家 → 怪」方向把黄怪推开，再扣血。
            # （红怪 / 绿怪 / 紫怪一剑就死，击退不作用于它们 —— 作者 2026-11-15 定）
            knock = best_obj.pos - pygame.Vector2(px, py)
            if best_obj.hurt(1, knock_dir=knock):
                self.yellows.remove(best_obj)
                self.audio.play("red_die")
            return
        # 红怪 / 绿怪 / 紫怪：一剑一个
        if best_kind == "red":
            self.monsters.remove(best_obj)
        elif best_kind == "green":
            self.greens.remove(best_obj)
        else:
            self.purples.remove(best_obj)
        self.audio.play("red_die")

    # ---------- 界丝（BOUND-THREAD）与跨缝通道 ----------
    def update_thread(self, dt):
        """界丝的黑点生产 + 通道计时。第二幕起才生产（第一幕没有界丝）。"""
        if self.act < 2:
            return
        # 黑点生产：不取走那根就停产（一个点只能停一根）
        if not self.thread_on_cell and self.thread_count < THREAD_MAX:
            self.thread_spawn_t -= dt
            if self.thread_spawn_t <= 0.0:
                self.thread_on_cell = True
                self.show_teach_anim("bridge")
                self.audio.play("pickup")          # 长出来了：一声轻响
                # 第一次长出来：讲「这是圣坛自己长的、一次只长一根」（一生一次）
                if not self.thread_born_said:
                    self.thread_born_said = True
                    self.say(story.A2_THREAD_BORN)
        # 通道计时
        if self.thread_bridge is not None:
            self.thread_bridge["t"] -= dt
            if self.thread_bridge["t"] <= 0.0:
                self.thread_bridge = None

    def thread_pos(self):
        """固定黑点的屏幕坐标（界丝长在那）。"""
        return cell_center(*self.board.thread_cell())

    def try_pick_thread(self):
        """站到固定黑点旁按 B：捡起界丝进背包。背包满则提示放不下。"""
        if not self.thread_on_cell:
            return
        if self.thread_count >= THREAD_MAX:
            self.show_hint(story.HINT_THREAD_FULL, 2.6)
            return
        r, c = self.board.thread_cell()
        px, py = cell_center(r, c)
        if math.hypot(self.player.pos.x - px, self.player.pos.y - py) > THREAD_PICK_RANGE:
            return                                     # 离黑点太远
        self.thread_on_cell = False
        self.thread_count += 1
        self.thread_spawn_t = THREAD_SPAWN_INTERVAL    # 重新计时下一根
        self.audio.play("pickup")
        # 第一次拿在手里：讲它的来历（圣坛自己的材料）和用途（拉过裂缝）
        if not self.thread_pick_said:
            self.thread_pick_said = True
            self.say(story.A2_THREAD_PICK)

    # ---- 道具（2026-11-16 作者定：每幕一个新）----
    _FACING_DELTA = {0: (-1, 0), 1: (1, 0), 2: (0, -1), 3: (0, 1)}

    def try_time_slow(self):
        """时停(E)：怪物减速 TIME_SLOW_DURATION 秒。冷却 TIME_SLOW_CD。"""
        if self.time_slow_cd > 0 or self.time_slow_t > 0:
            return
        self.time_slow_t = TIME_SLOW_DURATION
        self.time_slow_cd = TIME_SLOW_CD
        self.audio.play("ui")

    def try_dash(self):
        """冲刺(Q)：向面向方向瞬移 DASH_DIST 格。撞到不能站的地方就停在那之前。"""
        if self.dash_cd > 0:
            return
        dr, dc = self._FACING_DELTA.get(self.player.facing, (0, 0))
        if dr == 0 and dc == 0:
            return
        r, c = self.player.cell
        last = (r, c)
        for _ in range(DASH_DIST):
            nr, nc = last[0] + dr, last[1] + dc
            if not (0 <= nr < GRID_N and 0 <= nc < GRID_N):
                break
            if not self._can_stand(last, (nr, nc)):
                break
            last = (nr, nc)
        if last != (r, c):
            self.player.cell = last
            self.player.pos.update(cell_center(*last))
            self.dash_cd = DASH_CD
            self.audio.play("ui")

    def try_decoy(self):
        """诱饵(F)：在脚下放一个有血量的假黑域方块，强吸引怪物来攻击它。冷却 DECOY_CD。"""
        if self.decoy_cd > 0:
            return
        r, c = self.player.cell
        if not self.board.in_altar(r, c):
            return
        if self.board.state[r][c] != WHITE:
            return
        self.board.state[r][c] = VALID
        self.decoys.append(Decoy((r, c)))
        self.decoy_cd = DECOY_CD
        self.audio.play("ui")

    def update_decoys(self, dt):
        """诱饵计时：到期、或血量耗尽 → 把格子清回白、摘掉实体。"""
        if not self.decoys:
            return
        alive = []
        for dc in self.decoys:
            dc.t -= dt
            if dc.t <= 0 or dc.dead:
                if self.board.state[dc.cell[0]][dc.cell[1]] == VALID:
                    self.board.state[dc.cell[0]][dc.cell[1]] = WHITE
            else:
                alive.append(dc)
        self.decoys = alive

    def try_cast_bridge(self):
        """按 I 的那一下：只做预检和提示。读条交给每帧的 update_bridge_cast 推进。"""
        if self.thread_count <= 0:
            self.show_hint(story.HINT_THREAD_EMPTY, 2.6)
            return
        cells = self.board.bridge_cells(self.player.facing, self.player.cell)
        if cells is None:
            return                                     # 朝向没有缝可跨：静默

    def update_bridge_cast(self, dt):
        """I 键读条：按住不放推进，松手清零。搭成即扣一根界丝。"""
        if self.input.down(SC_I) and self.act >= 2 and self.state in PAINT_STATES:
            if self.thread_count > 0:
                cells = self.board.bridge_cells(self.player.facing, self.player.cell)
                if cells is not None and self.thread_bridge is None:
                    self.thread_cast_t += dt
                    if self.thread_cast_t >= THREAD_BRIDGE_CAST:
                        self.thread_cast_t = 0.0
                        self.thread_count -= 1
                        self.thread_bridge = {"cells": cells, "t": THREAD_BRIDGE_LIFE}
                        self.audio.play("ui")
                        # 第一次搭成：只飘一句「撑不久」，不停世界（玩家正在过桥）
                        if not self.thread_bridge_said:
                            self.thread_bridge_said = True
                            self.mumble(story.A2_THREAD_BRIDGE)
        else:
            self.thread_cast_t = 0.0

    def can_cross_bridge(self, r, c):
        """这一格是不是活动通道的落脚格（玩家能踩上去跨缝）。"""
        if self.thread_bridge is None:
            return False
        return (r, c) in self.thread_bridge["cells"]

    def _can_stand(self, from_cell, to_cell):
        """玩家能不能从 `from_cell` 走到 `to_cell`。

        三条规则：
          1. 通道落脚格 → 放行（跨缝走界丝桥）。
          2. 目标格本身不可站 → 挡（坛外/没接回/撞墙）。
          3. **跨分离缝** → 挡：从分离板块走到它的邻居（或反向），且没走通道，就过不去。
             同板块内移动、以及「两块都没分离」的相邻板块之间，照常走。
        """
        fr, fc = from_cell
        tr, tc = to_cell
        if self.can_cross_bridge(tr, tc):
            return True
        if not self.board.can_stand(tr, tc):
            return False
        fa = self.board.board_of(fr, fc)
        ta = self.board.board_of(tr, tc)
        if fa is not None and ta is not None and self.board.is_seam(fa, ta):
            return False                                  # 跨分离缝：没有桥就过不去
        return True

    def spawn_purple(self):
        """紫怪从生成环上进场。第四幕才首次出现（2026-11-16 延后）。"""
        self.purples.append(PurpleOne(self.ring_spawn_pos()))
        if self.purple_spawned == 1:                 # 第一次来：给一句独白 + 一记低音
            self.say(story.A4_PURPLE)
            self.audio.play("purple")
        else:
            self.audio.play("purple")

    def spawn_green(self):
        """绿怪从生成环上进场。第二幕起低频出现（2026-11-16）。"""
        speed = GREEN_SPEED * self.rng.uniform(*RED_SPD_JITTER)
        self.greens.append(GreenOne(self.ring_spawn_pos(), speed))
        if self.green_spawned == 1:                  # 第一次来：给一句独白 + 一记低音
            self.say(story.A2_GREEN)
            self.audio.play("purple")
        else:
            self.audio.play("purple")

    def on_line_wiped(self, axis, idx, cleared):
        """紫怪清掉一整条：只出声，不再弹提示。

        心声**只在第一次**被清时说（`A4_M2`，作者 2026-11-12：每次都说会影响体验）。
        之后靠画面（整条变白）+ "wipe" 音效就够了，玩家自己看得见。
        """
        self.audio.play("wipe")
        if not self.wipe_warned:                     # 一生只一次：正式独白
            self.wipe_warned = True
            self.mumble(story.A4_M2)

    def on_core_damaged(self, cell):
        """红怪吃掉一格：如果那是某块定位图案的核心，那块板块就分离（第二幕起）。"""
        if self.act < 2 or cell is None:
            return
        name = core_board_of(cell)
        if name is not None:
            self._detach(name)

    def on_line_core_damaged(self, axis, idx):
        """紫怪清掉一整行/列：检查这条线有没有擦到某块核心，擦到就分离。"""
        if self.act < 2:
            return
        line = ((idx, c) for c in range(GRID_N)) if axis == "row" \
            else ((r, idx) for r in range(GRID_N))
        for cell in line:
            name = core_board_of(cell)
            if name is not None and self.board.state[cell[0]][cell[1]] != VALID:
                self._detach(name)
                break

    def _detach(self, name):
        """分离一块板块：推开一格 + 一声闷响 + 一句提示（不冻世界）。"""
        if name in self.board.detached:
            return
        self.board.detach_board(name)
        self.audio.play("dull")
        self.mumble(story.CORE_BROKEN)

    def update_core_reattach(self):
        """分离中的板块：9 格核心全补满 → 滑回来。"""
        if not self.board.detached:
            return
        for name in list(self.board.detached):
            core = finder_cores().get(name, ())
            if core and all(self.board.state[r][c] == VALID for (r, c) in core):
                self.board.reattach_board(name)
                self.audio.play("ui")
                self.mumble(story.CORE_FIXED)

    def ring_spawn_pos(self):
        """在 30×30 生成环上随机取一点（红怪和紫怪共用）。"""
        side = self.rng.randrange(4)
        t = self.rng.random() * SPAWN_PX
        x0, y0 = SPAWN_ORIGIN
        if side == 0:
            return (x0 + t, y0)
        if side == 1:
            return (x0 + SPAWN_PX, y0 + t)
        if side == 2:
            return (x0 + t, y0 + SPAWN_PX)
        return (x0, y0 + t)

    def spawn_monster(self):
        speed = RED_SPEED * self.rng.uniform(*RED_SPD_JITTER)
        self.monsters.append(Monster(self.ring_spawn_pos(), speed))

    # ---------- 清屏 ----------
    def enter_clear(self):
        self.scribe_cells = []                       # 写完了，他停手（剩下的交给清屏波）
        self.scribe_target = None
        self.mini_wave = (self.act == 1 and self.act1_wave < len(BOARD_ORDER))
        self.state = "CLEAR"
        self.clear_phase = "glow"
        self.clear_t = 0.0
        self.wave_r = 0.0
        self.glow_t = 0.0
        self.prompt_text = ""
        # 第一波时玩家本来就站在坛里，不用再叫他进去；
        # 整幕收尾时他多半也站在坛里（刚涂完最后一格）—— 那就别喊了，否则这句会一直挂到波扫完。
        if not self.mini_wave and not self.board.in_altar(*self.player.cell):
            self.show_hint(story.STEP_INTO_ALTAR, 999.0)
        for m in self.monsters:
            m.claim(self.claims)
            m.mode = "hunt"
            m.target = None
        # 2026-11-29 作者定：紫怪 / 绿怪 / 黄怪**不再当场凭空消失**，和红怪一样留在场上定住，
        # 等冲击波扫到再收（`clear_monsters_in_wave`）。之前这里直接 `.clear()`，
        # 第三幕结束时黄怪会「啪」地不见，而不是被圣坛的波清掉。
        self.claims.clear()

    def update_clear(self, dt):
        self.glow_t += dt
        # 「走进圣坛」只说给还没进来的人听：他一进来就把这句收掉（2026-11-14）
        if self.hint_text == story.STEP_INTO_ALTAR and self.board.in_altar(*self.player.cell):
            self.hint_text, self.hint_t = "", 0.0
        cx, cy = altar_center()
        # ⚠️ 2026-11-29 作者定：本幕任务完成的那一刻起，怪物**原地定住**，一格都不许再动。
        # 以前这里有一句「被光牵着往坛心漂」（`pos += 朝中心的速度*0.5*dt`），于是画面变成
        # 「码都写完了，它们还在从黑域上滑过去」—— 很反常。现在先冻结，再让清屏波按半径收走
        # （`clear_monsters_in_wave`）。

        if self.clear_phase == "glow":
            self.clear_t += dt
            # 圣坛先亮够 CLEAR_GLOW_TIME，再认玩家「站进来了」。
            # （玩家涂完最后一格时通常本来就站在坛内，不设这个下限的话发光一帧都不会出现）
            if self.clear_t >= CLEAR_GLOW_TIME and self.board.in_altar(*self.player.cell):
                self.clear_phase = "wave"
                self.clear_t = 0.0
                self.wave_r = 0.0
                self.audio.play("clear")                # 圣坛发动：渐强的咻 + 一记低鸣
        elif self.clear_phase == "wave":
            self.wave_r += CLEAR_WAVE_SPEED * dt
            self.clear_monsters_in_wave()
            if self.mini_wave:                       # 半场：扫到圣坛外沿就停（整屏要 3.7 秒，太干）
                far = MINI_WAVE_REACH
            else:
                far = max(math.hypot(x - cx, y - cy) for x in (0, WINDOW_W) for y in (0, WINDOW_H))
            if self.wave_r >= far:
                self.board.wipe_stains()                 # 顺手把全部脏格抹掉
                self.clear_phase = "hold"
                self.clear_t = 0.0
        elif self.clear_phase == "hold":
            self.clear_t += dt
            if self.clear_t >= CLEAR_WAVE_HOLD:          # 光散完停一下，再让道具浮出来
                if self.mini_wave:
                    self.start_next_board()              # 再合一块板子进来
                else:
                    self.enter_reward()

    def clear_monsters_in_wave(self):
        """冲击波按半径收怪：红怪 / 紫怪 / 绿怪 / 黄怪都算。

        2026-11-29 作者反馈：「完成第三幕之后场上的黄怪直接消失了，而不是被圣坛的冲击波清除的。」
        原因是 `enter_clear()` 里把紫/绿/黄三队直接 `.clear()` 了。现在四队都留在场上（已定住），
        波扫到谁才删谁 —— 黄怪被波收掉的那一刻玩家看得见。
        """
        cx, cy = altar_center()

        def outside(lst):
            return [m for m in lst
                    if math.hypot(m.pos.x - cx, m.pos.y - cy) > self.wave_r]

        keep = []
        for m in self.monsters:
            if math.hypot(m.pos.x - cx, m.pos.y - cy) <= self.wave_r:
                m.claim(self.claims)
            else:
                keep.append(m)
        self.monsters = keep
        self.purples = outside(self.purples)
        self.greens = outside(self.greens)
        self.yellows = outside(self.yellows)

    # ---------- 奖励 ----------
    def enter_reward(self):
        self.state = "REWARD"
        self.reward_phase = "wait"
        self.reward_t = 0.0
        self.spread_r = 0.0
        self.hint_t = 0.0
        self.items = []
        self.prompt_text = ""
        self.sword_practice = False          # 每次奖励独立：只有真的捡到剑的那一次才多留时间
        self.sword_tried = False
        self.sword_try_t = None

    def spawn_items(self):
        """道具浮出来：第一幕 BAG + MAP，第二幕 SWORD（第三幕之后还没定）。"""
        kinds = {1: ("bag", "map"), 2: ("sword",)}.get(self.act, ())
        cells = sorted(c for c in self.must if self.board.state[c[0]][c[1]] == 1)
        self.rng.shuffle(cells)
        self.items = [Item(kind, cell) for kind, cell in zip(kinds, cells[:len(kinds)])]

    def update_reward(self, dt):
        for it in self.items:
            it.t = min(1.0, it.t + dt / ITEM_RISE_TIME)

        if self.reward_phase == "wait":
            self.reward_t += dt
            if self.reward_t >= REWARD_DELAY:
                if self.act >= 3:
                    # 第三幕之后暂时不发道具：直接收尾
                    self.reward_phase = "spread"
                    self.reward_t = 0.0
                    self.spread_r = 0.0
                else:
                    self.spawn_items()
                    self.reward_phase = "items"
                    self.reward_t = 0.0
        elif self.reward_phase == "items":
            near = self.nearest_item()
            self.prompt_text = story.PROMPT_PICK if near is not None else ""
            if near is not None:
                self.show_teach_anim("pick")
            if not self.items:
                self.reward_phase = "wait2"
                self.reward_t = 0.0
                self.prompt_text = ""
        elif self.reward_phase == "wait2":
            self.reward_t += dt
            # 2026-11-30：捡到剑的那一次，多留一段「试剑」时间（最多 SWORD_TRY_SECONDS 秒）；
            # 挥过一次就提前回到正常节奏（但至少让他看完那一道弧：+SWORD_AFTER_TRY）。
            if self.sword_tried and self.sword_try_t is not None:
                need = max(REWARD_WAIT, self.sword_try_t + SWORD_AFTER_TRY)
            elif self.sword_practice:
                need = REWARD_WAIT + SWORD_TRY_SECONDS
                # 提示和 ITEM_SWORD 那句**同时出现**（一个在棋盘下方、一个在最底部，不打架）：
                # 让玩家一捡到就能试，而不是等 5 秒那句话读完才告诉他按哪个键。
                self.prompt_text = story.TRY_SWORD
            else:
                need = REWARD_WAIT
            if self.reward_t >= need:
                self.prompt_text = ""
                self.reward_phase = "spread"
                self.reward_t = 0.0
                self.spread_r = 0.0
        elif self.reward_phase == "spread":
            self.spread_r += (max(WINDOW_W, WINDOW_H) / SPREAD_TIME) * dt
            if self.spread_r >= math.hypot(WINDOW_W, WINDOW_H):
                self.state = "END"
                self.menu_t = 0.0
                self.show_banner(story.act_title(self.act), 999.0)

    def nearest_item(self):
        best, best_d = None, None
        for it in self.items:
            d = self.dist(self.player.pos, it.pos)
            if d <= ITEM_PICK_RANGE and (best_d is None or d < best_d):
                best, best_d = it, d
        return best

    def try_pick(self):
        it = self.nearest_item()
        if it is None:
            return
        it.picked = True
        self.items.remove(it)
        self.audio.play("pickup")
        if it.kind == "bag":
            self.has_bag = True
            self.show_hint(story.ITEM_BAG, 5.0)
        elif it.kind == "map":
            self.has_map = True                       # 纯收藏：不绑按键，只进物品栏
            self.show_hint(story.ITEM_MAP, 5.0)
        elif it.kind == "sword":
            self.has_sword = True
            self.sword_practice = True            # 接下来这段 wait2 多留几秒给他试剑
            self.sword_tried = False
            self.sword_try_t = None
            self.show_teach_anim("sword")
            self.show_hint(story.ITEM_SWORD, 5.0)

    # ---------- 绘制 ----------
    def present(self):
        if self.needs_scale:
            pygame.transform.smoothscale(self.canvas, self.window.get_size(), self.window)
        else:
            self.window.blit(self.canvas, (0, 0))

    def draw(self):
        if self.state == "TITLE":
            draw_title(self)
            self.present()
            return

        draw_world(self)
        if self.map_card:
            draw_map_card(self)                          # 第二圣坛开场：地图卡片压在世界上、HUD 之下
        draw_hud(self)
        if self.state == "DIALOG" and self.dlg_phase != "approach":
            # 走过去那半秒先不开框：否则会先看到一个空框，人才慢慢挪进来（2026-11-29）
            draw_dialog(self)
        if self.state == "DEAD":
            draw_dead(self)
        elif self.state == "END":
            draw_end(self)
        if self.state == "PAUSE":
            draw_pause(self)                 # 暂停菜单盖在最上层
        self.apply_shake()                 # 开场碎码那一下的屏幕抖动（0,0 时是空操作）
        self.present()

    def apply_shake(self):
        dx, dy = self.shake_off
        if dx == 0 and dy == 0:
            return
        self.shake_buf.blit(self.canvas, (0, 0))
        self.canvas.fill(C_BG)                 # 补边用世界底色（旧版是冷蓝，早就不对了）
        self.canvas.blit(self.shake_buf, (dx, dy))

