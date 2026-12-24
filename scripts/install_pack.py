#!/usr/bin/env python3
"""Install a Starabyss pack (.mrpack or CurseForge .zip) into a fresh
instance + vanilla/NeoForge client. Format is detected from zip
contents, so the existing workflow input works for both -- the CF zip
install path was never real-machine tested before 2026-12-23, which is
how wrong-loader fileIDs in the CF manifest shipped in v7.5.0.

Generalized from tools/setup_client.py + tools/launch_client.py (1.20.1 Forge)
to MC 1.21.1 / NeoForge. Portable: all paths relative to --work.
Outputs <work>/launch.json consumed by drive_client.py.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "starabyss-actions-test/1.0"}

def normalize_url(url):
    """Percent-encode raw spaces/control chars in a download URL.
    CF fileNames can contain spaces (Geophilic v3.7.mod.jar); a raw
    space in the forgecdn URL makes http.client raise InvalidURL and
    kills the whole install (Actions run #48, 2026-12-24). Existing
    %XX escapes are preserved."""
    return urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%")

def get(url):
    return urllib.request.urlopen(
        urllib.request.Request(normalize_url(url), headers=UA),
        timeout=300).read()

def download(item):
    url, path, sha1 = item
    if os.path.exists(path) and os.path.getsize(path) > 0:
        if not sha1 or hashlib.sha1(open(path, "rb").read()).hexdigest() == sha1:
            return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = get(url)
    if sha1 and hashlib.sha1(data).hexdigest() != sha1:
        raise SystemExit(f"sha1 mismatch: {url}")
    open(path, "wb").write(data)
    return path

def lib_key(lib, art_path):
    """Maven coordinate without version: group:artifact[:classifier].

    Vanilla and NeoForge version JSONs both list e.g. com.google.code.gson:gson
    (possibly different versions). Putting both jars on -cp makes FML's module
    layer fail with "Duplicate key" for the gson module, so merge by this key
    and let the later (NeoForge) entry win, like a real launcher's inheritsFrom.
    """
    name = lib.get("name", "")
    parts = name.split(":")
    if len(parts) >= 2:
        return ":".join([parts[0], parts[1]] + parts[3:])  # drop version, keep classifier
    return art_path.rsplit("/", 2)[0]  # fallback: library dir minus version/file

def rules_allow(lib):
    allow = True
    for r in lib.get("rules", []):
        osname = r.get("os", {}).get("name")
        if r["action"] == "allow":
            allow = osname in (None, "linux")
        elif osname == "linux":
            allow = False
    return allow

def cf_items(man, fetch_json=None):
    """CurseForge manifest -> download items via the CF file API.
    Fails closed: any file without a downloadUrl aborts the install
    instead of silently producing a pack with missing mods."""
    if fetch_json is None:
        fetch_json = lambda url: json.loads(get(url))
    def one(f):
        d = fetch_json(
            f"https://www.curseforge.com/api/v1/mods/{f['projectID']}"
            f"/files/{f['fileID']}")["data"]
        if not d.get("fileName"):
            raise SystemExit(f"CF file {f} has no fileName")
        # Unauthenticated CF API returns downloadUrl=null; launchers
        # construct the forgecdn URL from fileID + fileName.
        url = d.get("downloadUrl") or (
            f"https://edge.forgecdn.net/files/{f['fileID'] // 1000}/"
            f"{f['fileID'] % 1000}/"
            f"{urllib.parse.quote(d['fileName'])}")
        sha1 = next((h["value"] for h in d.get("hashes", [])
                     if h.get("algo") == 1), None)
        # Shaderpacks ride in the CF manifest too; they belong in
        # shaderpacks/, not mods/ (FML would choke on a zip in mods/).
        sub = "shaderpacks" if d["fileName"].endswith(".zip") else "mods"
        return url, f"{sub}/{d['fileName']}", sha1
    files = [f for f in man["files"] if f.get("required", True)]
    with ThreadPoolExecutor(max_workers=16) as ex:
        return list(ex.map(one, files))


def parse_pack(z):
    """Return (name, version, mc_ver, nf_ver, kind, index_or_manifest)."""
    names = set(z.namelist())
    if "modrinth.index.json" in names:
        idx = json.loads(z.read("modrinth.index.json"))
        return (idx["name"], idx["versionId"],
                idx["dependencies"]["minecraft"],
                idx["dependencies"]["neoforge"], "mrpack", idx)
    if "manifest.json" in names:
        man = json.loads(z.read("manifest.json"))
        loader = man["minecraft"]["modLoaders"][0]["id"]
        if not loader.startswith("neoforge-"):
            raise SystemExit(f"CF pack loader is not NeoForge: {loader}")
        return (man["name"], man["version"], man["minecraft"]["version"],
                loader[len("neoforge-"):], "curseforge", man)
    raise SystemExit("pack zip has neither modrinth.index.json nor "
                     "manifest.json -- fail closed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mrpack", required=True, help="local path or http(s) URL")
    ap.add_argument("--work", default="mc-test")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    mc, game = os.path.join(work, "mc"), os.path.join(work, "instance")
    for d in (mc, game):
        os.makedirs(d, exist_ok=True)

    pack = a.mrpack
    if pack.startswith("http"):
        pack = os.path.join(work, "pack.mrpack")
        open(pack, "wb").write(get(a.mrpack))
    z = zipfile.ZipFile(pack)
    name, version, mc_ver, nf_ver, kind, idx = parse_pack(z)
    print(f"pack {name} {version} ({kind}) MC {mc_ver} NeoForge {nf_ver} files {len(idx['files'])}", flush=True)

    if kind == "mrpack":
        items = [(f["downloads"][0], os.path.join(game, f["path"]), f.get("hashes", {}).get("sha1"))
                 for f in idx["files"] if f.get("env", {}).get("client", "required") != "unsupported"]
    else:
        items = [(url, os.path.join(game, fn), sha1)
                 for url, fn, sha1 in cf_items(idx)]
    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(download, items))
    for n in z.namelist():
        if n.startswith("overrides/") and not n.endswith("/"):
            dst = os.path.join(game, n[len("overrides/"):])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "wb").write(z.read(n))
    print("mods:", len(os.listdir(os.path.join(game, "mods"))), flush=True)

    # vanilla version json + libraries + assets (setup_client.py, version-parameterized)
    manifest = json.loads(get("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"))
    vurl = [v for v in manifest["versions"] if v["id"] == mc_ver][0]["url"]
    vjson = json.loads(get(vurl))
    os.makedirs(os.path.join(mc, "versions", mc_ver), exist_ok=True)
    json.dump(vjson, open(os.path.join(mc, "versions", mc_ver, mc_ver + ".json"), "w"))
    items, cp_map = [], {}
    for lib in vjson["libraries"]:
        if not rules_allow(lib):
            continue
        art = lib.get("downloads", {}).get("artifact")
        if art:
            p = os.path.join(mc, "libraries", art["path"])
            items.append((art["url"], p, art.get("sha1")))
            cp_map[lib_key(lib, art["path"])] = p
    ai = vjson["assetIndex"]
    ai_path = os.path.join(mc, "assets/indexes", ai["id"] + ".json")
    items.append((ai["url"], ai_path, ai.get("sha1")))
    with ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(download, items))
    objects = json.load(open(ai_path))["objects"]
    aitems = [(f"https://resources.download.minecraft.net/{o['hash'][:2]}/{o['hash']}",
               os.path.join(mc, "assets/objects", o["hash"][:2], o["hash"]), o["hash"])
              for o in objects.values()]
    with ThreadPoolExecutor(max_workers=24) as ex:
        list(ex.map(download, aitems))
    print("assets:", len(aitems), flush=True)
    natives = os.path.join(mc, "natives-flat"); os.makedirs(natives, exist_ok=True)
    for p in cp_map.values():
        if "natives-linux" in p and zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as zz:
                for n in zz.namelist():
                    if n.endswith(".so"):
                        open(os.path.join(natives, os.path.basename(n)), "wb").write(zz.read(n))

    # NeoForge installer (official maven) into the same .minecraft layout
    json.dump({"profiles": {}}, open(os.path.join(mc, "launcher_profiles.json"), "w"))
    inst = os.path.join(work, "neoforge-installer.jar")
    open(inst, "wb").write(get(
        f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{nf_ver}/neoforge-{nf_ver}-installer.jar"))
    subprocess.run([shutil.which("java"), "-jar", inst, "--installClient", mc],
                   check=True, cwd=work)
    nf_id = f"neoforge-{nf_ver}"
    nf = json.load(open(os.path.join(mc, "versions", nf_id, nf_id + ".json")))
    for lib in nf.get("libraries", []):
        art = lib.get("downloads", {}).get("artifact")
        if art:
            p = os.path.join(mc, "libraries", art["path"])
            if not os.path.exists(p) and art.get("url"):
                download((art["url"], p, art.get("sha1")))
            cp_map[lib_key(lib, art["path"])] = p  # NeoForge wins over vanilla duplicate
    classpath = list(cp_map.values())
    print(f"classpath: {len(classpath)} jars (deduped by maven coordinate)", flush=True)
    json.dump({"mc": mc, "game": game, "version": nf_id, "mc_version": mc_ver,
               "asset_index": ai["id"], "classpath": classpath, "natives": natives,
               "main_class": nf["mainClass"], "jvm_args": nf.get("arguments", {}).get("jvm", []),
               "game_args": nf.get("arguments", {}).get("game", [])},
              open(os.path.join(work, "launch.json"), "w"), indent=1)
    print("launch.json written", flush=True)

if __name__ == "__main__":
    main()
