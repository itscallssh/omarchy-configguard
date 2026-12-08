#!/usr/bin/env python3
"""Writes configguard/i18n/en.json and fa.json from one table so the two never
drift. A Persian string that opens with Latin text, a digit or a placeholder
gets a leading U+200F so it lays out right to left."""
import json, os, re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "i18n")
P = "plural"

S = [
    # tooltips
    ("tooltip.calm", "Config Guard: your config is healthy", "نگهبان پیکربندی: پیکربندی شما سالم است"),
    ("tooltip.broken", {"one": "Hyprland can't read %1 part of your config", "other": "Hyprland can't read %1 parts of your config"},
     {"one": "Hyprland نمی‌تواند %1 بخش از پیکربندی شما را بخواند", "other": "Hyprland نمی‌تواند %1 بخش از پیکربندی شما را بخواند"}),
    ("tooltip.shell", "The bar can't read shell.json", "نوار نمی‌تواند shell.json را بخواند"),
    ("tooltip.stale", {"one": "Omarchy changed %1 default you override", "other": "Omarchy changed %1 defaults you override"},
     {"one": "Omarchy %1 پیش‌فرض را که شما تغییرش داده‌اید عوض کرده", "other": "Omarchy %1 پیش‌فرض را که شما تغییرشان داده‌اید عوض کرده"}),
    ("tooltip.changed", {"one": "Healthy · %1 file differs from Omarchy's defaults", "other": "Healthy · %1 files differ from Omarchy's defaults"},
     {"one": "سالم · %1 فایل با پیش‌فرض Omarchy فرق دارد", "other": "سالم · %1 فایل با پیش‌فرض‌های Omarchy فرق دارند"}),

    # hero
    ("hero.broken", {"one": "Hyprland can't read your config", "other": "Hyprland found %1 problems in your config"},
     {"one": "Hyprland نمی‌تواند پیکربندی شما را بخواند", "other": "Hyprland در پیکربندی شما %1 مشکل پیدا کرد"}),
    ("hero.shell", "The bar can't read shell.json", "نوار نمی‌تواند shell.json را بخواند"),
    ("hero.shellSub", "The shell is using its defaults and won't save bar changes until it's fixed.",
     "پوسته فعلاً از پیش‌فرض‌ها استفاده می‌کند و تا درست نشود تغییرات نوار را ذخیره نمی‌کند."),
    ("hero.stale", {"one": "Omarchy changed a default you override", "other": "Omarchy changed %1 defaults you override"},
     {"one": "Omarchy پیش‌فرضی را که شما تغییر داده‌اید عوض کرده", "other": "Omarchy %1 پیش‌فرض را که شما تغییر داده‌اید عوض کرده"}),
    ("hero.staleSub", "Your copy doesn't have the new lines yet. See what changed and add it in one step.",
     "نسخه‌ی شما هنوز خط‌های تازه را ندارد. ببینید چه عوض شده و با یک کلیک اضافه‌اش کنید."),
    ("hero.checking", "Checking your config…", "در حال بررسی پیکربندی…"),
    ("hero.healthy", "Your config is healthy", "پیکربندی شما سالم است"),
    ("hero.calm", "Everything matches Omarchy", "همه‌چیز با Omarchy یکی است"),
    ("hero.calmSub", "Every config Omarchy ships is at its default, and Hyprland reads it cleanly.",
     "همه‌ی پیکربندی‌هایی که Omarchy همراه دارد پیش‌فرض‌اند و Hyprland آن‌ها را بی‌خطا می‌خواند."),
    ("hero.changedSub", "%1 your own. Reset any of them to Omarchy's default, whole or keeping what you choose.",
     "%1 به سلیقه‌ی خودتان. هر کدام را می‌توانید کامل یا با نگه داشتن بخش‌هایی که می‌خواهید به پیش‌فرض Omarchy برگردانید."),
    ("hero.missingSub", "%1 from your ~/.config. Omarchy's default can be put back.",
     "%1 از ‎~/.config‎ شما. پیش‌فرض Omarchy را می‌شود برگرداند."),
    ("hero.changedMissing", "%1 your own, %2.", "%1 به سلیقه‌ی خودتان، %2."),
    ("count.files", {"one": "%1 file is", "other": "%1 files are"}, {"one": "%1 فایل", "other": "%1 فایل"}),
    ("count.missing", {"one": "%1 missing", "other": "%1 missing"}, {"one": "%1 فایل نیست", "other": "%1 فایل نیست"}),
    ("count.changed", {"one": "%1 changed", "other": "%1 changed"}, {"one": "%1 تغییر کرده", "other": "%1 تغییر کرده"}),
    ("count.yours", {"one": "%1 yours", "other": "%1 yours"}, {"one": "%1 مال شما", "other": "%1 مال شما"}),
    ("meta.checkedAt", "Checked %1", "بررسی %1"),
    ("when.today", "today %1", "امروز %1"),

    # actions
    ("action.goBack", "Go back to last healthy", "برگشت به آخرین نسخه‌ی سالم"),
    ("action.goBackFiles", {"one": "Go back to last healthy", "other": "Go back to last healthy (%1 files)"},
     {"one": "برگشت به آخرین نسخه‌ی سالم", "other": "برگشت به آخرین نسخه‌ی سالم (%1 فایل)"}),
    ("action.goBackShort", "Go back", "برگرد"),
    ("action.see", "See what's wrong", "ببینید چه مشکلی هست"),
    ("action.openAt", "Open at line", "باز کردن سر همان خط"),
    ("action.open", "Open", "باز کردن"),
    ("action.keepEditing", "Keep editing", "ادامه‌ی ویرایش"),
    ("action.review", "Review", "بررسی"),
    ("action.check", "Check again", "بررسی دوباره"),
    ("action.checking", "Checking…", "در حال بررسی…"),
    ("action.undo", "Undo", "واگرد"),
    ("action.dismiss", "Dismiss", "بستن"),
    ("action.cancel", "Cancel", "لغو"),
    ("action.merge", "Add Omarchy's change to mine", "تغییر Omarchy را به نسخه‌ی من اضافه کن"),
    ("action.restoreDefault", "Put Omarchy's default back", "پیش‌فرض Omarchy را برگردان"),
    ("action.resetFile", "Reset to Omarchy's default", "بازنشانی به پیش‌فرض Omarchy"),
    ("action.resetKeeping", {"one": "Reset, keeping %1 change", "other": "Reset, keeping %1 changes"},
     {"one": "بازنشانی با نگه داشتن %1 تغییر", "other": "بازنشانی با نگه داشتن %1 تغییر"}),
    ("action.resetApp", "Reset %1…", "بازنشانی %1…"),
    ("action.resetAll", "Reset everything to Omarchy's defaults…", "بازنشانی همه به پیش‌فرض‌های Omarchy…"),
    ("action.seeChanges", "Compare", "مقایسه"),
    ("action.moveAside", "Move to Config Guard's backup folder", "انتقال به پوشه‌ی پشتیبان نگهبان پیکربندی"),

    # tabs
    ("tab.health", "Health", "سلامت"),
    ("tab.changes", "Your changes", "تغییرات شما"),
    ("tab.history", "History", "تاریخچه"),

    # errors
    ("err.line", "line %1", "خط %1"),
    ("err.unknownPlace", "Hyprland didn't say where", "Hyprland نگفته کجا"),
    ("err.omarchyFile", "In Omarchy's own defaults", "در پیش‌فرض‌های خود Omarchy"),
    ("err.via", "the line that led into Omarchy's defaults", "خطی که به پیش‌فرض‌های Omarchy رسید"),
    ("err.suggest", "Did you mean %1?", "منظورتان %1 بود؟"),
    ("err.sinceHealthy", "What changed since the healthy version (%1)", "چه چیزی از نسخه‌ی سالم (%1) تا حالا عوض شده"),
    ("err.hyprlandSays", "Hyprland's words", "پیام خود Hyprland"),
    ("explain.syntax", "Lua can't read this file: a bracket, quote, comma or end is missing or extra around this line.",
     "Lua نمی‌تواند این فایل را بخواند: یک پرانتز، کوتیشن، ویرگول یا end همین حوالی کم یا زیاد است."),
    ("explain.nil-call", "This line calls %1, which doesn't exist. Usually a typo, or a name an Omarchy or Hyprland update changed.",
     "این خط %1 را صدا می‌زند که وجود ندارد. معمولاً یک غلط تایپی است، یا نامی که با به‌روزرسانی Omarchy یا Hyprland عوض شده."),
    ("explain.nil-index", "This line uses %1 before it exists: a typo, or a missing require.",
     "این خط از %1 استفاده می‌کند پیش از آنکه وجود داشته باشد: یک غلط تایپی یا یک require جاافتاده."),
    ("explain.unknown-option", "Hyprland has no option %1. It's misspelled, or a Hyprland update renamed or removed it.",
     "Hyprland گزینه‌ای به نام %1 ندارد. یا غلط نوشته شده، یا با به‌روزرسانی Hyprland تغییر نام داده یا حذف شده."),
    ("explain.bad-value", "The value given for %1 isn't one Hyprland accepts.", "مقداری که برای %1 داده شده برای Hyprland قابل قبول نیست."),
    ("explain.key", "Hyprland doesn't know the key %1.", "Hyprland کلیدی به نام %1 نمی‌شناسد."),
    ("explain.missing-module", "Lua can't find %1: the file is missing, or the name in require() is misspelled.",
     "Lua نمی‌تواند %1 را پیدا کند: یا فایلش نیست، یا نامش در require()‎ اشتباه نوشته شده."),
    ("explain.dispatcher", "This binding's action isn't something Hyprland can run: a misspelled dispatcher or a wrong argument.",
     "کاری که این میان‌بر انجام می‌دهد برای Hyprland قابل اجرا نیست: نام dispatcher اشتباه است یا آرگومانش."),
    ("explain.type", "A value of the wrong kind was passed to %1.", "مقداری از نوع نادرست به %1 داده شده."),
    ("explain.timeout", "Part of the config took too long, often a slow command right after boot. It usually passes on its own.",
     "بخشی از پیکربندی بیش از حد طول کشید؛ معمولاً یک فرمان کند درست بعد از راه‌اندازی. اغلب خودش برطرف می‌شود."),
    ("explain.legacy", "An old hyprland.conf-style error. Omarchy now reads hyprland.lua.",
     "خطایی به سبک hyprland.conf قدیمی. Omarchy حالا hyprland.lua را می‌خواند."),
    ("explain.other", "Hyprland reported a problem here.", "Hyprland اینجا مشکلی گزارش کرده."),
    ("cause.edit", "This came with an edit made after %1, when Hyprland last read this file cleanly.",
     "این مشکل با ویرایشی بعد از %1 آمد؛ آخرین باری که Hyprland این فایل را بی‌خطا خواند."),
    ("hero.brokenHealthy", "The last healthy version is from %1.", "آخرین نسخه‌ی سالم مال %1 است."),
    ("cause.unchanged", "This file hasn't changed since Hyprland last read it cleanly, so the cause is elsewhere: an update or another file.",
     "این فایل از آخرین باری که Hyprland آن را بی‌خطا خواند تغییری نکرده؛ پس علت جای دیگری است: یک به‌روزرسانی یا فایلی دیگر."),
    ("cause.update", "This file hasn't changed since Hyprland last read it cleanly. %1 was updated to %2 since: a renamed option is the likely cause.",
     "این فایل از آخرین باری که Hyprland آن را بی‌خطا خواند تغییری نکرده. از آن موقع %1 به نسخه‌ی %2 به‌روز شده؛ احتمالاً نام گزینه‌ای عوض شده."),
    ("cause.omarchy", "The error is inside Omarchy's defaults; something in your config may have led there.",
     "خطا داخل پیش‌فرض‌های Omarchy است؛ شاید چیزی در پیکربندی شما به آنجا رسیده باشد."),
    ("shell.parse", "This isn't valid JSON, so the shell is using its defaults and won't save bar changes.",
     "این JSON معتبر نیست؛ پس پوسته از پیش‌فرض‌ها استفاده می‌کند و تغییرات نوار را ذخیره نمی‌کند."),
    ("shell.version", "The file lacks \"version\": 1, so the shell ignores it and won't save bar changes.",
     "در این فایل ‎\"version\": 1‎ نیست؛ پس پوسته آن را نادیده می‌گیرد و تغییرات نوار را ذخیره نمی‌کند."),
    ("shell.not-object", "The file isn't a JSON object, so the shell ignores it.", "این فایل یک شیء JSON نیست؛ پس پوسته آن را نادیده می‌گیرد."),
    ("shell.unreadable", "The file can't be read.", "این فایل خوانده نمی‌شود."),
    ("warn.deprecated", "Hyprland says %1 is deprecated: %2", "به گفته‌ی Hyprland، %1 منسوخ شده: %2"),
    ("warn.duplicate", "%1 does two things at once (%2). Use o.rebind to replace Omarchy's binding.",
     "%1 هم‌زمان دو کار می‌کند (%2). برای جایگزین کردن میان‌بر Omarchy از o.rebind استفاده کنید."),
    ("chip.hyprOk", "Hyprland: no errors", "Hyprland: بدون خطا"),
    ("chip.hyprUnknown", "Hyprland: can't ask", "Hyprland: در دسترس نیست"),
    ("chip.shellOk", "Bar config readable", "پیکربندی نوار خواناست"),
    ("chip.healthyKept", {"one": "Healthy versions of %1 file", "other": "Healthy versions of %1 files"},
     {"one": "نسخه‌های سالم %1 فایل", "other": "نسخه‌های سالم %1 فایل"}),
    ("chip.defaultMoved", "Omarchy changed this default", "Omarchy این پیش‌فرض را عوض کرده"),
    ("health.how", "Config Guard checks each time Hyprland reloads its config, and keeps every clean load as a healthy version. A broken edit is one click from undone.",
     "نگهبان پیکربندی هر بار که Hyprland پیکربندی را دوباره می‌خواند بررسی می‌کند و هر بار خواندن بی‌خطا را به‌عنوان نسخه‌ی سالم نگه می‌دارد. یک ویرایش خراب با یک کلیک برمی‌گردد."),
    ("health.howOffline", "Hyprland can't be asked right now. Config Guard checks again when it reloads its config.",
     "فعلاً نمی‌شود از Hyprland پرسید. نگهبان پیکربندی وقتی Hyprland پیکربندی را دوباره بخواند باز بررسی می‌کند."),
    ("tty.text", "If Hyprland won't start, log in at a text console (Ctrl+Alt+F3) and run:",
     "اگر Hyprland بالا نیامد، در یک کنسول متنی (Ctrl+Alt+F3) وارد شوید و این را اجرا کنید:"),
    ("tty.install", "Make it a command", "به فرمان تبدیلش کن"),
    ("tty.installed", "Ready in ~/.local/bin", "آماده در ‎~/.local/bin"),

    # changes
    ("changes.source", "Compared with Omarchy's own copies in %1, on this machine. Nothing is downloaded.",
     "مقایسه با نسخه‌های خود Omarchy در %1، روی همین دستگاه. چیزی دانلود نمی‌شود."),
    ("changes.skelDiffers", "Your Omarchy checkout ships other defaults than the installed package (/etc/skel).",
     "نسخه‌ی Omarchy شما پیش‌فرض‌هایی متفاوت از بسته‌ی نصب‌شده (/etc/skel) دارد."),
    ("changes.noSource", "Omarchy's shipped configs weren't found on this machine.", "پیکربندی‌های همراه Omarchy روی این دستگاه پیدا نشد."),
    ("changes.backups", {"one": "%1 old .bak file sits beside your configs. Config Guard never deletes it.",
                         "other": "%1 old .bak files sit beside your configs. Config Guard never deletes them."},
     {"one": "%1 فایل ‎.bak‎ قدیمی کنار پیکربندی‌هایتان هست. نگهبان پیکربندی هیچ‌وقت آن را پاک نمی‌کند.",
      "other": "%1 فایل ‎.bak‎ قدیمی کنار پیکربندی‌هایتان هست. نگهبان پیکربندی هیچ‌وقت آن‌ها را پاک نمی‌کند."}),
    ("group.moreDefaults", {"one": "%1 more at Omarchy's default", "other": "%1 more at Omarchy's default"},
     {"one": "%1 فایل دیگر هم پیش‌فرض است", "other": "%1 فایل دیگر هم پیش‌فرض است"}),
    ("group.hideDefaults", "Hide the ones at default", "پنهان کردن پیش‌فرض‌ها"),
    ("group.matches", "matches Omarchy", "مثل Omarchy"),
    ("stale.title", "Omarchy changed these defaults since your copy", "Omarchy این پیش‌فرض‌ها را بعد از نسخه‌ی شما عوض کرده"),
    ("stale.text", "Your changes are still there; only Omarchy's newer lines are missing.",
     "تغییرات شما سر جایشان هستند؛ فقط خط‌های تازه‌ی Omarchy در نسخه‌ی شما نیست."),
    ("state.default", "default", "پیش‌فرض"),
    ("state.changes", {"one": "%1 change", "other": "%1 changes"}, {"one": "%1 تغییر", "other": "%1 تغییر"}),
    ("state.customized", "changed", "تغییر کرده"),
    ("state.missing", "missing", "نیست"),
    ("state.old-default", "older default", "پیش‌فرض قدیمی"),
    ("state.whitespace", "spacing only", "فقط فاصله‌ها"),
    ("state.linked", "symlink", "پیوند نمادین"),
    ("state.app-owned", "the app's own", "مال خود برنامه"),
    ("state.large", "too large", "بیش از حد بزرگ"),
    ("state.blocked", "skipped", "رد شد"),
    ("state.unshipped", "not shipped", "همراه Omarchy نیست"),
    ("state.unreadable", "unreadable", "خوانا نیست"),
    ("state.extra", "yours", "مال شما"),

    # apps
    ("app.hyprland", "Hyprland", "Hyprland"),
    ("app.nightlight", "Night light", "نور شب"),
    ("app.screenshare", "Screen sharing", "اشتراک صفحه"),
    ("app.shell", "Bar & shell", "نوار و پوسته"),
    ("app.omarchy", "Omarchy", "Omarchy"),
    ("app.terminal", "Terminals", "ترمینال‌ها"),
    ("app.tmux", "tmux", "tmux"),
    ("app.prompt", "Prompt (Starship)", "خط فرمان (Starship)"),
    ("app.git", "Git", "Git"),
    ("app.input", "Input method", "روش ورودی"),
    ("app.browser", "Browser", "مرورگر"),
    ("app.btop", "btop", "btop"),
    ("app.audio", "Audio", "صدا"),
    ("app.apps", "Other apps", "برنامه‌های دیگر"),

    # file
    ("note.monitors", "monitors.lua decides how your screens are set up. Resetting it can leave a screen dark until you undo, so it's never part of a bigger reset.",
     "monitors.lua چیدمان نمایشگرها را تعیین می‌کند. بازنشانی‌اش ممکن است تا وقتی واگرد کنید صفحه‌ای را خاموش بگذارد؛ برای همین هیچ‌وقت جزو بازنشانی گروهی نیست."),
    ("note.linked", "This is a symlink (yours, or a dotfiles setup). Config Guard never writes through links.",
     "این یک پیوند نمادین است (مال شما یا یک مجموعه‌ی dotfiles). نگهبان پیکربندی هیچ‌وقت از راه پیوند چیزی نمی‌نویسد."),
    ("note.appOwned", "Chromium rewrites this file itself; Omarchy's copy only seeds the first start. It's never reset.",
     "Chromium خودش این فایل را بازنویسی می‌کند؛ نسخه‌ی Omarchy فقط برای اولین اجراست. هیچ‌وقت بازنشانی نمی‌شود."),
    ("note.missing", "Omarchy ships this file, but it isn't in your ~/.config.", "Omarchy این فایل را دارد، اما در ‎~/.config‎ شما نیست."),
    ("note.oldDefault", "This is an older Omarchy default that you never edited. Updating it is safe.",
     "این یک پیش‌فرض قدیمی Omarchy است که هرگز ویرایشش نکرده‌اید. به‌روز کردنش بی‌خطر است."),
    ("note.whitespace", "Only blank lines or spacing differ.", "فقط خط‌های خالی یا فاصله‌ها فرق دارند."),
    ("note.default", "Your copy is Omarchy's default, byte for byte.", "نسخه‌ی شما دقیقاً همان پیش‌فرض Omarchy است."),
    ("note.theme", "Omarchy's theme switcher writes the icon theme here.", "تعویض‌کننده‌ی پوسته‌ی Omarchy نام بسته‌ی آیکون را اینجا می‌نویسد."),
    ("note.shell", "The shell rewrites this file when you move a widget. Your bar layout and plugins are kept unless you untick them.",
     "پوسته هر بار که ابزارکی را جابه‌جا کنید این فایل را بازنویسی می‌کند. چیدمان نوار و افزونه‌هایتان نگه داشته می‌شوند مگر تیکشان را بردارید."),
    ("three.title", "Omarchy changed this default since %1", "Omarchy این پیش‌فرض را بعد از %1 عوض کرده"),
    ("three.omarchy", "What Omarchy changed:", "آنچه Omarchy عوض کرده:"),
    ("three.mergeable", "It doesn't touch the lines you changed, so it can be added to your copy as is.",
     "به خط‌هایی که شما عوض کرده‌اید دست نمی‌زند؛ پس می‌شود همان‌طور به نسخه‌ی شما اضافه‌اش کرد."),
    ("three.conflicts", "It touches the same lines as your edit. Open the file to merge it by hand.",
     "به همان خط‌هایی دست می‌زند که شما ویرایش کرده‌اید. فایل را باز کنید و دستی ادغامش کنید."),
    ("three.noTool", "It can't be merged automatically here.", "اینجا نمی‌شود خودکار ادغامش کرد."),
    ("file.changes", {"one": "Your change", "other": "Your %1 changes"}, {"one": "تغییر شما", "other": "%1 تغییر شما"}),
    ("file.how", "Tick what to keep. Everything else goes back to Omarchy's default.",
     "هر چه را می‌خواهید بماند تیک بزنید. بقیه به پیش‌فرض Omarchy برمی‌گردد."),
    ("file.howLines", "This file doesn't read as valid Lua right now, so changes are shown line by line.",
     "این فایل الان Lua معتبر نیست؛ برای همین تغییرات خط به خط نشان داده می‌شوند."),
    ("file.keepNone", "Keep none", "هیچ‌کدام"),
    ("file.after", "What the reset does", "بازنشانی چه می‌کند"),
    ("file.fullDiff", "Whole file against the default", "کل فایل در برابر پیش‌فرض"),
    ("change.op.insert", "added", "اضافه شده"),
    ("change.op.delete", "removed", "حذف شده"),
    ("change.op.replace", "changed", "تغییر کرده"),
    ("change.removedBlank", "(lines removed)", "(خط‌های حذف‌شده)"),
    ("why.secret", "a secret: always kept, never shown", "یک رمز: همیشه می‌ماند و هرگز نشان داده نمی‌شود"),
    ("why.personal", "your identity: always kept", "هویت شما: همیشه می‌ماند"),
    ("why.setting", "an Omarchy setting (font, size, features)", "یک تنظیم Omarchy (قلم، اندازه، قابلیت‌ها)"),
    ("why.upstream", "new in Omarchy, not in your copy yet", "تازه در Omarchy، هنوز در نسخه‌ی شما نیست"),
    ("why.layout", "your bar layout or plugins", "چیدمان نوار یا افزونه‌های شما"),
    ("skip.nothing-to-reset", "Everything here is kept, so the reset changes nothing.", "همه‌چیز نگه داشته شده؛ پس بازنشانی چیزی را عوض نمی‌کند."),
    ("skip.keep-unsafe", "Keeping only these changes wouldn't leave valid code. Keep the ones they depend on too.",
     "نگه داشتن فقط این تغییرها کد معتبری باقی نمی‌گذارد. آن‌هایی را هم که به آن‌ها وابسته‌اند نگه دارید."),
    ("diff.more", {"one": "%1 more line", "other": "%1 more lines"}, {"one": "%1 خط دیگر", "other": "%1 خط دیگر"}),
    ("diff.less", "Less", "کمتر"),

    # confirm
    ("confirm.allTitle", "Reset everything to Omarchy's defaults?", "همه به پیش‌فرض‌های Omarchy بازنشانی شوند؟"),
    ("confirm.appTitle", "Reset %1 to Omarchy's defaults?", "%1 به پیش‌فرض‌های Omarchy بازنشانی شود؟"),
    ("confirm.monitorsTitle", "Reset monitors.lua?", "monitors.lua بازنشانی شود؟"),
    ("confirm.monitorsText", "This file decides how your screens are set up. If a screen goes dark afterwards, undo from the panel on another screen, or run config-guard undo at a text console.",
     "این فایل چیدمان نمایشگرها را تعیین می‌کند. اگر بعد از آن صفحه‌ای خاموش ماند، از پنل روی نمایشگر دیگر واگرد کنید، یا در کنسول متنی config-guard undo را اجرا کنید."),
    ("confirm.kept", "Your secrets, git identity, bar layout and Omarchy settings (font, size) are kept.",
     "رمزها، هویت git، چیدمان نوار و تنظیمات Omarchy (قلم، اندازه) نگه داشته می‌شوند."),
    ("confirm.monitorsLeft", "monitors.lua is left alone.", "به monitors.lua دست زده نمی‌شود."),
    ("confirm.undo", "A restore point is taken first and each file gets a .bak copy, like omarchy refresh. Undo puts everything back.",
     "اول یک نقطه‌ی بازیابی ساخته می‌شود و از هر فایل، مثل omarchy refresh، یک نسخه‌ی ‎.bak‎ گرفته می‌شود. واگرد همه را برمی‌گرداند."),
    ("confirm.button", {"one": "Reset %1 file", "other": "Reset %1 files"}, {"one": "بازنشانی %1 فایل", "other": "بازنشانی %1 فایل"}),
    ("confirm.nothing", "Nothing here differs from Omarchy's defaults.", "اینجا چیزی با پیش‌فرض‌های Omarchy فرق ندارد."),

    # results
    ("result.working.reset", "Resetting…", "در حال بازنشانی…"),
    ("result.working.undo", "Undoing…", "در حال واگرد…"),
    ("result.working.healthy", "Going back…", "در حال برگشت…"),
    ("result.working.merge", "Adding Omarchy's change…", "در حال افزودن تغییر Omarchy…"),
    ("result.working.move", "Moving…", "در حال انتقال…"),
    ("result.reset", "Reset %1. Your version is in a restore point and a .bak beside it.", "%1 بازنشانی شد. نسخه‌ی شما در یک نقطه‌ی بازیابی و یک فایل ‎.bak‎ کنارش هست."),
    ("result.undone", "Put back: %1.", "برگشت: %1."),
    ("result.healthy", "%1 is back to its healthy version of %2.", "%1 به نسخه‌ی سالم %2 برگشت."),
    ("result.merged", "Added Omarchy's change to %1.", "تغییر Omarchy به %1 اضافه شد."),
    ("result.moved", "Moved %1 to Config Guard's backup folder.", "%1 به پوشه‌ی پشتیبان نگهبان پیکربندی منتقل شد."),
    ("result.nothing", "Nothing needed resetting.", "چیزی برای بازنشانی نبود."),
    ("result.refused", "Hyprland refused the result, so nothing was changed.", "Hyprland نتیجه را نپذیرفت؛ پس چیزی تغییر نکرد."),
    ("refused.changed", "The file changed since you looked at it. Look again, then reset.", "فایل بعد از دیدن شما تغییر کرده. دوباره نگاه کنید و بعد بازنشانی کنید."),
    ("refused.linked", "It's a symlink; Config Guard never writes through links.", "این یک پیوند نمادین است؛ نگهبان پیکربندی از راه پیوند چیزی نمی‌نویسد."),
    ("refused.monitors-confirm", "monitors.lua needs its own yes.", "monitors.lua تأیید جداگانه می‌خواهد."),
    ("refused.nothing-to-undo", "There's nothing to undo.", "چیزی برای واگرد نیست."),
    ("refused.already-undone", "That was already undone.", "این قبلاً واگرد شده."),
    ("refused.no-healthy", "There's no earlier healthy version of that file.", "نسخه‌ی سالم قبلی از این فایل نیست."),
    ("refused.conflicts", "Omarchy's change and yours touch the same lines; merge it by hand.", "تغییر Omarchy و تغییر شما روی همان خط‌ها هستند؛ دستی ادغامش کنید."),
    ("refused.busy", "Config Guard is busy in a terminal; try again in a moment.", "نگهبان پیکربندی در یک ترمینال مشغول است؛ کمی بعد دوباره امتحان کنید."),
    ("refused.not-shipped", "Omarchy doesn't ship that file.", "Omarchy چنین فایلی ندارد."),
    ("refused.internal", "Something went wrong; nothing was changed.", "مشکلی پیش آمد؛ چیزی تغییر نکرد."),
    ("refused.other", "Not done: %1. Nothing was changed.", "انجام نشد: %1. چیزی تغییر نکرد."),

    # history
    ("history.points", "Changes by Config Guard", "تغییراتی که نگهبان پیکربندی داده"),
    ("history.none", "Nothing yet. Every reset will show here, ready to undo.", "هنوز چیزی نیست. هر بازنشانی اینجا می‌آید، آماده‌ی واگرد."),
    ("history.action.reset", "Reset", "بازنشانی"),
    ("history.action.undo", "Undo", "واگرد"),
    ("history.action.healthy", "Back to healthy", "برگشت به نسخه‌ی سالم"),
    ("history.action.merge", "Added Omarchy's change", "افزودن تغییر Omarchy"),
    ("history.action.move", "Moved aside", "منتقل شد"),
    ("history.undone", "undone", "واگرد شده"),
    ("history.healthy", "Healthy versions", "نسخه‌های سالم"),
    ("history.healthyHow", "Each time Hyprland or the bar reads these cleanly, that version is kept (the last 20).",
     "هر بار که Hyprland یا نوار این‌ها را بی‌خطا بخواند، آن نسخه نگه داشته می‌شود (۲۰ نسخه‌ی آخر)."),
    ("history.versions", {"one": "%1 version", "other": "%1 versions"}, {"one": "%1 نسخه", "other": "%1 نسخه"}),
    ("history.isCurrent", "the file is the newest healthy one", "فایل همان تازه‌ترین نسخه‌ی سالم است"),
    ("history.changedSince", "changed since %1", "بعد از %1 تغییر کرده"),

    # notifications
    ("notify.broken.title", "Hyprland can't read your config", "Hyprland نمی‌تواند پیکربندی شما را بخواند"),
    ("notify.broken.body", "Click to see what's wrong and go back to the last healthy version.", "کلیک کنید تا ببینید چه شده و به آخرین نسخه‌ی سالم برگردید."),
    ("notify.shell.title", "The bar can't read shell.json", "نوار نمی‌تواند shell.json را بخواند"),
    ("notify.shell.body", "Bar changes aren't saved until it's fixed. Click to go back to the last healthy version.",
     "تا درست نشود تغییرات نوار ذخیره نمی‌شود. برای برگشت به آخرین نسخه‌ی سالم کلیک کنید."),
]


RLM = "\u200f"


def rtl(s):
    if not s:
        return s
    if re.match(r"^[A-Za-z0-9%~\"(\u2066\u200e./]", s):
        return RLM + s
    return s


def build():
    en, fa = {}, {}
    keys = set()
    for k, e, f in S:
        assert k not in keys, "duplicate key " + k
        keys.add(k)
        en[k] = e
        if isinstance(f, dict):
            fa[k] = {c: rtl(v) for c, v in f.items()}
        else:
            fa[k] = rtl(f)
        assert type(e) == type(f), k
        if isinstance(e, str):
            for ph in re.findall(r"%\d", e):
                assert ph in f, "placeholder %s missing in fa %s" % (ph, k)
    os.makedirs(OUT, exist_ok=True)
    for name, d in (("en", en), ("fa", fa)):
        with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    print("i18n: %d keys" % len(en))


build()
