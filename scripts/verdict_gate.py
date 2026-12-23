#!/usr/bin/env python3
"""v7.6: judge client-test evidence by variant x format cell.

--expect takes comma cells "variant:format" (format mrpack|cf),
e.g. the six-cell release gate:
  --expect normal:mrpack,skyblock:mrpack,hardcore:mrpack,normal:cf,skyblock:cf,hardcore:cf
A missing cell is a FAIL (three variants x two install formats,
发几版验几版、每种格式走自己的安装路径): an mrpack summary never
fills a cf cell and vice versa, because each summary records its
own pack_format (drive_client --pack-format) and cells match on
(variant, pack_format) exactly. A summary with no/unknown
pack_format fills no cell. Bare "variant" entries still work
(any format) for single-cell quick checks. Rows print invalid
air/byg residual counts.

Works in Actions (one summary, --github-summary appends markdown to
$GITHUB_STEP_SUMMARY) and locally on downloaded artifacts:
  python3 verdict_gate.py shots-normal/summary.json ...
  python3 verdict_gate.py --dir artifacts/   # find */**/summary.json
A missing/unparseable summary is a FAIL, never a skip: no evidence,
no pass. manual_review items are printed but do not fail the gate;
they are the human screenshot checklist (see RUNBOOK-v760)."""
import argparse, glob, json, os, sys

FORMATS = ("mrpack", "cf")

def judge(path):
    try:
        s = json.load(open(path))
    except Exception as e:
        return {"path": path, "variant": "?", "format": "?",
                "pass": False,
                "failed": [f"unreadable summary: {e}"], "manual": []}
    v = s.get("verdict") or {}
    failed = [k for k, ok in (v.get("checks") or {}).items() if not ok]
    if not v:
        failed = ["no verdict in summary (old drive_client?)"]
    fmt = s.get("pack_format")
    if fmt not in FORMATS:
        # No recorded format = the summary cannot prove which
        # install path ran; it fills no variant:format cell.
        failed = failed + [f"pack_format missing/unknown ({fmt!r}): "
                           "cannot bind evidence to mrpack or cf cell"]
        fmt = "?"
    return {"path": path, "variant": s.get("variant", "?"),
            "format": fmt,
            "pass": bool(v.get("pass")) and not failed,
            "failed": failed, "manual": v.get("manual_review") or [],
            "pack_sha256": s.get("pack_sha256"),
            "invalid": (s.get("invalid_item_lines"),
                        s.get("invalid_air_lines"),
                        s.get("byg_missing_ref_lines")),
            "cold_starts": len(s.get("cold_starts") or []),
            "chapters_missing": s.get("chapters_missing"),
            "watcher": {k: (s.get("watcher") or {}).get(k) for k in
                        ("present_marker_log", "summon_feedback_log",
                         "dialogue_log_lines", "dialogue_ocr",
                         "cheats_path", "permission_denied_lines")},
            "boss": {k: (s.get("boss") or {}).get(k) for k in
                     ("entity", "configured", "present_marker_log",
                      "phase2_log", "phase3_log", "gone_marker_log")},
            "shader_probe": s.get("shader_probe")}

def parse_expect(spec):
    """'normal:cf,skyblock' -> [(variant, format-or-None)];
    malformed entries -> error list (fail closed, never ignored)."""
    cells, errors = [], []
    for entry in (e.strip() for e in spec.split(",")):
        if not entry:
            continue
        if ":" in entry:
            variant, _, fmt = entry.partition(":")
            if fmt not in FORMATS or not variant:
                errors.append(entry)
                continue
            cells.append((variant, fmt))
        else:
            cells.append((entry, None))
    return cells, errors

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("summaries", nargs="*")
    ap.add_argument("--dir", help="search recursively for summary.json")
    ap.add_argument("--expect", default="",
                    help="comma cells that must all be present, "
                         "variant:format e.g. normal:mrpack,normal:cf "
                         "(bare variant = any format); missing = FAIL")
    ap.add_argument("--github-summary", action="store_true",
                    help="append markdown table to $GITHUB_STEP_SUMMARY")
    a = ap.parse_args()
    paths = list(a.summaries)
    if a.dir:
        paths += sorted(glob.glob(os.path.join(a.dir, "**", "summary.json"),
                                  recursive=True))
    if not paths:
        print("FAIL: no summary.json given/found -- no evidence, no pass")
        sys.exit(1)
    rows = [judge(p) for p in paths]
    cells, bad_entries = parse_expect(a.expect)
    for entry in bad_entries:
        rows.append({"path": "-", "variant": entry, "format": "?",
                     "pass": False,
                     "failed": [f"malformed --expect cell {entry!r} "
                                "(want variant:mrpack or variant:cf)"],
                     "manual": [], "cold_starts": 0,
                     "chapters_missing": None, "invalid": None})
    have = {(r["variant"], r["format"]) for r in rows}
    have_variants = {r["variant"] for r in rows}
    for variant, fmt in cells:
        present = ((variant, fmt) in have if fmt
                   else variant in have_variants)
        if not present:
            label = f"{variant}:{fmt}" if fmt else variant
            rows.append({"path": "-", "variant": variant,
                         "format": fmt or "?", "pass": False,
                         "failed": [f"expected cell {label} summary "
                                    "missing (no evidence, no pass; "
                                    "the other format's summary does "
                                    "not fill this cell)"],
                         "manual": [], "cold_starts": 0,
                         "chapters_missing": None, "invalid": None})
    lines = ["| variant | format | verdict | cold starts | failed checks |",
             "|---|---|---|---|---|"]
    for r in rows:
        mark = "PASS" if r["pass"] else "FAIL"
        print(f"{mark} {r['variant']}:{r.get('format', '?')} ({r['path']}) "
              f"cold_starts={r.get('cold_starts')} "
              f"failed={r['failed'] or '-'} "
              f"chapters_missing={r.get('chapters_missing')} "
              f"invalid(total/air/byg)={r.get('invalid')} "
              f"pack_sha256={str(r.get('pack_sha256'))[:12]} "
              f"watcher={r.get('watcher')} "
              f"boss={r.get('boss')} shader={r.get('shader_probe')}")
        for m in r["manual"]:
            print(f"  manual: {m}")
        lines.append(f"| {r['variant']} | {r.get('format', '?')} | {mark} | "
                     f"{r.get('cold_starts')} | "
                     f"{', '.join(r['failed']) or '-'} |")
    if a.github_summary and os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write("## client-test verdict\n\n" + "\n".join(lines) + "\n")
            for r in rows:
                for m in r["manual"]:
                    fh.write(f"- manual ({r['variant']}:{r.get('format', '?')}): {m}\n")
    ok = all(r["pass"] for r in rows)
    print("RESULT:", "ALL PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
