#!/usr/bin/env python3
"""Launch the client under Xvfb, create a world, press U, screenshot chapters.

Main-menu readiness is judged from the client LOG, never OCR: Actions run
reached the menu at "Game took 175s" but "Sound engine started" never
appeared (no audio device under Xvfb), so the old single-marker wait burned
the full 900s. Any of MENU_MARKERS counts. Menu/world-creation clicks use
fixed coordinates calibrated from v4.0.9 Codespace shots (1280x720,
guiScale 3), screenshotting before each click; OCR (tesseract chi_sim) is
kept only for locating chapter names in the quest book, where positions
scroll. Every stage screenshots immediately so a timeout keeps evidence.
Exit 0 only if world entered + quest book opened; else 1 with summary.json.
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
QUESTBOOK_PHRASES = ["坠星序章", "序章", "任务书", "主线"]
# 1280x720, guiScale 3, window at 0,0 under Xvfb (v4.0.9 shots, window
# interior offset removed): singleplayer centre (640,320) -- the old OCR
# fallback y=285 sat just above the button; create buttons centre (400,685).
COORD_SINGLEPLAYER = (640, 320)
COORD_CREATE_WORLD = (400, 685)

def sh(*cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

class Driver:
    def __init__(self, work, shots):
        self.work, self.shots = work, shots
        self.log_path = os.path.join(work, "client.log")
        self.proc = None
        os.makedirs(shots, exist_ok=True)
    def shot(self, name):
        p = os.path.join(self.shots, name + ".png")
        sh("import", "-window", "root", p, env={**os.environ, "DISPLAY": ":99"})
        print("shot", p, flush=True); return p
    def click(self, x, y, wait=2):
        sh("xdotool", "mousemove", str(x), str(y), "click", "1",
           env={**os.environ, "DISPLAY": ":99"}); time.sleep(wait)
    def key(self, k, wait=2):
        sh("xdotool", "key", k, env={**os.environ, "DISPLAY": ":99"}); time.sleep(wait)
    def scroll(self, n, x=300, y=360):
        for _ in range(abs(n)):
            sh("xdotool", "mousemove", str(x), str(y), "click", "5" if n > 0 else "4",
               env={**os.environ, "DISPLAY": ":99"}); time.sleep(0.3)
        time.sleep(1)
    def ocr_find(self, png, phrases):
        """Return (x,y) center of first phrase found via tesseract TSV, else None."""
        try:
            r = sh("tesseract", png, "stdout", "-l", "chi_sim+eng", "tsv",
                   timeout=30)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
        words = []
        for line in r.stdout.splitlines()[1:]:
            f = line.split("\t")
            if len(f) == 12 and f[11].strip():
                words.append((f[11].strip(), int(f[6]), int(f[7]), int(f[8]), int(f[9])))
        for phrase in phrases:
            for w, x, y, wd, ht in words:
                if phrase in w:
                    return x + wd // 2, y + ht // 2
            joined = "".join(w for w, *_ in words)
            if phrase in joined:  # per-char OCR: locate first char
                for w, x, y, wd, ht in words:
                    if w and w[0] == phrase[0]:
                        return x + wd // 2, y + ht // 2
        return None
    def ocr_text(self, png):
        try:
            r = sh("tesseract", png, "stdout", "-l", "chi_sim+eng", timeout=30)
            return r.stdout or ""
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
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
        """Press U and OCR-confirm the quest book actually opened."""
        for i in range(1, attempts + 1):
            self.key("u", wait=5)
            png = self.shot("run1-08-questbook-u")
            text = self.ocr_text(png) or ""
            if any(p in text for p in QUESTBOOK_PHRASES):
                print(f"quest book: OCR confirmed attempt {i}", flush=True)
                return True
            hit = [p for p in LOADING_PHRASES if p in text]
            print(f"quest book: attempt {i} not confirmed "
                  f"(loading={hit}), waiting", flush=True)
            if hit:  # still loading: wait it out, then retry U
                self.wait_terrain_loaded()
            else:
                time.sleep(15)
        return False
    def click_coord(self, name, pos, wait=3):
        """Screenshot the stage, then click fixed calibrated coordinates."""
        self.shot(name)
        print("click", name, pos, flush=True)
        self.click(*pos, wait=wait)
    def wait_log_any(self, patterns, timeout, label):
        """Wait until any regex pattern appears in the client log.

        Reads only appended bytes (with a small overlap for split lines),
        polls every 2s, prints progress each minute. Returns
        (ok, matched_pattern_or_None, elapsed_seconds).
        """
        pats = [re.compile(p) for p in patterns]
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
    a = ap.parse_args()
    work, shots = os.path.abspath(a.work), os.path.abspath(a.shots)
    d = Driver(work, shots)
    summary = {"cold_starts": [], "world_entered": False, "quest_book": False}
    for run in range(1, a.cold_starts + 1):
        d.proc, d.log_path = launch(work, run)
        ok_menu, marker, menu_s = d.wait_log_any(
            MENU_MARKERS, a.menu_timeout, f"run{run} menu")
        time.sleep(5); d.shot(f"run{run}-01-title")
        entry = {"run": run, "menu": ok_menu, "menu_marker": marker,
                 "menu_seconds": round(menu_s)}
        if run == 1 and ok_menu:
            d.click_coord("run1-02-pre-singleplayer", COORD_SINGLEPLAYER, wait=5)
            d.shot("run1-03-world-list")
            d.click_coord("run1-04-pre-create", COORD_CREATE_WORLD, wait=5)
            d.shot("run1-05-create-default")
            d.click_coord("run1-06-pre-confirm", COORD_CREATE_WORLD, wait=5)
            ok_world, _, world_s = d.wait_log_any(
                WORLD_MARKERS, a.world_timeout, "world entry")
            summary["world_entered"] = ok_world
            summary["world_seconds"] = round(world_s)
            if ok_world:
                ok_terrain, terrain_s = d.wait_terrain_loaded(a.terrain_timeout)
                summary["terrain_loaded"] = ok_terrain
                summary["terrain_seconds"] = round(terrain_s)
            d.shot("run1-07-in-world")
            if summary["world_entered"]:
                summary["quest_book"] = d.open_quest_book()
                d.click(90, 360, wait=3)  # expand chapter list (left arrow)
                d.shot("run1-09-chapters")
                for i, name in enumerate(["铁魔法", "沉浸日常", "机械动力", "玄幻修仙", "战斗与枪械", "青木灵植", "血契献祭", "星铸锻造", "御龙血脉"]):
                    png = d.shot(f"run1-10-list-{i}")
                    pos = d.ocr_find(png, [name])
                    if pos:
                        d.click(*pos, wait=4); d.shot(f"run1-11-chapter-{name}")
                    else:
                        d.scroll(6); d.shot(f"run1-11-list-scroll-{i}")
                d.shot("run1-12-final")
        entry["exit_code"] = None
        if d.proc.poll() is None:
            d.proc.terminate()
            try: entry["exit_code"] = d.proc.wait(timeout=60)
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
    summary["invalid_item_lines"] = logs.count("invalid item")
    summary["mca_config_rejected"] = "MCA could not use" in logs
    json.dump(summary, open(os.path.join(shots, "summary.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    sys.exit(0 if summary["world_entered"] and summary["quest_book"] else 1)

if __name__ == "__main__":
    main()
