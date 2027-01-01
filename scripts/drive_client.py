#!/usr/bin/env python3
"""v7.6: three-variant x two-format (mrpack / CF zip) Actions matrix
for v7.6.13 (prologue marker 【v7.6.13 星渊修复版】 OCR phrases -- OCR
keys ONLY on v7.6.13 (【v7.6.13】/v7.6.13), never v7.6.12/v7.6.11/v7.6.10/v7.6.7/v7.6 or
older: v7.6.7 shares the 星渊修复版 suffix, so the bare suffix
proves nothing and is NOT a phrase; a v7.6.7 (or older) pack
cannot fake v7.6.13 quest-book evidence; 60 chapters ch00-ch59.
Format is recorded via --pack-format into summary.json pack_format
and gated in compute_verdict, so mrpack evidence cannot stand in
for a CF-zip cell (or vice versa); install itself is format-blind
here -- scripts/install_pack.py detects mrpack vs CF zip from zip
contents.
ch59 裂隙那一头 Boss chapter). NEW in v5.1: Boss VISUAL sequence
for starabyss:abyss_lord (registered in the v5.0 core, default
--boss-entity): summon shot run1-16-boss (phase-1 purple bossbar),
Health set to 350f -> phase 2 渊涌 announce + debut shield (10 s
starlight particle ring) shot run1-16b-boss-phase2, Health set to
140f -> phase 3 狂渊 (red bossbar, soul-fire embers after the
shield expires) shot run1-16c-boss-phase3, then kill boss+minions
and gone-marker. Phase evidence = announce lines in the client
log (boss_phase2/boss_phase3 checks) + human eyeball of bossbar/
shield particles/phase look; a non-abyss_lord --boss-entity has
no such announce lines, so the phase checks stay red by design.
Carries v5.0 Boss summon verification (summoned 6 blocks ahead
in creative QA world, present-marker, kill, gone-marker).
(2) Optional non-gating Iris shader probe (--shader-probe): Actions
standard runners have no GPU, Xvfb + Mesa llvmpipe software GL only,
so a Complementary shaderpack may compile yet run at slideshow fps
or fail; the probe only records log evidence + run1-18-shader.png
and NEVER gates the verdict nor represents player fps/looks.
Carries v4.9: (1) wait for the create-world
screen by OCR before touching variant settings -- v4.7.0 evidence
(v470-shots2) shows the create screen only appears ~20s after the
singleplayer click (datapack prep "正在准备生成世界" screen), so
the old fixed 5s clicks landed on the loading screen and the final
(400,685) click confirmed a DEFAULT world; skyblock/hardcore setup
would have OCR-failed on the loading screen while a wrong-settings
world generated anyway. (2) Watcher (守望者) verification: enable
Allow Commands on the create screen (Open-to-LAN cheats fallback if
the world auto-created / cheats stayed off), summon
starabyss:abyss_watcher in front of the player via chat command,
screenshot, right-click for dialogue, judge by log markers +
dialogue OCR (nameplate alone never passes).
Carries v4.6 line D: invalid-residual classification (air/byg/other, all
must be 0 -- v4.5.0 Normal client run had invalid air=1 from
structure-template ItemStacks and byg: tag missing-refs that the
old "invalid item" counter never saw), screenshot non-blank
inventory (250-byte blank shots after the v4.5 run1 crash must
fail, not pass as evidence), pack_sha256 must be recorded 64-hex,
variant-specific manual screenshot checklist, and --self-check
dry-run (no client launch). v4.6 added ch58 星渊群像 (59 chapters
in the v4.6.0 packs, verified in-pack); v4.7 chapter count is a
placeholder until the v4.7 packs exist.

Launch the client under Xvfb, create a world, press U, screenshot chapters.

Main-menu readiness is judged from the client LOG, never OCR: Actions run
reached the menu at "Game took 175s" but "Sound engine started" never
appeared (no audio device under Xvfb), so the old single-marker wait burned
the full 900s. Any of MENU_MARKERS counts. Menu/world-creation clicks use
fixed coordinates calibrated from v4.0.9 Codespace shots (1280x720,
guiScale 3), screenshotting before each click; OCR (tesseract chi_sim) is
kept only for locating chapter names in the quest book, where positions
scroll. Every stage screenshots immediately so a timeout keeps evidence.
Exit 0 only if world entered + quest book opened + variant_setup.ok;
else 1 with summary.json (which also carries a stricter verdict dict).

v4.5 line A (on v4.4.0 packs): quest-book OCR phrases expanded and U is
pressed ONCE (v4.4.0 Normal run: book visibly open in run1-08 screenshot
yet summary quest_book=false -- OCR missed, and blind re-presses toggle
the book shut); chapter-found OCR now also counts as quest-book evidence.
Chapter list adds ch56 四线深化 (title fixed in v4.4.0) + ch57 星渊终局.
Verdict requires the requested cold-start count, zero crash reports and
no FATAL log lines; summary records pack_sha256 when passed by workflow.
v4.4 line C hardening over the v4.3 line-D version: variant setup is
verified against the whole create screen (skyblock needs the 世界类型
label AND Skyblock value; hardcore needs 难度+困难 AND 生存, never 极限),
a failed setup ABORTS world creation instead of creating the wrong
world, a stuck (unchanging) screen fails early, OCR per-char fallback
only matches consecutive characters, and summary.json gains verdict{}
+ aggregated click_methods. Chapter list adds v4.3 ch53-55 (ch56 has
no chapter title in the pack, so it cannot be OCR-searched; check its
list entry visually in run1-09-chapters.png).
"""
import argparse, json, os, re, subprocess, sys, time, uuid

# Observed menu at ~175s on Actions; 360s = ~2x headroom, not 900s.
MENU_TIMEOUT = 360
# World gen + JEI on software rendering; observed ~150s click->login.
WORLD_TIMEOUT = 480
MENU_MARKERS = [r"Game took [\d.]+\s*s", r"Sound engine started"]
WORLD_MARKERS = [r"logged in with entity id", r"joined the game"]
# "logged in" fires while the client still shows the terrain-loading
# screen (observed: U-key shots all loading screen after a fixed 20s
# sleep on software rendering). No log line marks terrain done, so poll
# the screen: OCR for loading phrases until gone twice in a row, after a
# minimum extra wait. Timeout generous; chunks stream slowly under Xvfb.
TERRAIN_TIMEOUT = 600
TERRAIN_MIN_WAIT = 45
LOADING_PHRASES = ["加载地形", "正在加载", "生成区块", "Loading terrain",
                   "Generating chunks", "Loading world"]
# Prologue marker full text is 【v7.6.13 星渊修复版】 (v7.6.13
# staging packs' subtitle); OCR phrases also key on 【v7.6.13】 /
# v7.6.13 in case OCR drops brackets or part of the name. Do NOT
# add bare "星渊修复版" or generic "v7.6" back: v7.6.7's marker
# 【v7.6.7 星渊修复版】 shares the suffix, so either would let the
# old pack fake v7.6.13 quest-book evidence (unit test drives a
# v7.6.7-marker screen through open_quest_book, requires no
# confirmation). Same for v7.5/星渊玉衡版 or older.
# NOTE v4.7.0 run1-08 shows the book OPEN with the marker visible
# yet OCR missed every phrase (quest_book=false): OCR false must
# be judged by a human looking at run1-08/09, never auto-passed
# or auto-failed.
PROLOGUE_MARKER = "【v7.6.13 星渊修复版】"
QUESTBOOK_PHRASES = ["坠星序章", "序章", "任务书", "主线", "本章总览",
                     "本章", "个任务", "奖励", PROLOGUE_MARKER,
                     "【v7.6.13】", "v7.6.13"]
# 1280x720, guiScale 3, window at 0,0 under Xvfb (v4.0.9 shots, window
# interior offset removed): singleplayer centre (640,320) -- the old OCR
# fallback y=285 sat just above the button; create buttons centre (400,685).
# v4.7.0 title screenshot (v470-shots2 run1-02): 单人游戏 button
# spans y~276-319, so centre y=298; the old 320 sat on/below the
# bottom edge. OCR-locate the label first, this is only fallback.
COORD_SINGLEPLAYER = (640, 298)
# Calibrated from run #50/#51 create-screen screenshots (2026-12-24,
# 1280x720): the 1.21.1 create screen is TABBED （游戏/世界/更多 across
# the top), NOT the old vanilla layout with a 更多世界选项 button.
# 游戏 tab: 世界名称 field, then 游戏模式/难度/允许命令 full-width grey
# buttons centred x=640 at y=258/341/424; 创建新的世界 centre (370,680).
# Tabs: 游戏 centre ~(260,40), 世界 ~(640,40), 更多 ~(1010,40).
COORD_CREATE_WORLD = (370, 680)
COORD_GAME_TAB = (260, 40)
COORD_WORLD_TAB = (640, 40)
COORD_MORE_TAB = (1010, 40)
# --- v4.3 line D: variant world setup (skyblock / hardcore) ---
# Static audit (v430-work/test/AUDIT-v430-lineD.md): neither pack presets
# its world settings. Skyblock ships SkyblockBuilder+DefaultWorldType but
# NO config for either, so a default create makes normal terrain under
# skyblock quests. Hardcore ships profile="hardcore" (breakthrough fail /
# death XP loss in the core mod) but no difficulty preset: vanilla default
# is Survival + Normal difficulty. NOTE hardcore here is NOT vanilla
# hardcore mode: the quest book promises respawn weakness and beds, so
# game mode must stay Survival (生存) and only difficulty goes to Hard
# (困难). Clicking into 极限 (vanilla hardcore, permadeath->spectator)
# would break the pack's death design.
# Create-world button positions are NOT calibrated from screenshots for
# these sub-screens, so every step is OCR-first: locate the button label,
# click it, screenshot, OCR-verify the new state, and record failure in
# summary.json instead of silently creating the wrong world. Fixed
# fallbacks (1280x720 guiScale 3, vanilla layout estimate) are used only
# when OCR cannot find the label, and are flagged as fallback in summary.
# v7.6.13 packs: 60 chapters (ch00-ch59, same layout as v7.6.7;
# ch59 裂隙那一头 Boss chapter), 普通 410 Mod/5318 任务、空岛
# 365/5323、硬核 416/5318. If a future build adds a chapter,
# update EXPECTED_CHAPTER_COUNT + VARIANT_CHAPTERS and re-run
# tests BEFORE syncing (RUNBOOK-v760 §0).
EXPECTED_CHAPTER_COUNT = 60
_NEW_CHAPTERS = ["青木灵植", "血契献祭", "星铸锻造", "御龙血脉",
                 "守望者指引", "天赋星图", "星渊商店", "四线深化",
                 "星渊终局", "星渊群像", "裂隙那一头"]  # + ch59 Boss (v5.0.0)
VARIANT_CHAPTERS = {
    "normal": ["坠星序章", "玄幻修仙"] + _NEW_CHAPTERS + ["铁魔法", "机械动力"],
    "skyblock": ["坠星序章", "空岛生存", "空岛村民", "空岛远行"] + _NEW_CHAPTERS,
    "hardcore": ["坠星序章", "玄幻修仙"] + _NEW_CHAPTERS + ["铁魔法", "机械动力"],
}
SKY_WORLD_TYPE_PHRASES = ["Skyblock", "skyblock", "空岛"]
HARD_DIFFICULTY_PHRASES = ["困难", "Hard"]
SURVIVAL_PHRASES = ["生存", "Survival"]
VANILLA_HARDCORE_PHRASES = ["极限", "Hardcore"]
# 游戏-tab button centres calibrated from run #50/#51 screenshots
# (see COORD_CREATE_WORLD note); OCR-locate first, these are the
# fallback and are flagged as fallback in summary when used.
COORD_GAME_MODE = (640, 258)
COORD_DIFFICULTY = (640, 341)
COORD_ALLOW_COMMANDS = (640, 424)
# 世界-tab 世界类型 row is NOT yet screenshot-calibrated (no run has
# reached that tab: #51 clicked the old 更多世界选项 estimate (640,470),
# empty panorama below the buttons, and stayed on 游戏）. OCR-locate
# 世界类型 first; this fallback is a first-button-row guess and the
# cycle predicate + stuck detection fail closed if it misses.
COORD_WORLD_TYPE = (640, 258)
COORD_MORE_OPTIONS = COORD_WORLD_TAB  # legacy name; tabbed UI now
COORD_DONE = COORD_GAME_TAB
# Pause-menu / LAN-screen fallbacks (OCR first). COORD_OPEN_LAN
# calibrated from run #53 pause-menu screenshot (button x650-945,
# y403-448); the old (640,470) missed and LAN never opened.
COORD_OPEN_LAN = (797, 425)
# FTB Quests chapter-list expand arrow: white triangle at the left
# edge (run #53 run1-09, x~25,y~360); old click (90,360) landed
# inside the quest panel and the list never expanded.
COORD_CHAPTER_EXPAND = (25, 360)
# LAN screen calibrated from run67-68 normal-cf run1-13c2-lan-screen
# (1280x720): title 局域网世界, 允许命令：关 button right half
# ~(880,330), 创建局域网世界 ~(400,685). These are LAN-screen only;
# the create screen's 允许命令 button is COORD_ALLOW_COMMANDS
# (640,424) above -- do not conflate. Current zh translation is
# 允许命令/创建局域网世界; old 允许作弊/开始局域网世界 kept for
# other lang versions, English kept too.
COORD_ALLOW_CHEATS = (880, 330)
COORD_START_LAN = (400, 685)
LAN_ALLOW_PHRASES = ["允许命令", "允许作弊", "Allow Cheats",
                     "Allow Commands"]
LAN_START_PHRASES = ["创建局域网世界", "开始局域网世界",
                     "Start LAN World"]
LAN_SCREEN_PHRASES = ["局域网世界", "允许命令", "允许作弊",
                      "Allow Cheats", "Allow Commands"]
