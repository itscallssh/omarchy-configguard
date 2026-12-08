#!/usr/bin/env python3
"""Config Guard text-console tests: `config-guard` as a person runs it from a
TTY (doctor, status, diff, reset, undo, healthy-restore, history, merge).
Same fake HOME / OMARCHY_PATH / hyprctl / Hyprland as guard.test.py.
Run: python3 test/cli.test.py"""
import glob
import json
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "guard.test.py")).read()
# reuse the fixtures (Env, check, sha, make_old_version...) without running its tests
exec(compile(_src[:_src.index("\nTESTS = ")], os.path.join(HERE, "guard.test.py"), "exec"))
FIXTURE_NAMES = set(globals())

ESC = "\x1b["
STATE_REL = ".local/state/configguard/restore"


def out_of(p):
    return p.stdout + p.stderr


def restore_points(e):
    d = os.path.join(e.home, STATE_REL)
    return sorted(os.listdir(d)) if os.path.isdir(d) else []


def test_doctor_clean_and_broken():
    e = Env()
    try:
        p = e.run()                      # no arguments = doctor
        check("doctor clean rc 0", p.returncode == 0, out_of(p)[-800:])
        check("doctor says Hyprland is fine", "✓ Hyprland config loads with no errors" in p.stdout and "(live)" in p.stdout, p.stdout)
        check("doctor says all default", "Every shipped config matches Omarchy's default" in p.stdout, p.stdout)
        check("doctor names Omarchy version", "Omarchy 4.6.0" in p.stdout.split("\n")[0], p.stdout[:200])
        check("NO_COLOR honoured", ESC not in p.stdout)
        p2 = e.run("doctor")
        check("doctor alias", p2.returncode == 0 and p2.stdout == p.stdout)

        e.write("hypr/bindings.lua", '\no.bnd("SUPER + SHIFT + R", "SSH", "ssh box")\n', "a")
        ln = next(i for i, l in enumerate(e.read("hypr/bindings.lua").decode().split("\n"), 1) if "o.bnd" in l)
        e.json("configerrors", ["%s:%d: attempt to call a nil value (field 'bnd')" % (e.cfg("hypr/bindings.lua"), ln)])
        before = e.tree()
        p = e.run("doctor")
        check("doctor broken rc 2", p.returncode == 2, out_of(p)[-800:])
        check("doctor counts the error", "✗ Hyprland config has 1 error" in p.stdout, p.stdout)
        check("doctor names file:line", "~/.config/hypr/bindings.lua:%d" % ln in p.stdout, p.stdout)
        check("doctor suggests the right name", "o.bind" in p.stdout.replace("o.bnd", ""), p.stdout)
        check("doctor marks the line", "▶" in p.stdout and "o.bnd(" in p.stdout)
        check("doctor offers healthy-restore", "config-guard healthy-restore hypr/bindings.lua" in p.stdout, p.stdout)
        check("doctor lists the changed file", "hypr/bindings.lua" in p.stdout.split("Your configs that differ")[-1], p.stdout)
        check("doctor wrote nothing in ~/.config", e.tree() == before)

        # shell.json that the shell can't parse
        e.json("configerrors", [])
        e.write("omarchy/shell.json", "{ not json")
        p = e.run()
        check("doctor flags shell.json", p.returncode == 2 and "shell.json can't be used" in p.stdout, p.stdout)
    finally:
        e.close()


