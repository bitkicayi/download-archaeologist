"""download-archaeologist: the command line."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict

from . import (__version__, i18n, last_words, moves, packages, plan as planmod, remind, rules as rulesmod, strata,
               twins, xdg)
from .i18n import _

PROG = "download-archaeologist"
EXIT_OK, EXIT_ERR, EXIT_USAGE, EXIT_INTERRUPTED = 0, 1, 2, 130
KIND_ORDER = ["document", "image", "audio", "video", "cad", "code", "archive", "installer", "other"]


# ---------------------------------------------------------------- looks

def _color():
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def paint(s, code):
    return f"\033[{code}m{s}\033[0m" if _color() else s


def dim(s):
    return paint(s, "2")


def bold(s):
    return paint(s, "1")


def say(msg=""):
    print(msg, flush=True)


def err(msg):
    print(msg, file=sys.stderr, flush=True)


def human(n: int) -> str:
    for unit in ("b", "kb", "mb", "gb"):
        if n < 1024 or unit == "gb":
            return f"{n:.0f} {unit}" if unit == "b" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} gb"


def size(s: str) -> int:
    """100mb, 1.5g, 700k or plain bytes. ValueError otherwise (argparse shows it)."""
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*([kmgt]?)i?b?", s.strip().lower())
    if not m:
        raise ValueError(s)
    return int(float(m[1].replace(",", ".")) * 1024 ** " kmgt".index(m[2] or " "))


def pad(s: str, width: int) -> str:
    return s + " " * max(1, width - len(s))


class Site:
    """Where we dig: the real home, or the demo's made-up one."""
    def __init__(self, home, demo=False):
        self.home, self.demo = home, demo
        self.dirs = xdg.user_dirs(home)
        self._rules = None

    @property
    def downloads(self):
        return self.dirs["DOWNLOAD"]

    @property
    def rules(self):
        if self._rules is None:                 # read when first needed: `undo` works whatever they say
            self._rules = rulesmod.load(self.home)
        return self._rules

    def destination(self, find):
        return planmod.destination(find, self.dirs, self.rules)

    def t(self, path):
        return xdg.tilde(path, self.home)


# ---------------------------------------------------------------- dig

def cmd_dig(a, site):
    finds, folders, partial = strata.dig(site.downloads)
    copies = twins.mark(finds)
    if a.json:
        say(json.dumps({"downloads": site.downloads, "folders": folders, "in_progress": partial,
                        "finds": [f.as_json() for f in finds]}, indent=2, ensure_ascii=False))
        return EXIT_OK
    by_kind, by_rule = defaultdict(list), defaultdict(list)
    for f in finds:
        rule = rulesmod.match(f.name, site.rules)
        (by_rule[rule] if rule else by_kind[f.kind]).append(f)
    say(bold(_("report_title", dir=site.t(site.downloads))))
    if not finds:
        say(_("empty_site"))
        return EXIT_OK
    total = sum(f.size for f in finds)
    say(_("report_summary", n=len(finds), size=human(total)) +
        (" " + _("report_folders", n=folders) if folders else "") +
        (" " + _("report_partial", n=partial) if partial else ""))
    say()
    say(dim("  " + pad(_("col_layer"), 16) + pad(_("col_finds"), 8) + _("col_size")))
    by_layer = defaultdict(list)
    for f in finds:
        by_layer[f.layer].append(f)
    for name, _limit in strata.LAYERS:
        fs = by_layer.get(name, [])
        say("  " + pad(_("layer_" + name), 16) + pad(str(len(fs)), 8) + (human(sum(f.size for f in fs)) if fs else dim("·")))

    def heading(col):
        say()
        say(dim("  " + pad(_(col), 16) + pad(_("col_finds"), 8) + pad(_("col_size"), 11) + _("col_home")))
    if by_kind:
        heading("col_kind")
    for k in KIND_ORDER:
        fs = by_kind.get(k)
        if not fs:
            continue
        to = site.destination(fs[0])
        where = "→ " + site.t(to) if to else dim(_("stays"))
        say("  " + pad(_("kind_" + k), 16) + pad(str(len(fs)), 8) + pad(human(sum(f.size for f in fs)), 11) + where)
    if by_rule:
        heading("col_rule")
    for r in dict.fromkeys(site.rules):
        fs = by_rule.get(r)
        if fs:
            say("  " + pad(r.pattern, 16) + pad(str(len(fs)), 8) + pad(human(sum(f.size for f in fs)), 11) +
                ("→ " + site.t(r.to) if r.to else dim(_("stays_by_rule"))))
    say()
    oldest = finds[0]
    words = last_words.of(oldest.path)
    say(_("oldest", name=oldest.name, days=oldest.days) + (dim(f"  “{words}”") if words else ""))
    albums = [f for f in finds if f.photos]
    if albums:
        say(_("albums", n=len(albums), names=", ".join(f.name for f in albums[:3])))
    if copies:
        say(_("copies", n=len(copies), size=human(sum(f.size for f in copies)),
              names=", ".join(f.name for f in copies[:3]) + (" …" if len(copies) > 3 else "")))
    steps, _stay = planmod.make(finds, site.dirs, rules=site.rules)
    old = sum(1 for f in finds if f.days >= 365)
    say()
    if steps:
        say(dim(_("next_sort", n=len(steps))))
    say(dim(_("next_interview", n=old) if old else _("next_interview_none")))
    if copies:
        say(dim(_("next_copies", n=len(copies))))
    return EXIT_OK