# Create screen appears only after datapack prep (~20s in v4.7.0
# evidence, longer on slow runners); poll OCR instead of fixed sleeps.
CREATE_SCREEN_TIMEOUT = 240
INTEGRATED_SERVER_MARKER = "Starting integrated minecraft server"
# --- v4.9: Watcher （守望者） verification ---
# Entity starabyss:abyss_watcher (v4.7.0 NPC: right-click cycles 8
# dialogue lines via sendSystemMessage -> chat + client log [CHAT]).
# Commands need cheats: Allow Commands ON at create time (primary),
# or Open to LAN -> Allow Cheats ON in-world (fallback, also the only
# path if the world auto-created with defaults). Without either,
# /summon is permission-denied and watcher checks stay red -- that
# is honest failure, not something to waive silently.
WATCHER_ENTITY = "starabyss:abyss_watcher"
# NoGravity+PersistenceRequired: run #55/#56 skyblock summoned him
# ^ ^ ^3 past the island edge and he fell into the void and died
# (log: AbyssWatcherEntity y=-455.40 掉出了这个世界) before the
# present check. QA summon only; dialogue/render unaffected.
WATCHER_SUMMON_CMD = ("execute at @s run summon "
                      "starabyss:abyss_watcher ^ ^ ^3 "
                      "{NoGravity:1b,NoAI:1b,PersistenceRequired:1b}")
WATCHER_PRESENT_CMD = ("execute if entity "
                       "@e[type=starabyss:abyss_watcher,distance=..8] "
                       "run say WATCHER_QA_PRESENT")
WATCHER_TP_CMD = ("tp @e[type=starabyss:abyss_watcher,limit=1,"
                  "sort=nearest] ^ ^ ^2")
# run65/66: watcher stood dead ahead in frame yet 5 right-clicks
# never talked -- shoulder-surfing third person offsets the
# crosshair from the look ray, and he wandered. Face him by
# command (feet = ray through the body) right before clicking.
WATCHER_FACE_CMD = ("tp @s ~ ~ ~ facing entity "
                    "@e[type=starabyss:abyss_watcher,limit=1,"
                    "sort=nearest] feet")
# run69 hardcore-mrpack: spawn in tall grass -- watcher occluded,
# right-clicks hit 矮草丛， no dialogue (content was fine). Clear
# plants in a feet-up box around the player before summoning (QA
# world only; ground/island below feet untouched). Boss summoned
# later in the same spot inherits the cleared area.
CREATIVE_FEEDBACK = ["已将自己的游戏模式设置为创造模式",
                     "Set own game mode to Creative"]
# run79/80: 3-box clear still left tall grass in the click ray in
# normal-mrpack (watcher tp'd ^ ^ ^2 into uncleared plants) and
# dialogue never fired. Widen to 5-box / 3-high and cover common
# flowers; verify_watcher re-clears right before dialogue too.
# run81/82 normal-cf: tester stood on a spruce canopy, watcher
# inside the leaves -- plant-only clear never opened the click ray,
# dialogue never fired. Also clear leaves/logs/snow in a taller
# box (QA world only; creative tester falls to ground, watcher is
# tp'd in front afterwards and faced by command each round).
WATCHER_CLEAR_CMDS = [
    f"fill ~-5 ~ ~-5 ~5 ~6 ~5 minecraft:air replace minecraft:{b}"
    for b in ("tall_grass", "short_grass", "fern", "large_fern",
              "dead_bush", "dandelion", "poppy", "azure_bluet",
              "oxeye_daisy", "cornflower", "sunflower", "lilac",
              "rose_bush", "peony", "sweet_berry_bush",
              "sugar_cane", "bamboo", "wheat", "carrots",
              "potatoes", "beetroots", "snow",
              "oak_leaves", "spruce_leaves", "birch_leaves",
              "jungle_leaves", "acacia_leaves", "dark_oak_leaves",
              "mangrove_leaves", "cherry_leaves", "pale_oak_leaves",
              "azalea_leaves", "flowering_azalea_leaves",
              "oak_log", "spruce_log", "birch_log", "jungle_log",
              "acacia_log", "dark_oak_log", "mangrove_log",
              "cherry_log", "pale_oak_log")]
# Dialogue OCR phrases: distinctive snippets of the 8 lines (zh).
# "守望者" alone is NOT here: the nameplate shows it without any
# dialogue happening, so it must never pass the dialogue check.
WATCHER_DIALOGUE_PHRASES = ["你来了", "裂隙边上", "别急着赶路",
                            "任务书翻到", "芷蘅守田", "灵石别攒",
                            "我守的从来不是", "四条路不必",
                            "放在你家门口", "星渊之心面前"]
# run67-68: watcher summoned/NoAI/tp ^ ^ ^2/facing feet, yet 5
# right-clicks never talked in five cells -- screenshot shows
# over-shoulder third person, crosshair right of the Watcher, so
# the interact ray misses. Dialogue therefore cycles perspective
# with F5: press twice first (over-shoulder -> front third person
# -> first person), face + 2 clicks; then +1 press (back to
# over-shoulder) face + 2; then +1 (front) face + 2. Bounded,
# covers all three starting perspectives. Pure plan, unit-tested.
WATCHER_PERSPECTIVE_PLAN = [(2, 2), (1, 2), (1, 2)]
def watcher_perspective_plan():
    """[(f5_presses, right_clicks), ...] dialogue rounds."""
    return list(WATCHER_PERSPECTIVE_PLAN)
PERMISSION_DENIED_PHRASES = ["没有权限", "没有使用该命令的权限",
                             "Unknown or incomplete command",
                             "未知或不完整的命令"]
# --- v5.1: Boss summon + three-phase visual verification ---
# starabyss:abyss_lord is registered in the v5.0 core (boss line A
# report: 700 HP base, purple ServerBossEvent bar, phase 2 渊涌
# 33-66% with debut 10 s shield + starlight particle ring, phase 3
# 狂渊 <33% red bar + soul-fire embers; phase is derived from the
# health fraction every tick in AbyssLordEntity.updatePhase, so
# setting Health via /data modify triggers the real transition,
# announce line, shield and bar rename -- no damage-cap/shield
# arithmetic needed). Absolute Health values are fraction-safe
# across the three variant multipliers (skyblock 0.85x=595 HP,
# normal 1.0x=700, hardcore 1.3x=910): 350f = 59%/50%/38% (all
# phase 2), 140f = 24%/20%/15% (all phase 3). If a future build
# changes the [boss] multipliers outside ~0.75-1.5x, recheck.
# Empty --boss-entity = not configured: verify_boss records
# configured=False, takes no shots, boss checks stay red (honest
# deferral, never a silent pass). prepare_matrix rejects TODO/
# malformed ids up front.
BOSS_ENTITY_DEFAULT = "starabyss:abyss_lord"
BOSS_PHASE2_HEALTH = 350
BOSS_PHASE3_HEALTH = 140
# Announce-line snippets (zh + en lang) proving the phase really
# transitioned; bossbar rename 渊涌/狂渊 rides the same lines.
BOSS_PHASE2_PHRASES = ["渊水，要涨了", "星渊护体",
                       "deep waters rise", "deep shields me"]
BOSS_PHASE3_PHRASES = ["狂渊——把这一切都吞回去",
                       "Mad Deep — swallow it all back"]
BOSS_ENTITY_RE = re.compile(r"^[a-z0-9_.-]+:[a-z0-9_/.-]+$")
def boss_commands(entity):
    """Pure helper (unit-tested): summon/present/phase/kill/gone cmds.
    Summon 6 blocks ahead (^ ^ ^6) so a hostile Boss is in frame but
    not on top of the camera; present radius 16 covers wander/charge
    during the screenshot wait. Phase steps set Health (see above)
    on the nearest Boss; the BOSS_QA_PHASE*_SET say-markers only prove
    the Boss was still alive after the set -- the phase itself is
    proven by the announce line (classify_boss). Kill also clears
    phase-2+ minions (wither skeleton / husk) so the cleanup shot is
    really empty; kill + gone-marker leave the QA world clean for
    cold starts 2/3 menu evidence."""
    sel = f"@e[type={entity},distance=..32,limit=1,sort=nearest]"
    return {
        # NoGravity: skyblock ^ ^ ^6 is past the island edge; the
        # Watcher fell into the void in #55/#56, Boss would too.
        "summon": (f"execute at @s run summon {entity} ^ ^ ^6 "
                   "{NoGravity:1b,PersistenceRequired:1b}"),
        "present": ("execute if entity "
                    f"@e[type={entity},distance=..16] "
                    "run say BOSS_QA_PRESENT"),
        "phase2_health": (f"data modify entity {sel} Health "
                          f"set value {BOSS_PHASE2_HEALTH}.0f"),
        "phase2_marker": ("execute if entity "
                          f"@e[type={entity},distance=..32] "
                          "run say BOSS_QA_PHASE2_SET"),
        "phase3_health": (f"data modify entity {sel} Health "
                          f"set value {BOSS_PHASE3_HEALTH}.0f"),
        "phase3_marker": ("execute if entity "
                          f"@e[type={entity},distance=..32] "
                          "run say BOSS_QA_PHASE3_SET"),
        "kill": f"kill @e[type={entity},distance=..32]",
        "kill_minions": ("kill @e[type=minecraft:wither_skeleton,"
                         "distance=..32]"),
        "kill_minions2": "kill @e[type=minecraft:husk,distance=..32]",
        "gone": ("execute unless entity "
                 f"@e[type={entity},distance=..32] "
                 "run say BOSS_QA_GONE"),
    }
def boss_entity_valid(entity):
    return bool(entity) and "TODO" not in entity \
        and bool(BOSS_ENTITY_RE.match(entity))
# --- v5.0: optional Iris shader probe (NON-GATING) ---
# Actions ubuntu-24.04 standard runner: no GPU. The client runs
# under Xvfb with LIBGL_ALWAYS_SOFTWARE=1 (see launch()), i.e. Mesa
# llvmpipe CPU rasterisation. llvmpipe advertises modern GL, so Iris
# + Complementary Reimagined may well compile, but at 1280x720 with
# ~410 mods the frame time is CPU-bound: expect slideshow fps,
# multi-minute shader compile / chunk reload, possible black or
# half-compiled frames, and OOM risk on top of the 8G heap. Unbound
# is heavier still -- do not probe with it. Conclusion: a shader
# screenshot from Actions can at best prove "Iris loads the pack and
# renders something", never player fps or final looks; therefore it
# is an opt-in probe (workflow shader_probe=on, Reimagined only,
# pre-launch iris.properties) and is excluded from verdict checks.
SHADER_PROBE_PACK_HINT = "ComplementaryReimagined"
def iris_properties_text(shaderpack_filename):
    """Pure helper (unit-tested): config/iris.properties content the
    workflow writes BEFORE launch when shader_probe=on. Enabling via
    GUI mid-session (Options > Video > Shader Packs) is too fragile
    under software GL to automate honestly."""
    return ("enableShaders=true\n"
            f"shaderPack={shaderpack_filename}\n")
def classify_shader_log(logs):
    """Pure helper (unit-tested): shader-probe evidence from log.
    Loaded = Iris mentions the shaderpack / shaders enabled without
    a compile failure; errors kept as excerpts. Absence of both =
    probe inconclusive, not a pack failure (software GL)."""
    lines = logs.splitlines()
    loaded = [l for l in lines if "iris" in l.lower() and
              ("shaderpack" in l.lower() or "shaders" in l.lower())]
    errors = [l for l in lines if ("shader" in l.lower() or
              "iris" in l.lower()) and any(
                  w in l.lower() for w in
                  ("error", "failed", "exception", "could not"))]
    return {"shader_log_lines": len(loaded),
            "shader_error_lines": len(errors),
            "shader_error_excerpts": [l.strip()[:300]
                                      for l in errors[:6]]}

def text_has(text, phrases):
    return bool(text) and any(p in text for p in phrases)

def classify_create_screen(text):
    """Pure helper (unit-tested): what state does OCR text show?"""
    return {
        "skyblock_world_type": text_has(text, SKY_WORLD_TYPE_PHRASES),
        "hard_difficulty": text_has(text, HARD_DIFFICULTY_PHRASES),
        "survival_mode": text_has(text, SURVIVAL_PHRASES),
        "vanilla_hardcore_mode": text_has(text, VANILLA_HARDCORE_PHRASES),
        "more_options_visible": text_has(text, ["更多世界选项", "More World Options"]),
        "world_type_visible": text_has(text, ["世界类型", "World Type"]),
        "difficulty_visible": text_has(text, ["难度", "Difficulty"]),
        "game_mode_visible": text_has(text, ["游戏模式", "Game Mode"]),
    }

def _norm(text):
    return re.sub(r"\s+", "", text or "")

def variant_target_reached(variant, text):
    """Pure predicate (unit-tested): is the create screen in the exact
    state this variant needs? v4.9 tightened to label:value regexes
    on whitespace-stripped OCR, so a stray 空岛/困难/Skyblock word
    elsewhere on screen (quest hint, tooltip) cannot fake success --
    the value must sit right after its label. 极限 anywhere vetoes
    hardcore (vanilla hardcore breaks the pack death design)."""
    t = _norm(text)
    if variant == "skyblock":
        return bool(re.search(r"世界类[型形][：:](Skyblock|空岛)", t, re.I)
                    or re.search(r"类型[：:]Skyblock", t, re.I)
                    or re.search(r"WorldType[:：]Skyblock", t, re.I))
    if variant == "hardcore":
        return bool(re.search(r"难度[:：]困难", t)
                    and re.search(r"游戏模式[:：]生存", t)
                    and "极限" not in t)
    return variant == "normal"

def cheats_on_reached(text):
    """Pure predicate: Allow Commands toggle shows ON. Value must
    follow the label (开 elsewhere on screen proves nothing)."""
    t = _norm(text)
    # 允 is OCR-misread as 多/介/人 on the grey button (run #50/#51
    # tuning); the value must still sit right after 命令. 天 is NOT
    # accepted as 开: run67-68 normal-cf screenshot proves 关 is
    # also OCR-misread as 天 (允许命令：天 while actually OFF), and
    # accepting it skipped the toggle, so every command was
    # permission-denied. Only a literal 开/ON counts. If a real 开
    # is misread as 天, cycle_until clicks it off, re-reads 关/天,
    # clicks again (max_cycles=2 = back to ON) and still reports
    # not-reached -- fail closed, never a false success; the LAN
    # fallback then gets its chance. A false ON is far worse.
    return bool(re.search(r"[允多介人]许命令[:：]开", t)
                or re.search(r"AllowCommands[:：]ON", t, re.I))

