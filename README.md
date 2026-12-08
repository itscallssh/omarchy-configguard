# Config Guard

Get back to Omarchy's defaults without losing what you want to keep, and get out of a broken Hyprland config in one click.

Config Guard maps every config Omarchy ships against your `~/.config`, shows **a clear diff per file**, and resets **one file, one app or everything** while keeping the changes you tick, always with a restore point and one-click **Undo**. When Hyprland can't read your config it **explains the failing line in plain words** and takes you back to the last version that loaded cleanly. After an Omarchy update it notices when **a default you override has moved**, and can add Omarchy's change to your copy. It works from a text console too, and it never touches the network.

![Config Guard](preview.png)

## Health

The sliders in the bar stay calm while your config is healthy. They show a red dot when Hyprland or the bar can't read their config, and an amber dot when Omarchy changed a default you override. Click them for the panel.

- **Every Hyprland error, explained.** Config Guard asks Hyprland itself (`hyprctl configerrors` after every reload, or `Hyprland --verify-config` at a console) and turns each error into a sentence: the file and line, what went wrong (*This line calls o.bnd, which doesn't exist*), a **did-you-mean** for misspelled functions, options and key names, and the lines around it with the failing one marked.
- **Why it broke.** If the file changed since Hyprland last read it cleanly, you see exactly what changed since then. If the file didn't change at all, it says so: the cause is an update or another file.
- **Go back to last healthy.** Every time Hyprland reloads cleanly, Config Guard keeps that version of each Hyprland file (the last 20 per file). One button puts back every broken file at once, as one step you can undo. **Open at line** opens the file in your editor at the failing line; **Keep editing** quiets the alert while you fix it yourself.
- **The bar's own config.** If `~/.config/omarchy/shell.json` isn't valid JSON with `"version": 1`, the shell quietly falls back to its defaults and stops saving bar changes. Config Guard says so and offers the last healthy version or Omarchy's default.
- **Also checked:** deprecated options Hyprland reports, and two bindings on the same keys.
- **A notification** when the config breaks (you can turn it off). Clicking it opens the panel on the problem.

## Your changes

- **A map of everything Omarchy ships**, grouped by app (Hyprland, terminals, tmux, git, the bar and shell, input, browser, audio and the rest): which files you changed, which are missing, which are untouched, and which files in those folders are your own.
- **A diff per file**, split into separate changes. In Lua each statement is one change, with its comment and all its lines together. Tick the changes to keep; the diff below always shows exactly what the reset would do with those ticks.
- **Always kept:** lines that look like secrets (tokens, passwords, API keys) and your git identity and sign-in sections (`[user]`, `[credential]`, `[includeIf]`…). Kept unless you untick them: the font and size lines Omarchy's own settings write (`omarchy-font-set`, `omarchy-display-text-size`, `omarchy-chromium-add-feature`) and your bar layout and enabled plugins in `shell.json`.
- **Reset** a file, an app or everything. You see what will be written before anything is, and every reset is a restore point: **Undo** puts it all back, and an undo can be undone too.
- **After an Omarchy update**, a file you changed whose default Omarchy also changed is flagged: you see Omarchy's change next to yours, and **Add Omarchy's change to mine** merges it into your copy when the two don't touch the same lines. A copy that is just an older default you never edited is offered the new default.
- Older defaults come from what's already on your machine: the defaults Config Guard saw before the update, the git history of `$OMARCHY_PATH` when it's a checkout, older Omarchy packages still in the pacman cache, and Omarchy's own table of earlier default hashes.

## History

Every change Config Guard made (reset, go back, merge, undo), newest first, with **Undo** on the latest; and which Hyprland files have healthy versions to go back to.

## If Hyprland won't start

Press **Ctrl+Alt+F3**, log in, and run:

```bash
config-guard
```

With no arguments it runs `doctor`: whether Hyprland can read your config (it runs `Hyprland --verify-config`, which needs no running desktop), every error with its file, line, explanation and the code around it, what changed since the last healthy version, whether `shell.json` is usable, and which of your configs differ from Omarchy's defaults. It ends with the exact command that fixes what it found.

```bash
config-guard status                          # every shipped config: default, changed, missing, yours
config-guard diff hypr/bindings.lua          # your copy against Omarchy's default, with change numbers
config-guard reset hypr/bindings.lua --dry-run          # show what a reset would write, write nothing
config-guard reset hypr/bindings.lua --keep 0,2         # reset, keeping changes 0 and 2
config-guard reset hyprland                  # every Hyprland file (an app name)
config-guard reset all                       # everything Omarchy ships
config-guard undo                            # undo the last change (or: undo <restore point>)
config-guard healthy-restore hypr/bindings.lua          # back to the last version Hyprland loaded cleanly
config-guard history hypr/bindings.lua       # the healthy versions kept for that file
config-guard merge tmux/tmux.conf            # add Omarchy's newer default to your copy
```

A reset asks before writing (`--yes` skips the question). `monitors.lua` is never part of an app or `all` reset; on its own it needs `--confirm-monitors` or a separate yes. Exit codes: 0 done, 1 nothing done (no, usage), 2 Hyprland or the bar can't read the config / Hyprland refused the result, 3 refused (the reason is printed).

The `config-guard` command is added by **Make it a command** in the panel's Health tab (a link in `~/.local/bin`). Without it, run the helper directly:

```bash
~/.config/omarchy/plugins/io.github.itscallssh.configguard/guard
```

## Install

```bash
omarchy plugin add https://github.com/itscallssh/omarchy-configguard.git --enable
```

## Remove

```bash
omarchy plugin remove io.github.itscallssh.configguard
```

Your configs stay exactly as they are. Config Guard's own files are in `~/.local/state/configguard` (restore points, healthy versions, the defaults it has seen, files you moved aside), plus `~/.local/bin/config-guard` if you added it; delete them if you like. The `.bak.<epoch>` copies beside your configs are yours to keep or delete.

## Settings

In the bar settings:

- **Always show** (on). Off shows the sliders only when your config needs attention.
- **Notify me when the config breaks** (on). The notification opens the panel on the problem.

## Keys

In the panel: `r` check again; `u` undo the last change; `↑` `↓` (or `k` `j`) scroll; `Esc` back, then close. Right-click the sliders to check again.
`omarchy-shell shell toggle io.github.itscallssh.configguard` opens the panel from a key binding.

## Safety

- **Offline.** The defaults come from `$OMARCHY_PATH/config` (what `omarchy-refresh-config` copies from), falling back to `/etc/skel/.config` (what `omarchy-reinstall-configs` copies from). Nothing is downloaded; the helper imports no network module and runs no `git fetch` or `pull`.
- **No sudo.** It only writes inside `~/.config` and its own `~/.local/state/configguard`, as you.
- **Backups and restore points.** Every file it replaces is kept beside it as `<file>.bak.<epoch>` (Omarchy's own backup style, never overwriting an existing one), and every action is a restore point under `~/.local/state/configguard` that Undo puts back exactly (the last 30 are kept).
- **Never through symlinks.** A file or folder that is a link (your dotfiles, a theme) is shown as linked and never written, reset, merged or opened for editing.
- **`monitors.lua` only on an explicit yes.** A wrong monitor layout can leave a screen dark, so it is left out of app and "everything" resets and asks again on its own.
- **Never deletes your own files.** Files Omarchy doesn't ship are listed as yours and left alone; **Move aside** (only when you press it) moves one into `~/.local/state/configguard/moved`, and Undo brings it back.
- **Hyprland checks every write to its config.** After writing Hyprland files, Config Guard asks Hyprland to read the config again (a reload in your session, `--verify-config` at a console). If the result adds an error, every file of that step is put back as it was and you're told why.
- **Nothing half-done.** A step that writes several files checks all of them first; if any changed since you looked, it writes none. Only one Config Guard writes at a time.

## What it never touches

- Anything outside `~/.config` (and its own state folder): not `$OMARCHY_PATH`, not `/etc`, not packages.
- Files reached through a symlink, and Chromium's `Preferences` (Chromium rewrites it itself).
- Your secrets and git identity lines, in any reset.
- Your own files beside Omarchy's, unless you press Move aside on one.

## Privacy

Everything stays on your machine. Config Guard sends nothing anywhere, keeps no logs beyond its restore points and healthy versions in `~/.local/state/configguard`, and shows file contents and Hyprland's messages as plain text only.

## Tests

```bash
node test/run.js
```

## License

MIT
