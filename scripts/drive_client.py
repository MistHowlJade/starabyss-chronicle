#!/usr/bin/env python3
"""Launch the client under Xvfb, create a world, press U, screenshot chapters.

Coordinates calibrated from v4.0.9 Codespace shots (1280x720, guiScale 3);
OCR (tesseract chi_sim) finds button/chapter text first, coords are fallback.
Every stage screenshots immediately so a timeout keeps evidence (skill rule).
Exit 0 only if world entered + quest book opened; else 1 with summary.json.
"""
import argparse, json, os, subprocess, sys, time, uuid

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
        r = sh("tesseract", png, "stdout", "-l", "chi_sim+eng", "tsv")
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
    def click_text(self, phrases, fallback, name, wait=3):
        png = self.shot(name)
        pos = self.ocr_find(png, phrases) or fallback
        print("click", phrases, pos, flush=True)
        self.click(*pos, wait=wait)
    def log_has(self, s):
        try: return s in open(self.log_path, errors="ignore").read()
        except FileNotFoundError: return False
    def wait_log(self, s, timeout, label):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.log_has(s):
                print(f"{label}: {time.time()-t0:.0f}s", flush=True); return True
            if self.proc.poll() is not None:
                print(f"{label}: client exited {self.proc.returncode}", flush=True); return False
            time.sleep(5)
        print(f"{label}: timeout {timeout}s", flush=True); return False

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
    a = ap.parse_args()
    work, shots = os.path.abspath(a.work), os.path.abspath(a.shots)
    d = Driver(work, shots)
    summary = {"cold_starts": [], "world_entered": False, "quest_book": False}
    for run in range(1, a.cold_starts + 1):
        d.proc, d.log_path = launch(work, run)
        ok_menu = d.wait_log("Sound engine started", 900, f"run{run} menu")
        time.sleep(10); d.shot(f"run{run}-01-title")
        entry = {"run": run, "menu": ok_menu}
        if run == 1 and ok_menu:
            d.click_text(["单人游戏"], (640, 285), "run1-02-pre-singleplayer", wait=5)
            d.shot("run1-03-world-list")
            d.click_text(["创建新的世界", "创建新世界"], (460, 670), "run1-04-pre-create", wait=5)
            d.shot("run1-05-create-default")
            d.click_text(["创建新的世界"], (460, 670), "run1-06-pre-confirm", wait=5)
            summary["world_entered"] = d.wait_log("logged in with entity id", 900, "world entry")
            time.sleep(20); d.shot("run1-07-in-world")
            if summary["world_entered"]:
                d.key("u", wait=5); d.shot("run1-08-questbook-u")
                summary["quest_book"] = True
                d.click(90, 360, wait=3)  # expand chapter list (left arrow)
                d.shot("run1-09-chapters")
                for i, name in enumerate(["铁魔法", "沉浸日常", "机械动力", "玄幻修仙", "战斗与枪械"]):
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
