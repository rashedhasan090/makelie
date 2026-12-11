#!/usr/bin/env python3
"""makelie: find Makefile lines that silently do not do what they look like they do."""
import argparse, json, os, re, sys

SEV = {"phony-missing": "error", "shell-var": "error", "cd-lost": "warning",
       "dup-recipe": "warning", "phony-undefined": "info"}

def logical_lines(text):
    out, buf, start = [], "", 0
    for i, raw in enumerate(text.split("\n"), 1):
        if not buf:
            start = i
        if raw.endswith("\\"):
            buf += raw[:-1] + "\n"
            continue
        out.append((start, buf + raw))
        buf = ""
    if buf:
        out.append((start, buf))
    return out

RULE = re.compile(r"^([^:=\s#.\t][^:=]*?)\s*(::?)(?!=)\s*([^=]*)$")
ASSIGN = re.compile(r"^(?:export\s+)?([A-Za-z_][\w.]*)\s*[:+?!]*=")
SKIP = ("ifeq", "ifneq", "ifdef", "ifndef", "include", "-include", "define", "export", "else", "endif", "endef")

def analyze(text, basedir="."):
    findings = []
    def add(rule, line, msg):
        findings.append({"rule": rule, "severity": SEV[rule], "line": line, "message": msg})
    phony, defined = set(), set()
    oneshell = False
    targets = {}   # name -> {"line", "prereq", "double", "recipes": {rule_line: [(ln, cmd)]}}
    cur = None     # (name, rule_line)
    for ln, line in logical_lines(text):
        if line.startswith("\t"):
            if cur:
                targets[cur[0]]["recipes"].setdefault(cur[1], []).append((ln, line[1:]))
            continue
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = ASSIGN.match(s)
        if m:
            defined.add(m.group(1)); cur = None; continue
        if re.match(r"^\.ONESHELL\s*:", s):
            oneshell = True; cur = None; continue
        mp = re.match(r"^\.PHONY\s*:(.*)$", s)
        if mp:
            phony.update(mp.group(1).split("#")[0].split()); cur = None; continue
        mt = RULE.match(s)
        if mt and not s.startswith(SKIP):
            prereq = mt.group(3).split("#")[0].split(";")[0].split()
            cur = None
            for n in mt.group(1).split():
                if "%" in n or "$" in n:
                    continue
                t = targets.setdefault(n, {"line": ln, "prereq": False, "double": False, "recipes": {}})
                t["prereq"] = t["prereq"] or bool(prereq)
                t["double"] = t["double"] or mt.group(2) == "::"
                cur = (n, ln)
            continue
        cur = None
    for n, t in targets.items():
        recs = {k: v for k, v in t["recipes"].items() if v}
        if not oneshell:
            for lines in recs.values():
                for ln, cmd in lines[:-1]:
                    c = cmd.lstrip("@-+ ").strip()
                    if re.match(r"^cd\s+\S+\s*$", c):
                        add("cd-lost", ln, "'%s' in target '%s' runs in its own shell; the next recipe line will not see it (use 'cd x && cmd' or .ONESHELL)" % (c, n))
        for lines in recs.values():
            for ln, cmd in lines:
                for m in re.finditer(r"(?<!\$)\$([A-Za-z0-9_])([A-Za-z0-9_]+)", cmd.replace("$$", "\x00\x00")):
                    if m.group(1) in defined:
                        continue
                    add("shell-var", ln, "'$%s%s' is make var '$(%s)' followed by '%s', usually empty; write '$$%s%s' for a shell variable" % (m.group(1), m.group(2), m.group(1), m.group(2), m.group(1), m.group(2)))
        if not t["double"] and len(recs) > 1:
            add("dup-recipe", max(recs), "target '%s' has recipes at lines %s; make keeps only the last and ignores the earlier ones" % (n, ", ".join(str(k) for k in sorted(recs))))
        if recs and n not in phony and not t["double"] and not t["prereq"] and os.path.exists(os.path.join(basedir, n)):
            add("phony-missing", t["line"], "target '%s' has no prerequisites and '%s' exists on disk, so make says up to date and never runs it; add to .PHONY" % (n, n))
    for n in sorted(phony):
        if n not in targets:
            add("phony-undefined", 1, ".PHONY lists '%s' but no rule defines it" % n)
    return sorted(findings, key=lambda f: (f["line"], f["rule"]))

def main(argv=None):
    ap = argparse.ArgumentParser(prog="makelie", description=__doc__)
    ap.add_argument("makefile", nargs="?", default="Makefile")
    ap.add_argument("--format", choices=["text", "json"], default="text")
    ap.add_argument("--fail-on", choices=["error", "warning", "info", "never"], default="error")
    a = ap.parse_args(argv)
    with open(a.makefile) as f:
        text = f.read()
    res = analyze(text, os.path.dirname(os.path.abspath(a.makefile)))
    if a.format == "json":
        print(json.dumps(res, indent=2))
    else:
        for f in res:
            print("%s:%d: %s [%s] %s" % (a.makefile, f["line"], f["severity"], f["rule"], f["message"]))
        print("%d finding(s)" % len(res))
    order = ["info", "warning", "error"]
    if a.fail_on != "never" and any(order.index(f["severity"]) >= order.index(a.fail_on) for f in res):
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
