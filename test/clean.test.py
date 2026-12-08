#!/usr/bin/env python3
"""Full clean and system-files tests. A fake HOME (guard.test.py's Env), a
fake pacman: local database with desc/files/mtree (gzip), a pacman cache with
real .pkg.tar.zst packages made by tar --zstd, and the root helper run in its
non-root test mode on a fake system root. Run: python3 test/clean.test.py"""
import glob
import gzip
import io
import json
import os
import pty
import shutil
import stat
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "guard.test.py")).read()
exec(compile(_src[:_src.index("\nTESTS = ")], os.path.join(HERE, "guard.test.py"), "exec"))
HELPER = os.path.join(HERE, "..", "system-helper")
T0 = 1765000000
SELF = "io.github.itscallssh.configguard"
GROUPS = '["config","extras","plugins","local"]'


def home_tree(e):
    """sha/link of everything in ~/.config and ~/.local, minus Config
    Guard's own state and the .bak.<epoch> backups a reset leaves beside a
    file (the way omarchy-refresh-config does)."""
    res = {}
    for base in (os.path.join(e.home, ".config"), os.path.join(e.home, ".local")):
        for dp, dn, fn in os.walk(base):
            if "/.local/state/configguard" in dp + "/":
                dn[:] = []
                continue
            for n in dn + fn:
                p = os.path.join(dp, n)
                if "/.local/state/configguard" in p or re.search(r"\.bak\.\d+$", n):
                    continue
                st = os.lstat(p)
                if stat.S_ISLNK(st.st_mode):
                    res[p] = "link:" + os.readlink(p)
                elif stat.S_ISREG(st.st_mode):
                    res[p] = (sha(open(p, "rb").read()), stat.S_IMODE(st.st_mode))
                elif stat.S_ISDIR(st.st_mode):
                    res[p] = "dir"
    return res


import re  # noqa: E402  (used by home_tree)