def test_status_and_diff():
    e = Env()
    try:
        e.write("hypr/bindings.lua", '\no.bind("SUPER + SHIFT + R", "SSH", "ssh box")\n', "a")
        os.unlink(e.cfg("btop/btop.conf"))
        e.write("hypr/split.lua", "-- mine\n")
        e.write("hypr/bindings.lua.bak.1700000000", "old\n")
        p = e.run("status")
        lines = p.stdout.split("\n")
        row = lambda rel: next((l for l in lines if (" " + rel + " ") in l), "")
        check("status rc 0", p.returncode == 0, out_of(p)[-500:])
        check("status groups by app", any(l.startswith("hyprland") for l in lines), p.stdout[:400])
        check("customized row", row("hypr/bindings.lua").lstrip().startswith("•") and "+2 −0" in row("hypr/bindings.lua"),
              row("hypr/bindings.lua"))
        check("missing row", row("btop/btop.conf").lstrip().startswith("✗"), row("btop/btop.conf"))
        check("default row", row("kitty/kitty.conf").lstrip().startswith("✓"), row("kitty/kitty.conf"))
        check("extra row is yours", "never touched" in row("hypr/split.lua"), row("hypr/split.lua"))
        check("backups counted", "1 old backup file (*.bak.*)" in p.stdout, p.stdout[-300:])

        p = e.run("diff", "hypr/bindings.lua")
        check("diff rc 0", p.returncode == 0, out_of(p)[-500:])
        check("diff header", p.stdout.startswith("hypr/bindings.lua  changed"), p.stdout[:100])
        check("diff shows the added line", any(l.strip().startswith('+ o.bind("SUPER + SHIFT + R"') for l in p.stdout.split("\n")), p.stdout)
        check("diff lists change ids", 'change 0: o.bind("SUPER + SHIFT + R"' in p.stdout, p.stdout)

        p = e.run("diff")
        check("diff needs a file", p.returncode == 1 and "usage: config-guard diff" in p.stdout)
        p = e.run("diff", "nope/x.conf")
        check("diff of an unshipped file refused in words", p.returncode == 3 and "Omarchy doesn't ship that file" in p.stdout, p.stdout)
        p = e.run("diff", "../../etc/passwd")
        check("diff refuses traversal", p.returncode == 3 and "Refused" in p.stdout, p.stdout)
    finally:
        e.close()


def test_reset_dry_run_yes_and_undo():
    e = Env()
    try:
        orig = e.read("hypr/looknfeel.lua")
        e.write("hypr/looknfeel.lua", "\nhl.config({ decoration = { rounding = 8 } })\n", "a")
        os.unlink(e.cfg("foot/foot.ini"))
        mine = e.read("hypr/looknfeel.lua")
        before = e.tree()

        p = e.run("reset", "all", "--dry-run")
        check("dry-run rc 0", p.returncode == 0, out_of(p)[-500:])
        check("dry-run shows both files", "hypr/looknfeel.lua" in p.stdout and "foot/foot.ini" in p.stdout, p.stdout)
        check("dry-run shows the removed line", any(l.strip().startswith("- hl.config({ decoration = { rounding = 8 } })")
                                                    for l in p.stdout.split("\n")), p.stdout)
        check("dry-run says nothing is done", "Done" not in p.stdout)
        check("dry-run wrote nothing", e.tree() == before)
        check("dry-run took no restore point", restore_points(e) == [])
        p = e.run("reset", "hypr/looknfeel.lua", "--dry-run", "--yes")
        check("--dry-run wins over --yes", p.returncode == 0 and e.tree() == before and restore_points(e) == [], p.stdout)

        p = e.run("reset", "all")       # no TTY: the question gets no answer
        check("no tty: rc 1 and nothing changed", p.returncode == 1 and "Nothing changed." in p.stdout and e.tree() == before,
              p.stdout[-300:])
        p = e.run("reset", "all", stdin="y\n")   # piped yes is not a person
        check("piped y is not a yes", p.returncode == 1 and e.tree() == before)

        p = e.run("reset")
        check("reset needs a target", p.returncode == 1 and "usage: config-guard reset" in p.stdout)

        p = e.run("reset", "hypr/looknfeel.lua", "--yes")
        check("reset --yes rc 0", p.returncode == 0 and "✓ Done." in p.stdout, out_of(p)[-500:])
        check("reset wrote the default", e.read("hypr/looknfeel.lua") == orig)
        check("foot.ini untouched by a one-file reset", not os.path.exists(e.cfg("foot/foot.ini")))
        baks = glob.glob(e.cfg("hypr/looknfeel.lua.bak.*"))
        check("backup beside the file", len(baks) == 1 and open(baks[0], "rb").read() == mine, baks)
        check("backup printed", "backup: ~/.config/hypr/looknfeel.lua.bak." in p.stdout, p.stdout)
        check("restore point taken", len(restore_points(e)) == 1)
        check("undo hint", "config-guard undo" in p.stdout)

        p = e.run("undo")
        check("undo rc 0", p.returncode == 0 and "✓ Undone: hypr/looknfeel.lua" in p.stdout, out_of(p))
        check("undo put mine back", e.read("hypr/looknfeel.lua") == mine)
        p = e.run("undo")
        check("undo of the undo", p.returncode == 0 and e.read("hypr/looknfeel.lua") == orig, out_of(p))
        p = e.run("undo")
        check("undo again flips once more", p.returncode == 0 and e.read("hypr/looknfeel.lua") == mine, out_of(p))

        # a file changed after the restore point: undo refuses, --force goes ahead
        p = e.run("reset", "hypr/looknfeel.lua", "--yes")
        e.write("hypr/looknfeel.lua", "-- edited afterwards\n", "a")
        edited = e.read("hypr/looknfeel.lua")
        p = e.run("undo")
        check("undo refuses a file changed since", p.returncode == 3 and "changed since" in p.stdout
              and e.read("hypr/looknfeel.lua") == edited, p.stdout)
        p = e.run("undo", "--force")
        check("undo --force", p.returncode == 0 and e.read("hypr/looknfeel.lua") == mine, out_of(p))
        p = e.run("undo", "20000101-000000-abcdef")
        check("unknown restore point in words", p.returncode == 3 and "no such restore point" in p.stdout, p.stdout)

        p = e.run("reset", "all", "--yes")
        check("reset all --yes", p.returncode == 0 and e.read("hypr/looknfeel.lua") == orig
              and e.read("foot/foot.ini") == e.default("foot/foot.ini"), out_of(p)[-500:])
        p = e.run("reset", "all", "--yes")
        check("nothing left to reset", p.returncode == 0 and "Nothing to reset." in p.stdout, p.stdout[-300:])
        check("no colour codes anywhere", ESC not in p.stdout)
    finally:
        e.close()


