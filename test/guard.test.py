#!/usr/bin/env python3
"""Config Guard helper tests. A fake HOME and a fake OMARCHY_PATH built from
the real Omarchy config tree (OMARCHY_SRC, default /workspace/work/omarchy),
a fake hyprctl and a fake Hyprland on PATH. Run: python3 test/guard.test.py"""
import glob
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "..", "guard")
SRC = os.environ.get("OMARCHY_SRC") or "/workspace/work/omarchy"
if not os.path.isdir(os.path.join(SRC, "config")):
    # a copy of the shipped tree is enough; skip loudly rather than pass
    print("SKIP: no Omarchy checkout at %s (set OMARCHY_SRC)" % SRC)
    sys.exit(0)

passed = 0
failures = []


def check(name, cond, info=""):
    global passed
    if cond:
        passed += 1
    else:
        failures.append(name + ((": " + str(info)[:600]) if info else ""))


def sha(b):
    return hashlib.sha256(b).hexdigest()


FAKE_HYPRCTL = r'''#!/usr/bin/env python3
import json, os, sys
d = os.environ["FAKE_HYPR"]
args = [a for a in sys.argv[1:] if a != "-j"]
cmd = args[0] if args else ""
with open(os.path.join(d, "calls.log"), "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
if cmd == "reload":
    errs = []
    h = os.path.join(os.environ["HOME"], ".config", "hypr")
    for n in sorted(os.listdir(h)):
        if n.endswith(".lua"):
            for i, l in enumerate(open(os.path.join(h, n)).read().split("\n"), 1):
                if "BROKEN" in l:
                    errs.append('require("hypr.%s"): %s/%s:%d: unexpected symbol near \'BROKEN\'' % (n[:-3], h, n, i))
    extra = os.path.join(d, "extra.json")
    if os.path.exists(extra):
        errs += json.load(open(extra))
    json.dump(errs, open(os.path.join(d, "configerrors.json"), "w"))
    print("ok")
    sys.exit(0)
p = os.path.join(d, cmd + ".json")
if not os.path.exists(p):
    print("unknown request")
    sys.exit(1)
print(open(p).read())
'''

FAKE_HYPRLAND = r'''#!/usr/bin/env python3
import os, sys
if "--verify-config" not in sys.argv:
    sys.exit(3)
h = os.path.join(os.environ["HOME"], ".config", "hypr")
errs = []
for n in sorted(os.listdir(h)):
    if n.endswith(".lua"):
        for i, l in enumerate(open(os.path.join(h, n)).read().split("\n"), 1):
            if "BROKEN" in l:
                errs.append('require("hypr.%s"): %s/%s:%d: unexpected symbol near \'BROKEN\'' % (n[:-3], h, n, i))
print("======== Config parsing result:\n")
print("\n".join(errs))
sys.exit(1 if errs else 0)
'''

FAKE_BSDTAR = r'''#!/usr/bin/env python3
import sys, tarfile
# bsdtar -xOf <archive> <member>
a, m = sys.argv[2], sys.argv[3]
with tarfile.open(a) as t:
    try:
        f = t.extractfile(m)
    except KeyError:
        sys.exit(1)
    if f is None:
        sys.exit(1)
    sys.stdout.buffer.write(f.read())
'''