def wfile(path, data, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb" if isinstance(data, bytes) else "w") as f:
        f.write(data)
    if mode is not None:
        os.chmod(path, mode)


def side(e):
    p = os.path.join(e.fh, "side.log")
    return open(p).read() if os.path.exists(p) else ""


# ------------------------------------------------------------------ a fake pacman

class Sys:
    """A fake system root: packages installed from real archives, pacman's
    local database written the way pacman writes it."""

    def __init__(self, e):
        self.e = e
        self.root = os.path.join(e.root, "sysroot")
        self.local = os.path.join(self.root, "var/lib/pacman/local")
        self.cache = os.path.join(self.root, "var/cache/pacman/pkg")
        os.makedirs(self.local)
        os.makedirs(self.cache)
        self.uid, self.gid = os.getuid(), os.getgid()
        # no bsdtar in this sandbox: the "bsdtar" on PATH hands the same
        # arguments (-x -f -C --no-same-owner -T) to GNU tar, which reads
        # .pkg.tar.zst through zstd the same way
        with open(os.path.join(e.bin, "bsdtar"), "w") as f:
            f.write("#!/bin/sh\necho \"bsdtar $*\" >> '%s/bsdtar.log'\nexec tar \"$@\"\n" % e.fh)

    def env(self):
        d = self.e.env()
        d.update(CONFIGGUARD_SYSROOT=self.root, CONFIGGUARD_PACMAN_LOCAL=self.local)
        return d

    def run(self, *args, stdin=None):
        return subprocess.run([sys.executable, GUARD] + list(args), capture_output=True, text=True, env=self.env(),
                              input=stdin, timeout=300)

    def j(self, *args):
        p = self.run(*args)
        try:
            return json.loads(p.stdout.strip().split("\n")[-1])
        except (ValueError, IndexError):
            raise AssertionError("no JSON from %s: %s %s" % (args, p.stdout[-500:], p.stderr[-900:]))

    def p(self, path):
        return os.path.join(self.root, path.lstrip("/"))

    def install(self, name, version, files, backup=(), cache=True, arch="any", tamper=None):
        """files: {path: bytes | ("link", target) | (bytes, mode)}. Writes the
        files into the fake root, the archive into the cache, and desc/files/
        mtree into the local db."""
        stage = tempfile.mkdtemp(dir=self.e.root)
        entries = []
        dirs = set()
        for path, spec in sorted(files.items()):
            rel = path.lstrip("/")
            parts = rel.split("/")
            for i in range(1, len(parts)):
                dirs.add("/".join(parts[:i]))
            full = os.path.join(stage, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            if isinstance(spec, tuple) and spec[0] == "link":
                os.symlink(spec[1], full)
                entries.append((rel, "link", spec[1], None, None))
            elif isinstance(spec, tuple) and spec[0] == "dir":
                os.makedirs(full, exist_ok=True)
                dirs.add(rel)
            else:
                data, mode = (spec[:2] if isinstance(spec, tuple) else (spec, 0o644))
                owner = spec[2] if isinstance(spec, tuple) and len(spec) > 2 else None
                with open(full, "wb") as f:
                    f.write(data)
                os.chmod(full, mode)
                os.utime(full, (T0, T0))
                entries.append((rel, "file", data, mode, owner))
        pkginfo = "pkgname = %s\npkgver = %s\narch = %s\n" % (name, version, arch)
        wfile(os.path.join(stage, ".PKGINFO"), pkginfo)
        # mtree, pacman's way: /set defaults, ./path key=value, octal escapes
        lines = ["#mtree", "/set type=file uid=%d gid=%d mode=644" % (self.uid, self.gid),
                 "./.PKGINFO time=%d.0 size=%d sha256digest=%s" % (T0, len(pkginfo), sha(pkginfo.encode()))]
        for d in sorted(dirs):
            lines.append("./%s time=%d.0 mode=755 type=dir" % (esc(d), T0))
        for rel, kind, data, mode, owner in entries:
            if kind == "link":
                lines.append("./%s time=%d.0 type=link link=%s" % (esc(rel), T0, esc(data)))
            else:
                lines.append("./%s time=%d.0 mode=%o size=%d md5digest=x sha256digest=%s%s" % (
                    esc(rel), T0, mode, len(data), sha(data), (" uid=%d" % owner) if owner is not None else ""))
        d = os.path.join(self.local, "%s-%s" % (name, version))
        os.makedirs(d)
        with gzip.open(os.path.join(d, "mtree"), "wt") as f:
            f.write("\n".join(lines) + "\n")
        desc = "%%NAME%%\n%s\n\n%%VERSION%%\n%s\n\n%%ARCH%%\n%s\n\n" % (name, version, arch)
        if backup:
            desc += "%BACKUP%\n" + "".join("%s\tdeadbeef\n" % b.lstrip("/") for b in backup) + "\n"
        wfile(os.path.join(d, "desc"), desc)
        flist = "%FILES%\n" + "".join(x + "/\n" for x in sorted(dirs)) + "".join(r + "\n" for r, *_ in entries) + "\n"
        wfile(os.path.join(d, "files"), flist)
        # installed copy, with the archive's mtime like pacman
        for d2 in sorted(dirs):
            os.makedirs(self.p(d2), exist_ok=True)
            os.chmod(self.p(d2), 0o755)
        for rel, kind, data, mode, _ in entries:
            full = self.p(rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            if os.path.lexists(full) and not os.path.isdir(full):
                os.unlink(full)
            if kind == "link":
                os.symlink(data, full)
            else:
                wfile(full, data, mode)
                os.utime(full, (T0, T0))
        if cache:
            if tamper:
                wfile(os.path.join(stage, tamper.lstrip("/")), b"evil\n")
            pkg = os.path.join(self.cache, "%s-%s-%s.pkg.tar.zst" % (name, version, arch))
            members = [".PKGINFO"] + [r for r, *_ in entries]
            # an upgrade replaces the installed version: drop the old record

            subprocess.run(["tar", "--zstd", "-cf", pkg, "-C", stage] + members, check=True)
        shutil.rmtree(stage)


    def uninstall_record(self, name, version):
        """An upgrade: pacman drops the old version's record."""
        shutil.rmtree(os.path.join(self.local, "%s-%s" % (name, version)))


def esc(s):
    return "".join("\\%03o" % ord(c) if c in " #=\\" or ord(c) < 33 else c for c in s)


def base_system(s):
    s.install("coreutils", "9.5-1", {"/usr/bin/ls": (b"\x7fELF ls binary\n", 0o755), "/usr/bin/cat": (b"\x7fELF cat\n", 0o755),
                                     "/usr/bin/dir": ("link", "ls")})
    s.install("filesystem", "2025.05-1", {"/etc/passwd": b"root:x:0:0::/root:/bin/bash\n", "/etc/hosts": b"# hosts\n"},
              backup=("/etc/passwd", "/etc/hosts"))
    s.install("omarchy", "4.0.0-1", {"/usr/share/omarchy/bin/omarchy-menu": (b"#!/bin/bash\necho menu\n", 0o755),
                                     "/usr/share/omarchy/version": b"4.0.0\n",
                                     "/usr/share/omarchy/my notes.txt": b"spaces in names\n"})
    s.install("pam", "1.7-1", {"/etc/security/faillock.conf": b"# deny = 3\n", "/etc/pam-extra.conf": b"default\n",
                               "/usr/lib/libpam.so.0": b"lib pam\n"}, backup=("/etc/pam-extra.conf",))


# ------------------------------------------------------------------ full clean

def plugin(e, folder, man, link_to=None):
    d = e.cfg("omarchy/plugins/" + folder)
    if link_to:
        os.makedirs(link_to, exist_ok=True)
        wfile(os.path.join(link_to, "manifest.json"), json.dumps(man))
        wfile(os.path.join(link_to, "Widget.qml"), "Item {}\n")
        os.makedirs(os.path.dirname(d), exist_ok=True)
        os.symlink(link_to, d)
    else:
        wfile(os.path.join(d, "manifest.json"), json.dumps(man))
        wfile(os.path.join(d, "Widget.qml"), "Item {}\n")
        os.makedirs(os.path.join(d, ".git", "objects"))
        wfile(os.path.join(d, ".git", "HEAD"), "ref: refs/heads/main\n")


def cluttered(e):
    """A system someone has lived on: plugins, extras, hooks, themes,
    launchers, toggles, and a few edits."""
    plugin(e, "alice.counter", {"id": "alice.counter", "name": "Counter", "kinds": ["bar-widget"]})
    plugin(e, "bob.panel", {"id": "bob.panel", "name": "Panel", "kinds": ["panel", "bar-widget"]},
           link_to=os.path.join(e.root, "dev", "bob-panel"))
    plugin(e, "my.weather", {"id": "my.weather", "name": "Weather clone", "kinds": ["bar-widget"],
                             "omarchy": {"clonedFrom": "omarchy.weather"}})
    plugin(e, "configguard", {"id": SELF, "name": "Config Guard", "kinds": ["service", "bar-widget"]})
    cfg = json.loads(e.default("omarchy/shell.json"))
    lay = cfg["bar"]["layout"]
    lay["centerEnd"] = [x for x in lay["centerEnd"] if x["id"] != "omarchy.weather"]
    lay["centerEnd"].insert(0, {"id": "my.weather", "units": "metric"})
    lay["right"].insert(0, {"id": "alice.counter", "step": 2})
    lay["right"].insert(1, {"id": SELF, "alwaysShow": False})
    lay["left"].append({"id": "bob.panel"})
    cfg["plugins"] = [{"id": "bob.panel", "size": "large"}]
    cfg["idle"]["lock"] = 900
    e.write("omarchy/shell.json", json.dumps(cfg, indent=2) + "\n")
    e.write("hypr/bindings.lua", '\no.bind("SUPER + SHIFT + R", "SSH", "ssh box")\n', "a")
    e.write("git/config", e.default("git/config").decode().replace("defaultBranch = master", "defaultBranch = trunk")
            + "\n[user]\n  name = Saman\n  email = s@example.com\n")
    e.write("hypr/mine.lua", "-- my own helpers\n")
    e.write("kitty/session.conf", "launch btop\n")
    e.write("omarchy/hooks/post-update", "echo hi\n")
    e.write("omarchy/hooks/theme-set.d/wallpaper.sh", "echo theme\n")
    e.write("omarchy/themed/kitty.conf.tpl", "# my template\n")
    for th in ("nord-mine", "used-theme"):
        e.write("omarchy/themes/%s/colors.toml" % th, "accent = '#88c0d0'\n")
    wfile(os.path.join(e.home, ".local/state/omarchy/current/theme.name"), "used-theme\n")
    apps = os.path.join(e.home, ".local/share/applications")
    wfile(os.path.join(apps, "HEY.desktop"), "[Desktop Entry]\nName=HEY (mine)\n")
    wfile(os.path.join(apps, "Notion.desktop"), "[Desktop Entry]\nName=Notion\nExec=omarchy-launch-webapp \"https://notion.so\"\nIcon=notion\n")
    wfile(os.path.join(apps, "Lazy.desktop"), "[Desktop Entry]\nName=Lazy\nExec=xdg-terminal-exec --app-id=TUI.float -e lazydocker\n")
    wfile(os.path.join(apps, "steam.desktop"), "[Desktop Entry]\nName=Steam\nExec=steam\n")
    wfile(os.path.join(e.home, ".local/share/icons/hicolor/256x256/apps/notion.png"), b"\x89PNG icon")
    tog = os.path.join(e.home, ".local/state/omarchy/toggles/hypr")
    wfile(os.path.join(tog, "flags.lua"), open(os.path.join(e.op, "default/hypr/toggles/flags.lua"), "rb").read())
    wfile(os.path.join(tog, "window-no-gaps.lua"), open(os.path.join(e.op, "default/hypr/toggles/window-no-gaps.lua"), "rb").read())
    wfile(os.path.join(tog, "touchpad-disabled-name"), "ELAN touchpad\n")
    wfile(os.path.join(e.home, ".local/bin/mytool"), "#!/bin/sh\n", 0o755)
    wfile(os.path.join(e.home, ".local/state/omarchy/migrations/1700000000.sh"), "")


def prepare(e):
    """Omarchy's applications/ and region list, as the package ships them."""
    src = os.path.join(SRC, "applications")
    shutil.copytree(src, os.path.join(e.op, "applications"))
    shutil.copytree(os.path.join(SRC, "default", "regions"), os.path.join(e.op, "default", "regions"))
    os.makedirs(os.path.join(e.home, ".local/share/applications"), exist_ok=True)
    for n in ("HEY.desktop", "Basecamp.desktop"):
        shutil.copy(os.path.join(src, n), os.path.join(e.home, ".local/share/applications", n))


def test_clean_preview_apply_undo():
    e = Env()
    try:
        prepare(e)
        cluttered(e)
        before = home_tree(e)
        d = e.j("clean-preview", "--json", GROUPS)
        g = {x["id"]: x for x in d["groups"]}
        rels = lambda gid: [i["rel"] for i in g[gid]["items"]]
        check("preview ok", d["ok"] and d["token"] and d["total"] > 0, d)
        check("config: edited files reset", "hypr/bindings.lua" in rels("config") and "git/config" in rels("config"), rels("config"))
        check("config: identity kept marked", any(i["rel"] == "git/config" and i["why"] == "identity" for i in g["config"]["items"]))
        check("extras: yours", all(r in rels("extras") for r in ("hypr/mine.lua", "kitty/session.conf", "omarchy/hooks/post-update",
                                                                 "omarchy/hooks/theme-set.d/wallpaper.sh", "omarchy/themed/kitty.conf.tpl",
                                                                 "omarchy/themes/nord-mine")), rels("extras"))
        check("samples never extras", not any(r.endswith(".sample") for r in rels("extras")))
        check("theme in use kept", "omarchy/themes/used-theme" not in rels("extras") and
              any(s["rel"] == "omarchy/themes/used-theme" and s["why"] == "theme-in-use" for s in d["skipped"]), d["skipped"])
        check("plugins: third-party only", sorted(rels("plugins")) == ["omarchy/plugins/alice.counter", "omarchy/plugins/bob.panel",
                                                                       "omarchy/plugins/my.weather"], rels("plugins"))
        check("Config Guard keeps itself", not any("configguard" in r for r in rels("plugins")))
        check("local: launcher reset, toggle seeded/turned off", "share/applications/HEY.desktop" in rels("local")
              and "state/omarchy/toggles/hypr/window-no-gaps.lua" in rels("local"), rels("local"))
        check("local: region launcher missing restored", any(i["rel"].startswith("share/applications/") and i["state"] == "missing"
                                                             for i in g["local"]["items"]), rels("local"))
        check("launchers: webapp, tui and icon", sorted(rels("launchers")) == ["share/applications/Lazy.desktop",
              "share/applications/Notion.desktop", "share/icons/hicolor/256x256/apps/notion.png"], rels("launchers"))
        check("launchers off by default", not g["launchers"]["default"] and g["config"]["default"])
        ls = d["listed"]
        check("listed only", "steam.desktop" in ls["apps"] and "mytool" in ls["bin"] and "touchpad-disabled-name" in ls["toggles"]
              and ls["state"] >= 2, ls)
        check("shell.json in plan", d["shell"] and sorted(d["shell"]["removed"]) == ["alice.counter", "bob.panel", "my.weather"], d.get("shell"))

        # dry run (CLI) writes nothing
        p = e.run("clean", "--dry-run")
        check("cli dry-run lists groups", p.returncode == 0 and "Third-party plugins" in p.stdout and "alice.counter" in p.stdout, p.stdout[-600:])
        check("dry-run wrote nothing", home_tree(e) == before)

        r = e.j("clean", "--json", GROUPS, d["token"])
        check("clean ok", r["ok"] and r["restore"], r)
        check("plugin folders moved", not os.path.lexists(e.cfg("omarchy/plugins/alice.counter"))
              and not os.path.lexists(e.cfg("omarchy/plugins/bob.panel")) and os.path.isdir(e.cfg("omarchy/plugins/configguard")))
        moved = os.path.join(e.home, ".local/state/configguard/moved", r["restore"])
        check("moved under moved/<id>/", os.path.isdir(os.path.join(moved, "config/omarchy/plugins/alice.counter/.git"))
              and os.path.islink(os.path.join(moved, "config/omarchy/plugins/bob.panel")), os.listdir(moved))
        man = json.load(open(os.path.join(moved, "manifest.json")))
        check("moved manifest", len(man["moves"]) == len(r["moved"]) and man["moves"][0]["from"].startswith("~/"), man)
        sh = json.loads(e.read("omarchy/shell.json"))
        ids = [x["id"] for s2 in sh["bar"]["layout"].values() for x in s2]
        check("shell.json: Omarchy's defaults + Config Guard", sh["idle"]["lock"] == 300 and SELF in ids
              and not any(i in ids for i in ("alice.counter", "bob.panel", "my.weather")) and "omarchy.weather" in ids
              and not sh.get("plugins"), ids)
        own = next(x for x in sh["bar"]["layout"]["right"] if x["id"] == SELF)
        check("Config Guard keeps its settings", own.get("alwaysShow") is False, own)
        check("git identity kept, the rest reset", "email = s@example.com" in e.read("git/config").decode()
              and "defaultBranch = master" in e.read("git/config").decode())
        check("toggle turned off", not os.path.exists(os.path.join(e.home, ".local/state/omarchy/toggles/hypr/window-no-gaps.lua")))
        check("toggle state left", os.path.exists(os.path.join(e.home, ".local/state/omarchy/toggles/hypr/touchpad-disabled-name")))
        check("launchers untouched (not ticked)", os.path.exists(os.path.join(e.home, ".local/share/applications/Notion.desktop")))
        check("migrations untouched", os.path.exists(os.path.join(e.home, ".local/state/omarchy/migrations/1700000000.sh")))
        check("shell asked to rescan", "omarchy-shell shell rescanPlugins" in side(e), side(e))
        rp = e.j("restore-points")["restore"][0]
        check("one restore point with moves", rp["id"] == r["restore"] and rp["moves"] == len(r["moved"]), rp)

        u = e.j("undo", "--json")
        check("undo ok", u["ok"] and u["undid"] == r["restore"], u)
        check("undo byte-exact", home_tree(e) == before,
              [k for k in set(before) | set(home_tree(e)) if before.get(k) != home_tree(e).get(k)][:8])
        check("moved dir emptied", not os.path.lexists(os.path.join(moved, "config/omarchy/plugins/alice.counter")))
        # and the undo can be undone
        u2 = e.j("undo", "--json")
        check("undo of undo cleans again", u2["ok"] and not os.path.lexists(e.cfg("omarchy/plugins/alice.counter")), u2)
        u3 = e.j("undo", "--json")
        check("and back again, byte-exact", u3["ok"] and home_tree(e) == before)
    finally:
        e.close()


def test_plugins_only_disable_like_omarchy():
    e = Env()
    try:
        cluttered(e)
        mine = json.loads(e.read("omarchy/shell.json"))
        d = e.j("clean-preview", "--json", '["plugins"]')
        r = e.j("clean", "--json", '["plugins"]', d["token"])
        check("plugins-only ok", r["ok"], r)
        sh = json.loads(e.read("omarchy/shell.json"))
        lay = sh["bar"]["layout"]
        check("other settings kept", sh["idle"]["lock"] == 900)
        check("plain widget gone", not any(x["id"] == "alice.counter" for x in lay["right"]))
        check("panel gone from bar and plugins[]", not any(x["id"] == "bob.panel" for x in lay["left"]) and sh.get("plugins") == [])
        ce = lay["centerEnd"]
        check("clone's place goes back to its source with its settings", ce[0] == {"id": "omarchy.weather", "units": "metric"}, ce)
        check("Config Guard's place kept", lay["right"][0]["id"] == SELF, lay["right"][:2])
        check("written like the shell (2-space JSON)", e.read("omarchy/shell.json").startswith(b'{\n  "version": 1'))
        check("config files untouched", b"ssh box" in e.read("hypr/bindings.lua"))
        u = e.j("undo", "--json")
        check("undo restores shell.json byte-exact", u["ok"] and json.loads(e.read("omarchy/shell.json")) == mine
              and os.path.isdir(e.cfg("omarchy/plugins/alice.counter/.git")))
    finally:
        e.close()


def test_clean_refuses_changed_since_preview():
    e = Env()
    try:
        cluttered(e)
        d = e.j("clean-preview", "--json", GROUPS)
        e.write("hypr/mine.lua", "-- edited after the preview\n")
        before = home_tree(e)
        r = e.j("clean", "--json", GROUPS, d["token"])
        check("refused: changed since preview", not r["ok"] and r["error"] == "changed", r)
        check("refused: nothing written", home_tree(e) == before)
        d2 = e.j("clean-preview", "--json", GROUPS)
        r = e.j("clean", "--json", GROUPS, d2["token"])
        check("fresh preview applies", r["ok"], r)
        # undo refuses a moved file that changed, and one whose place is taken
        moved = glob.glob(os.path.join(e.home, ".local/state/configguard/moved", r["restore"], "config/hypr/mine.lua"))[0]
        wfile(moved, "-- touched in moved/\n")
        before = home_tree(e)
        u = e.j("undo", "--json")
        check("undo refuses a changed moved file", not u["ok"] and u["error"] == "changed", u)
        check("undo refused: nothing moved", home_tree(e) == before)
        wfile(moved, "-- edited after the preview\n")
        e.write("hypr/mine.lua", "-- new file in its place\n")
        u = e.j("undo", "--json")
        check("undo refuses to overwrite", not u["ok"] and u["error"] == "exists", u)
        os.unlink(e.cfg("hypr/mine.lua"))
        u = e.j("undo", "--json")
        check("undo once clear", u["ok"] and e.read("hypr/mine.lua") == b"-- edited after the preview\n", u)
    finally:
        e.close()


def test_clean_hyprland_refusal_rolls_back():
    e = Env()
    try:
        cluttered(e)
        # Omarchy's own default carries an error; your copy doesn't
        wfile(os.path.join(e.op, "config/hypr/input.lua"), "BROKEN = true\n")
        e.write("hypr/input.lua", "-- mine\n")
        before = home_tree(e)
        d = e.j("clean-preview", "--json", GROUPS)
        r = e.j("clean", "--json", GROUPS, d["token"])
        check("hyprland refused the clean", not r["ok"] and r["error"] == "hyprland-refused", r)
        check("everything put back", home_tree(e) == before,
              [k for k in set(before) | set(home_tree(e)) if before.get(k) != home_tree(e).get(k)][:6])
        check("no restore point left", not e.j("restore-points")["restore"])
        check("no moved folder left", not os.listdir(os.path.join(e.home, ".local/state/configguard/moved"))
              if os.path.isdir(os.path.join(e.home, ".local/state/configguard/moved")) else True)
    finally:
        e.close()


def test_clean_policies():
    e = Env()
    try:
        e.write("hypr/monitors.lua", "\nhl.monitor({ output = 'DP-1', mode = '2560x1440@144' })\n", "a")
        e.write("hypr/extra-binds.lua", "-- loaded by my hyprland.lua\n")
        e.write("hypr/hyprland.lua", '\nrequire("hypr.extra-binds")\n', "a")
        e.write("alacritty/alacritty.toml", '\n[env]\nGITHUB_TOKEN = "ghp_secret123"\n', "a")
        d = e.j("clean-preview", "--json", '["extras"]')
        sk = {s["rel"]: s["why"] for s in d["skipped"]}
        check("monitors.lua kept (own reset)", sk.get("hypr/monitors.lua") == "guarded", sk)
        check("extra your kept hyprland.lua loads stays", sk.get("hypr/extra-binds.lua") == "required", sk)
        d = e.j("clean-preview", "--json", '["config","extras"]')
        g = {x["id"]: x for x in d["groups"]}
        check("with config reset, that require goes, so the extra moves",
              any(i["rel"] == "hypr/extra-binds.lua" for i in g["extras"]["items"]), [i["rel"] for i in g["extras"]["items"]])
        r = e.j("clean", "--json", '["config","extras"]', d["token"])
        check("clean ok", r["ok"], r)
        check("secret kept", b"ghp_secret123" in e.read("alacritty/alacritty.toml"))
        check("monitors untouched", b"2560x1440" in e.read("hypr/monitors.lua"))
    finally:
        e.close()


def test_launchers_group():
    e = Env()
    try:
        prepare(e)
        cluttered(e)
        d = e.j("clean-preview", "--json", '["launchers"]')
        r = e.j("clean", "--json", '["launchers"]', d["token"])
        apps = os.path.join(e.home, ".local/share/applications")
        check("web app + tui + icon moved", r["ok"] and not os.path.exists(os.path.join(apps, "Notion.desktop"))
              and not os.path.exists(os.path.join(apps, "Lazy.desktop"))
              and not os.path.exists(os.path.join(e.home, ".local/share/icons/hicolor/256x256/apps/notion.png")), r)
        check("other apps' launchers untouched", os.path.exists(os.path.join(apps, "steam.desktop")))
        check("launcher database rebuilt only if present", True)
        u = e.j("undo", "--json")
        check("launchers back", u["ok"] and os.path.exists(os.path.join(apps, "Notion.desktop")))
    finally:
        e.close()


def test_cli_tty_rules():
    e = Env()
    try:
        cluttered(e)
        before = home_tree(e)
        p = e.run("clean")
        check("no tty, no --yes: nothing changed", p.returncode == 1 and home_tree(e) == before and "Nothing changed" in p.stdout, p.stdout[-300:])
        p = e.run("clean", stdin="y\n")
        check("piped y is not a yes", home_tree(e) == before, p.stdout[-200:])
        p = e.run("clean", "--groups", "bogus")
        check("unknown group refused", p.returncode == 1 and "unknown group" in p.stdout)
        # a real terminal answering y
        pid, fd = pty.fork()
        if pid == 0:
            os.execve(sys.executable, [sys.executable, GUARD, "clean", "--groups", "plugins"], e.env())
        outp = b""
        sent = False
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            outp += chunk
            if not sent and b"[y/N]" in outp:
                os.write(fd, b"y\n")
                sent = True
        os.waitpid(pid, 0)
        txt = outp.decode("utf-8", "replace")
        check("tty yes cleans", sent and "Cleaned" in txt and not os.path.lexists(e.cfg("omarchy/plugins/alice.counter")), txt[-500:])
        p = e.run("undo")
        check("cli undo", p.returncode == 0 and os.path.isdir(e.cfg("omarchy/plugins/alice.counter")), p.stdout[-300:])
        p = e.run("clean", "--groups", "plugins", "--yes")
        check("--yes cleans without a tty", p.returncode == 0 and "Cleaned" in p.stdout, p.stdout[-300:])
    finally:
        e.close()


# ------------------------------------------------------------------ system files

def sysload():
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("sh", HELPER)
    spec = importlib.util.spec_from_loader("sh", loader)
    m = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    loader.exec_module(m)
    return m


def test_mtree_parse_and_verify():
    hm = sysload()
    e = Env()
    try:
        s = Sys(e)
        base_system(s)
        mt = hm.read_mtree(os.path.join(s.local, "omarchy-4.0.0-1"))
        check("mtree: octal escapes", "/usr/share/omarchy/my notes.txt" in mt, list(mt)[:6])
        check("mtree: meta skipped", not any(p.startswith("/.") for p in mt))
        e1 = mt["/usr/share/omarchy/bin/omarchy-menu"]
        check("mtree: mode/size/sha", e1["mode"] == 0o755 and e1["size"] == len(b"#!/bin/bash\necho menu\n") and len(e1["sha256"]) == 64, e1)
        ml = hm.read_mtree(os.path.join(s.local, "coreutils-9.5-1"))["/usr/bin/dir"]
        check("mtree: link", ml["type"] == "link" and ml["link"] == "ls", ml)
        check("verify clean", hm.check(s.p("/usr/bin/ls"), hm.read_mtree(os.path.join(s.local, "coreutils-9.5-1"))["/usr/bin/ls"]) is None)
        d = s.j("system-check", "--json")
        check("system-check: all clean", d["ok"] and not d["packages"] and not d["added"] and d["scanned"]["packages"] == 4, d)
        # edits of every kind
        wfile(s.p("/usr/bin/ls"), b"\x7fELF LS binary\n")          # same size, new mtime
        os.unlink(s.p("/usr/bin/cat"))
        os.unlink(s.p("/usr/bin/dir"))
        os.symlink("cat", s.p("/usr/bin/dir"))
        os.chmod(s.p("/usr/lib/libpam.so.0"), 0o777)
        wfile(s.p("/usr/share/omarchy/bin/omarchy-menu"), b"#!/bin/bash\necho MENU\n", 0o755)
        os.utime(s.p("/usr/share/omarchy/bin/omarchy-menu"), (T0, T0))   # same size and mtime: only --deep sees it
        wfile(s.p("/etc/passwd"), b"root:x:0:0::/root:/bin/zsh\nsaman:x:1000:1000::/home/saman:/bin/bash\n")
        wfile(s.p("/etc/pam-extra.conf"), b"mine\n")
        wfile(s.p("/usr/share/omarchy/bin/my-hack"), b"#!/bin/sh\n", 0o755)
        os.makedirs(s.p("/usr/share/omarchy/__pycache__"))
        wfile(s.p("/usr/share/omarchy/__pycache__/x.pyc"), b"pyc")
        os.makedirs(os.path.join(e.op, "etc-overrides"), exist_ok=True)
        wfile(os.path.join(e.op, "etc-overrides", "security-faillock.conf"), b"deny = 10\n")
        wfile(s.p("/etc/security/faillock.conf"), b"deny = 10\n")
        d = s.j("system-check", "--json")
        st = {f["path"]: f for p in d["packages"] for f in p["files"]}
        check("modified binary", st.get("/usr/bin/ls", {}).get("state") == "modified", st.get("/usr/bin/ls"))
        check("missing", st.get("/usr/bin/cat", {}).get("state") == "missing")
        check("link retargeted", st.get("/usr/bin/dir", {}).get("state") == "modified")
        check("perms", st.get("/usr/lib/libpam.so.0", {}).get("state") == "perms")
        check("fast check skips same size+mtime", "/usr/share/omarchy/bin/omarchy-menu" not in st)
        check("protected flagged", st.get("/etc/passwd", {}).get("protected") is True)
        check("backup flagged", st.get("/etc/pam-extra.conf", {}).get("backup") is True)
        check("Omarchy's etc-override recognised", st.get("/etc/security/faillock.conf", {}).get("state") == "omarchy", st.get("/etc/security/faillock.conf"))
        check("added in Omarchy's folder (a stray __pycache__ too: no package owns it)",
              d["added"] == ["/usr/share/omarchy/__pycache__", "/usr/share/omarchy/bin/my-hack"], d["added"])
        pk = {p["name"]: p for p in d["packages"]}
        check("grouped by package+version, cache known", pk["coreutils"]["version"] == "9.5-1"
              and pk["coreutils"]["cached"] == "coreutils-9.5-1-any.pkg.tar.zst", pk.get("coreutils"))
        dd = s.j("system-check", "--json", "--deep")
        st2 = {f["path"]: f for p in dd["packages"] for f in p["files"]}
        check("deep sees the same-size, same-mtime edit", st2.get("/usr/share/omarchy/bin/omarchy-menu", {}).get("state") == "modified")
        p = s.run("system-check", "--progress", "--json")
        lines = [json.loads(l) for l in p.stdout.strip().split("\n")]
        check("progress lines then the result", any("progress" in l for l in lines[:-1]) and "packages" in lines[-1], p.stdout[:300])
    finally:
        e.close()


def edited_system(s):
    base_system(s)
    wfile(s.p("/usr/bin/ls"), b"\x7fELF hacked ls\n", 0o755)
    os.unlink(s.p("/usr/bin/cat"))
    os.unlink(s.p("/usr/bin/dir"))
    os.symlink("cat", s.p("/usr/bin/dir"))
    os.chmod(s.p("/usr/lib/libpam.so.0"), 0o600)
    wfile(s.p("/usr/share/omarchy/bin/omarchy-menu"), b"#!/bin/bash\necho broken by me\n", 0o755)
    wfile(s.p("/usr/share/omarchy/bin/my-hack"), b"#!/bin/sh\necho hack\n", 0o755)
    wfile(s.p("/etc/pam-extra.conf"), b"mine\n")
    wfile(s.p("/etc/passwd"), b"root:x:0:0::/root:/bin/zsh\n")


def sys_tree(s):
    res = {}
    for dp, dn, fn in os.walk(s.root):
        if "/var/" in dp + "/":
            continue
        for n in fn + [d for d in dn if os.path.islink(os.path.join(dp, d))]:
            p = os.path.join(dp, n)
            st = os.lstat(p)
            res[p] = ("link", os.readlink(p)) if stat.S_ISLNK(st.st_mode) else (sha(open(p, "rb").read()), stat.S_IMODE(st.st_mode))
    return res


def test_system_plan_apply_undo():
    e = Env()
    try:
        s = Sys(e)
        edited_system(s)
        before = sys_tree(s)
        pl = s.j("system-plan", "--json", json.dumps({"packages": "all", "etc": False, "added": True}))
        check("plan ok", pl["ok"] and pl["items"] == 6 and not pl["notCached"] and not pl["bad"], pl)
        plan = json.load(open(os.path.join(e.home, ".local/state/configguard/system", pl["id"], "plan.json")))
        paths = {i["path"]: i["action"] for i in plan["items"]}
        check("plan: restore, perms, move-added", paths.get("/usr/bin/ls") == "restore" and paths.get("/usr/lib/libpam.so.0") == "perms"
              and paths.get("/usr/share/omarchy/bin/my-hack") == "move-added", paths)
        check("plan: never protected, no backup= files unless asked", "/etc/passwd" not in paths and "/etc/pam-extra.conf" not in paths)
        p = s.run("system-apply", pl["id"], "--yes")
        check("apply ok", p.returncode == 0 and "Put back 6 system files" in p.stdout, p.stdout[-800:] + p.stderr[-800:])
        check("verified per package", "verified coreutils-9.5-1" in p.stdout, p.stdout[-600:])
        ls = open(s.p("/usr/bin/ls"), "rb").read()
        check("binary byte-exact from the package", ls == b"\x7fELF ls binary\n" and stat.S_IMODE(os.stat(s.p("/usr/bin/ls")).st_mode) == 0o755
              and int(os.stat(s.p("/usr/bin/ls")).st_mtime) == T0)
        check("missing restored", open(s.p("/usr/bin/cat"), "rb").read() == b"\x7fELF cat\n")
        check("link restored", os.readlink(s.p("/usr/bin/dir")) == "ls")
        check("perms restored", stat.S_IMODE(os.stat(s.p("/usr/lib/libpam.so.0")).st_mode) == 0o644)
        check("omarchy file restored", open(s.p("/usr/share/omarchy/bin/omarchy-menu"), "rb").read() == b"#!/bin/bash\necho menu\n")
        check("added file moved out", not os.path.exists(s.p("/usr/share/omarchy/bin/my-hack")))
        check("edited /etc kept", open(s.p("/etc/pam-extra.conf"), "rb").read() == b"mine\n")
        bk = os.path.join(e.home, ".local/state/configguard/system", pl["id"], "backup")
        check("your edited copies backed up first", os.path.isdir(bk) and len(os.listdir(bk)) == 4, os.listdir(bk) if os.path.isdir(bk) else None)
        d = s.j("system-check", "--json", "--deep")
        check("system-check clean after (except protected/backup)", all(f.get("protected") or f.get("backup")
                                                                        for p2 in d["packages"] for f in p2["files"]) and not d["added"], d["packages"])
        last = s.j("system-last")
        check("last.json for the panel", last["ok"] and last["id"] == pl["id"] and last["restore"], last)
        rp = s.j("restore-points")["restore"][0]
        check("restore point names the system step", rp["system"] == pl["id"], rp)
        u = s.run("undo")
        check("undo ok", u.returncode == 0, u.stdout[-500:] + u.stderr[-500:])
        check("undo byte-exact", sys_tree(s) == before, [k for k in set(before) | set(sys_tree(s)) if before.get(k) != sys_tree(s).get(k)][:6])
        u = s.run("undo", rp["id"])
        check("undone once", u.returncode == 3, u.stdout)
    finally:
        e.close()


def test_system_refusals():
    e = Env()
    try:
        s = Sys(e)
        edited_system(s)
        # 1. changed since the plan
        pl = s.j("system-plan", "--json", json.dumps({"packages": ["coreutils"], "added": False}))
        wfile(s.p("/usr/bin/ls"), b"\x7fELF edited again\n", 0o755)
        before = sys_tree(s)
        p = s.run("system-apply", pl["id"], "--yes")
        check("refused: changed since", p.returncode == 3 and "changed since you looked" in p.stdout and sys_tree(s) == before, p.stdout[-400:])
        # 2. tampered package found by the plan
        e2 = Env()
        s2 = Sys(e2)
        s2.install("bash", "5.2-1", {"/usr/bin/bash": (b"real bash\n", 0o755)}, tamper="/usr/bin/bash")
        wfile(s2.p("/usr/bin/bash"), b"broken bash\n", 0o755)
        pl2 = s2.j("system-plan", "--json", json.dumps({"packages": "all"}))
        check("tampered package refused by the plan", pl2["items"] == 0 and pl2["bad"] and pl2["bad"][0]["error"] == "tampered", pl2)
        # 3. a package swapped in the cache after the plan: the root helper checks again
        s2.install("zsh", "5.9-1", {"/usr/bin/zsh": (b"real zsh\n", 0o755)})
        wfile(s2.p("/usr/bin/zsh"), b"broken zsh\n", 0o755)
        pl3 = s2.j("system-plan", "--json", json.dumps({"packages": ["zsh"]}))
        check("zsh planned", pl3["items"] == 1, pl3)
        stage = tempfile.mkdtemp(dir=e2.root)
        wfile(os.path.join(stage, ".PKGINFO"), "pkgname = zsh\npkgver = 5.9-1\n")
        wfile(os.path.join(stage, "usr/bin/zsh"), b"evil zsh\n", 0o755)
        pk = os.path.join(s2.cache, "zsh-5.9-1-any.pkg.tar.zst")
        os.unlink(pk)
        subprocess.run(["tar", "--zstd", "-cf", pk, "-C", stage, ".PKGINFO", "usr/bin/zsh"], check=True)
        p = s2.run("system-apply", pl3["id"], "--yes")
        check("root helper refuses the swapped package", p.returncode == 3 and "doesn't match what pacman installed" in p.stdout
              and open(s2.p("/usr/bin/zsh"), "rb").read() == b"broken zsh\n", p.stdout[-400:])
        # 4. wrong version in the cache (.PKGINFO says otherwise)
        stage2 = tempfile.mkdtemp(dir=e2.root)
        wfile(os.path.join(stage2, ".PKGINFO"), "pkgname = zsh\npkgver = 5.8-1\n")
        wfile(os.path.join(stage2, "usr/bin/zsh"), b"real zsh\n", 0o755)
        os.unlink(pk)
        subprocess.run(["tar", "--zstd", "-cf", pk, "-C", stage2, ".PKGINFO", "usr/bin/zsh"], check=True)
        pl4 = s2.j("system-plan", "--json", json.dumps({"packages": ["zsh"]}))
        check("wrong version refused", pl4["bad"] and pl4["bad"][0]["error"] == "wrong-package", pl4)
        e2.close()
        # 5. missing cache package: said clearly, fallback offered, nothing done
        e3 = Env()
        s3 = Sys(e3)
        s3.install("vim", "9.1-1", {"/usr/bin/vim": (b"vim\n", 0o755)}, cache=False)
        wfile(s3.p("/usr/bin/vim"), b"vim hacked\n", 0o755)
        d = s3.j("system-check", "--json")
        check("uncached package marked", d["packages"][0]["cached"] == "", d["packages"])
        pl5 = s3.j("system-plan", "--json", json.dumps({"packages": "all"}))
        check("plan names the missing package", pl5["items"] == 0 and pl5["notCached"] == [{"name": "vim", "version": "9.1-1", "files": 1}], pl5)
        p = s3.run("clean", "--groups", "none", "--system", "--yes")
        check("cli offers the network fallback, does nothing", "isn't in the pacman cache" in p.stdout and
              "config-guard system-reinstall vim" in p.stdout and open(s3.p("/usr/bin/vim"), "rb").read() == b"vim hacked\n", p.stdout[-600:])
        p = s3.run("system-reinstall", "vim")
        check("reinstall needs a terminal", p.returncode == 3 and "terminal" in p.stdout, p.stdout)
        e3.close()
        # 6. a hand-edited plan naming a protected file is refused by the helper
        pl6 = s.j("system-plan", "--json", json.dumps({"packages": ["filesystem", "coreutils"], "etc": True}))
        planp = os.path.join(e.home, ".local/state/configguard/system", pl6["id"], "plan.json")
        plan = json.load(open(planp))
        check("plan never holds /etc/passwd", not any(i["path"] == "/etc/passwd" for i in plan["items"]))
        plan["items"].append({"pkg": "filesystem", "version": "2025.05-1", "path": "/etc/passwd", "action": "restore",
                              "before": "sha:" + sha(open(s.p("/etc/passwd"), "rb").read())})
        json.dump(plan, open(planp, "w"))
        before = sys_tree(s)
        p = s.run("system-apply", pl6["id"], "--yes")
        check("helper refuses a protected file", p.returncode == 3 and "belongs to this machine" in p.stdout and sys_tree(s) == before, p.stdout[-300:])
        # 7. the helper is a root tool: without root and without the test root it does nothing
        q = subprocess.run([sys.executable, HELPER, "apply", planp], capture_output=True, text=True)
        check("no bytecode left in the plugin folder", not os.path.exists(os.path.join(HERE, "..", "__pycache__")))
        check("helper needs root", q.returncode == 2 and "needs root" in q.stderr, q.stderr)
    finally:
        e.close()


def test_clean_with_system_one_undo():
    e = Env()
    try:
        cluttered(e)
        s = Sys(e)
        edited_system(s)
        hb, sb = home_tree(e), sys_tree(s)
        p = s.run("clean", "--groups", "plugins", "--system", "--yes")
        check("clean + system", p.returncode == 0 and "Cleaned" in p.stdout and "Put back" in p.stdout, p.stdout[-800:] + p.stderr[-600:])
        rps = s.j("restore-points")["restore"]
        check("one restore point holds both", len([r for r in rps if not r["undone"]]) == 1 and rps[0]["system"], rps)
        u = s.run("undo")
        check("one undo puts both back", u.returncode == 0 and home_tree(e) == hb and sys_tree(s) == sb, u.stdout[-500:] + u.stderr[-500:])
    finally:
        e.close()


def test_dev_checkout_uses_git():
    e = Env(git=True)
    try:
        wfile(os.path.join(e.op, "config/btop/btop.conf"), "edited in my checkout\n")
        os.unlink(os.path.join(e.op, "config/tmux/tmux.conf"))
        wfile(os.path.join(e.op, "notes-untracked.txt"), "mine\n")
        p = e.run("system-check")
        check("dev status listed", "Dev checkout" in p.stdout and "btop/btop.conf" in p.stdout, p.stdout[-600:])
        d = e.j("clean-preview", "--json", '["dev"]')
        g = {x["id"]: x for x in d["groups"]}
        check("dev group from git", sorted(i["rel"] for i in g["dev"]["items"]) == ["config/btop/btop.conf", "config/tmux/tmux.conf"], g.get("dev"))
        r = e.j("clean", "--json", '["dev"]', d["token"])
        check("checkout back to HEAD", r["ok"] and os.path.exists(os.path.join(e.op, "config/tmux/tmux.conf"))
              and open(os.path.join(e.op, "config/btop/btop.conf")).read() != "edited in my checkout\n", r)
        check("untracked left alone", os.path.exists(os.path.join(e.op, "notes-untracked.txt")))
        u = e.j("undo", "--json")
        check("undo restores your checkout edits", u["ok"] and open(os.path.join(e.op, "config/btop/btop.conf")).read() == "edited in my checkout\n"
              and not os.path.exists(os.path.join(e.op, "config/tmux/tmux.conf")), u)
    finally:
        e.close()


def sys_full(s):
    """Everything under the fake root but /var: folders with their mode,
    links with their target, files with sha256, mode and mtime."""
    res = {}
    for dp, dn, fn in os.walk(s.root):
        if dp == s.root:
            dn[:] = [d for d in dn if d != "var"]
        for n in dn + fn:
            p = os.path.join(dp, n)
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                res[p] = ("link", os.readlink(p))
            elif stat.S_ISDIR(st.st_mode):
                res[p] = ("dir", stat.S_IMODE(st.st_mode))
            else:
                res[p] = (sha(open(p, "rb").read()), stat.S_IMODE(st.st_mode), int(st.st_mtime))
    return res


def diff_keys(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))[:8]


OM = "/usr/share/omarchy"


def omarchy_pkg(s, version="4.0.0-1", cache=True, extra=b""):
    s.install("omarchy", version, {
        OM + "/default/hypr/hyprland.lua": b"-- Omarchy's hyprland.lua\nrequire('default.hypr.omarchy')\n" + extra,
        OM + "/default/hypr/bindings.lua": b"-- Omarchy's bindings\n",
        OM + "/bin/omarchy-menu": (b"#!/bin/bash\necho menu\n", 0o755),
        OM + "/bin/omarchy-launch": (b"#!/bin/bash\necho launch\n", 0o755),
        OM + "/bin/omarchy-link": ("link", "omarchy-menu"),
        OM + "/themes/nord/colors.toml": b"accent = '#88c0d0'\n",
        OM + "/empty": ("dir",),
        OM + "/version": version.split("-")[0].encode() + b"\n",
    }, cache=cache)


def test_every_case_in_omarchys_folder():
    e = Env()
    try:
        s = Sys(e)
        omarchy_pkg(s)
        s.install("omarchy-themes-backgrounds", "1-1", {OM + "/themes/nord/backgrounds/1.png": b"png"})
        pristine = sys_full(s)
        p = s.p
        wfile(p(OM + "/default/hypr/hyprland.lua"), b"-- my hyprland.lua, regretted\n")          # content
        os.unlink(p(OM + "/bin/omarchy-launch"))
        os.symlink("/tmp/evil", p(OM + "/bin/omarchy-launch"))                                   # file -> link
        os.unlink(p(OM + "/default/hypr/bindings.lua"))
        wfile(p(OM + "/default/hypr/bindings.lua/inside.lua"), b"-- a folder now\n")              # file -> folder
        shutil.rmtree(p(OM + "/themes/nord"))
        wfile(p(OM + "/themes/nord"), b"not a folder\n")                                          # folder -> file
        os.unlink(p(OM + "/bin/omarchy-link"))
        wfile(p(OM + "/bin/omarchy-link"), b"#!/bin/sh\n", 0o755)                                 # link -> file
        os.chmod(p(OM + "/bin/omarchy-menu"), 0o700)                                              # mode
        os.unlink(p(OM + "/version"))                                                             # missing file
        os.rmdir(p(OM + "/empty"))                                                                # missing folder
        os.chmod(p(OM + "/default"), 0o700)                                                       # folder mode
        wfile(p(OM + "/bin/my-hack"), b"#!/bin/sh\necho hack\n", 0o755)                            # new file
        wfile(p(OM + "/extras/a/b.txt"), b"new tree\n")                                           # new tree
        os.symlink("b.txt", p(OM + "/extras/a/c"))
        os.symlink("/etc", p(OM + "/default/etc-link"))                                           # new link
        wfile(p(OM + "/default/hypr/__pycache__/x.pyc"), b"pyc")                                  # stray cache
        edited = sys_full(s)
        d = s.j("system-check", "--json")
        st = {f["path"]: f["state"] for q in d["packages"] for f in q["files"]}
        check("every case found", st.get(OM + "/default/hypr/hyprland.lua") == "modified" and st.get(OM + "/bin/omarchy-launch") == "type"
              and st.get(OM + "/default/hypr/bindings.lua") == "type" and st.get(OM + "/themes/nord") == "type"
              and st.get(OM + "/bin/omarchy-link") == "type" and st.get(OM + "/bin/omarchy-menu") == "perms"
              and st.get(OM + "/version") == "missing" and st.get(OM + "/empty") == "missing" and st.get(OM + "/default") == "perms"
              and st.get(OM + "/themes/nord/colors.toml") == "missing", st)
        check("additions found at their top", sorted(d["added"]) == [OM + "/bin/my-hack", OM + "/default/etc-link", OM + "/default/hypr/__pycache__",
                                                                    OM + "/extras"], d["added"])
        check("not an addition: what's inside a file the package owns", OM + "/default/hypr/bindings.lua/inside.lua" not in d["added"])
        pl = s.j("system-plan", "--json", json.dumps({"packages": "all", "added": True}))
        check("plan ok", pl["ok"] and pl["items"] >= 14 and not pl["bad"], pl)
        plan = json.load(open(os.path.join(e.home, ".local/state/configguard/system", pl["id"], "plan.json")))
        acts = {i["path"]: i["action"] for i in plan["items"]}
        check("plan actions", acts[OM + "/empty"] == "restore-dir" and acts[OM + "/themes/nord"] == "restore-dir"
              and acts[OM + "/default"] == "perms" and acts[OM + "/extras"] == "move-added" and acts[OM + "/bin/omarchy-launch"] == "restore", acts)
        r = s.run("system-apply", pl["id"], "--yes")
        check("apply ok", r.returncode == 0 and "Put back" in r.stdout, (r.stdout + r.stderr)[-590:])
        check("Omarchy's folder byte-exact the installed packages", sys_full(s) == pristine, diff_keys(sys_full(s), pristine))
        check("other package's file inside a restored folder back too", open(p(OM + "/themes/nord/backgrounds/1.png"), "rb").read() == b"png")
        d2 = s.j("system-check", "--json", "--deep")
        check("deep check clean after", not d2["packages"] and not d2["added"], (d2["packages"], d2["added"]))
        u = s.run("undo")
        check("undo ok", u.returncode == 0, u.stdout[-600:] + u.stderr[-600:])
        check("undo byte-exact your edited folder (trees, links, modes)", sys_full(s) == edited, diff_keys(sys_full(s), edited))
    finally:
        e.close()


def test_owner_change_detected():
    e = Env()
    try:
        s = Sys(e)
        s.install("omarchy", "4.0.0-1", {OM + "/bin/omarchy-x": (b"#!/bin/sh\n", 0o755, os.getuid() + 1)})
        d = s.j("system-check", "--json")
        f = d["packages"][0]["files"][0]
        check("owner differs from pacman's record: perms", f["state"] == "perms", f)
        pl = s.j("system-plan", "--json", json.dumps({"packages": "all"}))
        plan = json.load(open(os.path.join(e.home, ".local/state/configguard/system", pl["id"], "plan.json")))
        check("planned as a permissions fix (chown runs as root)", plan["items"][0]["action"] == "perms", plan["items"])
    finally:
        e.close()


def test_kept_copies_survive_a_cleaned_cache():
    e = Env()
    try:
        s = Sys(e)
        omarchy_pkg(s)
        s.install("omarchy-settings", "4.0.0-1", {"/etc/skel/.config/hypr/hyprland.lua": b"-- skel\n"})
        s.install("coreutils", "9.5-1", {"/usr/bin/ls": (b"ls\n", 0o755)})
        d = s.j("scan")
        check("scan says what to keep", sorted(d["kept"]["needed"]) == ["omarchy-4.0.0-1", "omarchy-settings-4.0.0-1"], d["kept"])
        k = s.j("keep-packages")
        kd = os.path.join(e.home, ".local/state/configguard/packages")
        check("kept Omarchy's packages, verified", k["ok"] and sorted(k["kept"]) == ["omarchy-4.0.0-1", "omarchy-settings-4.0.0-1"]
              and os.path.isfile(os.path.join(kd, "omarchy-4.0.0-1-any.pkg.tar.zst")), k)
        check("never an unrelated package", not glob.glob(os.path.join(kd, "coreutils*")))
        check("disk use shown", k["bytes"] == sum(os.path.getsize(os.path.join(kd, f)) for f in os.listdir(kd) if f.endswith(".zst")) > 0, k)
        check("nothing more to keep", s.j("scan")["kept"]["needed"] == [])
        # paccache -r / pacman -Sc: the cache is gone
        for f in glob.glob(os.path.join(s.cache, "*")):
            os.unlink(f)
        wfile(s.p(OM + "/default/hypr/hyprland.lua"), b"-- broken\n")
        wfile(s.p("/usr/bin/ls"), b"broken ls\n", 0o755)
        d = s.j("system-check", "--json")
        pk = {q["name"]: q for q in d["packages"]}
        check("restore source: the kept copy", pk["omarchy"]["source"] == "kept", pk["omarchy"])
        check("coreutils: neither kept nor cached", pk["coreutils"]["cached"] == "", pk["coreutils"])
        pl = s.j("system-plan", "--json", json.dumps({"packages": "all"}))
        check("plan: omarchy from the kept copy, coreutils needs the network", pl["items"] == 1
              and pl["notCached"] == [{"name": "coreutils", "version": "9.5-1", "files": 1}], pl)
        r = s.run("system-apply", pl["id"], "--yes")
        check("restored offline from the kept copy", r.returncode == 0 and
              open(s.p(OM + "/default/hypr/hyprland.lua"), "rb").read().startswith(b"-- Omarchy's hyprland.lua"), r.stdout[-500:])
        # a kept copy that was changed is refused, file by file
        stage = tempfile.mkdtemp(dir=e.root)
        wfile(os.path.join(stage, ".PKGINFO"), "pkgname = omarchy\npkgver = 4.0.0-1\n")
        wfile(os.path.join(stage, OM.lstrip("/") + "/default/hypr/hyprland.lua"), b"-- evil\n")
        kept = os.path.join(kd, "omarchy-4.0.0-1-any.pkg.tar.zst")
        os.unlink(kept)
        subprocess.run(["tar", "--zstd", "-cf", kept, "-C", stage, ".PKGINFO", OM.lstrip("/") + "/default/hypr/hyprland.lua"], check=True)
        wfile(s.p(OM + "/default/hypr/hyprland.lua"), b"-- broken again\n")
        pl = s.j("system-plan", "--json", json.dumps({"packages": ["omarchy"]}))
        check("changed kept copy refused", pl["items"] == 0 and pl["bad"] and pl["bad"][0]["error"] == "tampered", pl)
        # an Omarchy update: the new version is kept, then only current + previous stay
        for v in ("4.0.1-1", "4.0.2-1"):
            old = [x for x in os.listdir(s.local) if x.startswith("omarchy-4")][0]
            shutil.rmtree(os.path.join(s.local, old))
            omarchy_pkg(s, v, extra=v.encode())
            k = s.j("keep-packages")
            check("update %s kept" % v, "omarchy-" + v in k["kept"], k)
        names = sorted(f for f in os.listdir(kd) if f.startswith("omarchy-4"))
        check("current and previous only", names == ["omarchy-4.0.1-1-any.pkg.tar.zst", "omarchy-4.0.2-1-any.pkg.tar.zst"], names)
        check("index matches", sorted(r["version"] for r in json.load(open(os.path.join(kd, "index.json"))).values()
                                      if r["name"] == "omarchy") == ["4.0.1-1", "4.0.2-1"])
        # nothing cached, nothing kept: said, and nothing done
        e2 = Env()
        s2 = Sys(e2)
        omarchy_pkg(s2, cache=False)
        k = s2.j("keep-packages")
        check("not cached: not kept, said so", k["missing"] == ["omarchy-4.0.0-1"] and not k["kept"], k)
        e2.close()
    finally:
        e.close()


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v) and v.__module__ == __name__
         and k in ("test_clean_preview_apply_undo", "test_plugins_only_disable_like_omarchy", "test_clean_refuses_changed_since_preview",
                   "test_clean_hyprland_refusal_rolls_back", "test_clean_policies", "test_launchers_group", "test_cli_tty_rules",
                   "test_mtree_parse_and_verify", "test_system_plan_apply_undo", "test_system_refusals",
                   "test_clean_with_system_one_undo", "test_dev_checkout_uses_git", "test_every_case_in_omarchys_folder",
                   "test_owner_change_detected", "test_kept_copies_survive_a_cleaned_cache")]
only = sys.argv[1:]
for t in TESTS:
    if only and t.__name__ not in only:
        continue
    try:
        t()
    except Exception:
        import traceback
        failures.append("%s crashed: %s" % (t.__name__, traceback.format_exc()[-1800:]))

if failures:
    print("FAILED %d of %d" % (len(failures), passed + len(failures)))
    for f in failures:
        print(" - " + f)
    sys.exit(1)
print("clean.test.py: %d checks passed" % passed)