def test_reset_keep():
    e = Env()
    try:
        e.write("hypr/bindings.lua", textwrap.dedent('''
            o.bind("SUPER + SHIFT + R", "SSH", "ssh box")
            hl.config({
              general = { gaps_in = 0 },
            })
            '''), "a")
        p = e.run("diff", "hypr/bindings.lua")
        check("two changes listed", "change 0:" in p.stdout and "change 1:" in p.stdout, p.stdout)
        p = e.run("reset", "hypr/bindings.lua", "--keep", "1", "--dry-run")
        check("keep shown in the plan", p.returncode == 0 and "keeping changes 1" in p.stdout, p.stdout)
        p = e.run("reset", "hypr/bindings.lua", "--keep", "1", "--yes")
        txt = e.read("hypr/bindings.lua").decode()
        check("keep: kept change stays", p.returncode == 0 and "gaps_in = 0" in txt, out_of(p))
        check("keep: other change gone", "ssh box" not in txt, txt[-300:])
    finally:
        e.close()


def test_monitors_need_their_own_yes():
    e = Env()
    try:
        e.write("hypr/monitors.lua", '\nhl.monitor({ output = "DP-1", mode = "2560x1440@144", position = "0x0", scale = 1 })\n', "a")
        e.write("hypr/looknfeel.lua", "-- mine\n", "a")
        mine = e.read("hypr/monitors.lua")
        p = e.run("reset", "all", "--yes")
        check("all skips monitors, says so", p.returncode == 0 and "skipped hypr/monitors.lua" in p.stdout
              and e.read("hypr/monitors.lua") == mine and e.read("hypr/looknfeel.lua") == e.default("hypr/looknfeel.lua"), p.stdout)
        p = e.run("reset", "hypr/monitors.lua", "--yes")
        check("monitors alone: --yes is not enough", p.returncode == 1 and e.read("hypr/monitors.lua") == mine
              and "screen dark" in p.stdout, p.stdout[-400:])
        p = e.run("reset", "hypr/monitors.lua", "--yes", "--confirm-monitors")
        check("monitors with --confirm-monitors", p.returncode == 0 and e.read("hypr/monitors.lua") == e.default("hypr/monitors.lua"),
              out_of(p)[-400:])
        e.write("hypr/looknfeel.lua", "-- again\n", "a")
        p = e.run("reset", "all", "--yes")
        check("an untouched monitors.lua isn't reported as skipped", p.returncode == 0 and "monitors" not in p.stdout, p.stdout)
        os.unlink(e.cfg("hypr/monitors.lua"))
        p = e.run("reset", "hyprland", "--yes")
        check("a missing monitors.lua comes back with its app", p.returncode == 0
              and e.read("hypr/monitors.lua") == e.default("hypr/monitors.lua"), out_of(p)[-400:])
    finally:
        e.close()