# run59-64: the tester's hotbar had a book selected （论玫瑰金）;
# right-clicking the Watcher opened the book GUI instead of
# dialogue, and every later Boss command was typed into the book
# (run1-13-watcher/run1-16-boss shots are the book screen in the
# affected cells). Dialogue prep therefore clears the main hand
# by command, and any GUI that would swallow chat commands is
# Esc-closed only when OCR actually sees it (blind Esc in-world
# opens the pause menu and swallows commands just the same).
CLEAR_MAINHAND_CMD = ("item replace entity @s weapon.mainhand "
                      "with minecraft:air")
def is_book_gui(text):
    """Pure predicate: a written-book GUI is open. 完成 (Done
    button) AND 页 (page indicator) together, or the book title;
    a lone 完成 (quest-book/other screens) is not enough."""
    t = _norm(text)
    return "论玫瑰金" in t or ("完成" in t and "页" in t) \
        or ("Done" in (text or "") and "Page" in (text or ""))
def is_blocking_gui(text):
    """Pure predicate: book GUI or pause menu -- either swallows
    chat commands typed after it. Death screen is NOT here
    (respawn_if_dead owns it; Esc does nothing useful there)."""
    t = _norm(text)
    return is_book_gui(text) or "游戏菜单" in t \
        or ("对局域网开放" in t and "回到游戏" in t) \
        or ("局域网世界" in t and "允许命令" in t) \
        or "GameMenu" in t or "BacktoGame" in t

def lan_cheats_on_reached(text):
    """Pure predicate: Open-to-LAN screen 允许命令 (current zh;
    old 允许作弊) shows ON. Same 天 rule as cheats_on_reached:
    only literal 开/ON, never the ambiguous 天 misread."""
    t = _norm(text)
    return bool(re.search(r"允许(?:作弊|命令)[:：]开", t)
                or re.search(r"Allow(?:Cheats|Commands)[:：]ON",
                             t, re.I))

def final_screen_ok(variant, text):
    """Pure predicate (unit-tested): confirm-screen re-verification
    right before clicking 创建新的世界. Hardcore must still show
    难度：困难+游戏模式：生存 on the 游戏 tab. Skyblock's 世界类型 lives
    on the 世界 tab, so the 游戏-tab confirm screen cannot re-show it:
    setup_variant_world already OCR-verified 世界类型：Skyblock there and
    the return to 游戏； here we only require still being on the create
    screen (not title/world-list/loading). Normal likewise. A title
    or world-list screen fails for every variant."""
    if variant == "hardcore":
        return variant_target_reached("hardcore", text)
    if classify_screen(text) == "create":
        return True
    t = _norm(text)
    if any(p in t for p in ("世界名称", "游戏模式", "难度",
                            "WorldName", "GameMode", "Difficulty")):
        return True
    # Run #55 normal: screen was visually correct （生存/普通/允许命令：开）
    # but the hover tooltip over 允许命令 garbled OCR so none of the
    # labels above survived; what did survive was the default world
    # name + 允许命令 fragments. That combo only occurs on the create
    # screen (world list has 创建新的世界 but no 允许命令； title has
    # neither), so it re-confirms create-screen without weakening
    # the title/world-list rejection.
    return ("新的世界" in t and "允许" in t) or \
        ("创建新的世界" in t and "允许命令" in t)

def is_death_screen(text):
    """Pure predicate: death screen （你死了！/重生/标题屏幕）.
    Run #55 hardcore: tester was shot by a skeleton at spawn before
    the chapter collect; every later shot was the death screen and
    watcher/boss commands were typed into it."""
    t = _norm(text)
    return "你死了" in t or ("重生" in t and "标题屏幕" in t) \
        or "You died" in (text or "")

def is_map_screen(text):
    """Pure predicate: Xaero world-map/waypoint screen (Routes
    dropdown + Zoom readout), NOT the quest book. Run #75/#76
    (v7.6.13 six cells): quest_book=false in all six, screenshots
    show this screen -- the old open_quest_book CLICKED screen
    centre (640,360) to hover a tooltip after an OCR miss, and
    that click landed on a quest node / map entry, leaving the
    map screen up for every later chapter shot. Routes+Zoom
    together cannot be the quest book (no Zoom readout there).
    Run #85/#86 (2026-12-26): normal both formats + hardcore
    mrpack trapped on this screen for ~1h -- tesseract reads
    the pixel-font "Zoom: 2.0x" readout but garbles "Routes",
    so requiring both never fired, close_map_screen never
    Escaped, protect_tester typed 12 gamemode commands into
    the map, quest_book 'u' likewise, hardcore tester died
    repeatedly and the job hit the 120-min timeout. The Zoom
    readout alone is map-only (quest book / HUD / create
    screen have no "Zoom" text), so it suffices."""
    t = text or ""
    return "Zoom" in t

def classify_screen(text):
    """Pure helper (unit-tested): which screen does OCR text show?
    Order matters: create screen also contains 创建新的世界 (its
    confirm button), world list contains it too -- 游戏模式/难度/
    更多世界选项 labels are create-only, 选择世界 is list-only.
    正在准备生成世界 is ambiguous (datapack prep before the create
    screen AND true world generation): callers must cross-check the
    integrated-server log line before calling it 'generating'."""
    t = _norm(text)
    if not t:
        return "unknown"
    # English labels too: run #47 (2026-12-24) all three mrpack
    # cells stuck "unknown" here; if the zh_cn defaultoptions preset
    # does not apply on a fresh instance the screen is English and
    # Chinese-only phrases never match.
    if ("游戏模式" in t and "难度" in t) or "更多世界选项" in t \
            or "世界名称" in t \
            or ("GameMode" in t and "Difficulty" in t) \
            or "MoreWorldOptions" in t or "WorldName" in t:
        return "create"
    if "选择世界" in t or "SelectWorld" in t:
        return "world_list"
    if ("单人游戏" in t and "多人游戏" in t) \
            or ("Singleplayer" in t and "Multiplayer" in t):
        return "title"
    if any(p in t for p in ["正在准备生成世界", "生成区块",
                            "加载地形", "正在加载",
                            "Preparingforworldcreation",
                            "Loadingterrain", "Generatingchunks"]):
        return "loading"
    return "unknown"

def ocr_preprocess_cmds(png):
    """ImageMagick variants for tesseract (pure, unit-tested).
    Returns [(cmd, out_path, scale, psm, offset_x, offset_y), ...];
    scale/offset map OCR coords back to screenshot coords, psm is
    the tesseract --psm for that variant (None = default).

    Run #47/#50/#51 evidence: white Chinese text on grey buttons
    over a blurred panorama is unread by raw/gray/inverted OCR
    (create screen reached, OCR garbage, five cells stuck unknown).
    Local tuning on the real #50/#51 screenshots (2026-12-24):
    threshold-55% + negate isolates the white glyphs; full-frame
    2x psm11 reads 游戏模式：生存/难度：普通 in all six cells, and a
    centre-column crop (the button column x325-955) at 2x/3x psm6
    reads 允许命令：关 etc. in most. Variants are concatenated by
    ocr_text, so each only has to catch part of the screen."""
    base = png[:-4] if png.endswith(".png") else png
    out = []
    for suffix, extra in (("-ocr-gray", []), ("-ocr-inv", ["-negate"])):
        dst = base + suffix + ".png"
        out.append((["convert", png, "-resize", "200%",
                     "-colorspace", "Gray"] + extra + [dst],
                    dst, 2, None, 0, 0))
    dst = base + "-ocr-thr.png"
    out.append((["convert", png, "-resize", "200%", "-colorspace",
                 "Gray", "-threshold", "55%", "-negate", dst],
                dst, 2, 11, 0, 0))
    for suffix, pct, scale in (("-ocr-col", "200%", 2),
                               ("-ocr-col3", "300%", 3)):
        dst = base + suffix + ".png"
        out.append((["convert", png, "-crop", "630x380+325+80",
                     "+repage", "-resize", pct, "-colorspace",
                     "Gray", "-threshold", "55%", "-negate", dst],
                    dst, scale, 6, 325, 80))
    return out

def parse_chapter_titles(snbt_texts):
    """Chapter titles from FTB Quests chapter .snbt texts (pure,
    unit-tested). Pack-shipped files indent the top-level title by
    one tab (quest titles deeper). run65/66: the installed
    instance held all 60 chapter files yet parsed 0 titles, so
    FTB Quests re-saves chapters in a shape the tab rule misses
    (compact / re-indented). Fallbacks, in order: least-indented
    title line(s) (last wins, chapter title serialises after the
    quests); a single-line/compact file's last title field, only
    when the file carries a chapter filename field. A file with
    no title contributes nothing (count check catches it).
    Colour codes (&6 etc.) are stripped."""
    titles = []
    for text in snbt_texts:
        lined = [(len(m.group(1).expandtabs(4)), m.group(2))
                 for m in re.finditer(
                     r'^([ \t]*)title:\s*"([^"]*)"', text, re.M)]
        if lined:
            shallow = min(i for i, _ in lined)
            cand = [t for i, t in lined if i == shallow]
            titles.append(re.sub(r"&[0-9a-fk-or]", "",
                                 cand[-1]).strip())
            continue
        if re.search(r'filename:\s*"ch\d+"', text):
            flat = re.findall(r'title:\s*"([^"]*)"', text)
            if flat:
                titles.append(re.sub(r"&[0-9a-fk-or]", "",
                                     flat[-1]).strip())
    return titles

def parse_lang_chapter_titles(snbt_texts):
    """Chapter titles from FTB Quests lang .snbt texts (pure,
    unit-tested). FTB Quests 2101.1.41 externalises ALL text to
    config/ftbquests/quests/lang/en_us.snbt (fallback_locale
    defaults to en_us, so even the Chinese text is filed there)
    and re-saved chapter files carry no title field at all --
    run67-68: 60 chapter files, 0 titles parsed, six cells red.
    Lang keys: chapter.<HEXID>.title: "坠星序章" (key quoted or
    not), quest.<HEXID>.title / chapter.<HEXID>.chapter_subtitle
    alongside. ONLY chapter.*.title counts; a quest title must
    never inflate the chapter count (known-bad unit test).
    Colour codes (&6 etc.) stripped, empties dropped."""
    titles = []
    for text in snbt_texts:
        for m in re.finditer(
                r'"?chapter\.[0-9A-Fa-f]+\.title"?\s*:\s*"([^"]*)"',
                text):
            t = re.sub(r"&[0-9a-fk-or]", "", m.group(1)).strip()
            if t:
                titles.append(t)
    return titles

def read_chapter_config(work, expected):
    """Existence proof from the installed instance: parse every
    ftbquests/quests/chapters/*.snbt title under instance/ and
    check the expected variant chapters are present (substring:
    titles may carry suffixes like 空岛生存：筛矿与安家）. Recursive
    because FTB Quests materialises chapters under the world save
    (saves/<world>/ftbquests/...) as well as config/ -- run59-64
    all six cells read count=0 from config/ alone while the pack
    ships 60 chapter files. Titles deduped (config+save copies of
    one chapter count once). File count + path samples recorded
    for diagnosis; missing dir/files = count 0, everything
    missing (fail closed, never a pass).
    run67-68: FTB Quests 2101.1.41 re-saves chapters WITHOUT title
    fields and externalises text to quests/lang/*.snbt, so chapter
    titles are the union of chapters/*.snbt titles and lang
    chapter.*.title values (see parse_lang_chapter_titles). No
    lang file and no chapter titles still = count 0, fail closed."""
    import glob as _glob
    inst = os.path.join(work, "instance")
    paths = sorted(_glob.glob(os.path.join(
        inst, "**", "ftbquests", "quests", "chapters", "*.snbt"),
        recursive=True))
    lang_paths = sorted(_glob.glob(os.path.join(
        inst, "**", "ftbquests", "quests", "lang", "*.snbt"),
        recursive=True))
    def _read_all(ps):
        out = []
        for p in ps:
            try:
                with open(p, errors="ignore") as f:
                    out.append(f.read())
            except OSError:
                pass
        return out
    texts = _read_all(paths)
    lang_texts = _read_all(lang_paths)
    titles, seen = [], set()
    for t in (parse_chapter_titles(texts)
              + parse_lang_chapter_titles(lang_texts)):
        if t not in seen:
            seen.add(t); titles.append(t)
    missing = [n for n in expected
               if not any(n in t for t in titles)]
    return {"chapters_config_count": len(titles),
            "chapters_config_titles": titles,
            "chapters_config_missing": missing,
            "chapters_config_files": len(paths),
            "chapters_config_file_samples":
                [os.path.relpath(p, inst) for p in paths[:5]],
            # run65/66 parsed 0/60 with no format evidence in the
            # artifact; keep head+tail of one installed file so a
            # future 0 is diagnosable without another hour run.
            "chapters_config_sample_head":
                texts[0][:300] if texts else "",
            "chapters_config_sample_tail":
                texts[0][-300:] if texts else "",
            # run67-68 lang externalisation: file count + head of
            # the first lang file, so a future count=0 shows
            # whether lang existed and what shape it had.
            "chapters_lang_files": len(lang_paths),
            "chapters_lang_sample_head":
                lang_texts[0][:500] if lang_texts else ""}

def say_marker_pattern(marker):
    """Regex (re.M) for a REAL say-output marker line:
    "[CHAT] [Tester] MARKER" / "[CHAT] MARKER" at line end.
    run59-64 normal-mrpack (cheats off): the command-error echo
    "[CHAT] execute if entity ... run say WATCHER_QA_PRESENT
    <--[此处]" contains the marker string and faked present in
    both classify_* and the wait_log_any present check (which
    also suppressed the LAN-cheats fallback). The echo shape --
    marker preceded by "run say", followed by <--[ -- never
    matches this pattern."""
    return r"\]\s*(?:\[[^\]]+\]\s*)?" + re.escape(marker) + r"\s*$"
def _is_say_marker_line(line, marker):
    """Pure predicate: line is genuine say output of marker, not
    a command echo/error line quoting it."""
    if marker not in line:
        return False
    if "<--[" in line or "未知或不完整的命令" in line \
            or "Unknown or incomplete command" in line:
        return False
    if "execute" in line and ("run say " + marker) in line:
        return False
    return bool(re.search(say_marker_pattern(marker), line))