# ---------------------------------------------------------------- sort

def _confirm(a, question=None):
    if getattr(a, "yes", False):
        return True
    if not sys.stdin.isatty():
        err(_("need_yes"))
        return False
    try:
        ans = input((question or _("proceed")) + " " + _("yn") + " ").strip().lower()
    except EOFError:
        return False
    return ans in _("yes_answers").split(",")


def _open_journal(site, what):
    try:
        return moves.Journal(site.home, what)
    except OSError as e:
        err(paint(_("journal_closed", path=site.t(moves.journal_path(site.home)), err=e.strerror or e), "31"))
        return None


def cmd_sort(a, site):
    finds, _folders, _partial = strata.dig(site.downloads)
    steps, stay = planmod.make(finds, site.dirs, settle=a.settle, rules=site.rules)
    if not steps:
        say(_("nothing_to_sort"))
        return EXIT_OK
    groups = defaultdict(list)
    for s in steps:
        groups[s.to].append(s.find)
    say(bold(_("sort_title", n=len(steps), dir=site.t(site.downloads))))
    for to, fs in groups.items():
        say()
        say(f"  → {bold(site.t(to))}  {dim(f'({len(fs)}, {human(sum(f.size for f in fs))})')}")
        shown = fs if a.all else fs[:5]
        for f in shown:
            say("      " + f.name + dim(f"  · {_('days_short', d=f.days)}"))
        if len(fs) > len(shown):
            say("      " + dim(_("and_more", n=len(fs) - len(shown))))
    young = sum(1 for f in stay if f.days < a.settle and site.destination(f))
    say()
    if young:
        say(dim(_("sort_young", n=young, d=a.settle)))
    say(dim(_("sort_stays", n=len(stay) - young)))
    if not a.apply:
        say(dim(_("sort_dry")))
        return EXIT_OK
    if not _confirm(a):
        say(_("cancelled"))
        return EXIT_OK
    failed, interrupted = [], False
    journal = _open_journal(site, "sort")
    if not journal:
        return EXIT_ERR
    with journal:
        try:
            for s in steps:
                try:
                    journal.move(s.find.path, s.to)
                except (OSError, moves.Refused) as e:
                    failed.append((s.find, e))
        except KeyboardInterrupt:
            interrupted = True
    if interrupted:
        say()
        say(_("sort_interrupted", n=journal.count, total=len(steps)))
    else:
        say(paint(_("sorted", n=journal.count), "32"))
    for f, e in failed:
        err(paint(_("move_failed", name=f.name, err=getattr(e, "strerror", None) or e), "31"))
    if journal.count:
        say(dim(_("undo_hint")))
    return EXIT_INTERRUPTED if interrupted else EXIT_ERR if failed else EXIT_OK


# ---------------------------------------------------------------- interview

def _paper_exorcist():
    return shutil.which("paper-exorcist")


def _exorcise(site, f):
    pdf = moves.free_name(os.path.dirname(f.path), os.path.splitext(f.name)[0] + ".pdf")
    if site.demo:
        say(dim(_("demo_exorcist", cmd=f"paper-exorcist -o '{os.path.basename(pdf)}' '{f.name}'")))
        return
    say(dim(_("exorcising", name=f.name)))
    r = subprocess.run([_paper_exorcist(), "-o", pdf, f.path])
    if r.returncode == 0 and os.path.exists(pdf):
        say(paint(_("exorcised", pdf=site.t(pdf)), "32"))
    else:
        err(_("exorcise_failed", rc=r.returncode))


def _ask(prompt, keys):
    while True:
        try:
            ans = input(prompt).strip().lower()
        except EOFError:
            return "q"
        if ans[:1] in keys:
            return ans[:1]
        say(dim(_("which_key", keys="/".join(keys))))


def _twin_still_here(f, finds, where):
    """Where an identical file still is, if there is one: burying this find would lose nothing."""
    family = f.copy_of or f.name
    for g in finds:
        if g is not f and family in (g.name, g.copy_of) and os.path.exists(where.get(g.name, "")):
            return where[g.name]
    return None


