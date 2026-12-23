"""Every sentence the archaeologist says, in english and turkish.

Language: --lang, else DA_LANG, else LC_ALL / LC_MESSAGES / LANG (tr* -> turkish), else english.
Command names and json keys are never translated.
"""
from __future__ import annotations

import os

LANGS = ("en", "tr")
_lang = "en"


def detect(env=None) -> str:
    env = os.environ if env is None else env
    for var in ("DA_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = env.get(var)
        if v:
            return "tr" if v.lower().startswith("tr") else "en"
    return "en"


def set_lang(lang=None) -> str:
    global _lang
    _lang = lang if lang in LANGS else detect()
    return _lang


def lang() -> str:
    return _lang


def _(key: str, **kw) -> str:
    en, tr = MSG[key]
    s = tr if _lang == "tr" else en
    return s.format(**kw) if kw else s


ARGPARSE_TR = {
    "usage: ": "kullanım: ",
    "positional arguments": "argümanlar",
    "options": "seçenekler",
    "show this help message and exit": "bu yardımı göster ve çık",
    "show program's version number and exit": "sürümü göster ve çık",
    "%(prog)s: error: %(message)s\n": "%(prog)s: hata: %(message)s\n",
    "invalid choice: %(value)r (choose from %(choices)s)": "geçersiz seçim: %(value)r (seçenekler: %(choices)s)",
    "invalid choice: %(value)r, maybe you meant %(closest)r? ": "geçersiz seçim: %(value)r, %(closest)r mı demek istedin? ",
    "unrecognized arguments: %s": "tanınmayan argümanlar: %s",
    "expected one argument": "bir değer bekleniyordu",
    "invalid %(type)s value: %(value)r": "geçersiz değer: %(value)r",
    "argument %(argument_name)s: %(message)s": "%(argument_name)s: %(message)s",
}

MSG: dict[str, tuple[str, str]] = {
    # ---- general
    "app_desc": ("digs through your downloads folder, dates every layer, and sends the finds home.\n"
                 "documents to documents, photos to pictures. the rest gets an interview.",
                 "indirilenler klasörünü kazar, her katmanı tarihler, buluntuları evlerine gönderir.\n"
                 "belgeler belgelere, fotoğraflar resimlere. gerisi tek tek sorguya çekilir."),
    "help_epilog": ("examples:\n"
                    "  download-archaeologist                    the excavation report\n"
                    "  download-archaeologist sort               what would go where (moves nothing)\n"
                    "  download-archaeologist sort --apply       send them home, after asking\n"
                    "  download-archaeologist interview          one by one, the ones untouched for a year\n"
                    "  download-archaeologist interview --older-than 60\n"
                    "  download-archaeologist undo               put the last dig back\n\n"
                    "more: man download-archaeologist",
                    "örnekler:\n"
                    "  download-archaeologist                    kazı raporu\n"
                    "  download-archaeologist sort               ne nereye gider (hiçbir şey taşımaz)\n"
                    "  download-archaeologist sort --apply       sorduktan sonra evlerine gönder\n"
                    "  download-archaeologist interview          bir yıldır dokunulmayanlar, tek tek\n"
                    "  download-archaeologist interview --older-than 60\n"
                    "  download-archaeologist undo               son kazıyı geri al\n\n"
                    "fazlası: man download-archaeologist"),
    "cancelled": ("cancelled. nothing moved.", "iptal edildi. hiçbir şey taşınmadı."),
    "proceed": ("go ahead?", "devam edilsin mi?"),
    "yes_answers": ("y,yes", "e,evet,y,yes"),
    "yn": ("[y/N]", "[e/H]"),
    "need_yes": ("not a terminal, so nobody to ask. add --yes if you mean it.",
                 "terminal yok, soracak kimse yok. emin isen --yes ekle."),
    "demo_note": ("(demo: a made-up downloads folder in {dir}. it's real, it's just not yours, and it's gone when this ends.)",
                  "(demo: {dir} içinde uydurma bir indirilenler klasörü. gerçek, sadece senin değil, iş bitince silinir.)"),

    # ---- commands and options
    "c_dig": ("the excavation report (the default): layers, kinds, where each would go",
              "kazı raporu (varsayılan): katmanlar, türler, hangisi nereye gider"),
    "c_sort": ("send documents, photos, music, videos and cad files to their folders",
               "belgeleri, fotoğrafları, müziği, videoları ve cad dosyalarını klasörlerine gönder"),
    "c_interview": ("one find at a time: hear its last words, then keep it, trash it or skip it",
                    "her seferinde bir buluntu: son sözlerini dinle, sonra sakla, çöpe at ya da geç"),
    "c_undo": ("put everything the last sort or interview moved back where it was",
               "son sort ya da interview'in taşıdığı her şeyi eski yerine koy"),
    "c_remind": ("count the old finds in one line, or once a week by itself. moves nothing",
                 "eski buluntuları tek satırda say, istersen haftada bir kendiliğinden. hiçbir şey taşımaz"),
    "h_lang": ("interface language", "arayüz dili"),
    "h_demo": ("dig through a made-up downloads folder instead (safe: yours is never touched)",
               "onun yerine uydurma bir indirilenler klasörünü kaz (güvenli: seninkine dokunulmaz)"),
    "h_json": ("machine-readable output", "makinenin okuyacağı çıktı"),
    "h_apply": ("actually move them (asks first)", "gerçekten taşı (önce sorar)"),
    "h_yes": ("don't ask", "sorma"),
    "h_settle": ("leave anything touched in the last DAYS days (default 1): it's still in use",
                 "son DAYS gün içinde dokunulanları bırak (varsayılan 1): hâlâ kullanılıyor"),
    "h_all": ("list every file, not five per folder", "klasör başına beş değil, her dosyayı listele"),
    "h_older": ("interview files untouched for at least DAYS days (default 365)",
                "en az DAYS gündür dokunulmamış dosyaları sorgula (varsayılan 365)"),
    "h_older_remind": ("count files untouched for at least DAYS days (default 365)",
                       "en az DAYS gündür dokunulmamış dosyaları say (varsayılan 365)"),
    "h_notify": ("as a desktop notification, and only if there is something to say",
                 "masaüstü bildirimi olarak, o da sadece söyleyecek bir şey varsa"),
    "h_weekly": ("do that every monday, with a systemd user timer",
                 "bunu her pazartesi yap, bir systemd kullanıcı zamanlayıcısıyla"),
    "h_stop": ("no more mondays: remove the timer", "pazartesileri bırak: zamanlayıcıyı kaldır"),
    "h_kind": ("only this kind (more than once for more kinds): {kinds}",
               "sadece bu tür (birden çok tür için tekrarla): {kinds}"),
    "h_larger": ("only files of at least SIZE (100mb, 1.5g), biggest first",
                 "sadece en az SIZE olan dosyalar (100mb, 1.5g), en büyükten başlayarak"),
    "h_copies": ("interview the files that repeat another one byte for byte, however old",
                 "yaşına bakmadan, bir başkasının birebir aynısı olan dosyaları sorgula"),

    # ---- dig
    "report_title": ("excavation report: {dir}", "kazı raporu: {dir}"),
    "empty_site": ("nothing here. the site has been excavated, or never settled.",
                   "burada bir şey yok. alan ya kazılmış ya da hiç yerleşilmemiş."),
    "report_summary": ("{n} finds, {size}.", "{n} buluntu, {size}."),
    "report_folders": ("{n} folders left alone.", "{n} klasöre dokunulmadı."),
    "report_partial": ("{n} still downloading, ignored.", "{n} tanesi hâlâ iniyor, yok sayıldı."),
    "col_layer": ("layer", "katman"),
    "col_kind": ("kind", "tür"),
    "col_rule": ("your rules", "kuralların"),
    "stays_by_rule": ("stays: you said so", "kalır: sen öyle dedin"),
    "bad_rule": ("{path}, line {line}: “{text}” isn't a rule. they look like `*.ino -> ~/Arduino` or `*.iso -> stay`. nothing moved.",
                 "{path}, satır {line}: “{text}” bir kural değil. kurallar şöyle olur: `*.ino -> ~/Arduino` ya da `*.iso -> stay`. hiçbir şey taşınmadı."),
    "col_finds": ("finds", "adet"),
    "col_size": ("size", "boyut"),
    "col_home": ("home", "evi"),
    "layer_week": ("this week", "bu hafta"),
    "layer_month": ("this month", "bu ay"),
    "layer_year": ("this year", "bu yıl"),
    "layer_older": ("older", "daha eski"),
    "kind_document": ("documents", "belgeler"),
    "kind_image": ("images", "görseller"),
    "kind_audio": ("audio", "ses"),
    "kind_video": ("video", "video"),
    "kind_cad": ("cad / 3d", "cad / 3b"),
    "kind_code": ("code / data", "kod / veri"),
    "kind_archive": ("archives", "arşivler"),
    "kind_installer": ("installers", "kurulumlar"),
    "kind_other": ("other", "diğer"),
    "one_document": ("document", "belge"),
    "one_image": ("image", "görsel"),
    "one_audio": ("audio", "ses"),
    "one_video": ("video", "video"),
    "one_cad": ("cad / 3d", "cad / 3b"),
    "one_code": ("code / data", "kod / veri"),
    "one_archive": ("archive", "arşiv"),
    "one_installer": ("installer", "kurulum dosyası"),
    "one_other": ("something", "bir şey"),
    "stays": ("stays: judged one by one", "kalır: tek tek değerlendirilir"),
    "oldest": ("the deepest find: {name}, untouched for {days} days.", "en derindeki buluntu: {name}, {days} gündür dokunulmamış."),
    "albums": ("{n} zip(s) full of photos ({names}): paper-exorcist could make pdfs of them in `interview`.",
               "{n} zip fotoğrafla dolu ({names}): `interview` sırasında paper-exorcist onlardan pdf yapabilir."),
    "copies": ("{n} find(s) are copies of another one here ({names}): {size} you already have.",
               "{n} buluntu buradaki bir başkasının kopyası ({names}): zaten sende olan {size}."),
    "next_copies": ("      `download-archaeologist interview --copies` asks the {n} that are just copies.",
                    "      `download-archaeologist interview --copies` sadece kopya olan {n} dosyaya sorar."),
    "next_sort": ("next: `download-archaeologist sort` shows where {n} finds would go. nothing moves until --apply.",
                  "sırada: `download-archaeologist sort` {n} buluntunun nereye gideceğini gösterir. --apply olmadan hiçbir şey taşınmaz."),
    "next_interview": ("      `download-archaeologist interview` asks the {n} untouched for a year for their last words.",
                       "      `download-archaeologist interview` bir yıldır dokunulmayan {n} dosyaya son sözlerini sorar."),
    "next_interview_none": ("      nothing has been down there for a year. `interview --older-than 60` digs shallower.",
                            "      bir yıldır orada bekleyen bir şey yok. `interview --older-than 60` daha sığ kazar."),

    # ---- sort
    "nothing_to_sort": ("nothing to send home. everything here is either young, or not a document, photo, song, video or cad file.",
                        "evine gönderilecek bir şey yok. buradaki her şey ya çok yeni ya da belge, fotoğraf, şarkı, video veya cad dosyası değil."),
    "sort_title": ("{n} finds in {dir} have a home to go to:", "{dir} içinde {n} buluntunun gidecek bir evi var:"),
    "days_short": ("{d} days", "{d} gün"),
    "and_more": ("… and {n} more (--all lists them)", "… ve {n} tane daha (--all hepsini listeler)"),
    "sort_young": ("{n} touched in the last {d} day(s) stay: they're still in use.",
                   "son {d} gün içinde dokunulan {n} dosya kalıyor: hâlâ kullanılıyorlar."),
    "sort_stays": ("{n} other finds stay (code, archives, installers, …): `interview` is for those.",
                   "{n} diğer buluntu kalıyor (kod, arşiv, kurulum, …): onlar için `interview` var."),
    "sort_dry": ("nothing moved. --apply moves them, after asking. nothing is ever overwritten, and `undo` puts it all back.",
                 "hiçbir şey taşınmadı. --apply sorduktan sonra taşır. hiçbir dosyanın üzerine yazılmaz, `undo` hepsini geri koyar."),
    "sorted": ("✓ {n} finds sent home.", "✓ {n} buluntu evine gönderildi."),
    "sort_interrupted": ("stopped. {n} of {total} finds had already gone home.",
                         "durduruldu. {total} buluntudan {n} tanesi çoktan evine gitmişti."),
    "journal_closed": ("can't write the field journal ({path}): {err}. nothing moved.",
                       "saha günlüğü yazılamıyor ({path}): {err}. hiçbir şey taşınmadı."),
    "move_failed": ("couldn't move {name}: {err}", "{name} taşınamadı: {err}"),
    "undo_hint": ("written in the field journal. `download-archaeologist undo` puts it all back.",
                  "saha günlüğüne yazıldı. `download-archaeologist undo` hepsini geri koyar."),

    # ---- interview
    "nobody_old": ("nothing here has been untouched for {d} days.", "burada {d} gündür dokunulmamış bir şey yok."),
    "nobody_like_that": ("no copies like that here.", "burada öyle bir kopya yok."),
    "nobody_like_that_old": ("nothing like that here has been untouched for {d} days. --older-than digs shallower.",
                             "burada {d} gündür dokunulmamış öyle bir şey yok. --older-than daha sığ kazar."),
    "nobody_old_hint": ("the deepest find is {d} days down. --older-than digs shallower.",
                        "en derindeki buluntu {d} gün aşağıda. --older-than daha sığ kazar."),
    "no_copies": ("nothing here is a copy of anything else here.", "burada başka bir dosyanın kopyası olan bir şey yok."),
    "copies_title": ("{n} finds that are byte for byte the same as another one.",
                     "bir başkasıyla birebir aynı olan {n} buluntu."),
    "installed_same": ("already installed ({v}): the installer has done its job.",
                       "zaten kurulu ({v}): kurulum dosyası işini yapmış."),
    "installed_newer": ("a newer one is installed ({v}): this one is history.",
                        "daha yenisi kurulu ({v}): bu artık tarih olmuş."),
    "installed_older": ("an older one is installed ({v}): this could still update it.",
                        "daha eskisi kurulu ({v}): bu onu hâlâ güncelleyebilir."),
    "has_twin": ("it has an identical twin: {where}", "birebir aynı bir ikizi var: {where}"),
    "interview_title": ("{n} finds nobody touched for {d}+ days. each gets to say its last words.",
                        "{d}+ gündür kimsenin dokunmadığı {n} buluntu. her biri son sözlerini söyleyecek."),
    "interview_keys": ("trash means the real trash: your file manager can still restore it. q or ctrl+c stops; what's done stays done.",
                       "çöp gerçek çöp kutusu: dosya yöneticin hâlâ geri getirebilir. q ya da ctrl+c durdurur; yapılan yapılmış olur."),
    "untouched": ("untouched for {d} days", "{d} gündür dokunulmamış"),
    "last_words": ("its last words: “{w}”", "son sözleri: “{w}”"),
    "no_last_words": ("it says nothing. some files are like that.", "hiçbir şey söylemiyor. bazı dosyalar böyledir."),
    "opt_keep_to": ("keep → {dir}", "sakla → {dir}"),
    "opt_keep_here": ("keep (stays here)", "sakla (burada kalır)"),
    "opt_trash": ("trash", "çöpe"),
    "opt_skip": ("skip", "geç"),
    "opt_open": ("open", "aç"),
    "opt_pdf": ("pdf of its {n} photos", "{n} fotoğrafından pdf"),
    "opt_quit": ("quit", "bitir"),
    "which_key": ("one of: {keys}", "şunlardan biri: {keys}"),
    "sent_home": ("→ sent home to {dir}", "→ evine gönderildi: {dir}"),
    "buried": ("→ buried (in the trash)", "→ gömüldü (çöp kutusuna)"),
    "demo_open": ("(demo: it would open now)", "(demo: şimdi açılırdı)"),
    "demo_exorcist": ("(demo: would run {cmd})", "(demo: şu çalışırdı: {cmd})"),
    "exorcising": ("handing {name} to paper-exorcist…", "{name} paper-exorcist'e veriliyor…"),
    "exorcised": ("✓ {pdf}. now, about the zip itself:", "✓ {pdf}. peki ya zip'in kendisi:"),
    "exorcise_failed": ("paper-exorcist gave up (exit {rc}). the zip is untouched.",
                        "paper-exorcist pes etti (çıkış {rc}). zip'e dokunulmadı."),
    "interview_done": ("interviews over: {kept} kept, {trashed} buried, {skipped} skipped.",
                       "sorgular bitti: {kept} saklandı, {trashed} gömüldü, {skipped} geçildi."),

    # ---- remind
    "remind_title": ("the downloads folder has layers", "indirilenler klasörü katman katman"),
    "remind_count": ("{n} finds ({size}) nobody touched for {d}+ days.",
                     "{d}+ gündür kimsenin dokunmadığı {n} buluntu ({size})."),
    "remind_next": ("`download-archaeologist interview` hears them out.",
                    "`download-archaeologist interview` hepsini dinler."),
    "remind_on": ("✓ every monday at 10:00, or when the computer next wakes up. it only counts; it never moves anything. `remind --stop` ends it.",
                  "✓ her pazartesi 10:00'da, ya da bilgisayar bir sonraki açılışında. sadece sayar, hiçbir şey taşımaz. `remind --stop` bitirir."),
    "remind_off": ("no more mondays. the timer is gone.", "pazartesiler bitti. zamanlayıcı kaldırıldı."),
    "remind_was_off": ("there was no reminder to stop.", "durdurulacak bir hatırlatma yoktu."),
    "remind_not_installed": ("the timer needs an installed archaeologist to call. `make install` first.",
                             "zamanlayıcının çağıracağı kurulu bir arkeolog lazım. önce `make install`."),
    "no_systemd": ("systemd wouldn't take the timer, so there is no weekly reminder. `remind` still works by hand, or from cron.",
                   "systemd zamanlayıcıyı kabul etmedi, haftalık hatırlatma yok. `remind` elle ya da cron'dan yine çalışır."),
    "demo_remind": ("(demo: no timer is set. your mondays are safe.)", "(demo: zamanlayıcı kurulmadı. pazartesilerin güvende.)"),

    # ---- undo
    "nothing_to_undo": ("the field journal is empty. nothing to put back.", "saha günlüğü boş. geri konacak bir şey yok."),
    "undo_what": ("the last dig was a {what} on {when}: {moved} moved, {trashed} trashed. all of it goes back.",
                  "son kazı {when} tarihli bir {what}: {moved} taşındı, {trashed} çöpe atıldı. hepsi geri dönecek."),
    "undone": ("✓ {n} finds are back where they were found.", "✓ {n} buluntu bulunduğu yere döndü."),
    "undo_gone": ("{name} isn't where it was put anymore (moved by hand, or the trash was emptied). it can't come back.",
                  "{name} bırakıldığı yerde değil artık (elle taşınmış ya da çöp boşaltılmış). geri gelemez."),
    "undo_failed": ("{name} couldn't be put back in {where}. it waits for the next undo.",
                    "{name} {where} yerine geri konamadı. bir sonraki undo'yu bekliyor."),
    "undo_taken": ("{where} has a new file in it now; {name} waits. move that one away and undo again.",
                   "{where} yerinde artık yeni bir dosya var; {name} bekliyor. onu kaldır ve tekrar undo de."),
}