def _marker_lines(lines, marker):
    return [l for l in lines if _is_say_marker_line(l, marker)]

def classify_watcher(logs):
    """Pure helper (unit-tested): Watcher evidence from client log.
    Summoned = execute-marker say line or summon feedback naming the
    entity; dialogue = a [CHAT]/system line carrying 守望者： plus a
    distinctive dialogue snippet. Permission-denied lines are kept
    as excerpts so a cheats-off failure is diagnosable, not silent."""
    lines = logs.splitlines()
    present = _marker_lines(lines, "WATCHER_QA_PRESENT")
    feedback = [l for l in lines
                if ("Summoned new" in l or "已召唤" in l
                    or "召唤了新的" in l)
                and ("守望者" in l or "abyss_watcher" in l
                     or "Watcher" in l)]
    dialogue = [l for l in lines if "守望者" in l
                and any(p in l for p in WATCHER_DIALOGUE_PHRASES)]
    denied = [l for l in lines
              if any(p in l for p in PERMISSION_DENIED_PHRASES)]
    return {"watcher_present_marker_log": bool(present),
            "watcher_summon_feedback_log": bool(feedback),
            "watcher_dialogue_log_lines": len(dialogue),
            "watcher_dialogue_excerpts":
                [l.strip()[:300] for l in dialogue[:4]],
            "watcher_permission_denied_lines": len(denied),
            "watcher_permission_excerpts":
                [l.strip()[:300] for l in denied[:4]]}


def classify_boss(logs, entity=""):
    """Pure helper (unit-tested): Boss evidence from client log.
    Summoned = BOSS_QA_PRESENT marker or summon feedback naming the
    entity id; phase2/phase3 = the abyss_lord announce lines (the
    same transition that renames the bossbar 渊涌/狂渊 and raises the
    debut shield); cleaned = BOSS_QA_GONE marker after the kill.
    A marker from a previous run cannot leak in: logs are per-run
    files read after all cold starts."""
    lines = logs.splitlines()
    present = _marker_lines(lines, "BOSS_QA_PRESENT")
    gone = _marker_lines(lines, "BOSS_QA_GONE")
    feedback = [l for l in lines
                if ("Summoned new" in l or "已召唤" in l)
                and entity and entity.split(":")[-1] in l]
    denied = [l for l in lines
              if any(p in l for p in PERMISSION_DENIED_PHRASES)]
    phase2 = [l for l in lines
              if any(p in l for p in BOSS_PHASE2_PHRASES)]
    phase3 = [l for l in lines
              if any(p in l for p in BOSS_PHASE3_PHRASES)]
    return {"boss_present_marker_log": bool(present),
            "boss_gone_marker_log": bool(gone),
            "boss_phase2_log": bool(phase2),
            "boss_phase3_log": bool(phase3),
            "boss_phase_excerpts":
                [l.strip()[:300] for l in (phase2 + phase3)[:4]],
            "boss_summon_feedback_log": bool(feedback),
            "boss_permission_denied_lines": len(denied),
            "boss_permission_excerpts":
                [l.strip()[:300] for l in denied[:4]]}

def classify_invalid(logs):
    """Pure helper (unit-tested): split invalid residuals by kind.

    v4.5.0 Normal client evidence: 1x "Tried to load invalid item:
    'Item must not be minecraft:air'" (structure-template ItemStacks;
    air-fix cleaned 439 stacks Normal/Hardcore, 187 Skyblock, but 3
    jars were not in cache so residual is possible) plus byg: tag
    missing-refs (idas:has_structure/byg_* -> byg:redwood_thicket /
    byg:tropical_rainforest; Oh The Biomes You'll Go is not in the
    pack) which contain no "invalid item" wording and were invisible
    to the old counter. All counts must be 0 for a clean pass.
    """
    lines = logs.splitlines()
    air = [l for l in lines if "invalid item" in l.lower()
           and "minecraft:air" in l]
    other = [l for l in lines if "invalid item" in l.lower()
             and "minecraft:air" not in l]
    # Real log shape (v4.5): header "Couldn't load tag
    # idas:has_structure/byg_redwood_biomes as it is missing following
    # references:" then detail "\tbyg:redwood_thicket (from mod/idas)".
    byg = [l for l in lines if "byg" in l.lower()
           and ("missing" in l.lower()
                or "couldn't load tag" in l.lower()
                or "could not load tag" in l.lower())]
    byg_refs = sorted(set(re.findall(r"\bbyg:[a-z_]+", logs)))
    return {"invalid_item_lines": len(air) + len(other),
            "invalid_air_lines": len(air),
            "invalid_other_lines": len(other),
            "byg_missing_ref_lines": len(byg),
            "byg_refs": byg_refs,
            "invalid_excerpts": [l.strip()[:300] for l in (air + other)[:10]],
            "byg_excerpts": [l.strip()[:300] for l in byg[:10]]}

# Key screenshots that must exist and be non-blank. v4.5 run produced
# 250-byte blank PNGs (run1-10-list-6..8, run1-12-final) after the
# run1 crash; a blank key shot is missing evidence, not a pass.
KEY_SHOTS = ["run1-01-title", "run1-07-in-world", "run1-08-questbook-u",
             "run1-09-chapters", "run1-13-watcher",
             "run1-14-watcher-dialogue", "run1-16-boss",
             "run1-16b-boss-phase2", "run1-16c-boss-phase3"]
BLANK_SHOT_MAX_BYTES = 5120

def screenshot_inventory(shots_dir, cold_starts=3):
    """Inventory key shots (unit-tested on a tmp dir)."""
    inv = {}
    names = KEY_SHOTS + [f"run{r}-01-title"
                         for r in range(2, cold_starts + 1)]
    for name in names:
        p = os.path.join(shots_dir, name + ".png")
        size = os.path.getsize(p) if os.path.exists(p) else None
        inv[name] = {"size": size,
                     "blank_suspect": size is None
                     or size <= BLANK_SHOT_MAX_BYTES}
    return inv

def compute_verdict(summary):
    """Pure stricter判定 for summary.json. pass = every automated check;
    manual_review lists what a human must still eyeball (fallback clicks,
    OCR-missed chapters, ch56 untitled entry). Exit code stays the looser
    world+quest+setup gate so an OCR chapter miss does not discard an
    otherwise valid run, but verdict.pass=false must not be reported as
    a clean pass without the manual checks."""
    setup = summary.get("variant_setup") or {}
    methods = setup.get("click_methods") or []
    checks = {
        "variant_setup_ok": bool(setup.get("ok")),
        "no_fallback_clicks": "fallback" not in methods,
        "world_entered": bool(summary.get("world_entered")),
        "terrain_loaded": bool(summary.get("terrain_loaded")),
        "quest_book": bool(summary.get("quest_book")),
        "invalid_item_lines_zero": summary.get("invalid_item_lines") == 0,
        "invalid_air_lines_zero": summary.get("invalid_air_lines") == 0,
        "byg_missing_ref_lines_zero":
            summary.get("byg_missing_ref_lines") == 0,
        "pack_sha256_recorded": bool(re.fullmatch(
            r"[0-9a-f]{64}", summary.get("pack_sha256") or "")),
        # Format cell identity: a summary without a recorded
        # mrpack/cf format (old drive_client, or workflow forgot
        # --pack-format) is missing evidence, never a pass; this
        # is what stops mrpack evidence filling a CF-zip cell.
        "pack_format_recorded": summary.get("pack_format")
            in ("mrpack", "cf"),
        "key_screenshots_nonblank": bool(summary.get("screenshots"))
            and not any(v.get("blank_suspect")
                        for v in summary["screenshots"].values()),
        "mca_config_ok": summary.get("mca_config_rejected") is False,
        # Chapter evidence: OCR of the cyan-on-dark list reliably
        # misses names (星渊商店->星洲商店 etc., #55/#56 all cells),
        # so the installed instance's FTB Quests chapter files are
        # the existence proof (titles parsed from the pack the
        # player downloaded, count checked), with the book-open +
        # chapter-list screenshots as render proof (manual review).
        # Either full OCR or full config coverage passes; partial
        # both stays red. Old summaries without config fields keep
        # the OCR-only rule (fail closed when OCR missed).
        "chapters_all_found": (
            not summary.get("chapters_missing")
            or (summary.get("chapters_config_missing") == []
                and (summary.get("chapters_config_count") or 0)
                >= EXPECTED_CHAPTER_COUNT)),
        "cold_starts_menu_all": bool(summary.get("cold_starts")) and all(
            e.get("menu") for e in summary["cold_starts"]),
        "cold_starts_no_crash": bool(summary.get("cold_starts")) and all(
            e.get("exit_code") in (0, 143, -15) for e in summary["cold_starts"]),
        "cold_starts_count": len(summary.get("cold_starts") or []) >=
            int(summary.get("expected_cold_starts") or 3),
        "no_crash_reports": not summary.get("crash_reports"),
        "no_fatal_lines": summary.get("fatal_lines") == 0,
    }
    watcher = summary.get("watcher") or {}
    checks["watcher_summoned"] = bool(
        watcher.get("present_marker_log")
        or watcher.get("summon_feedback_log"))
    checks["watcher_dialogue"] = bool(
        watcher.get("dialogue_log_lines") or watcher.get("dialogue_ocr"))
    boss = summary.get("boss") or {}
    # Unconfigured Boss (no --boss-entity) is a red check, not a
    # skip: a v5.1 verdict must not pass without Boss evidence.
    # Phase checks need the announce lines: summon-only evidence
    # (the v5.0 bar) no longer passes -- bossbar/shield/phase look
    # is the v5.1 point, and run1-16b/16c are key shots besides.
    checks["boss_summoned"] = bool(
        boss.get("configured")
        and (boss.get("present_marker_log")
             or boss.get("summon_feedback_log")))
    checks["boss_phase2"] = bool(
        boss.get("configured") and boss.get("phase2_log"))
    checks["boss_phase3"] = bool(
        boss.get("configured") and boss.get("phase3_log"))
    checks["boss_cleaned_up"] = bool(
        boss.get("configured") and boss.get("gone_marker_log"))
    v = summary.get("variant")
    if v == "skyblock":
        checks["sky_kit_log"] = bool(summary.get("sky_kit_log"))
    elif v == "hardcore":
        checks["hardcore_evidence_log"] = bool(
            summary.get("hardcore_kit_log")
            or summary.get("profile_hardcore_log"))
    manual = []
    if not checks["no_fallback_clicks"]:
        manual.append("fallback clicks used: verify run1-05* screenshots "
                      "clicked the intended buttons")
    if summary.get("chapters_missing"):
        manual.append(f"chapters OCR-missed {summary['chapters_missing']}: "
                      "confirm OCR miss vs missing/? icon in screenshots")
    manual.append("brand main menu first look: run1-01-title.png "
                  "(background/logo/buttons, no pink-black/misalign); "
                  "run2/run3-01-title must also show the menu")
    manual.append("in-world first look: run1-07-in-world.png must show "
                  "loaded terrain + HUD, not the loading screen")
    manual.append("quest book: run1-08-questbook-u.png + "
                  f"run1-09-chapters.png ({EXPECTED_CHAPTER_COUNT} "
                  "chapters expected [v7.6.13 packs, ch00-ch59], "
                  f"prologue marker {PROLOGUE_MARKER}, ch59 裂隙那一头 / ch58 星渊群像 / "
                  "ch57 星渊终局 entries, no ?/pink-black icons)")
    if not checks["quest_book"]:
        # v4.7.0 precedent: book visibly open, OCR false. Human must
        # look; neither auto-fail the pack nor wave it through.
        manual.append("quest_book OCR=false: MUST eyeball "
                      "run1-08-questbook-u.png + run1-09-chapters.png "
                      "and judge by eye (book open + "
                      f"{PROLOGUE_MARKER} marker = manual pass, cite "
                      "the screenshot; book closed/loading = real "
                      "fail). OCR false alone decides nothing.")
    manual.append("watcher: run1-13-watcher.png must show the "
                  "守望者 entity in-world (nameplate/model, not "
                  "pink-black/missing texture); "
                  "run1-14-watcher-dialogue.png chat line must be a "
                  "dialogue line, nameplate alone is not dialogue")
    manual.append("boss: run1-16-boss.png phase 1 (model + purple "
                  "星渊之主 bossbar near-full), run1-16b-boss-phase2.png "
                  "phase 2 (bossbar 星渊之主 · 渊涌 ~half + starlight "
                  "shield particle ring + announce chat), "
                  "run1-16c-boss-phase3.png phase 3 (RED bossbar "
                  "星渊之主 · 狂渊 low + soul-fire embers), "
                  "run1-17-boss-cleanup.png empty after kill; "
                  "pink-black/missing texture or chat-only = fail; "
                  "boss entity id in summary.boss must be "
                  "starabyss:abyss_lord")
    if not boss.get("configured"):
        manual.append("boss NOT configured (--boss-entity empty): "
                      "boss_summoned/boss_phase2/boss_phase3/"
                      "boss_cleaned_up are red by design; fill "
                      "starabyss:abyss_lord and re-run before "
                      "claiming Boss verified")
    if boss.get("permission_denied_lines"):
        manual.append("boss commands permission-denied "
                      f"({boss.get('permission_denied_lines')} log "
                      "lines): cheats were off -- fix Allow "
                      "Commands / LAN path and re-run, do not waive")
    shader = summary.get("shader_probe") or {}
    if shader.get("attempted"):
        manual.append("shader probe (NON-GATING, software GL): "
                      "run1-18-shader.png + summary.shader_probe "
                      "log evidence only prove Iris loaded/rendered "
                      "under llvmpipe; fps and final looks need a "
                      "real GPU, do not cite as player experience")
    if watcher.get("permission_denied_lines"):
        manual.append("watcher commands permission-denied "
                      f"({watcher.get('permission_denied_lines')} log "
                      "lines): cheats were off -- fix Allow "
                      "Commands / LAN path and re-run, do not waive")
    if watcher.get("click_methods") and \
            "fallback" in watcher["click_methods"]:
        manual.append("watcher/cheats fallback clicks used: verify "
                      "run1-05g*/run1-13* screenshots clicked the "
                      "intended buttons")
    if v == "skyblock":
        manual.append("skyblock: run1-05* world type = Skyblock AND "
                      "run1-07 must be a floating island (normal "
                      "terrain = wrong world, fail even if setup ok)")
    elif v == "hardcore":
        manual.append("hardcore: run1-05* difficulty = 困难 AND game "
                      "mode = 生存 (never 极限); run1-07 spawn normal")
    if summary.get("byg_refs"):
        manual.append(f"byg refs in log {summary['byg_refs']}: tag "
                      "missing-ref residual, must be fixed or waived "
                      "in writing -- not a silent pass")
    return {"pass": all(checks.values()), "checks": checks,
            "manual_review": manual}