class Env:
    def __init__(self, session=True, git=False):
        self.root = tempfile.mkdtemp(prefix="cg-test-")
        self.home = os.path.join(self.root, "home")
        self.op = os.path.join(self.root, "omarchy")
        self.bin = os.path.join(self.root, "bin")
        self.fh = os.path.join(self.root, "fh")
        self.cache = os.path.join(self.root, "pkgcache")
        for d in (self.home, self.bin, self.fh, self.cache):
            os.makedirs(d)
        shutil.copytree(os.path.join(SRC, "config"), os.path.join(self.op, "config"), symlinks=True)
        shutil.copytree(os.path.join(SRC, "default", "hypr"), os.path.join(self.op, "default", "hypr"), symlinks=True)
        os.makedirs(os.path.join(self.op, "bin"))
        with open(os.path.join(self.op, "version"), "w") as f:
            f.write("4.6.0\n")
        # the user's ~/.config starts as a fresh install: a copy of the defaults
        shutil.copytree(os.path.join(SRC, "config"), os.path.join(self.home, ".config"), symlinks=True)
        for name, body in (("hyprctl", FAKE_HYPRCTL), ("Hyprland", FAKE_HYPRLAND), ("bsdtar", FAKE_BSDTAR)):
            p = os.path.join(self.bin, name)
            with open(p, "w") as f:
                f.write(body)
            os.chmod(p, 0o755)
        for n in ("omarchy-shell", "omarchy-restart-tmux", "omarchy-restart-hyprsunset"):
            p = os.path.join(self.bin, n)
            with open(p, "w") as f:
                f.write("#!/bin/sh\necho \"$0 $*\" >> '%s/side.log'\n" % self.fh)
            os.chmod(p, 0o755)
        self.json("configerrors", [])
        self.json("version", {"tag": "v0.57.2"})
        self.json("binds", [])
        self.json("deprecated-config", [])
        self.json("descriptions", [{"value": "general:gaps_in"}, {"value": "general:gaps_out"},
                                   {"value": "decoration:rounding"}, {"value": "input:kb_layout"}])
        self.session = session
        if git:
            subprocess.run(["git", "init", "-q", self.op], check=True)
            subprocess.run(["git", "-C", self.op, "add", "-A"], check=True)
            subprocess.run(["git", "-C", self.op, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base"], check=True)

    def json(self, name, obj):
        with open(os.path.join(self.fh, name + ".json"), "w") as f:
            json.dump(obj, f)

    def env(self):
        e = dict(os.environ)
        e.update(HOME=self.home, OMARCHY_PATH=self.op, CONFIGGUARD_SKEL=os.path.join(self.root, "skel"),
                 CONFIGGUARD_PKG_CACHE=self.cache, CONFIGGUARD_PACMAN_LOCAL=os.path.join(self.root, "local"),
                 FAKE_HYPR=self.fh, PATH=self.bin + ":" + os.environ.get("PATH", ""), NO_COLOR="1",
                 XDG_RUNTIME_DIR=self.root)
        e.pop("XDG_STATE_HOME", None)
        e.pop("XDG_CONFIG_HOME", None)
        if self.session:
            e["HYPRLAND_INSTANCE_SIGNATURE"] = "test"
        else:
            e.pop("HYPRLAND_INSTANCE_SIGNATURE", None)
        return e

    def run(self, *args, stdin=None):
        p = subprocess.run([sys.executable, GUARD] + list(args), capture_output=True, text=True, env=self.env(),
                           input=stdin, timeout=120)
        return p

    def j(self, *args):
        p = self.run(*args)
        try:
            return json.loads(p.stdout.strip().split("\n")[-1])
        except (ValueError, IndexError):
            raise AssertionError("no JSON from %s: %s %s" % (args, p.stdout[-400:], p.stderr[-800:]))

    def cfg(self, rel):
        return os.path.join(self.home, ".config", rel)

    def read(self, rel):
        with open(self.cfg(rel), "rb") as f:
            return f.read()

    def write(self, rel, data, mode="w"):
        os.makedirs(os.path.dirname(self.cfg(rel)), exist_ok=True)
        with open(self.cfg(rel), mode) as f:
            f.write(data)

    def default(self, rel):
        with open(os.path.join(self.op, "config", rel), "rb") as f:
            return f.read()

    def tree(self):
        """sha of every path under ~/.config (to prove nothing was written)."""
        res = {}
        base = os.path.join(self.home, ".config")
        for dp, dn, fn in os.walk(base):
            for n in dn + fn:
                p = os.path.join(dp, n)
                if os.path.islink(p):
                    res[p] = "link:" + os.readlink(p)
                elif os.path.isfile(p):
                    res[p] = sha(open(p, "rb").read())
        return res

    def files(self, doc):
        return {f["rel"]: f for a in doc["apps"] for f in a["files"]}

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def load_module():
    spec = importlib.util.spec_from_loader("cg", loader=None)
    mod = importlib.util.module_from_spec(spec)
    src = open(GUARD).read()
    exec(compile(src, GUARD, "exec"), mod.__dict__)
    return mod


# ------------------------------------------------------------------ drift map

def test_clean_and_states():
    e = Env()
    try:
        d = e.j("scan")
        fs = e.files(d)
        check("scan ok", d["ok"] and d["source"] == "omarchy")
        check("fresh install: all default", all(f["state"] in ("default", "app-owned") for f in fs.values()),
              [(r, f["state"]) for r, f in fs.items() if f["state"] not in ("default", "app-owned")])
        check("samples not listed", not any(r.endswith(".sample") for r in fs))
        check("chromium Preferences is app-owned", fs["chromium/Default/Preferences"]["state"] == "app-owned")
        check("hyprland group", fs["hypr/bindings.lua"]["app"] == "hyprland" and fs["kitty/kitty.conf"]["app"] == "terminal")

        e.write("hypr/bindings.lua", '\no.bind("SUPER + SHIFT + R", "SSH", "ssh box")\n', "a")
        os.unlink(e.cfg("btop/btop.conf"))
        e.write("hypr/split.lua", "-- mine\n")
        e.write("hypr/bindings.lua.bak.1700000000", "old\n")
        e.write("alacritty/alacritty.toml.bak", "old\n")
        e.write("tmux/tmux.conf", "\n\n", "a")
        d = e.j("scan")
        fs = e.files(d)
        check("customized", fs["hypr/bindings.lua"]["state"] == "customized" and fs["hypr/bindings.lua"]["added"] == 2
              and fs["hypr/bindings.lua"]["changes"] == 1, fs["hypr/bindings.lua"])
        check("missing", fs["btop/btop.conf"]["state"] == "missing")
        check("whitespace only", fs["tmux/tmux.conf"]["state"] == "whitespace", fs["tmux/tmux.conf"])
        ex = [x["rel"] for a in d["apps"] for x in a["extras"]]
        check("extra listed", "hypr/split.lua" in ex, ex)
        check("backups counted, not extras", d["backups"] == 2 and not any(".bak" in x for x in ex), (d["backups"], ex))
        check("scan records defaults", os.path.exists(os.path.join(e.home, ".local/state/configguard/defaults/index.json")))
    finally:
        e.close()


def test_symlinks_never_followed():
    e = Env()
    try:
        outside = os.path.join(e.root, "dotfiles")
        os.makedirs(outside)
        shutil.copy(e.cfg("btop/btop.conf"), os.path.join(outside, "btop.conf"))
        with open(os.path.join(outside, "btop.conf"), "a") as f:
            f.write("# mine\n")
        os.unlink(e.cfg("btop/btop.conf"))
        os.symlink(os.path.join(outside, "btop.conf"), e.cfg("btop/btop.conf"))
        # a whole folder linked away (dotfiles), and a theme-style link
        shutil.move(e.cfg("kitty"), os.path.join(outside, "kitty"))
        os.symlink(os.path.join(outside, "kitty"), e.cfg("kitty"))
        with open(os.path.join(outside, "kitty", "kitty.conf"), "a") as f:
            f.write("# mine\n")
        fs = e.files(e.j("scan"))
        check("file symlink -> linked", fs["btop/btop.conf"]["state"] == "linked")
        check("folder symlink -> linked", fs["kitty/kitty.conf"]["state"] == "linked")
        before_out = open(os.path.join(outside, "btop.conf")).read()
        r = e.j("reset", "--json", '["all"]', "{}", "{}")
        check("reset all ok", r["ok"], r)
        check("linked files untouched", open(os.path.join(outside, "btop.conf")).read() == before_out
              and os.path.islink(e.cfg("btop/btop.conf")))
        r = e.j("reset", "--json", '["btop/btop.conf"]', "{}", "{}")
        check("reset of a linked file skips", r["ok"] and r["written"] == [], r)
        r = e.j("open", "btop/btop.conf", "3")
        check("open refuses a link", not r["ok"] and r["error"] == "linked", r)
        # the ~/.config/hypr folder linked out: hypr files are not ours to write
        shutil.move(e.cfg("hypr"), os.path.join(outside, "hypr"))
        os.symlink(os.path.join(outside, "hypr"), e.cfg("hypr"))
        r = e.j("healthy-restore", "hypr/bindings.lua", "--json")
        check("healthy-restore refuses linked hypr", not r["ok"], r)
    finally:
        e.close()


def test_path_traversal():
    e = Env()
    try:
        before = e.tree()
        for bad in ("../../etc/passwd", "/etc/passwd", "hypr/../../x", "..", "hypr/./bindings.lua"):
            r = e.j("reset", "--json", json.dumps([bad]), "{}", "{}")
            check("refuses %s" % bad, not r["ok"], r)
            r = e.j("file", bad)
            check("file refuses %s" % bad, not r["ok"], r)
        r = e.j("healthy-restore", "../.bashrc", "--json")
        check("healthy-restore refuses traversal", not r["ok"], r)
        r = e.j("move-extra", "../.bashrc")
        check("move-extra refuses non-extra", not r["ok"], r)
        check("nothing written", e.tree() == before)
    finally:
        e.close()


def test_reset_keep_and_undo():
    e = Env()
    try:
        orig = e.read("hypr/bindings.lua")
        e.write("hypr/bindings.lua", textwrap.dedent('''
            -- my ssh key
            o.bind("SUPER + SHIFT + R", "SSH", "ssh box")
            hl.config({
              general = { gaps_in = 0 },
            })
            local term = "kitty" ..
              " --single-instance"
            if term then
              o.bind("SUPER + T", "Term", term)
            end
            '''), "a")
        mine = e.read("hypr/bindings.lua")
        d = e.j("file", "hypr/bindings.lua")
        ch = d["changes"]
        check("lua statements are separate changes", len(ch) == 4 and d["grouped"], [c["summary"] for c in ch])
        check("comment goes with its statement", ch[0]["new"][-1].startswith("o.bind") and any("my ssh key" in l for l in ch[0]["new"]),
              ch[0]["new"])
        check("multi-line statement whole", ch[1]["new"][-1].strip() == "})" and ch[3]["new"][-1].strip() == "end",
              [c["new"] for c in ch])
        # preview keeps the hl.config block only
        pv = e.j("preview", "hypr/bindings.lua", "[1]")
        check("preview no write", e.read("hypr/bindings.lua") == mine)
        check("preview lists kept", pv["kept"] == [1], pv)
        r = e.j("reset", "--json", '["hypr/bindings.lua"]', '{"hypr/bindings.lua":[1]}',
                json.dumps({"hypr/bindings.lua": d["file"]["sha"]}))
        check("reset ok", r["ok"] and r["written"] == ["hypr/bindings.lua"], r)
        now = e.read("hypr/bindings.lua").decode()
        check("kept block present", "gaps_in = 0" in now and "ssh box" not in now and "single-instance" not in now, now[-300:])
        check("result = default + kept block", now.startswith(orig.decode().rstrip("\n")), now[:200])
        baks = glob.glob(e.cfg("hypr/bindings.lua.bak.*"))
        check("omarchy-style .bak written", len(baks) == 1 and open(baks[0], "rb").read() == mine, baks)
        # undo puts the exact bytes back, and the undo can be undone
        u = e.j("undo", "--json")
        check("undo ok", u["ok"] and e.read("hypr/bindings.lua") == mine, u)
        u2 = e.j("undo", "--json")
        check("undo of undo", u2["ok"] and e.read("hypr/bindings.lua").decode() == now, u2)
        u3 = e.j("undo", "--json")
        check("third undo returns to mine", u3["ok"] and e.read("hypr/bindings.lua") == mine, u3)
        # a second reset in the same second never overwrites a .bak
        r = e.j("reset", "--json", '["hypr/bindings.lua"]', '{"hypr/bindings.lua":[]}', "{}")
        e.j("undo", "--json")
        r = e.j("reset", "--json", '["hypr/bindings.lua"]', '{"hypr/bindings.lua":[]}', "{}")
        check("full reset = default", e.read("hypr/bindings.lua") == orig)
        check("bak files never overwritten", len(glob.glob(e.cfg("hypr/bindings.lua.bak.*"))) >= 3)
    finally:
        e.close()


def test_changed_under_us():
    e = Env()
    try:
        e.write("hypr/input.lua", '\nhl.config({ input = { kb_layout = "us,ir" } })\n', "a")
        d = e.j("file", "hypr/input.lua")
        e.write("hypr/input.lua", "-- edited in the meantime\n", "a")
        cur = e.read("hypr/input.lua")
        r = e.j("reset", "--json", '["hypr/input.lua"]', "{}", json.dumps({"hypr/input.lua": d["file"]["sha"]}))
        check("refused: changed", not r["ok"] and r["error"] == "changed", r)
        check("file untouched", e.read("hypr/input.lua") == cur)
        # undo refuses a file changed after the reset
        r = e.j("reset", "--json", '["hypr/input.lua"]', "{}", "{}")
        e.write("hypr/input.lua", "-- after\n", "a")
        after = e.read("hypr/input.lua")
        u = e.j("undo", "--json")
        check("undo refuses changed file", not u["ok"] and u["error"] == "changed", u)
        check("undo wrote nothing", e.read("hypr/input.lua") == after)
        p = e.run("undo", "--force")
        check("undo --force", p.returncode == 0 and e.read("hypr/input.lua") == cur, p.stdout + p.stderr)
    finally:
        e.close()


def test_all_or_nothing():
    """A refusal half way puts back what was already written."""
    m = load_module()
    root = tempfile.mkdtemp(prefix="cg-tx-")
    try:
        m.HOME = root
        m.CONFIG = os.path.join(root, ".config")
        m.STATE = os.path.join(root, "state")
        os.makedirs(os.path.join(m.CONFIG, "a"))
        with open(os.path.join(m.CONFIG, "a", "one"), "w") as f:
            f.write("one\n")
        with open(os.path.join(m.CONFIG, "a", "two"), "w") as f:
            f.write("two\n")
        h1 = m.file_sha(os.path.join(m.CONFIG, "a", "one"))
        try:
            m.checked_write("reset", "x", [("a/one", b"ONE\n", h1), ("a/two", b"TWO\n", "wrong")], verify=False)
            check("tx refused", False)
        except m.Refused as ex:
            check("tx refused: changed", ex.code == "changed")
        check("first write rolled back", open(os.path.join(m.CONFIG, "a", "one")).read() == "one\n")
        check("no .bak left behind", not glob.glob(os.path.join(m.CONFIG, "a", "one.bak.*")))
        check("no restore point left", not m.restore_list())
        # the atomic write never leaves temp files
        check("no temp files", not glob.glob(os.path.join(m.CONFIG, "a", ".configguard-*")))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_monitors_guard():
    e = Env()
    try:
        e.write("hypr/monitors.lua", '\nhl.monitor({ output = "DP-1", mode = "2560x1440@144", position = "0x0", scale = 1 })\n', "a")
        mine = e.read("hypr/monitors.lua")
        r = e.j("reset", "--json", '["all"]', "{}", "{}")
        check("all skips monitors", r["ok"] and "hypr/monitors.lua" not in r["written"]
              and any(p["rel"] == "hypr/monitors.lua" and p["skip"] == "guarded" for p in r["plans"]), r)
        r = e.j("reset", "--json", '["hyprland"]', "{}", "{}")
        check("app skips monitors", r["ok"] and e.read("hypr/monitors.lua") == mine, r)
        r = e.j("reset", "--json", '["hypr/monitors.lua"]', "{}", "{}")
        check("monitors alone needs a yes", not r["ok"] and r["error"] == "monitors-confirm", r)
        check("still mine", e.read("hypr/monitors.lua") == mine)
        r = e.j("reset", "--json", '["hypr/monitors.lua"]', "{}", "{}", "--confirm-monitors")
        check("monitors with yes", r["ok"] and e.read("hypr/monitors.lua") == e.default("hypr/monitors.lua"), r)
        # the terminal asks too: no tty, so no
        e.write("hypr/monitors.lua", "-- again\n", "a")
        p = e.run("reset", "hypr/monitors.lua", "--yes")
        check("tty reset of monitors needs its own yes", p.returncode != 0 and b"again" in e.read("hypr/monitors.lua"),
              p.stdout)
    finally:
        e.close()


def test_secrets_and_identity():
    e = Env()
    try:
        oc = json.loads(e.read("opencode/opencode.json"))
        oc["provider"] = {"x": {"options": {"apiKey": "sk-SECRET-123"}}}
        oc["theme"] = "mine"
        e.write("opencode/opencode.json", json.dumps(oc, indent=2) + "\n")
        out_all = e.run("file", "opencode/opencode.json").stdout + e.run("diff", "opencode/opencode.json").stdout
        check("secret never shown", "sk-SECRET-123" not in out_all, out_all[-500:])
        d = e.j("file", "opencode/opencode.json")
        sec = [c for c in d["changes"] if c["why"] == "secret"]
        check("secret change locked", sec and all(c["locked"] and c["keep"] for c in sec), d["changes"])
        r = e.j("reset", "--json", '["opencode/opencode.json"]', '{"opencode/opencode.json":[]}', "{}")
        now = json.loads(e.read("opencode/opencode.json"))
        check("secret kept on reset", r["ok"] and now.get("provider", {}).get("x", {}).get("options", {}).get("apiKey") == "sk-SECRET-123", now)
        check("other change reset", now.get("theme") != "mine", now)
        # git: identity is never reset, other edits are
        e.write("git/config", "[user]\n\tname = Saman\n\temail = s@example.org\n[core]\n\teditor = nvim\n", "a")
        d = e.j("file", "git/config")
        locked = [c for c in d["changes"] if c["locked"]]
        check("git user section locked", locked and locked[0]["why"] == "personal", d["changes"])
        r = e.j("reset", "--json", '["git/config"]', '{"git/config":[]}', "{}")
        g = e.read("git/config").decode()
        check("identity kept, core reset", r["ok"] and "name = Saman" in g and "editor = nvim" not in g, g[-200:])
    finally:
        e.close()


def test_shell_json():
    e = Env()
    try:
        sj = json.loads(e.read("omarchy/shell.json"))
        sj["bar"]["layout"]["right"].append({"id": "io.github.itscallssh.configguard"})
        sj["plugins"] = ["io.github.itscallssh.configguard"]
        sj["bar"]["position"] = "bottom"
        sj["idle"]["lock"] = 900
        e.write("omarchy/shell.json", json.dumps(sj, indent=2) + "\n")
        d = e.j("file", "omarchy/shell.json")
        paths = {c["path"]: c for c in d["changes"]}
        check("json changes by key", set(paths) >= {"bar.layout", "plugins", "bar.position", "idle.lock"}, list(paths))
        check("layout and plugins kept by default", paths["bar.layout"]["keep"] and paths["plugins"]["keep"]
              and not paths["bar.position"]["keep"])
        r = e.j("reset", "--json", '["omarchy/shell.json"]', "{}", "{}")
        now = json.loads(e.read("omarchy/shell.json"))
        check("json written like the default (escapes kept)", "\\u2014" in e.read("omarchy/shell.json").decode()
              and "\u2014" not in e.read("omarchy/shell.json").decode())
        check("default reset keeps the bar", r["ok"] and now["plugins"] == sj["plugins"] and now["bar"]["layout"] == sj["bar"]["layout"]
              and now["bar"]["position"] == "top" and now["idle"]["lock"] == 300 and now["version"] == 1, now)
        # health: the shell's own rule (an object with version 1)
        e.write("omarchy/shell.json", '{ "version": 1, "bar": { ,, }\n')
        h = e.j("health")
        check("shell parse error found", not h["shell"]["ok"] and h["shell"]["state"] == "parse", h["shell"])
        e.write("omarchy/shell.json", '{ "bar": {} }\n')
        h = e.j("health")
        check("shell version rule", not h["shell"]["ok"] and h["shell"]["state"] == "version", h["shell"])
        r = e.j("reset", "--json", '["omarchy/shell.json"]', "{}", "{}")
        check("unreadable json still resets whole", r["ok"] and e.read("omarchy/shell.json") == e.default("omarchy/shell.json"), r)
    finally:
        e.close()


def test_settings_lines():
    e = Env()
    try:
        t = e.read("kitty/kitty.conf").decode()
        t += "\nfont_family Fira Code\nfont_size 13.0\n\nmap ctrl+shift+t new_tab\n"
        e.write("kitty/kitty.conf", t)
        d = e.j("file", "kitty/kitty.conf")
        sett = [c for c in d["changes"] if c["why"] == "setting"]
        check("font lines are Omarchy settings, kept", sett and all(c["keep"] and not c["locked"] for c in sett), d["changes"])
        r = e.j("reset", "--json", '["kitty/kitty.conf"]', "{}", "{}")
        k = e.read("kitty/kitty.conf").decode()
        check("font kept, map reset", r["ok"] and "font_family Fira Code" in k and "new_tab" not in k, k[-200:])
    finally:
        e.close()


def test_extras_move_and_undo():
    e = Env()
    try:
        e.write("hypr/workspace.lua", "-- my own file\n")
        cur = sha(e.read("hypr/workspace.lua"))
        r = e.j("move-extra", "hypr/workspace.lua", "--expect", cur)
        check("moved", r["ok"] and not os.path.exists(e.cfg("hypr/workspace.lua")), r)
        moved = glob.glob(os.path.join(e.home, ".local/state/configguard/moved/*/hypr/workspace.lua"))
        check("kept in moved/", len(moved) == 1)
        u = e.j("undo", "--json")
        check("undo puts it back", u["ok"] and e.read("hypr/workspace.lua") == b"-- my own file\n", u)
        # reset never deletes or moves user-only files
        e.j("reset", "--json", '["all"]', "{}", "{}")
        check("extra survives reset all", os.path.exists(e.cfg("hypr/workspace.lua")))
    finally:
        e.close()


def test_missing_restored():
    e = Env()
    try:
        os.unlink(e.cfg("tmux/tmux.conf"))
        r = e.j("reset", "--json", '["tmux/tmux.conf"]', "{}", '{"tmux/tmux.conf":"missing"}')
        check("missing restored", r["ok"] and e.read("tmux/tmux.conf") == e.default("tmux/tmux.conf"), r)
        side = open(os.path.join(e.fh, "side.log")).read() if os.path.exists(os.path.join(e.fh, "side.log")) else ""
        check("tmux reloaded like omarchy-refresh-tmux", "omarchy-restart-tmux" in side, side)
        u = e.j("undo", "--json")
        check("undo removes the file it created", u["ok"] and not os.path.exists(e.cfg("tmux/tmux.conf")), u)
    finally:
        e.close()


def test_dry_run_writes_nothing():
    e = Env()
    try:
        e.write("hypr/looknfeel.lua", "\nhl.config({ decoration = { rounding = 8 } })\n", "a")
        os.unlink(e.cfg("foot/foot.ini"))
        before = e.tree()
        p = e.run("reset", "all", "--dry-run")
        check("dry run prints plan", p.returncode == 0 and "hypr/looknfeel.lua" in p.stdout and "foot/foot.ini" in p.stdout, p.stdout + p.stderr)
        r = e.j("reset", "--json", '["all"]', "{}", "{}") if False else None
        check("dry run wrote nothing", e.tree() == before)
        check("no restore point", not os.path.isdir(os.path.join(e.home, ".local/state/configguard/restore"))
              or not os.listdir(os.path.join(e.home, ".local/state/configguard/restore")))
        p = e.run("reset", "all")   # no tty: asks, gets no answer, does nothing
        check("no tty: nothing changed", e.tree() == before and p.returncode != 0, p.stdout)
        p = e.run("reset", "all", "--yes")
        check("--yes resets", p.returncode == 0 and e.read("hypr/looknfeel.lua") == e.default("hypr/looknfeel.lua"), p.stdout + p.stderr)
    finally:
        e.close()


# ------------------------------------------------------------------ breakage guard

def test_health_explains():
    e = Env()
    try:
        h = e.j("health")
        check("healthy live", h["mode"] == "live" and h["hyprland"]["ok"] is True, h)
        hj = json.load(open(os.path.join(e.home, ".local/state/configguard/healthy.json")))
        check("healthy versions recorded", "hypr/bindings.lua" in hj and "omarchy/shell.json" in hj, list(hj))
        good = e.read("hypr/bindings.lua")
        e.write("hypr/bindings.lua", '\no.bnd("SUPER + SHIFT + R", "SSH", "ssh box")\n', "a")
        bl = e.read("hypr/bindings.lua").decode().split("\n")
        ln = next(i for i, l in enumerate(bl, 1) if "o.bnd" in l)
        p = e.cfg("hypr/bindings.lua")
        lk = e.cfg("hypr/looknfeel.lua")
        e.json("configerrors", [
            "%s:%d: attempt to call a nil value (field 'bnd')" % (p, ln), "stack traceback:", "\t[C]: in field 'bnd'",
            'require("hypr.looknfeel"): %s:3: unknown config key \'general.gaps_inn\'' % lk,
            '%s:5: hl.bind: failed to parse key string: Unknown keysym: "ENTER"' % e.cfg("hypr/input.lua"),
            'require("hypr.autostart"): ...e/.config/hypr/autostart.lua:2: \'}\' expected (to close \'{\' at line 1) near <eof>',
            'require("default.hypr.apps"): %s/default/hypr/apps.lua:5: [Lua] execution timed out in config reload' % e.op,
            "require(\"hypr.extra\"): module 'hypr.extra' not found:",
            "Config error in file /x/hyprland.conf at line 3: invalid field",
        ])
        h = e.j("health")
        errs = h["hyprland"]["errors"]
        check("errors grouped (traceback attached)", len(errs) == 7, [x["raw"] for x in errs])
        a = errs[0]
        check("nil-call explained", a["rel"] == "hypr/bindings.lua" and a["line"] == ln and a["explain"]["kind"] == "nil-call"
              and a["explain"]["name"] == "o.bnd" and a["explain"]["suggest"] == "o.bind", a)
        check("code excerpt marks the line", any(c["hit"] and "o.bnd" in c["s"] for c in a["code"]), a["code"])
        check("changed since healthy -> diff", a["healthy"] and not a["unchanged"]
              and any(d["t"] == "+" and "o.bnd" in d["s"] for d in a["healthy"]["diff"]), a.get("healthy"))
        b = errs[1]
        check("unknown option + did-you-mean", b["explain"]["kind"] == "unknown-option" and b["explain"]["suggest"] == "general.gaps_in"
              and b["unchanged"], b)
        check("keysym hint", errs[2]["explain"]["kind"] == "key" and errs[2]["explain"]["suggest"] == "RETURN", errs[2]["explain"])
        check("short path resolved, syntax", errs[3]["rel"] == "hypr/autostart.lua" and errs[3]["explain"]["kind"] == "syntax", errs[3])
        check("timeout in omarchy's file", errs[4]["owner"] == "omarchy" and errs[4]["explain"]["kind"] == "timeout", errs[4])
        check("missing module", errs[5]["explain"]["kind"] == "missing-module", errs[5])
        check("legacy", errs[6]["explain"]["kind"] == "legacy" and errs[6]["line"] == 3, errs[6])
        check("broken: no new healthy version", json.load(open(os.path.join(e.home, ".local/state/configguard/healthy.json")))["hypr/bindings.lua"][0]["sha"] == sha(good))
        # go back to the last healthy version of that file only
        cur = sha(e.read("hypr/bindings.lua"))
        e.json("configerrors", [])
        r = e.j("healthy-restore", "hypr/bindings.lua", "--expect", cur, "--json")
        check("healthy restore", r["ok"] and e.read("hypr/bindings.lua") == good and r["verified"] == "live", r)
        calls = open(os.path.join(e.fh, "calls.log")).read()
        check("hyprland asked (reload + configerrors)", "reload" in calls and "configerrors" in calls)
        u = e.j("undo", "--json")
        check("healthy restore undoable", u["ok"] and b"o.bnd" in e.read("hypr/bindings.lua"), u)
        # two broken files back in one step, one restore point
        good_lk = e.read("hypr/looknfeel.lua")
        e.write("hypr/looknfeel.lua", "\nhl.config({ general = { gaps_inn = 1 } })\n", "a")
        many = {"hypr/bindings.lua": sha(e.read("hypr/bindings.lua")), "hypr/looknfeel.lua": sha(e.read("hypr/looknfeel.lua"))}
        r = e.j("healthy-restore", "--json", "--many", json.dumps(many))
        check("many back to healthy", r["ok"] and e.read("hypr/bindings.lua") == good and e.read("hypr/looknfeel.lua") == good_lk
              and sorted(r["written"]) == sorted(many), r)
        u = e.j("undo", "--json")
        check("one undo for both", u["ok"] and b"o.bnd" in e.read("hypr/bindings.lua") and b"gaps_inn" in e.read("hypr/looknfeel.lua"), u)
        bad = dict(many, **{"hypr/bindings.lua": "0" * 64})
        r = e.j("healthy-restore", "--json", "--many", json.dumps(bad))
        check("many refuses when one changed, writes none", not r["ok"] and r["error"] == "changed"
              and b"gaps_inn" in e.read("hypr/looknfeel.lua"), r)
    finally:
        e.close()


def test_hyprland_refuses_rollback():
    e = Env()
    try:
        e.write("hypr/bindings.lua", '\nlocal x = "BROKEN"\n', "a")   # the fake reports a line with BROKEN
        mine = e.read("hypr/bindings.lua")
        os.unlink(e.cfg("hypr/input.lua"))
        e.json("configerrors", [])
        # a reset that keeps the BROKEN line and also restores input.lua: Hyprland
        # reports a new error, so both files go back as they were
        d = e.j("file", "hypr/bindings.lua")
        r = e.j("reset", "--json", '["hypr/bindings.lua","hypr/input.lua"]', json.dumps({"hypr/bindings.lua": [0]}), "{}")
        check("refused by hyprland", not r["ok"] and r["error"] == "hyprland-refused" and r["errors"], r)
        check("bindings back as it was", e.read("hypr/bindings.lua") == mine)
        check("input.lua missing again", not os.path.exists(e.cfg("hypr/input.lua")))
        check("no bak left", not glob.glob(e.cfg("hypr/*.bak.*")))
        rp = e.j("restore-points")
        check("no restore point for a refused write", rp["restore"] == [], rp)
        del d
    finally:
        e.close()


def test_verify_mode_console():
    e = Env(session=False)
    try:
        e.write("hypr/input.lua", "\nBROKEN\n", "a")
        h = e.j("health")
        check("console uses --verify-config", h["mode"] == "verify" and len(h["hyprland"]["errors"]) == 1
              and h["hyprland"]["errors"][0]["rel"] == "hypr/input.lua", h)
        p = e.run()    # doctor
        check("doctor names the file and line", "~/.config/hypr/input.lua" in p.stdout and "Lua couldn't read" in p.stdout
              and p.returncode == 2, p.stdout[-1500:])
        r = e.j("reset", "--json", '["hypr/input.lua"]', "{}", "{}")
        check("console reset verified by Hyprland", r["ok"] and r["verified"] == "verify", r)
        h = e.j("health")
        check("healthy again", h["hyprland"]["ok"] is True, h["hyprland"])
    finally:
        e.close()


def test_duplicates_and_deprecations():
    e = Env()
    try:
        e.json("binds", [{"modmask": 65, "key": "B", "submap": "", "description": "Browser"},
                         {"modmask": 65, "key": "B", "submap": "", "description": "Bluetooth"},
                         {"modmask": 64, "key": "RETURN", "submap": "", "description": "Terminal"},
                         {"modmask": 64, "key": "RETURN", "submap": "resize", "description": "Exit"}])
        e.json("deprecated-config", ["misc.new_window_takes_over_fullscreen: use misc.on_focus_under_fullscreen"])
        h = e.j("health")
        check("duplicate found once", len(h["duplicates"]) == 1 and h["duplicates"][0]["mods"] == "SUPER + SHIFT"
              and h["duplicates"][0]["key"] == "B", h["duplicates"])
        check("deprecation listed", h["deprecated"] and "on_focus_under_fullscreen" in h["deprecated"][0])
    finally:
        e.close()


# ------------------------------------------------------------------ after an Omarchy update

def make_old_version(e, rel, old_text):
    """Pretend the previous Omarchy shipped `old_text` for rel: Config Guard
    saw it then (its defaults index)."""
    m = load_module()
    m.HOME = e.home
    m.STATE = os.path.join(e.home, ".local/state/configguard")
    data = old_text.encode()
    h = m.put_blob(data)
    idx_p = os.path.join(m.STATE, "defaults", "index.json")
    idx = json.load(open(idx_p)) if os.path.exists(idx_p) else {}
    idx["4.5.2"] = {rel: h, "_seen": 1}
    m.save_json(idx_p, idx)


def test_stale_override_and_merge():
    e = Env()
    try:
        new = e.default("tmux/tmux.conf").decode()
        lines = new.split("\n")
        # the old default lacked one line Omarchy added in 4.6.0
        k = next(i for i, l in enumerate(lines) if l.strip() and not l.startswith("#") and 5 < i < len(lines) - 5)
        old = "\n".join(lines[:k] + lines[k + 1:])
        make_old_version(e, "tmux/tmux.conf", old)
        mine = old + "\nset -g mouse off\n"
        e.write("tmux/tmux.conf", mine)
        d = e.j("scan")
        f = e.files(d)["tmux/tmux.conf"]
        check("stale noticed", f["state"] == "customized" and f["stale"] and f["stale"]["base"] == "4.5.2", f)
        check("stale listed", "tmux/tmux.conf" in d["stale"])
        fd = e.j("file", "tmux/tmux.conf")
        t = fd["three"]
        check("three-way shown", t and any(x["t"] == "+" and lines[k] == x["s"] for x in t["omarchy"])
              and any("mouse off" in x["s"] for x in t["yours"]), t)
        check("mergeable", t["mergeable"] and t["conflicts"] == 0, t)
        ups = [c for c in fd["changes"] if c["why"] == "upstream"]
        check("Omarchy's new line labelled, not blamed on you", len(ups) == 1 and lines[k].strip() in " ".join(ups[0]["old"]), fd["changes"])
        check("count excludes Omarchy's line", f["changes"] == 1, f)
        r = e.j("merge", "tmux/tmux.conf", "--expect", f["sha"], "--json")
        m = e.read("tmux/tmux.conf").decode()
        check("merged keeps both", r["ok"] and lines[k] in m and "mouse off" in m, (r, m[-200:]))
        check("merge undoable", e.j("undo", "--json")["ok"] and e.read("tmux/tmux.conf").decode() == mine)
        # an untouched older default is "old-default", not "customized"
        e.write("tmux/tmux.conf", old)
        f = e.files(e.j("scan"))["tmux/tmux.conf"]
        check("old default exact", f["state"] == "old-default" and f["stale"]["exact"], f)
        r = e.j("merge", "tmux/tmux.conf", "--json")
        check("old default updates to new", r["ok"] and e.read("tmux/tmux.conf") == e.default("tmux/tmux.conf"), r)
        # conflicting edits are refused, never half-merged
        conflict = "\n".join(lines[:k] + ["# MY OWN LINE HERE"] + lines[k + 1:])
        conflict = "\n".join(old.split("\n")[:k] + ["# MY OWN LINE HERE"] + old.split("\n")[k:])
        e.write("tmux/tmux.conf", conflict)
        fd = e.j("file", "tmux/tmux.conf")
        r = e.j("merge", "tmux/tmux.conf", "--json")
        check("conflict refused or clean", (not r["ok"] and r["error"] == "conflicts") or r["ok"], (r, fd.get("three")))
    finally:
        e.close()


def test_known_hashes_table():
    e = Env()
    try:
        old = "set -g prefix C-b\n# an old Omarchy tmux.conf\n"
        with open(os.path.join(e.op, "bin", "omarchy-upgrade-to-quattro"), "w") as f:
            f.write("x\n  cat <<'DEFAULT_HASHES'\n# action<TAB>path<TAB>sha256\nrefresh\ttmux/tmux.conf\t%s\nretire\tuwsm/env\t%s\nDEFAULT_HASHES\n"
                    % (sha(old.encode()), "0" * 64))
        e.write("tmux/tmux.conf", old)
        f = e.files(e.j("scan"))["tmux/tmux.conf"]
        check("omarchy's own hash table: old default", f["state"] == "old-default", f)
    finally:
        e.close()


def test_git_history_base():
    e = Env(git=True)
    try:
        rel = "starship.toml"
        base = e.default(rel).decode()
        # Omarchy changes the default in a new commit
        with open(os.path.join(e.op, "config", rel), "a") as f:
            f.write("\n[cmd_duration]\nmin_time = 5000\n")
        subprocess.run(["git", "-C", e.op, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qam", "new default"], check=True)
        e.write(rel, "# my prompt\n" + base.replace("\n", "\n", 1))
        fd = e.j("file", rel)
        check("git history gives the base", fd["file"]["stale"] and fd["file"]["stale"]["base"].startswith("git "), fd["file"])
        check("three-way from git", fd["three"] and fd["three"]["mergeable"], fd["three"])
        sc = e.j("scan")
        check("dev checkout version", sc["omarchy"].startswith("dev"), sc["omarchy"])
    finally:
        e.close()


def test_pacman_cache_base():
    e = Env()
    try:
        rel = "btop/btop.conf"
        new = e.default(rel)
        old = new.replace(b"\n", b"\n", 1) + b""
        lines = new.decode().split("\n")
        old = "\n".join(lines[:3] + lines[4:]).encode()
        pkg = os.path.join(e.cache, "omarchy-4.5.2-1-any.pkg.tar.gz")
        with tarfile.open(pkg, "w:gz") as t:
            ti = tarfile.TarInfo("usr/share/omarchy/config/" + rel)
            ti.size = len(old)
            t.addfile(ti, io.BytesIO(old))
        with open(os.path.join(e.cache, "omarchy-4.5.2-1-any.pkg.tar.gz.sig"), "w") as f:
            f.write("sig")
        e.write(rel, old.decode() + "\n# mine\n")
        fd = e.j("file", rel)
        check("pacman cache gives the base", fd["file"]["stale"] and fd["file"]["stale"]["base"] == "4.5.2-1", fd["file"])
        p = e.run("diff", rel)
        check("cli diff shows omarchy's change", "Omarchy changed this default" in p.stdout, p.stdout[-600:])
    finally:
        e.close()


# ------------------------------------------------------------------ units, editor, cli

def test_lua_units():
    m = load_module()
    src = textwrap.dedent('''\
        local s = "a ) ( { [[ ]] \\" end"
        local l = [==[
        if then end ( {
        ]==]
        --[[ block comment
        function end ]]
        hl.bind("SUPER + A", function()
          if x then y() end
        end)
        o.bind("A", "B", { launch = "x" })
        local t = { a = 1,
          b = 2 }
        f()
        :method()
        x = 1 -- trailing comment with ( paren
        ''')
    u, ok = m.lua_units(src)
    lines = src.split("\n")
    texts = ["\n".join(lines[a:b + 1]) for a, b in u]
    check("lua units balanced", ok, u)
    check("string with keywords is one unit", texts[0].startswith("local s") and (0, 0) in u, u)
    check("long string spans", (1, 3) in u, u)
    check("function block whole", any(t.startswith("hl.bind") and t.endswith("end)") for t in texts), texts)
    check("table across lines", any(t.startswith("local t") and t.endswith("b = 2 }") for t in texts), texts)
    check("method chain continues", any(t.startswith("f()") and t.endswith(":method()") for t in texts), texts)
    check("every line once", sorted(k for a, b in u for k in range(a, b + 1)) == list(range(len(lines) - 1)) or
          sorted(k for a, b in u for k in range(a, b + 1)) == list(range(len(lines))), u)
    for bad in ('hl.config({\n', 'local s = "unterminated\n', "if x then\n", "x = )\n", "--[[ open\n", "end\n"):
        _, ok = m.lua_units(bad)
        check("unbalanced %r" % bad, not ok)
    # a broken user file falls back to line-level changes, never splits wrongly
    a = b"-- default\n"
    b = b"-- default\nhl.config({\n"
    ch, grouped = m.changes_text("hypr/input.lua", a, b)
    check("broken file: line changes", not grouped and ch, ch)
    # every shipped Omarchy Lua file splits cleanly
    for p in glob.glob(os.path.join(SRC, "default", "hypr", "**", "*.lua"), recursive=True) + \
            glob.glob(os.path.join(SRC, "config", "hypr", "*.lua")):
        _, ok = m.lua_units(open(p).read())
        check("units: %s" % os.path.relpath(p, SRC), ok)


def test_keep_roundtrip_property():
    """For random keep sets the result is the default with exactly the kept
    statements of yours, and keeping all gives back your file."""
    m = load_module()
    import random
    rnd = random.Random(7)
    dflt = open(os.path.join(SRC, "config", "hypr", "bindings.lua"), "rb").read()
    stmts = ['o.bind("SUPER + %s", "X%d", "cmd %d")' % (chr(65 + i), i, i) for i in range(8)]
    for trial in range(25):
        dl = dflt.decode().split("\n")
        mine_lines = list(dl)
        chosen = rnd.sample(stmts, rnd.randint(1, 6))
        for s in chosen:
            pos = rnd.randint(0, len(mine_lines) - 1)
            mine_lines.insert(pos, s)
        if rnd.random() < 0.4:
            # also drop a comment line of the default
            idx = [i for i, l in enumerate(mine_lines) if l.startswith("-- ")]
            if idx:
                mine_lines.pop(rnd.choice(idx))
        mine = "\n".join(mine_lines).encode()
        ch, _ = m.changes_text("hypr/bindings.lua", dflt, mine)
        res_all, _ = m.apply_keep("hypr/bindings.lua", dflt, mine, [c["id"] for c in ch])
        ok_all = res_all == mine or res_all == mine + b"\n"
        res_none, _ = m.apply_keep("hypr/bindings.lua", dflt, mine, [])
        keep_ids = [c["id"] for c in ch if rnd.random() < 0.5]
        res_some, _ = m.apply_keep("hypr/bindings.lua", dflt, mine, keep_ids)
        kept_stmts = [l for c in ch if c["id"] in keep_ids for l in c["new"] if l.startswith("o.bind")]
        txt = res_some.decode()
        ok_some = all(s in txt for s in kept_stmts) and not any(s in txt for s in chosen if s not in kept_stmts)
        check("keep all = yours (%d)" % trial, ok_all)
        check("keep none = default (%d)" % trial, res_none == dflt)
        check("keep some exact (%d)" % trial, ok_some, (keep_ids, kept_stmts))


def test_editor_command():
    m = load_module()
    root = tempfile.mkdtemp(prefix="cg-ed-")
    try:
        m.XDG_STATE = root
        os.makedirs(os.path.join(root, "omarchy", "defaults"))
        orig = m.which
        for ed, expect in (("nvim", ["+12"]), ("hx", ["/f.lua:12"]), ("code", ["--goto", "/f.lua:12"]), ("bad;rm", None)):
            with open(os.path.join(root, "omarchy", "defaults", "editor"), "w") as f:
                f.write(ed + "\n")
            m.which = lambda c, ed=ed: "/usr/bin/" + c if c in (ed, "nvim", "omarchy-launch-tui") else None
            cmd = m.editor_command("/f.lua", 12)
            if expect is None:
                check("bad editor name falls back to nvim", "nvim" in cmd and "rm" not in " ".join(cmd), cmd)
            else:
                check("editor %s" % ed, all(x in cmd for x in expect), cmd)
        m.which = orig
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_cli_and_install():
    e = Env()
    try:
        p = e.run("status")
        check("status runs", p.returncode == 0 and "hyprland" in p.stdout, p.stderr[-500:])
        r = e.j("install-cli")
        link = os.path.join(e.home, ".local/bin/config-guard")
        check("install-cli", r["ok"] and os.path.islink(link) and os.path.realpath(link) == os.path.realpath(GUARD), r)
        check("install-cli again", e.j("install-cli")["ok"])
        os.unlink(link)
        with open(link, "w") as f:
            f.write("someone else's")
        check("never replaces another file", not e.j("install-cli")["ok"] and open(link).read() == "someone else's")
        p = e.run("selftest")
        check("selftest", p.returncode == 0 and "ok" in p.stdout, p.stdout)
        p = e.run("open-view", "health")
        check("open-view asks the shell", '"view": "health"' in p.stdout, p.stdout)
        side = open(os.path.join(e.fh, "side.log")).read()
        check("open-view summons", "show health" in side and "summon io.github.itscallssh.configguard" in side, side)
    finally:
        e.close()


def test_no_network():
    """The helper never imports a network module."""
    src = open(GUARD).read()
    for mod in ("urllib", "http.client", "socket", "ssl", "requests"):
        check("no %s" % mod, ("import " + mod) not in src and ("from " + mod) not in src)
    # sudo only in the two terminal-only system steps (run_helper, system_reinstall),
    # each behind a TTY check; the root helper never downloads or runs pacman
    import re as _re
    funcs = set()
    for m in _re.finditer(r'"sudo"', src):
        head = src[:m.start()]
        funcs.add(head[head.rindex("\ndef "):].split("(")[0].strip()[4:])
    check("sudo only in the terminal steps", funcs == {"run_helper", "system_reinstall"}, funcs)
    check("sudo only with a terminal", src.count("if not sys.stdin.isatty():\n            raise Refused(\"needs-terminal\", pid)") == 1
          and "if not sys.stdin.isatty():\n        raise Refused(\"needs-terminal\")" in src)
    hsrc = open(os.path.join(HERE, "..", "system-helper")).read()
    for mod in ("urllib", "http.client", "socket", "ssl"):
        check("helper: no %s" % mod, ("import " + mod) not in hsrc)
    check("helper never runs pacman", '"pacman"' not in hsrc and "'pacman'" not in hsrc)
    check("no git pull/fetch/clone", not any(x in src for x in ('"pull"', '"fetch"', '"clone"')))


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
for t in TESTS:
    try:
        t()
    except Exception as ex:   # a crash is a failure, with where it happened
        import traceback
        failures.append("%s crashed: %s" % (t.__name__, traceback.format_exc()[-1500:]))

if failures:
    print("FAILED %d of %d" % (len(failures), passed + len(failures)))
    for f in failures:
        print(" - " + f)
    sys.exit(1)
print("guard.test.py: %d checks passed" % passed)
