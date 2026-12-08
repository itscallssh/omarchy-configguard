# Config Guard

Get back to Omarchy's defaults without losing what you want to keep, and get out of a broken Hyprland config in one click.

Config Guard maps every config Omarchy ships against your `~/.config`, shows **a clear diff per file**, and resets **one file, one app or everything** while keeping the changes you tick, always with a restore point and one-click **Undo**. When Hyprland can't read your config it **explains the failing line in plain words** and takes you back to the last version that loaded cleanly. After an Omarchy update it notices when **a default you override has moved**, and can add Omarchy's change to your copy. **Full clean** takes a cluttered system back to a fresh Omarchy (configs, your extra files, third-party plugins, what Omarchy keeps in `~/.local`) without deleting anything, with one Undo; optionally it also puts back **system files** you edited or broke (in `/usr/bin`, `/usr/lib`, `/usr/share/omarchy`, …) exactly as your installed packages shipped them. It works from a text console too, and it never touches the network (the one exception is a package reinstall you start yourself, in a terminal).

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

## Full clean

At the bottom of **Your changes**: back to a fresh Omarchy in one step. You see every group, its count and each thing it will do before anything happens, and each group has its own tick:

| Group | Default | What happens |
| --- | --- | --- |
| Omarchy's configs in `~/.config` | on | Every config Omarchy ships, reset whole to its default (the same source `omarchy-refresh-config` copies from). Your secrets and git identity stay. `monitors.lua` keeps its own reset. |
| Your files in Omarchy's folders | on | Files you added beside Omarchy's (`hypr`, terminals, `tmux`, `btop`, `git`…), your hooks (`~/.config/omarchy/hooks`, never the `.sample` files), template overrides (`themed`), menu extensions and themes you installed: **moved aside**. A Hyprland file your config still loads stays, and so does the theme you're using. |
| Third-party plugins | on | Taken out of `shell.json` the way `omarchy plugin disable` does it (every bar section and `plugins[]`; a bar handed back; a clone's place given back to the built-in it was cloned from), then the folders (or links) in `~/.config/omarchy/plugins` are moved aside and the shell rescans. **Config Guard keeps itself**, with its place and settings. |
| Omarchy's files in `~/.local` | on | What `/etc/skel` and Omarchy's commands put there: launchers in `~/.local/share/applications` back to Omarchy's copies (missing ones from your region's list put back, as `omarchy-refresh-applications` does), Nautilus extensions, and Hyprland toggles (the seeded flags back; flags you turned on, turned off). |
| Web apps and TUIs you added | off | Launchers you made with `omarchy-webapp-install` / `omarchy-tui-install` (recognised the way `omarchy-webapp-remove-all` and `omarchy-tui-remove-all` do), with their icons: moved aside. |

**Left alone, and listed:** launchers from other apps, everything in `~/.local/bin` (Omarchy ships nothing there), toggle files Omarchy's commands write (a disabled touchpad's name, monitor states), and Omarchy's own state in `~/.local/state/omarchy` (migrations, the current theme, markers), which a reset would break.

**Nothing is deleted.** Moved things go to `~/.local/state/configguard/moved/<id>/` (with a `manifest.json` saying where each came from), by rename, so bytes, modes and times are untouched. Every reset file is in a restore point. **One Undo puts everything back**, byte for byte; it refuses (and changes nothing) when something you moved was changed meanwhile or something new sits where it would go back. If the cleaned config makes Hyprland report a new error, the whole clean is put back at once. A clean whose preview no longer matches what's on disk is refused: look again.

### System files (unticked by default)

A separate tick, with a warning, for the files pacman installed. Config Guard compares every installed package's files and folders with **pacman's own record** (`/var/lib/pacman/local/<pkg>-<version>/mtree`: sha256, size, mode, owner, link target) and lists what differs, grouped by package and version. Every kind of change is covered and put back:

- changed content (an edited `default/hypr/hyprland.lua`, a replaced `bin` script);
- a file replaced by a link, a link replaced by a file, a file turned into a folder, a folder turned into a file;
- changed mode or owner, of files and folders;
- deleted files and folders;
- **new things nobody owns inside `/usr/share/omarchy`** (files, links, whole folders, a stray `__pycache__`): moved aside into the backup, never deleted, found at their top (a new folder is one entry).

Afterwards the folder is byte-exact the installed packages (content, modes, owners, link targets, file times), and Undo puts your version back the same way, folders and links included. The check is fast (size, mtime, type and mode first; a file is hashed only when one of those differs, about 1 s per 100,000 files); **Check every byte** hashes everything.

Putting files back:

- comes **offline from the exact installed version's package**, looked for first in **Config Guard's own kept copies**, then in the pacman cache (`CacheDir` from `pacman.conf`), read with `bsdtar`. Every extracted file's sha256 is checked against pacman's record before anything is written (and again after it is copied into place); a package that doesn't match, or isn't that version, is refused.
- **Kept copies:** on first run and after every Omarchy update, Config Guard copies the installed `omarchy` and `omarchy-settings` packages (or their `-dev` twins) from the pacman cache into `~/.local/state/configguard/packages`, after checking that every file in them matches pacman's record, so a restore still works after `paccache -r` or `pacman -Sc`. Only the installed and the previous version are kept, and the panel shows the disk use. Nothing else is copied: other packages (`coreutils` for `/usr/bin/ls`, say) come from the pacman cache or, when it's gone, the network fallback below. As root, a kept copy is unpacked as you, never as root.
- needs root, so it runs the way Omarchy runs its own privileged commands: a floating terminal opens (`omarchy-launch-floating-terminal-with-presentation`), shows the list, asks, and `sudo` asks for your password. The root part is a small separate script (`system-helper`, about 1000 lines, standard library) that only writes the files of that verified list. It reads pacman's record and extracts the package itself, refuses anything that changed since you looked, and copies your edited files to `~/.local/state/configguard/system/<id>/backup` first, so **Undo puts them back** (Undo opens the terminal again).
- never touches files that describe this machine (`/etc/passwd`, `fstab`, `hostname`, `sudoers`, `pacman.conf`, `mkinitcpio.conf`, PAM, boot…), and recognises the `/etc` files Omarchy itself replaces (`etc-overrides`) as Omarchy's settings, not your edits.
- leaves `/etc` files pacman treats as yours to edit (`backup=` in the package) alone unless you tick **Also config files in /etc that you edited**.
- when a needed package **isn't in the cache**, says which, and offers **Reinstall from the network…** (`pacman -S`, which installs the repository's version: it may be newer). That only runs in the terminal after you say yes there; Config Guard never does it on its own.
- on a dev checkout (`omarchy dev link`), puts the checkout's changed files back to its own `HEAD` with git, locally, and leaves untracked files alone.

## History

Every change Config Guard made (reset, go back, merge, full clean, system files, undo), newest first, with **Undo** on the latest; and which Hyprland files have healthy versions to go back to.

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
config-guard clean --dry-run                 # what a full clean would do (default groups), change nothing
config-guard clean --groups plugins,extras   # only those groups (config, extras, plugins, local, launchers, or none)
config-guard clean --system                  # and the system files (asks for sudo in this terminal)
config-guard system-check [--deep]           # every package's files against pacman's record
config-guard system-reinstall vim            # the network fallback for a package that isn't cached
```

A reset or clean asks before writing (`--yes` skips the question; with no terminal and no `--yes` nothing is done, and a piped "y" is not a yes). The system step always asks again in the terminal, and `sudo` asks for your password. `monitors.lua` is never part of an app or `all` reset; on its own it needs `--confirm-monitors` or a separate yes. Exit codes: 0 done, 1 nothing done (no, usage), 2 Hyprland or the bar can't read the config / Hyprland refused the result, 3 refused (the reason is printed).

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

- **Offline.** Only `config-guard system-reinstall`, which you run (or start from the panel) and confirm in a terminal, downloads anything. The defaults come from `$OMARCHY_PATH/config` (what `omarchy-refresh-config` copies from), falling back to `/etc/skel/.config` (what `omarchy-reinstall-configs` copies from). Nothing is downloaded; the helper imports no network module and runs no `git fetch` or `pull`.
- **sudo only for system files, only in a terminal you see.** Everything else is written as you, inside `~/.config`, `~/.local` (full clean) and its own `~/.local/state/configguard`. The panel never runs sudo; the system step opens a terminal where you read the list and type your password.
- **Backups and restore points.** Every file it replaces is kept beside it as `<file>.bak.<epoch>` (Omarchy's own backup style, never overwriting an existing one), and every action is a restore point under `~/.local/state/configguard` that Undo puts back exactly (the last 30 are kept).
- **Never through symlinks.** A file or folder that is a link (your dotfiles, a theme) is shown as linked and never written, reset, merged or opened for editing.
- **`monitors.lua` only on an explicit yes.** A wrong monitor layout can leave a screen dark, so it is left out of app and "everything" resets and asks again on its own.
- **Never deletes your own files.** Files Omarchy doesn't ship are listed as yours; **Move aside** or **Full clean** (only when you choose it) moves them into `~/.local/state/configguard/moved`, and Undo brings them back. Restore points holding moved or system files are never pruned automatically.
- **Hyprland checks every write to its config.** After writing Hyprland files, Config Guard asks Hyprland to read the config again (a reload in your session, `--verify-config` at a console). If the result adds an error, every file of that step is put back as it was and you're told why.
- **Nothing half-done.** A step that writes several files checks all of them first; if any changed since you looked, it writes none. Only one Config Guard writes at a time.

## What it never touches

- Anything outside `~/.config`, unless you choose Full clean (`~/.local`, as listed above) or its System files tick (package files, after the terminal asks you).
- Files that describe this machine (users, disks, hostname, boot, sudo, pacman's own setup), even with System files ticked.
- Files reached through a symlink, and Chromium's `Preferences` (Chromium rewrites it itself).
- Your secrets and git identity lines, in any reset.
- Your own files beside Omarchy's, unless you press Move aside on one.

## Privacy

Everything stays on your machine. Config Guard sends nothing anywhere, keeps no logs beyond its restore points and healthy versions in `~/.local/state/configguard`, and shows file contents and Hyprland's messages as plain text only.

## Tests

```bash
node test/run.js
```

The Full clean and System files tests run on a fake home and a fake system root: a pacman database written the way pacman writes it (desc, files, gzip mtree), and real `.pkg.tar.zst` packages in a fake cache. They have not yet been run on a real Omarchy install with a real pacman database, cache and `sudo`.

## License

MIT