def sh(*cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

class Driver:
    def __init__(self, work, shots):
        self.work, self.shots = work, shots
        self.log_path = os.path.join(work, "client.log")
        self.proc = None
        self._cmd_shot_seq = 0
        os.makedirs(shots, exist_ok=True)
    def shot(self, name):
        p = os.path.join(self.shots, name + ".png")
        sh("import", "-window", "root", p, env={**os.environ, "DISPLAY": ":99"})
        print("shot", p, flush=True); return p
    def click(self, x, y, wait=2):
        sh("xdotool", "mousemove", str(x), str(y), "click", "1",
           env={**os.environ, "DISPLAY": ":99"}); time.sleep(wait)
    def move(self, x, y, wait=1):
        """Park the mouse without clicking: a hover tooltip over the
        last-clicked button garbled final-screen OCR in run #55."""
        sh("xdotool", "mousemove", str(x), str(y),
           env={**os.environ, "DISPLAY": ":99"}); time.sleep(wait)
    def respawn_if_dead(self):
        """Death-screen recovery: OCR once; if dead, click 重生
        (button centre ~(640,430) in run #55 shots) and wait.
        Returns True if a respawn click was made."""
        png = self.shot("run1-07b-death-check")
        if is_death_screen(self.ocr_text(png) or ""):
            print("death screen: clicking respawn", flush=True)
            self.click(640, 430, wait=6)
            self.shot("run1-07c-respawned")
            return True
        return False
    def close_blocking_gui(self, shot_name, text=None):
        """OCR-guarded Esc: close a book/pause GUI that would
        swallow chat commands, ONLY if OCR sees one (blind Esc
        in-world opens the pause menu). text = already-OCR'd
        screen to reuse; else screenshot+OCR shot_name.
        Returns True if Esc was pressed."""
        if text is None:
            text = self.ocr_text(self.shot(shot_name)) or ""
        if is_blocking_gui(text):
            print("blocking GUI (book/menu): Esc to close",
                  flush=True)
            self.key("Escape", wait=2)
            self.shot(shot_name + "-closed")
            return True
        return False
    def close_map_screen(self, shot_name):
        """OCR-guarded Esc for the Xaero map screen. Run77/78: the
        protect_tester gamemode command typed during the terrain-
        loading screen never opened chat, so its 'm' opened the
        Xaero map and skyblock run1-07 was the Routes screen.
        Returns True if Esc was pressed."""
        text = self.ocr_text(self.shot(shot_name)) or ""
        if is_map_screen(text):
            print("map screen up: Esc to close", flush=True)
            self.key("Escape", wait=2)
            self.shot(shot_name + "-closed")
            return True
        return False
    def protect_tester(self, cheats_ok):
        """Creative + daytime right after entering the QA world so
        spawn hostiles cannot kill the tester mid-evidence (run #55
        hardcore died to a skeleton before the chapter collect).
        QA world only; variant difficulty was already verified on
        the create screen and is not changed."""
        if not cheats_ok:
            return {"ok": False, "error": "cheats off on create screen"}
        # run71: the gamemode command typed right after respawn
        # never reached the log, yet ok=True was reported and the
        # tester died again. Verify the creative feedback line
        # actually appears (count increase), retry respawn+command;
        # unverified is an honest fail, never ok.
        baseline = self.log_count(CREATIVE_FEEDBACK)
        # run77/78: 4 attempts all landed on the terrain-loading
        # screen (chat never opened, command swallowed, 'm' opened
        # the Xaero map) and protection failed in all six cells;
        # hardcore-cf then died to zombies through the watcher
        # step. Retry across the whole loading window and close
        # the map screen a swallowed command may have opened.
        for attempt in range(1, 13):
            self.respawn_if_dead()
            self.close_map_screen("run1-07a-protect-map-check")
            self.send_command("gamemode creative", wait=3)
            for _ in range(5):
                if self.log_count(CREATIVE_FEEDBACK) > baseline:
                    self.send_command("time set day", wait=2)
                    return {"ok": True, "mode": "creative+day",
                            "creative_verified": True,
                            "attempts": attempt}
                self._sleep(2)
            print(f"protect_tester: creative unverified "
                  f"(attempt {attempt})", flush=True)
        return {"ok": False, "mode": "creative+day",
                "creative_verified": False, "attempts": 12,
                "error": "creative feedback never reached log"}
    def key(self, k, wait=2):
        sh("xdotool", "key", k, env={**os.environ, "DISPLAY": ":99"}); time.sleep(wait)
    def type_text(self, text, wait=1):
        """Type literal text (chat command). xdotool type handles the
        ASCII command syntax; no Chinese is ever typed."""
        sh("xdotool", "type", "--delay", "30", text,
           env={**os.environ, "DISPLAY": ":99"}); time.sleep(wait)
    def right_click(self, wait=2):
        """Right-click WITHOUT mousemove: in-world, mousemove rotates
        the camera (cursor is grabbed), so aiming = crosshair centre
        only. GUI screens use click(x,y) instead."""
        sh("xdotool", "click", "3",
           env={**os.environ, "DISPLAY": ":99"}); time.sleep(wait)
    def send_command(self, cmd, wait=3):
        """Open chat with 't', type '/'+command, Enter. Run #53 used
        the slash key and no command ever reached the log; 't' is the
        plain chat key and the slash is typed text. Each command gets
        its own evidence shot (the old shared name was overwritten by
        later commands, hiding the first summon)."""
        self.key("t", wait=2)
        self.type_text("/" + cmd, wait=1)
        self._cmd_shot_seq = getattr(self, "_cmd_shot_seq", 0) + 1
        self.shot(f"run1-13a-command-{self._cmd_shot_seq:02d}-typed")
        self.key("Return", wait=wait)
    def log_contains(self, phrase):
        try:
            with open(self.log_path, errors="ignore") as f:
                return phrase in f.read()
        except FileNotFoundError:
            return False
    def log_count(self, phrases):
        """Total occurrences of phrases in the client log (0 when the
        log is unreadable / unit fake). Count-based so a feedback
        line from an earlier step cannot fake a later one."""
        try:
            with open(self.log_path, errors="ignore") as f:
                text = f.read()
        except (AttributeError, OSError):
            return 0
        return sum(text.count(p) for p in phrases)
    def _sleep(self, seconds):
        time.sleep(seconds)
    def scroll(self, n, x=300, y=360):
        for _ in range(abs(n)):
            sh("xdotool", "mousemove", str(x), str(y), "click", "5" if n > 0 else "4",
               env={**os.environ, "DISPLAY": ":99"}); time.sleep(0.3)
        time.sleep(1)
    def _ocr_variants(self, png):
        """[(path, scale, psm, ox, oy)]: original + preprocessed
        copies if ImageMagick convert is available (workflow
        installs it)."""
        variants = [(png, 1, None, 0, 0)]
        for cmd, dst, scale, psm, ox, oy in ocr_preprocess_cmds(png):
            try:
                sh(*cmd, timeout=30)
                variants.append((dst, scale, psm, ox, oy))
            except (FileNotFoundError, subprocess.TimeoutExpired,
                    subprocess.CalledProcessError):
                pass
        return variants
    def ocr_find(self, png, phrases):
        """Return (x,y) center of first phrase found via tesseract TSV, else None."""
        words = []
        for path, scale, psm, ox, oy in self._ocr_variants(png):
            args = ["tesseract", path, "stdout", "-l", "chi_sim+eng"]
            if psm is not None:
                args += ["--psm", str(psm)]
            args.append("tsv")
            try:
                r = sh(*args, timeout=30)
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
            for line in r.stdout.splitlines()[1:]:
                f = line.split("\t")
                if len(f) == 12 and f[11].strip():
                    words.append((f[11].strip(),
                                  int(f[6]) // scale + ox,
                                  int(f[7]) // scale + oy,
                                  int(f[8]) // scale,
                                  int(f[9]) // scale))
        for phrase in phrases:
            for w, x, y, wd, ht in words:
                if phrase in w:
                    return x + wd // 2, y + ht // 2
            # Per-char OCR: only a CONSECUTIVE run of single-char words
            # spelling the phrase counts (clicking the first stray char
            # anywhere on screen clicks the wrong button).
            for i in range(len(words) - len(phrase) + 1):
                if "".join(w for w, *_ in words[i:i + len(phrase)]) == phrase:
                    _, x, y, wd, ht = words[i]
                    return x + wd // 2, y + ht // 2
        return None
    def ocr_text(self, png):
        texts, ran = [], False
        for path, _scale, psm, _ox, _oy in self._ocr_variants(png):
            args = ["tesseract", path, "stdout", "-l", "chi_sim+eng"]
            if psm is not None:
                args += ["--psm", str(psm)]
            try:
                r = sh(*args, timeout=30)
                ran = True
                if r.stdout:
                    texts.append(r.stdout)
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
        return "\n".join(texts) if ran else None
    def wait_terrain_loaded(self, timeout=TERRAIN_TIMEOUT):
        """Wait until the terrain-loading screen is gone.

        Login log != playable: chunks still stream behind the loading
        screen and keypresses (U) are swallowed. Require TERRAIN_MIN_WAIT
        elapsed AND two consecutive screenshots (10s apart) with no
        loading phrase. Returns (ok, elapsed). Screenshots each poll
        overwrite terrain-wait.png so a timeout keeps the last screen.
        """
        t0, clear_streak, ocr_failures = time.time(), 0, 0
        while time.time() - t0 < timeout:
            if self.proc.poll() is not None:
                print(f"terrain: client exited {self.proc.returncode}", flush=True)
                return False, time.time() - t0
            elapsed = time.time() - t0
            if elapsed >= TERRAIN_MIN_WAIT:
                png = self.shot("terrain-wait")
                text = self.ocr_text(png)
                if text is None:  # OCR unavailable: fixed extra wait, no fake pass
                    ocr_failures += 1
                    print(f"terrain: OCR failed {ocr_failures}/3", flush=True)
                    if ocr_failures >= 3 and elapsed >= 180:
                        print("terrain: OCR fallback, proceeding after 180s",
                              flush=True)
                        return True, time.time() - t0
                    time.sleep(10); continue
                hit = [p for p in LOADING_PHRASES if p in text]
                if hit:
                    clear_streak = 0
                    print(f"terrain: still loading {hit} at {elapsed:.0f}s",
                          flush=True)
                else:
                    clear_streak += 1
                    print(f"terrain: no loading text ({clear_streak}/2) "
                          f"at {elapsed:.0f}s", flush=True)
                    if clear_streak >= 2:
                        return True, time.time() - t0
            time.sleep(10)
        print(f"terrain: timeout {timeout}s", flush=True)
        return False, time.time() - t0
    def open_quest_book(self, attempts=3):
        """Press U and OCR-confirm. NEVER click screen centre to
        hover: run #75/#76 that click opened the Xaero map screen
        in all six cells and quest_book went false everywhere.
        Hover = mousemove only. Re-press U ONLY when the screen
        proves the book is not open: terrain loading, the Xaero
        map screen (Esc-close it first), or the death screen
        (respawn first). OCR-blind with no such proof = return
        False without re-pressing (U toggles an open book shut)."""
        for i in range(1, attempts + 1):
            self.key("u", wait=5)
            retry = None
            for shot_i in range(3):
                png = self.shot("run1-08-questbook-u")
                text = self.ocr_text(png) or ""
                if any(p in text for p in QUESTBOOK_PHRASES):
                    print(f"quest book: OCR confirmed attempt {i} "
                          f"shot {shot_i}", flush=True)
                    return True
                if is_map_screen(text):
                    retry = "map"; break
                if is_death_screen(text):
                    retry = "death"; break
                hit = [p for p in LOADING_PHRASES if p in text]
                print(f"quest book: attempt {i} shot {shot_i} not "
                      f"confirmed (loading={hit})", flush=True)
                if hit:
                    retry = "loading"; break
                self.move(640, 360, wait=3)  # hover only, never click
            if retry == "map":
                print("quest book: Xaero map screen up, Esc + retry U",
                      flush=True)
                self.key("Escape", wait=2); continue
            if retry == "death":
                print("quest book: death screen, respawn + retry U",
                      flush=True)
                self.click(640, 430, wait=6); continue
            if retry == "loading":
                self.wait_terrain_loaded(); continue
            return False
        return False
    def ocr_click(self, name, phrases, fallback, wait=3):
        """Screenshot, OCR-locate a labelled button, click it.
        Returns 'ocr' or 'fallback' so summary can flag uncalibrated clicks."""
        png = self.shot(name)
        pos = self.ocr_find(png, phrases)
        if pos:
            print("click", name, pos, "(ocr)", flush=True)
            self.click(*pos, wait=wait); return "ocr"
        print("click", name, fallback, "(FALLBACK, OCR miss)", phrases, flush=True)
        self.click(*fallback, wait=wait); return "fallback"
    def cycle_until(self, name, button_phrases, fallback, target_phrases,
                    max_cycles, forbid_phrases=(), predicate=None,
                    calibrated=False):
        """Click a cycling button until OCR shows the target state.
        Checks before the first click (already-correct state = 0 clicks).
        predicate(text) overrides phrase matching. Three consecutive
        identical OCR screens = stuck (wrong screen / click not landing):
        fail early instead of clicking blindly to the cap.
        Returns dict(ok, cycles, click_methods, final_text_excerpt[, error])."""
        methods, prev_norm, same_streak, text = [], None, 0, ""
        for cycle in range(max_cycles + 1):
            png = self.shot(f"{name}-cycle{cycle}")
            text = self.ocr_text(png) or ""
            reached = (predicate(text) if predicate else
                       text_has(text, target_phrases)
                       and not text_has(text, forbid_phrases))
            if reached:
                print(f"{name}: target reached after {cycle} clicks", flush=True)
                return {"ok": True, "cycles": cycle, "click_methods": methods,
                        "final_text_excerpt": text[:500]}
            norm = re.sub(r"\s+", "", text)
            same_streak = same_streak + 1 if norm and norm == prev_norm else 0
            prev_norm = norm
            if same_streak >= 2 and cycle >= 2:
                print(f"{name}: screen unchanged x3, stuck", flush=True)
                return {"ok": False, "cycles": cycle, "click_methods": methods,
                        "error": "screen unchanged after clicks (wrong screen "
                                 "or click not landing)",
                        "final_text_excerpt": text[:500]}
            if cycle == max_cycles:
                break
            if calibrated:
                # Button coord calibrated from create-screen shots
                # (run69: 难度 label OCR-missed -> fallback failed
                # no_fallback_clicks despite verified state). OCR
                # predicate above still verifies every cycle and the
                # stuck-screen check still fails closed.
                methods.append(self.click_coord(
                    f"{name}-pre-click{cycle}", fallback, wait=2))
            else:
                methods.append(self.ocr_click(
                    f"{name}-pre-click{cycle}", button_phrases,
                    fallback, wait=2))
        print(f"{name}: target NOT reached in {max_cycles} clicks", flush=True)
        return {"ok": False, "cycles": max_cycles, "click_methods": methods,
                "error": f"target not reached in {max_cycles} clicks",
                "final_text_excerpt": text[:500]}
    def setup_variant_world(self, variant):
        """On the create-world screen, set skyblock type / hard difficulty.
        Returns setup dict with aggregated click_methods; ok=False must
        abort world creation (wrong-world evidence is worse than none).
        Both variants verify the sub-screen actually opened before
        cycling, and the final state via variant_target_reached()."""
        if variant == "normal":
            return {"variant": variant, "ok": True, "click_methods": [],
                    "note": "default create"}
        if variant == "skyblock":
            # Tabbed create screen (run #50/#51 screenshots): 世界类型
            # lives on the 世界 tab. Click the tab by calibrated
            # coords -- OCR-finding "世界" could match 世界名称 or
            # 创建新的世界 instead. Verify the tab actually opened
            # （世界类型 label OCR-visible) before cycling; retry once.
            methods = []
            opened = False
            for attempt in range(2):
                methods.append(self.click_coord(
                    f"run1-05b-pre-world-tab{attempt}",
                    COORD_WORLD_TAB, wait=4))
                png = self.shot(f"run1-05c-world-tab{attempt}")
                if classify_create_screen(
                        self.ocr_text(png) or "")["world_type_visible"]:
                    opened = True; break
                print("skyblock: world tab not confirmed, "
                      f"attempt {attempt}", flush=True)
            if not opened:
                return {"variant": variant, "ok": False,
                        "click_methods": methods,
                        "error": "world tab never showed 世界类型; "
                                 "not cycling blind"}
            res = self.cycle_until(
                "run1-05d-world-type", ["世界类型", "World Type"],
                COORD_WORLD_TYPE, SKY_WORLD_TYPE_PHRASES, max_cycles=12,
                predicate=lambda t: variant_target_reached("skyblock", t))
            methods += res["click_methods"]
            if res["ok"]:
                # Back to 游戏 tab for 允许命令 + confirm; verify the
                # game-tab create screen is showing again.
                methods.append(self.click_coord(
                    "run1-05e-pre-game-tab", COORD_GAME_TAB, wait=4))
                png = self.shot("run1-05f-back-create")
                back_text = self.ocr_text(png) or ""
                res["back_on_create_screen"] = final_screen_ok(
                    "skyblock", back_text)
                if not res["back_on_create_screen"]:
                    res["ok"] = False
                    res["error"] = ("game-tab click did not return to "
                                    "create screen (see run1-05f)")
            res.update({"variant": variant, "click_methods": methods})
            return res
        if variant == "hardcore":
            # Difficulty cycles Peaceful->Easy->Normal->Hard; start Normal.
            # Predicate requires 难度+困难+生存 and forbids 极限 in one screen.
            res = self.cycle_until(
                "run1-05b-difficulty", ["难度", "Difficulty"],
                COORD_DIFFICULTY, HARD_DIFFICULTY_PHRASES, max_cycles=4,
                forbid_phrases=VANILLA_HARDCORE_PHRASES, calibrated=True,
                predicate=lambda t: variant_target_reached("hardcore", t))
            png = self.shot("run1-05c-game-mode-check")
            state = classify_create_screen(self.ocr_text(png) or "")
            res.update({"variant": variant, "create_screen_state": state})
            if state["vanilla_hardcore_mode"]:
                res["ok"] = False
                res["error"] = ("vanilla hardcore mode (极限) detected; pack "
                                "design is Survival+Hard")
            elif res["ok"] and not (state["hard_difficulty"]
                                    and state["survival_mode"]):
                # Final screenshot disagrees with the cycle OCR: trust
                # neither, fail with both excerpts in summary.
                res["ok"] = False
                res["error"] = ("final create-screen OCR does not confirm "
                                "生存+困难 (see run1-05c)")
            return res
        return {"variant": variant, "ok": False, "click_methods": [],
                "error": "unknown variant"}
    def wait_create_screen(self, timeout=CREATE_SCREEN_TIMEOUT):
        """Poll screenshots until the create-world screen is OCR-
        confirmed. v4.7.0 evidence: ~20s of datapack-prep loading
        screen between singleplayer click and create screen; blind
        fixed-sleep clicks confirmed a default world. World-list
        screen (existing worlds) gets its 创建新的世界 button clicked
        (max 3). Returns (state, methods): state is 'create',
        'generating' (integrated server already starting = world
        auto-created with defaults, settings no longer changeable),
        or 'unknown' on timeout. Never clicks confirm here."""
        methods, list_clicks, t0 = [], 0, time.time()
        self.last_create_ocr_excerpt = ""
        while time.time() - t0 < timeout:
            if self.proc is not None and self.proc.poll() is not None:
                return "unknown", methods
            if self.log_contains(INTEGRATED_SERVER_MARKER):
                print("create-screen wait: integrated server already "
                      "starting (auto-created world)", flush=True)
                return "generating", methods
            png = self.shot("run1-03-screen-poll")
            ocr = self.ocr_text(png) or ""
            # Keep the raw OCR: run #47 failed here with no text
            # recorded, leaving nothing to diagnose from.
            self.last_create_ocr_excerpt = ocr[:500]
            state = classify_screen(ocr)
            print(f"create-screen wait: {state} at "
                  f"{time.time() - t0:.0f}s ocr={ocr[:200]!r}",
                  flush=True)
            if state == "create":
                return "create", methods
            if state == "world_list" and list_clicks < 3:
                list_clicks += 1
                methods.append(self.ocr_click(
                    f"run1-04-pre-create{list_clicks}",
                    ["创建新的世界", "Create New World"],
                    COORD_CREATE_WORLD, wait=5))
                continue
            if state == "title" and list_clicks == 0:
                # Singleplayer click missed; retry once via OCR.
                list_clicks += 1
                methods.append(self.ocr_click(
                    "run1-02b-pre-singleplayer-retry",
                    ["单人游戏", "Singleplayer"],
                    COORD_SINGLEPLAYER, wait=5))
                continue
            time.sleep(10)
        return "unknown", methods
    def enable_cheats_create_screen(self):
        """Cycle 允许命令 to 开 on the create screen (QA world only;
        needed for /summon watcher). Failure is recorded, not fatal:
        LAN fallback in-world is the second path."""
        # max_cycles=3 (odd): run112/114 hardcore-mrpack OCR
        # missed a real 开 after click 1, click 2 toggled back
        # to 关 and the cap ended OFF. With 3 clicks the toggle
        # ends ON even if every 开 is OCR-missed; ok may still
        # report False (honest), but commands then work and the
        # watcher summon proves it in the log.
        res = self.cycle_until(
            "run1-05g-allow-commands", ["允许命令", "Allow Commands"],
            COORD_ALLOW_COMMANDS, [], max_cycles=3,
            predicate=cheats_on_reached)
        res["path"] = "create_screen" if res["ok"] else None
        return res
    def _esc_to_game(self):
        """Esc until the pause/LAN menu text is gone (max 3). A blind
        double-Esc reopened the pause menu in run #53 when the LAN
        screen had never opened, and watcher/boss commands were then
        typed into the menu."""
        for _ in range(3):
            self.key("Escape", wait=2)
            png = self.shot("run1-13g-esc-to-game")
            if not text_has(self.ocr_text(png) or "",
                            ["游戏菜单", "对局域网开放", "允许作弊",
                             "允许命令", "局域网世界",
                             "Game Menu", "Open to LAN", "Allow Cheats"]):
                return True
        return False
    def open_lan_cheats(self):
        """Fallback cheats path in-world: Esc -> 对局域网开放 ->
        允许命令：开 -> 创建局域网世界 (current zh; old 允许作弊/
        开始局域网世界 kept). run67-68 normal-cf: the LAN screen
        DID open but the driver only knew the old translation, so
        OCR never confirmed it and the fallback was abandoned.
        OCR-first, screenshots each step; any failure leaves the
        pause menu via Esc and records ok=False (watcher checks
        then stay red, honestly)."""
        methods = []
        # run114 hardcore-mrpack: tester died (spider, no cheats
        # protection) before this fallback; Esc on the death
        # screen opens no pause menu, so respawn first.
        self.respawn_if_dead()
        self.key("Escape", wait=3)
        png = self.shot("run1-13b-pause-menu")
        if not text_has(self.ocr_text(png) or "",
                        ["对局域网开放", "Open to LAN"]):
            self.key("Escape", wait=2)
            return {"ok": False, "click_methods": methods,
                    "error": "pause menu / Open to LAN not OCR-found"}
        methods.append(self.ocr_click(
            "run1-13c-pre-open-lan", ["对局域网开放", "Open to LAN"],
            COORD_OPEN_LAN, wait=4))
        # Verify the LAN screen actually opened before cycling:
        # run #53 clicked beside the button, stayed on the pause
        # menu, and cycle_until burned its clicks there.
        png = self.shot("run1-13c2-lan-screen")
        if not text_has(self.ocr_text(png) or "", LAN_SCREEN_PHRASES):
            self._esc_to_game()
            return {"ok": False, "click_methods": methods,
                    "error": "LAN screen never opened after Open to "
                             "LAN click (see run1-13c2)"}
        res = self.cycle_until(
            "run1-13d-lan-cheats", LAN_ALLOW_PHRASES,
            COORD_ALLOW_CHEATS, [], max_cycles=3,
            predicate=lan_cheats_on_reached)
        methods += res["click_methods"]
        if not res["ok"]:
            self._esc_to_game()
            return {"ok": False, "click_methods": methods,
                    "error": "LAN 允许命令 never showed 开"}
        methods.append(self.ocr_click(
            "run1-13e-pre-start-lan", LAN_START_PHRASES,
            COORD_START_LAN, wait=5))
        self.shot("run1-13f-lan-started")
        return {"ok": True, "click_methods": methods, "path": "lan"}
    def _dialogue_in_log(self):
        """Dialogue line already in client log? OCR can miss the
        chat line; the log cannot. Any distinctive phrase or the
        守望者： speaker prefix counts (nameplate never reaches
        the log). Missing log path (unit fakes) = False."""
        try:
            return any(self.log_contains(p) for p in
                       WATCHER_DIALOGUE_PHRASES + ["守望者："])
        except (AttributeError, OSError):
            return False
    def verify_watcher(self, cheats_ok):
        """Summon the Watcher in front of the player, screenshot,
        right-click for dialogue. Evidence tiers: present-marker /
        summon-feedback in log (post-hoc classify_watcher), dialogue
        OCR here + dialogue log lines post-hoc. If the first summon
        yields no present marker (cheats off / mistype), try the LAN
        cheats path once and re-summon. Bounded attempts throughout;
        a miss is recorded, never retried blindly forever."""
        result = {"attempts": 0, "dialogue_ocr": False,
                  "present_marker_seen": False, "gui_guard_closed": 0,
                  "perspective_presses": 0,
                  "dialogue_after_perspective": None,
                  "cheats_path": "create_screen" if cheats_ok else None,
                  "click_methods": []}
        self.respawn_if_dead()
        for cmd in WATCHER_CLEAR_CMDS:
            self.send_command(cmd, wait=1)
        for attempt in (1, 2):
            result["attempts"] = attempt
            self.send_command(WATCHER_SUMMON_CMD, wait=4)
            self.shot("run1-13-watcher")
            self.send_command(WATCHER_PRESENT_CMD, wait=3)
            ok, _, _ = self.wait_log_any(
                [say_marker_pattern("WATCHER_QA_PRESENT")], 15,
                "watcher present marker")
            result["present_marker_seen"] = bool(ok)
            self.shot("run1-13-watcher")
            if ok:
                break
            if attempt == 1:
                lan = self.open_lan_cheats()
                result["click_methods"] += lan.get("click_methods", [])
                result["lan_fallback"] = lan
                if lan.get("ok"):
                    result["cheats_path"] = "lan"
                else:
                    break
        # Dialogue prep (run59-64 book-GUI swallow): close any
        # blocking GUI first so the prep commands themselves are
        # not typed into it, clear the main hand (a selected book
        # opens its GUI on right-click instead of talking), and
        # tp the Watcher to ^ ^ ^2 in front BEFORE clicking --
        # summoned at ^ ^ ^3 he may be out of interaction reach.
        if self.close_blocking_gui("run1-13b-pre-dialogue-guard"):
            result["gui_guard_closed"] += 1
        # run79/80 hardcore-mrpack: dialogue shot was a death
        # screen (spider shot the tester; protection had lapsed).
        # Re-assert respawn + creative + plant clear immediately
        # before dialogue, not only at world entry.
        self.respawn_if_dead()
        self.send_command("gamemode creative", wait=2)
        for cmd in WATCHER_CLEAR_CMDS:
            self.send_command(cmd, wait=1)
        self.send_command(CLEAR_MAINHAND_CMD, wait=2)
        self.send_command(WATCHER_TP_CMD, wait=3)
        self.shot("run1-13-watcher")
        # Dialogue (run67-68 over-shoulder crosshair offset):
        # cycle perspective with F5 per watcher_perspective_plan
        # (2 presses, then 1, then 1 -- all three starting views
        # covered, bounded), face him by command each round, 2
        # right-clicks per round. After every click check OCR
        # AND the client log for a dialogue line, stop at the
        # first hit. A book GUI after any click is Esc-closed
        # before the next click (never blind Esc).
        clicks = 0
        for presses, round_clicks in watcher_perspective_plan():
            self.respawn_if_dead()
            for _ in range(presses):
                self.key("F5", wait=2)
                result["perspective_presses"] += 1
            # Book-GUI guard already ran pre-dialogue and runs
            # after every click below, so commands here are safe.
            self.send_command(CLEAR_MAINHAND_CMD, wait=2)
            self.send_command(WATCHER_TP_CMD, wait=3)
            self.send_command(WATCHER_FACE_CMD, wait=2)
            self.shot("run1-13-watcher")
            for _ in range(round_clicks):
                self.right_click(wait=2)
                clicks += 1
                png = self.shot("run1-14-watcher-dialogue")
                text = self.ocr_text(png) or ""
                if text_has(text, WATCHER_DIALOGUE_PHRASES) \
                        or self._dialogue_in_log():
                    result["dialogue_ocr"] = True
                    result["dialogue_clicks"] = clicks
                    result["dialogue_after_perspective"] = \
                        result["perspective_presses"]
                    break
                if self.close_blocking_gui(
                        "run1-14b-dialogue-gui-guard", text=text):
                    result["gui_guard_closed"] += 1
            if result["dialogue_ocr"]:
                break
        self.shot("run1-14-watcher-dialogue")
        return result
    def verify_boss(self, entity):
        """Summon the Boss and shoot the three-phase visual sequence.
        Creative mode + daytime first (QA world): a hostile Boss must
        not kill the tester and replace evidence with a death screen,
        and daylight keeps model/texture readable. Phase shots are
        taken right after the announce line hits the log: phase 2's
        debut shield ring only lasts 10 s, so run1-16b must land
        inside it; phase 3 waits out any leftover shield (embers only
        render when unshielded) before run1-16c. Unconfigured/invalid
        entity records configured=False and takes NO screenshot, so
        missing key shots + red checks make the deferral visible
        instead of faking evidence."""
        if not boss_entity_valid(entity):
            return {"entity": entity or None, "configured": False,
                    "attempts": 0,
                    "error": "boss entity not configured/invalid; "
                             "pass --boss-entity starabyss:abyss_lord"}
        cmds = boss_commands(entity)
        # run59-64: a book GUI left open by the Watcher dialogue
        # swallowed every Boss command. OCR-guarded Esc first
        # (never blind: clean screen must not get a pause menu).
        gui_closed = self.close_blocking_gui(
            "run1-15b-pre-boss-gui-guard")
        self.respawn_if_dead()
        result = {"entity": entity, "configured": True, "attempts": 1,
                  "gui_guard_closed": gui_closed,
                  "present_marker_seen": False,
                  "phase2_announce_seen": False,
                  "phase3_announce_seen": False,
                  "gone_marker_seen": False, "commands": cmds}
        self.send_command("gamemode creative", wait=3)
        self.send_command("time set day", wait=2)
        self.send_command(cmds["summon"], wait=5)
        self.shot("run1-16-boss")
        self.send_command(cmds["present"], wait=3)
        ok, _, _ = self.wait_log_any(
            [say_marker_pattern("BOSS_QA_PRESENT")], 15,
            "boss present marker")
        result["present_marker_seen"] = bool(ok)
        self.shot("run1-16-boss")
        if ok:
            # Phase 2: Health 350f (38-59% across variants) -> 渊涌
            # announce + debut shield ring (10 s). Shoot fast.
            self.send_command(cmds["phase2_health"], wait=2)
            self.send_command(cmds["phase2_marker"], wait=2)
            ok2, _, _ = self.wait_log_any(
                [re.escape(p) for p in BOSS_PHASE2_PHRASES], 20,
                "boss phase2 announce")
            result["phase2_announce_seen"] = bool(ok2)
            self.shot("run1-16b-boss-phase2")
            time.sleep(3)  # second angle on the shield ring
            self.shot("run1-16b-boss-phase2")
            # Phase 3: Health 140f (15-24%) -> 狂渊, red bar. Wait
            # ~8 s so the phase-2 shield (10 s from transition) has
            # expired and soul-fire embers are what renders.
            self.send_command(cmds["phase3_health"], wait=2)
            self.send_command(cmds["phase3_marker"], wait=2)
            ok3, _, _ = self.wait_log_any(
                [re.escape(p) for p in BOSS_PHASE3_PHRASES], 20,
                "boss phase3 announce")
            result["phase3_announce_seen"] = bool(ok3)
            self.shot("run1-16c-boss-phase3")
            time.sleep(8)
            self.shot("run1-16c-boss-phase3")
        # run79 normal-mrpack: kill+gone sent once, gone marker
        # timed out at 15s (boss_cleaned_up red) though phases all
        # passed. Retry the whole kill/gone sequence bounded x3;
        # still no marker = honest red.
        ok = False
        for gone_attempt in (1, 2, 3):
            self.send_command(cmds["kill"], wait=3)
            self.send_command(cmds["kill_minions"], wait=2)
            self.send_command(cmds["kill_minions2"], wait=2)
            self.send_command(cmds["gone"], wait=3)
            ok, _, _ = self.wait_log_any(
                [say_marker_pattern("BOSS_QA_GONE")], 20,
                "boss gone marker")
            result["gone_attempts"] = gone_attempt
            if ok:
                break
        result["gone_marker_seen"] = bool(ok)
        self.shot("run1-17-boss-cleanup")
        return result
    def chapter_panel_ocr(self, png):
        """OCR only the left chapter-list panel (x0-430) with two
        variants tuned on #55/#56 screenshots: 3x gray-negate-
        sharpen and 2x red-channel-negate, psm6 chi_sim. Full-frame
        variants read the cyan list worse and cost 5 tesseract
        passes/screen; panel union caught strictly more names in
        local tuning. Config titles are the existence proof; this
        is render evidence."""
        base = png[:-4] if png.endswith(".png") else png
        texts = []
        for suffix, extra in (
                ("-panel1", ["-resize", "300%", "-colorspace",
                             "Gray", "-negate", "-sharpen", "0x1"]),
                ("-panel2", ["-resize", "200%", "-channel", "R",
                             "-separate", "-negate"])):
            dst = base + suffix + ".png"
            try:
                sh("convert", png, "-crop", "430x720+0+0",
                   "+repage", *extra, dst, timeout=30)
                r = sh("tesseract", dst, "stdout", "-l", "chi_sim",
                       "--psm", "6", timeout=30)
                if r.stdout:
                    texts.append(r.stdout)
            except (FileNotFoundError, subprocess.TimeoutExpired,
                    subprocess.CalledProcessError):
                continue
        return "\n".join(texts)
    def collect_chapters(self, names, max_screens=14):
        """Single-pass chapter-list evidence: expand the list, then
        scroll down screen by screen OCR-ing each screen ONCE and
        collecting every wanted name visible. Replaces per-chapter
        scroll-search (15 chapters x 12 screens x 6 OCR variants =
        ~40min/cell in run #53; normal/hardcore hit the 2h cap).
        Stops when all found, the screen stops changing, or
        max_screens is reached. Returns (found, missing) in the
        input order; a name never OCR-seen stays missing (red)."""
        self.click(*COORD_CHAPTER_EXPAND, wait=3)
        remaining = list(names); seen_texts = []
        for screen in range(max_screens):
            png = self.shot(f"run1-10-chapters-screen{screen}")
            text = self.chapter_panel_ocr(png)
            norm = re.sub(r"\s+", "", text)
            remaining = [n for n in remaining if n not in norm]
            if not remaining:
                break
            if norm and norm in seen_texts:
                print("chapters: list stopped changing, "
                      f"{len(remaining)} still missing", flush=True)
                break
            seen_texts.append(norm)
            self.scroll(6, x=100, y=360)
        self.shot("run1-09-chapters")
        found = [n for n in names if n not in remaining]
        return found, remaining
    def find_and_open_chapter(self, name, idx):
        """Scroll-search the chapter list (down, then up) for one chapter.
        Returns True if OCR found and clicked it; screenshots either way."""
        for direction, scrolls in ((6, 4), (-6, 8)):
            for attempt in range(scrolls):
                png = self.shot(f"run1-10-list-{idx}-{direction}-{attempt}")
                pos = self.ocr_find(png, [name])
                if pos:
                    self.click(*pos, wait=4)
                    self.shot(f"run1-11-chapter-{name}")
                    return True
                self.scroll(direction)
        self.shot(f"run1-11-chapter-MISSING-{name}")
        return False
    def click_coord(self, name, pos, wait=3):
        """Screenshot the stage, then click fixed calibrated
        coordinates (from real run screenshots). Returns
        'calibrated' for click_methods accounting -- distinct from
        'fallback' (uncalibrated guess when OCR missed)."""
        self.shot(name)
        print("click", name, pos, "(calibrated)", flush=True)
        self.click(*pos, wait=wait)
        return "calibrated"
    def wait_log_any(self, patterns, timeout, label):
        """Wait until any regex pattern appears in the client log.

        Reads only appended bytes (with a small overlap for split lines),
        polls every 2s, prints progress each minute. Returns
        (ok, matched_pattern_or_None, elapsed_seconds).
        """
        pats = [re.compile(p, re.M) for p in patterns]  # run77/78: say_marker_pattern ends \s*$; without re.M a marker followed by more log lines never matches, boss phases were skipped in both mrpack cells
        t0, offset, tail, last_progress = time.time(), 0, "", 0
        while time.time() - t0 < timeout:
            try:
                with open(self.log_path, errors="ignore") as f:
                    f.seek(offset); chunk = f.read(); offset = f.tell()
            except FileNotFoundError:
                chunk = ""
            if chunk:
                text = tail + chunk
                for pat in pats:
                    if pat.search(text):
                        elapsed = time.time() - t0
                        print(f"{label}: {pat.pattern!r} at {elapsed:.0f}s",
                              flush=True)
                        return True, pat.pattern, elapsed
                tail = text[-4096:]
            if self.proc.poll() is not None:
                print(f"{label}: client exited {self.proc.returncode}",
                      flush=True)
                return False, None, time.time() - t0
            if time.time() - t0 - last_progress >= 60:
                last_progress = time.time() - t0
                print(f"{label}: waiting {last_progress:.0f}/{timeout}s",
                      flush=True)
            time.sleep(2)
        print(f"{label}: timeout {timeout}s", flush=True)
        return False, None, time.time() - t0

def dedupe_classpath(paths):
    """Safety net for launch.json built by older install_pack.py: keep one jar
    per library (group dirs + artifact + classifier, ignoring version), last
    wins. Duplicate gson jars otherwise crash FML with "Duplicate key"."""
    seen = {}
    for p in paths:
        parts = p.replace("\\", "/").split("/")
        key = tuple(parts[:-2])  # drop <version>/<file>.jar
        if len(parts) >= 3:
            stem = parts[-1][:-4] if parts[-1].endswith(".jar") else parts[-1]
            prefix = f"{parts[-3]}-{parts[-2]}"
            classifier = stem[len(prefix):] if stem.startswith(prefix) else stem
            key = key + (classifier,)
        seen[key] = p
    return list(seen.values())

def launch(work, run):
    cfg = json.load(open(os.path.join(work, "launch.json")))
    cfg["classpath"] = dedupe_classpath(cfg["classpath"])
    subst = {"${library_directory}": cfg["mc"] + "/libraries",
             "${classpath_separator}": ":", "${version_name}": cfg["version"],
             "${natives_directory}": cfg["natives"]}
    jvm = []
    for a in cfg["jvm_args"]:
        if isinstance(a, str):
            for k, v in subst.items(): a = a.replace(k, v)
            jvm.append(a)
    cmd = ["java", "-Xms2G", "-Xmx8G",
           "-Djava.library.path=" + cfg["natives"],
           "-Dorg.lwjgl.librarypath=" + cfg["natives"],
           "-Dminecraft.launcher.brand=starabyss-qa", "-Dminecraft.launcher.version=1.0",
           ] + jvm + ["-cp", ":".join(cfg["classpath"]), cfg["main_class"],
           "--username", "Tester", "--version", cfg["version"],
           "--gameDir", cfg["game"], "--assetsDir", cfg["mc"] + "/assets",
           "--assetIndex", cfg["asset_index"], "--uuid", str(uuid.uuid4()),
           "--accessToken", "0", "--userType", "legacy", "--versionType", "release",
           "--width", "1280", "--height", "720"] + [a for a in cfg["game_args"] if isinstance(a, str)]
    env = {**os.environ, "DISPLAY": ":99", "LIBGL_ALWAYS_SOFTWARE": "1"}
    log = open(os.path.join(work, f"client-run{run}.log"), "w")
    return subprocess.Popen(cmd, cwd=cfg["game"], env=env, stdout=log, stderr=subprocess.STDOUT), log.name

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="mc-test")
    ap.add_argument("--shots", default="shots")
    ap.add_argument("--cold-starts", type=int, default=3)
    ap.add_argument("--menu-timeout", type=int, default=MENU_TIMEOUT)
    ap.add_argument("--world-timeout", type=int, default=WORLD_TIMEOUT)
    ap.add_argument("--terrain-timeout", type=int, default=TERRAIN_TIMEOUT)
    ap.add_argument("--pack-sha256", default=None,
                    help="pack sha256 verified by workflow; recorded "
                         "in summary so evidence binds to the pack")
    ap.add_argument("--pack-format", choices=["mrpack", "cf"],
                    default="mrpack",
                    help="which install path this run proves "
                         "(mrpack or CF zip); recorded as "
                         "summary pack_format and gated")
    ap.add_argument("--variant", choices=["normal", "skyblock", "hardcore"],
                    default="normal",
                    help="skyblock: cycle world type to Skyblock; "
                         "hardcore: difficulty Hard, mode stays Survival")
    ap.add_argument("--boss-entity", default=BOSS_ENTITY_DEFAULT,
                    help="Boss entity id (default "
                         "starabyss:abyss_lord); empty = boss "
                         "checks stay red")
    ap.add_argument("--shader-probe", action="store_true",
                    help="record non-gating Iris shader probe "
                         "evidence (run1-18-shader + log classify); "
                         "shaders must be enabled pre-launch via "
                         "config/iris.properties, see RUNBOOK")
    ap.add_argument("--self-check", action="store_true",
                    help="dry-run: print config, launch nothing, exit 0")
    a = ap.parse_args()
    if a.self_check:
        print(json.dumps({
            "variant": a.variant, "pack_format": a.pack_format,
            "cold_starts": a.cold_starts,
            "prologue_marker": PROLOGUE_MARKER,
            "expected_chapter_count": EXPECTED_CHAPTER_COUNT,
            "chapters": VARIANT_CHAPTERS[a.variant],
            "questbook_phrases": QUESTBOOK_PHRASES,
            "key_shots": KEY_SHOTS,
            "watcher": {"entity": WATCHER_ENTITY,
                        "summon_cmd": WATCHER_SUMMON_CMD,
                        "present_cmd": WATCHER_PRESENT_CMD,
                        "dialogue_phrases": WATCHER_DIALOGUE_PHRASES,
                        "classifier_probe": classify_watcher(
                            "[CHAT] WATCHER_QA_PRESENT\n"
                            "[CHAT] 守望者：你来了。裂隙边上的风")},
            "boss": {"entity": a.boss_entity or None,
                     "configured": boss_entity_valid(a.boss_entity),
                     "commands": boss_commands(a.boss_entity)
                     if boss_entity_valid(a.boss_entity) else None,
                     "classifier_probe": classify_boss(
                         "[CHAT] BOSS_QA_PRESENT\n"
                         "[CHAT] 星渊之主：有点意思。渊水，要涨了。\n"
                         "[CHAT] 星渊之主：够了！狂渊——把这一切都吞回去！\n"
                         "[CHAT] BOSS_QA_GONE",
                         a.boss_entity)},
            "shader_probe": {"attempted": a.shader_probe,
                             "gating": False,
                             "pack_hint": SHADER_PROBE_PACK_HINT,
                             "iris_properties_probe":
                                 iris_properties_text(
                                     "ComplementaryReimagined_r5.zip")},
            "create_screen_timeout": CREATE_SCREEN_TIMEOUT,
            "invalid_classifier_probe": classify_invalid(
                "Tried to load invalid item: 'Item must not be "
                "minecraft:air'\nCouldn't load tag "
                "idas:has_structure/byg_redwood_biomes as it is "
                "missing following references:\n\tbyg:redwood_thicket"),
        }, ensure_ascii=False, indent=1))
        return
    work, shots = os.path.abspath(a.work), os.path.abspath(a.shots)
    d = Driver(work, shots)
    summary = {"cold_starts": [], "world_entered": False, "quest_book": False,
               "variant": a.variant, "variant_setup": None,
               "pack_format": a.pack_format,
               "pack_sha256": a.pack_sha256,
               "expected_cold_starts": a.cold_starts,
               "chapters_found": [], "chapters_missing": []}
    for run in range(1, a.cold_starts + 1):
        d.proc, d.log_path = launch(work, run)
        ok_menu, marker, menu_s = d.wait_log_any(
            MENU_MARKERS, a.menu_timeout, f"run{run} menu")
        time.sleep(5); d.shot(f"run{run}-01-title")
        entry = {"run": run, "menu": ok_menu, "menu_marker": marker,
                 "menu_seconds": round(menu_s)}
        if run == 1 and ok_menu:
            # OCR-locate 单人游戏 (fallback = recalibrated centre).
            nav_methods = [d.ocr_click(
                "run1-02-pre-singleplayer", ["单人游戏", "Singleplayer"],
                COORD_SINGLEPLAYER, wait=5)]
            # WAIT for the create screen (datapack prep ~20s+); the
            # v4.7 blind clicks confirmed a default world instead.
            screen_state, wait_methods = d.wait_create_screen()
            nav_methods += wait_methods
            summary["create_screen_state"] = screen_state
            summary["create_screen_ocr_excerpt"] = getattr(
                d, "last_create_ocr_excerpt", "")
            cheats = {"ok": False, "click_methods": [], "path": None}
            proceed = False
            if screen_state == "create":
                d.shot("run1-05-create-default")
                summary["variant_setup"] = d.setup_variant_world(a.variant)
                print("variant_setup", summary["variant_setup"], flush=True)
                if summary["variant_setup"].get("ok"):
                    cheats = d.enable_cheats_create_screen()
                    print("cheats", cheats, flush=True)
                    # Final re-verify on the confirm screen itself:
                    # variant predicate must still hold (skyblock
                    # returns from more-options; hardcore/cheats
                    # toggles must not have disturbed it).
                    # run81/82 hardcore-cf: single OCR garbled the
                    # confirm screen (difficulty was hard, cheats
                    # excerpt proved it) and aborted world creation.
                    # Retry shot+OCR bounded x3, parking the mouse
                    # at different off-button spots; predicate itself
                    # unchanged (no weakening).
                    final_text, final_ok = "", False
                    for park in ((640, 600), (200, 200), (1080, 200)):
                        d.move(*park)  # park off buttons: no tooltip
                        png = d.shot("run1-06-pre-confirm")
                        final_text = d.ocr_text(png) or ""
                        final_ok = final_screen_ok(a.variant,
                                                   final_text)
                        if final_ok:
                            break
                        time.sleep(3)
                    summary["variant_setup"]["final_screen_ok"] = final_ok
                    summary["variant_setup"]["final_text_excerpt"] = \
                        final_text[:500]
                    if final_ok:
                        proceed = True
                        nav_methods.append(d.ocr_click(
                            "run1-06b-pre-confirm-click",
                            ["创建新的世界", "Create New World"],
                            COORD_CREATE_WORLD, wait=5))
                    else:
                        summary["variant_setup"]["ok"] = False
                        summary["variant_setup"]["error"] = (
                            "final confirm-screen OCR does not "
                            "re-confirm variant state (see run1-06)")
                if not proceed:
                    # Do NOT create the wrong world. Cold starts 2..n
                    # still run (menu evidence); exit will be 1.
                    summary["error"] = (
                        "variant_setup failed, world creation aborted: "
                        + str(summary["variant_setup"].get("error")))
                    print(summary["error"], flush=True)
                    d.shot("run1-06-setup-failed-abort")
            elif screen_state == "generating":
                # World auto-created with defaults before settings
                # could be applied. Collect evidence anyway, but
                # skyblock/hardcore setup is honestly NOT ok (wrong
                # world type/difficulty unless the pack presets it,
                # which run1-07 must then prove visually).
                proceed = True
                summary["variant_setup"] = {
                    "variant": a.variant,
                    "ok": a.variant == "normal",
                    "click_methods": [],
                    "error": None if a.variant == "normal" else
                        "world auto-created with default settings; "
                        "variant settings never applied",
                    "auto_created": True}
                print("variant_setup", summary["variant_setup"],
                      flush=True)
            else:
                summary["variant_setup"] = {
                    "variant": a.variant, "ok": False,
                    "click_methods": [],
                    "error": "create screen never OCR-confirmed "
                             f"({screen_state}); not clicking blind"}
                summary["error"] = summary["variant_setup"]["error"]
                print(summary["error"], flush=True)
                d.shot("run1-06-setup-failed-abort")
            summary["nav_click_methods"] = nav_methods
            summary["cheats_setup"] = cheats
            if proceed:
                ok_world, _, world_s = d.wait_log_any(
                    WORLD_MARKERS, a.world_timeout, "world entry")
                summary["world_entered"] = ok_world
                summary["world_seconds"] = round(world_s)
                if ok_world:
                    # Protect BEFORE the terrain wait: run71's tester
                    # was killed by a zombie during the 299s wait,
                    # before protection ever ran.
                    summary["tester_protection"] = d.protect_tester(
                        bool(cheats.get("ok")))
                    print("tester_protection",
                          summary["tester_protection"], flush=True)
                    ok_terrain, terrain_s = d.wait_terrain_loaded(a.terrain_timeout)
                    summary["terrain_loaded"] = ok_terrain
                    summary["terrain_seconds"] = round(terrain_s)
                d.close_map_screen("run1-07a-pre-inworld-map-check")
                d.shot("run1-07-in-world")
                if summary["world_entered"]:
                    # Re-verify before evidence steps (death during
                    # terrain wait / chapter collect must not carry
                    # into quest book + watcher as in run71).
                    summary["tester_protection_2"] = d.protect_tester(
                        bool(cheats.get("ok")))
                    print("tester_protection_2",
                          summary["tester_protection_2"], flush=True)
                    summary["quest_book"] = d.open_quest_book()
                    # Single-pass list collect (expand arrow + scroll
                    # screens, one OCR per screen); per-chapter
                    # scroll-search timed cells out in run #53/#54.
                    found, missing = d.collect_chapters(
                        VARIANT_CHAPTERS[a.variant])
                    summary["chapters_found"] = found
                    summary["chapters_missing"] = missing
                    summary.update(read_chapter_config(
                        work, VARIANT_CHAPTERS[a.variant]))
                    print("chapters_config",
                          summary["chapters_config_count"],
                          "missing",
                          summary["chapters_config_missing"],
                          flush=True)
                    if summary["chapters_found"] and not summary["quest_book"]:
                        # Chapter list OCR-clicked => book was open even
                        # if the U-shot OCR missed (v4.4.0 Normal case).
                        summary["quest_book"] = True
                        summary["quest_book_evidence"] = "chapter_ocr"
                    elif summary["quest_book"]:
                        summary["quest_book_evidence"] = "u_shot_ocr"
                    d.shot("run1-12-final")
                    # Close the book before chat commands (Esc; U
                    # would toggle, Esc is unambiguous close here).
                    d.key("Escape", wait=3)
                    d.shot("run1-12b-book-closed")
                    summary["watcher"] = d.verify_watcher(
                        bool(cheats.get("ok")))
                    print("watcher", summary["watcher"], flush=True)
                    summary["boss"] = d.verify_boss(a.boss_entity)
                    print("boss", summary["boss"], flush=True)
                    summary["shader_probe"] = {
                        "attempted": bool(a.shader_probe),
                        "gating": False}
                    if a.shader_probe:
                        # Shaders (if any) were enabled pre-launch
                        # via iris.properties; this shot + post-hoc
                        # log classify are the whole probe. Long
                        # wait: software-GL shader frames are slow.
                        time.sleep(10)
                        d.shot("run1-18-shader")
                    d.shot("run1-15-final")
        entry["exit_code"] = None
        if d.proc.poll() is None:
            d.proc.terminate()
            try: entry["exit_code"] = d.proc.wait(timeout=150)
            except subprocess.TimeoutExpired:
                d.proc.kill(); entry["exit_code"] = d.proc.wait()
        else:
            entry["exit_code"] = d.proc.returncode
        summary["cold_starts"].append(entry)
        print(entry, flush=True)
    # log evidence
    logs = ""
    for run in range(1, a.cold_starts + 1):
        p = os.path.join(work, f"client-run{run}.log")
        if os.path.exists(p): logs += open(p, errors="ignore").read()
    summary.update(classify_invalid(logs))
    summary["game_crashed_log"] = "Game crashed!" in logs
    summary["screenshots"] = screenshot_inventory(shots, a.cold_starts)
    summary["fatal_lines"] = len(re.findall(r"/FATAL\]", logs))
    crash_dir = os.path.join(work, "instance", "crash-reports")
    summary["crash_reports"] = (sorted(os.listdir(crash_dir))
                                if os.path.isdir(crash_dir) else [])
    summary["mca_config_rejected"] = "MCA could not use" in logs
    # Variant kit/profile evidence from log + chat tell lines
    summary["sky_kit_log"] = "空岛起步包" in logs
    summary["hardcore_kit_log"] = "硬核版开局礼包" in logs
    summary["profile_hardcore_log"] = "profile=hardcore" in logs
    # Hints only (log wording unconfirmed for these packs; screenshots and
    # variant_setup remain the primary evidence):
    summary["skyblock_log_hint"] = bool(re.search(r"skyblock", logs, re.I))
    # Watcher log evidence merged into the in-world result dict;
    # verdict reads present_marker_log/summon_feedback_log/
    # dialogue_log_lines/dialogue_ocr from summary["watcher"].
    watcher_log = classify_watcher(logs)
    watcher = summary.get("watcher") or {}
    watcher.update({
        "present_marker_log": watcher_log["watcher_present_marker_log"],
        "summon_feedback_log":
            watcher_log["watcher_summon_feedback_log"],
        "dialogue_log_lines": watcher_log["watcher_dialogue_log_lines"],
        "dialogue_excerpts": watcher_log["watcher_dialogue_excerpts"],
        "permission_denied_lines":
            watcher_log["watcher_permission_denied_lines"],
        "permission_excerpts":
            watcher_log["watcher_permission_excerpts"]})
    summary["watcher"] = watcher
    boss_log = classify_boss(logs, a.boss_entity)
    boss = summary.get("boss") or {"entity": a.boss_entity or None,
                                   "configured":
                                       boss_entity_valid(a.boss_entity)}
    boss.update({
        "present_marker_log": boss_log["boss_present_marker_log"],
        "gone_marker_log": boss_log["boss_gone_marker_log"],
        "phase2_log": boss_log["boss_phase2_log"],
        "phase3_log": boss_log["boss_phase3_log"],
        "phase_excerpts": boss_log["boss_phase_excerpts"],
        "summon_feedback_log": boss_log["boss_summon_feedback_log"],
        "permission_denied_lines":
            boss_log["boss_permission_denied_lines"],
        "permission_excerpts": boss_log["boss_permission_excerpts"]})
    summary["boss"] = boss
    shader = summary.get("shader_probe") or {"attempted": False,
                                             "gating": False}
    if shader.get("attempted"):
        shader.update(classify_shader_log(logs))
    summary["shader_probe"] = shader
    summary["verdict"] = compute_verdict(summary)
    json.dump(summary, open(os.path.join(shots, "summary.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    setup_ok = bool(summary["variant_setup"] and summary["variant_setup"].get("ok"))
    sys.exit(0 if summary["world_entered"] and summary["quest_book"] and setup_ok else 1)

if __name__ == "__main__":
    main()
