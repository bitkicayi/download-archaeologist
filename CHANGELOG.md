# changelog

the field journal. dates are approximate, like everything in archaeology.

## unreleased

- copies: `dig` notices files that repeat another one byte for byte, whatever they're called, and `interview --copies` asks about just those. any find with an identical twin says where the twin is. `dig --json` has `copy_of`.
- rules: `~/.config/download-archaeologist/rules` says where a name goes (`*fatura* -> ~/Belgeler/faturalar`, `*.iso -> stay`), before its kind does.
- `interview --kind KIND` and `interview --larger-than SIZE` (biggest first) ask only the finds you have in mind.
- more last words: an epub's title and author, who sings an mp3, a jpg's size and when it was taken, the package, version and purpose of a `.deb`.
- a `.deb` in the interview says whether its package is already installed, and whether that one is newer or older.
- `remind` counts the old finds in one line. `--weekly` sets a systemd user timer that does it every monday as a notification, `--stop` removes it. it never moves anything.
- tab completion for zsh and fish, and `make deb` for a package apt can install.
- fixed: looking into a zip or an office file counted as opening it, so a single `dig` made every old zip look brand new and `interview` never got to it. they're read without a trace now, like everything else.
- fixed: the field journal is written move by move, not at the end, so a `sort` or `interview` cut short by ctrl+c or a closed terminal can still be undone. if the journal can't be written, nothing moves.
- fixed: one unreadable line in the journal no longer hides every dig before it.
- fixed: a copy to another disk that's interrupted doesn't leave half a file at the destination.
- fixed: odt files were promised last words and never got any. they speak now, and so do ods and odp, and slides without a title say their first line.
- fixed (security): run from inside the downloads folder, the installed command would import a downloaded `json.py` as if it were python's own. it no longer looks there.
- fixed: one damaged zip could end the whole dig. now it just says nothing.

## 0.1.0

- first dig.
- `dig`: the excavation report. finds by layer (this week, this month, this year, older) and by kind, with each kind's size and the folder it would go home to. the deepest find and what it last said. zips that are mostly photos. `--json` for every find.
- `sort`: documents, images, audio, video and cad files go to the folders `user-dirs.dirs` names, cad and 3d files to a `cad` shelf inside documents. moves nothing without `--apply`, asks before it does, leaves anything touched in the last day, and never overwrites: a taken name becomes `name (2).ext`.
- `interview`: the finds untouched for a year (or `--older-than`), one at a time, each saying its last words first: a pdf's title (utf-16 and octal-escaped ones too, since that's how half the turkish pdfs store theirs), an office file's title or first paragraph, a spreadsheet's sheets, a text file's first real line, a zip's contents, a png's size. then keep, trash, skip, open, or, for a zip of photos, hand it to paper-exorcist first.
- the trash is the freedesktop trash, `.trashinfo` and all, so the file manager can restore from it.
- `undo`: every move goes into a field journal, and `undo` puts the last run back. a find whose old spot is taken waits for the next undo; one that's gone for good (trash emptied) is forgotten instead of blocking the rest.
- files are read with `O_NOATIME`, so asking a file for its last words doesn't make it look recently opened.
- english and turkish, a man page in both, tab completion, and `--demo` for a downloads folder that isn't yours.