def test_reset_refused_by_hyprland():
    e = Env()
    try:
        e.write("hypr/bindings.lua", '\nlocal x = "BROKEN"\n', "a")
        mine = e.read("hypr/bindings.lua")
        os.unlink(e.cfg("hypr/input.lua"))
        p = e.run("reset", "hypr/bindings.lua", "hypr/input.lua", "--keep", "0", "--yes")
        # --keep only applies with one target, so this resets both whole: Hyprland is happy
        check("multi-target reset", p.returncode == 0 and e.read("hypr/bindings.lua") == e.default("hypr/bindings.lua"), out_of(p))
        e.run("undo")
        check("undo brings both back", e.read("hypr/bindings.lua") == mine and not os.path.exists(e.cfg("hypr/input.lua")))
        # Hyprland reports a new error after the write: everything goes back
        e.write("hypr/input.lua", e.default("hypr/input.lua").decode())
        e.write("hypr/input.lua", "-- mine\n", "a")
        inp = e.read("hypr/input.lua")
        rps = restore_points(e)
        with open(os.path.join(e.fh, "extra.json"), "w") as f:
            json.dump(["%s:3: unknown config key 'input.kb_layoutt'" % e.cfg("hypr/input.lua")], f)
        p = e.run("reset", "hypr/input.lua", "--yes")
        check("refused rc 2", p.returncode == 2 and "Hyprland refused the result, so nothing was changed" in p.stdout, out_of(p))
        check("refused: file as it was", e.read("hypr/bindings.lua") == mine and e.read("hypr/input.lua") == inp)
        check("refused: no restore point", restore_points(e) == rps)
        check("refused: no backup left", not glob.glob(e.cfg("hypr/input.lua.bak.*")))
    finally:
        e.close()


def test_healthy_restore_and_history():
    e = Env()
    try:
        p = e.run("history")
        check("history needs a file", p.returncode == 1 and "usage" in p.stdout)
        p = e.run("history", "hypr/bindings.lua")
        check("no healthy versions yet", p.returncode == 0 and "No healthy versions" in p.stdout, p.stdout)
        p = e.run("healthy-restore", "hypr/bindings.lua")
        check("nothing healthy to go back to", p.returncode == 3 and "no earlier healthy version" in p.stdout, p.stdout)

        e.run()                                   # doctor on a healthy config records it
        good = e.read("hypr/bindings.lua")
        p = e.run("history", "hypr/bindings.lua")
        check("history lists the healthy version", p.returncode == 0 and sha(good)[:10] in p.stdout and "(current)" in p.stdout, p.stdout)

        e.write("hypr/bindings.lua", '\no.bnd("SUPER + SHIFT + R", "SSH", "ssh box")\n', "a")
        e.write("hypr/looknfeel.lua", "\nhl.config({ general = { gaps_inn = 1 } })\n", "a")
        good_lk = e.default("hypr/looknfeel.lua")
        p = e.run("history", "hypr/bindings.lua")
        check("history: current is no longer healthy", "(current)" not in p.stdout, p.stdout)
        p = e.run("healthy-restore")
        check("healthy-restore needs a file", p.returncode == 1 and "usage" in p.stdout)
        p = e.run("healthy-restore", "hypr/bindings.lua", "hypr/looknfeel.lua")
        check("healthy-restore two files", p.returncode == 0 and "✓ Done." in p.stdout, out_of(p))
        check("both back to healthy", e.read("hypr/bindings.lua") == good and e.read("hypr/looknfeel.lua") == good_lk)
        calls = open(os.path.join(e.fh, "calls.log")).read()
        check("Hyprland asked after the write", "reload" in calls, calls[-300:])
        p = e.run("undo")
        check("one undo for both", p.returncode == 0 and b"o.bnd" in e.read("hypr/bindings.lua")
              and b"gaps_inn" in e.read("hypr/looknfeel.lua"), out_of(p))
        p = e.run("healthy-restore", "../.bashrc")
        check("healthy-restore refuses traversal", p.returncode == 3, p.stdout)
    finally:
        e.close()