def cmd_interview(a, site):
    site.rules                                      # a bad one stops us before the first question
    finds, _folders, _partial = strata.dig(site.downloads)
    twins.mark(finds)
    where = {f.name: f.path for f in finds}         # where each find is now; the trashed ones drop out
    if a.copies:
        cands = [f for f in finds if f.copy_of]
        if not cands:
            say(_("no_copies"))
            return EXIT_OK
    else:
        cands = [f for f in finds if f.days >= a.older_than]
    if a.kind or a.larger_than:
        cands = [f for f in cands if (not a.kind or f.kind in a.kind) and f.size >= (a.larger_than or 0)]
        if not cands:
            say(_("nobody_like_that") if a.copies else _("nobody_like_that_old", d=a.older_than))
            return EXIT_OK
    if a.larger_than:
        cands.sort(key=lambda f: -f.size)           # it's about the space, so the biggest speak first
    if not cands:
        say(_("nobody_old", d=a.older_than))
        if a.older_than > 30 and finds:
            say(dim(_("nobody_old_hint", d=finds[0].days)))
        return EXIT_OK
    say(bold(_("copies_title", n=len(cands)) if a.copies else _("interview_title", n=len(cands), d=a.older_than)))
    say(dim(_("interview_keys")))
    kept, trashed, skipped = 0, 0, 0
    journal = _open_journal(site, "interview")
    if not journal:
        return EXIT_ERR
    try:
        for i, f in enumerate(cands, 1):
            if not os.path.exists(f.path):
                continue
            to = site.destination(f)
            say()
            say(f"{dim(f'[{i}/{len(cands)}]')} {bold(f.name)}")
            say("       " + dim(_("one_" + f.kind) + " · " + human(f.size) + " · " + _("untouched", d=f.days)))
            words = last_words.of(f.path)
            say("       " + (_("last_words", w=words) if words else dim(_("no_last_words"))))
            if strata.ext_of(f.name) == "deb" and not site.demo:
                have = packages.verdict(f.path)
                if have:
                    say("       " + _("installed_" + have[0], v=have[1]))
            twin = _twin_still_here(f, finds, where)
            if twin:
                say("       " + _("has_twin", where=site.t(twin)))
            options = [("k", _("opt_keep_to", dir=site.t(to)) if to else _("opt_keep_here")),
                       ("t", _("opt_trash")), ("s", _("opt_skip")), ("o", _("opt_open"))]
            if f.photos and (_paper_exorcist() or site.demo):
                options.insert(1, ("p", _("opt_pdf", n=f.photos)))
            options.append(("q", _("opt_quit")))
            prompt = "  " + "  ".join(f"{bold('(' + k + ')')} {label}" for k, label in options) + "\n  > "
            while True:
                choice = _ask(prompt, [k for k, _l in options])
                if choice == "o":
                    if site.demo:
                        say(dim(_("demo_open")))
                    else:
                        subprocess.Popen(["xdg-open", f.path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    continue
                if choice == "p":
                    _exorcise(site, f)
                    continue                       # the zip still needs a verdict
                break
            if choice == "q":
                break
            if choice == "s" or (choice == "k" and not to):
                skipped += choice == "s"
                kept += choice == "k"
                continue
            try:
                if choice == "k":
                    where[f.name] = journal.move(f.path, to)
                    kept += 1
                    say("       " + paint(_("sent_home", dir=site.t(to)), "32"))
                else:
                    journal.trash(f.path)
                    del where[f.name]
                    trashed += 1
                    say("       " + paint(_("buried"), "33"))
            except (OSError, moves.Refused) as e:
                err("       " + paint(_("move_failed", name=f.name, err=getattr(e, "strerror", None) or e), "31"))
    except KeyboardInterrupt:
        say()
    finally:
        journal.close()
    say()
    say(_("interview_done", kept=kept, trashed=trashed, skipped=skipped))
    if journal.count:
        say(dim(_("undo_hint")))
    return EXIT_OK


# ---------------------------------------------------------------- undo

def cmd_undo(a, site):
    all_ = moves.sessions(site.home)
    if not all_:
        say(_("nothing_to_undo"))
        return EXIT_OK
    last = all_[-1]
    n_move = sum(1 for e in last["entries"] if e["how"] == "move")
    n_trash = sum(1 for e in last["entries"] if e["how"] == "trash")
    import time as _t
    when = _t.strftime("%Y-%m-%d %H:%M", _t.localtime(last["time"]))
    say(_("undo_what", what=last["what"], when=when, moved=n_move, trashed=n_trash))
    if not _confirm(a):
        say(_("cancelled"))
        return EXIT_OK
    restored, skipped, _s = moves.undo_last(site.home)
    say(paint(_("undone", n=len(restored)), "32"))
    for e, why in skipped:
        err(paint(_("undo_" + why, name=os.path.basename(e.src), where=site.t(e.src)), "33"))
    return EXIT_OK if not skipped else EXIT_ERR


# ---------------------------------------------------------------- remind

def cmd_remind(a, site):
    if a.weekly or a.stop:
        if site.demo:
            say(dim(_("demo_remind")))
            return EXIT_OK
        try:
            if a.weekly:
                remind.turn_on(site.home, i18n.lang(), a.older_than)
                say(paint(_("remind_on"), "32"))
            else:
                say(_("remind_off") if remind.turn_off(site.home) else _("remind_was_off"))
        except remind.NoTimer as e:
            err(_(str(e)))
            return EXIT_ERR
        return EXIT_OK
    old = [f for f in strata.dig(site.downloads)[0] if f.days >= a.older_than]
    if not old:
        if not a.notify:                            # no news isn't worth a notification
            say(_("nobody_old", d=a.older_than))
        return EXIT_OK
    message = _("remind_count", n=len(old), size=human(sum(f.size for f in old)), d=a.older_than)
    if not (a.notify and remind.notify(_("remind_title"), message + "\n" + _("remind_next"))):
        say(message)                                # nobody at the desk: the timer's journal keeps it
        say(dim(_("remind_next")))
    return EXIT_OK


# ---------------------------------------------------------------- parser

def build_parser():
    table = i18n.ARGPARSE_TR if i18n.lang() == "tr" else {}
    argparse._ = lambda s: table.get(s, s)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--lang", choices=i18n.LANGS, default=argparse.SUPPRESS, help=_("h_lang"))
    common.add_argument("--demo", action="store_true", default=argparse.SUPPRESS, help=_("h_demo"))
    ap = argparse.ArgumentParser(prog=PROG, description=_("app_desc"), parents=[common], epilog=_("help_epilog"),
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    sub = ap.add_subparsers(dest="cmd", metavar="COMMAND")

    def cmd(name, key):
        return sub.add_parser(name, parents=[common], help=_(key), description=_(key),
                              formatter_class=argparse.RawDescriptionHelpFormatter)
    s = cmd("dig", "c_dig")
    s.add_argument("--json", action="store_true", help=_("h_json"))
    s = cmd("sort", "c_sort")
    s.add_argument("--apply", action="store_true", help=_("h_apply"))
    s.add_argument("-y", "--yes", action="store_true", help=_("h_yes"))
    s.add_argument("--settle", type=int, default=1, metavar="DAYS", help=_("h_settle"))
    s.add_argument("--all", action="store_true", help=_("h_all"))
    s = cmd("interview", "c_interview")
    s.add_argument("--older-than", type=int, default=365, metavar="DAYS", help=_("h_older"))
    s.add_argument("--copies", action="store_true", help=_("h_copies"))
    s.add_argument("--kind", choices=KIND_ORDER, action="append", metavar="KIND",
                   help=_("h_kind", kinds=", ".join(KIND_ORDER)))
    s.add_argument("--larger-than", type=size, metavar="SIZE", help=_("h_larger"))
    s = cmd("undo", "c_undo")
    s.add_argument("-y", "--yes", action="store_true", help=_("h_yes"))
    s = cmd("remind", "c_remind")
    s.add_argument("--older-than", type=int, default=365, metavar="DAYS", help=_("h_older_remind"))
    s.add_argument("--notify", action="store_true", help=_("h_notify"))
    g = s.add_mutually_exclusive_group()
    g.add_argument("--weekly", action="store_true", help=_("h_weekly"))
    g.add_argument("--stop", action="store_true", help=_("h_stop"))
    return ap


COMMANDS = {"dig": cmd_dig, "sort": cmd_sort, "interview": cmd_interview, "undo": cmd_undo, "remind": cmd_remind}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    lang = None
    for i, x in enumerate(argv):
        if x == "--lang" and i + 1 < len(argv):
            lang = argv[i + 1]
        elif x.startswith("--lang="):
            lang = x.split("=", 1)[1]
    i18n.set_lang(lang)
    try:
        a = build_parser().parse_args(argv)
        if not a.cmd:
            a = build_parser().parse_args(argv + ["dig"])
    except SystemExit as e:
        return e.code
    demo = None
    if getattr(a, "demo", False):
        from . import demo as demomod
        demo = demomod.Site()
        site = Site(demo.home, demo=True)
        err(dim(_("demo_note", dir=demo.home)))
    else:
        site = Site(os.path.expanduser("~"))
    try:
        return COMMANDS[a.cmd](a, site)
    except rulesmod.BadRule as e:
        err(_("bad_rule", path=site.t(rulesmod.rules_path(site.home)), line=e.line, text=e.text))
        return EXIT_USAGE
    except KeyboardInterrupt:
        return EXIT_INTERRUPTED
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return EXIT_OK
    finally:
        if demo:
            demo.close()