def test_merge():
    e = Env()
    try:
        new = e.default("tmux/tmux.conf").decode()
        lines = new.split("\n")
        k = next(i for i, l in enumerate(lines) if l.strip() and not l.startswith("#") and 5 < i < len(lines) - 5)
        old = "\n".join(lines[:k] + lines[k + 1:])
        p = e.run("merge", "tmux/tmux.conf")
        check("merge with nothing new, in words", p.returncode == 3 and "nothing to merge" in p.stdout and "not-stale" not in p.stdout,
              p.stdout)
        make_old_version(e, "tmux/tmux.conf", old)
        mine = old + "\nset -g mouse off\n"
        e.write("tmux/tmux.conf", mine)
        p = e.run("status")
        check("status: Omarchy moved this default", "Omarchy moved this default" in p.stdout, p.stdout)
        p = e.run("diff", "tmux/tmux.conf")
        check("diff shows Omarchy's change", "Omarchy changed this default since your copy" in p.stdout
              and "config-guard merge tmux/tmux.conf" in p.stdout, p.stdout)
        p = e.run()
        check("doctor flags the moved default", "Omarchy changed this default since your copy" in p.stdout, p.stdout)
        before = e.tree()
        p = e.run("merge")
        check("merge needs a file", p.returncode == 1 and e.tree() == before, p.stdout)
        p = e.run("merge", "tmux/tmux.conf")
        m = e.read("tmux/tmux.conf").decode()
        check("merge rc 0", p.returncode == 0 and "✓ Done." in p.stdout, out_of(p))
        check("merge keeps both", lines[k] in m and "mouse off" in m, m[-300:])
        p = e.run("undo")
        check("merge undone", p.returncode == 0 and e.read("tmux/tmux.conf").decode() == mine, out_of(p))
    finally:
        e.close()


def test_help_and_unknown():
    e = Env()
    try:
        before = e.tree()
        p = e.run("help")
        check("help", p.returncode == 0 and "commands: doctor" in p.stdout and "--dry-run" in p.stdout)
        p = e.run("--version")
        check("version", p.returncode == 0 and p.stdout.strip() == open(os.path.join(HERE, "..", "VERSION")).read().strip(), p.stdout)
        p = e.run("frobnicate")
        check("unknown command", p.returncode == 1 and "unknown command: frobnicate" in p.stdout)
        check("help/unknown wrote nothing", e.tree() == before)
        check("no traceback ever", "Traceback" not in p.stderr)
    finally:
        e.close()


def test_console_without_hyprland_session():
    e = Env(session=False)
    try:
        e.write("hypr/input.lua", "\nBROKEN\n", "a")
        p = e.run()
        check("console doctor uses --verify-config", p.returncode == 2 and "~/.config/hypr/input.lua" in p.stdout, p.stdout[-800:])
        check("console doctor offers a reset or restore",
              "config-guard reset hypr/input.lua" in p.stdout or "config-guard healthy-restore hypr/input.lua" in p.stdout
              or "config-guard" in p.stdout.split("hypr/input.lua")[-1], p.stdout[-600:])
        p = e.run("reset", "hypr/input.lua", "--yes")
        check("console reset", p.returncode == 0 and e.read("hypr/input.lua") == e.default("hypr/input.lua"), out_of(p))
        p = e.run()
        check("console doctor healthy again", p.returncode == 0 and "Hyprland --verify-config" in p.stdout, p.stdout[:400])
    finally:
        e.close()


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v) and k not in FIXTURE_NAMES]
for t in TESTS:
    try:
        t()
    except Exception:
        import traceback
        failures.append("%s crashed: %s" % (t.__name__, traceback.format_exc()[-1500:]))

if failures:
    print("FAILED %d of %d" % (len(failures), passed + len(failures)))
    for f in failures:
        print(" - " + f)
    sys.exit(1)
print("cli.test.py: %d checks passed" % passed)
