# download-archaeologist

my downloads folder has layers. on top: this week's lab report, twice, as `lab-report-final (1).pdf`. a bit lower: an exam schedule and a wedding invitation. further down, untouched since the bronze age: an ubuntu iso, a discord `.deb`, and a zip called `lecture-photos.zip` that nobody has opened since the lecture.

so i hired an archaeologist. it digs through the folder, dates every layer by how long nothing was opened or changed, and sends the finds home: documents to documents, photos to pictures, cad files to a shelf of their own. the ones nobody can place get an interview, where each file says its last words (a pdf's title, a document's first line, what a zip is holding) before you decide whether it stays or gets buried. it runs in a terminal, needs nothing but python, and never moves anything without asking first.

![a terminal session: the excavation report sorts a made-up downloads folder into layers by age and kinds by home, sort shows which finds go to documents, pictures, music and the cad shelf, and the interview asks an ubuntu iso and an old syllabus for their last words, burying one and keeping the other](docs/demo.gif)

made this for myself. use it if you want ([mit](LICENSE)). the carbon dating is approximate. the trash can is real.

## hire it (ubuntu 22.04 or newer)

```bash
git clone https://github.com/bitkicayi/download-archaeologist.git
cd download-archaeologist
make install
```

`make install` puts it in `~/.local/bin` with a man page (`man download-archaeologist`) and tab completion for bash, fish and zsh. `archaeologist` works too, because nobody types the long one twice. open a new terminal for the tab to wake up.
if your terminal still forgets the command, add `$HOME/.local/bin` to its `PATH`.
`make uninstall` sends it back to the university (`remind --stop` first, if you had it visit weekly). or skip installation and run `python3 -m download_archaeologist` from the clone.

zsh only looks where it's told: put `fpath=(~/.local/share/zsh/site-functions $fpath)` above `compinit` in your `~/.zshrc`.

for every user of the machine, or if you'd rather have apt keep track of it:

```bash
make deb
sudo apt install ./dist/download-archaeologist_*_all.deb
```

it's python 3.10 and the standard library. no pip, no virtualenv, no root.

## the dig

```bash
# the excavation report: how much lies in each layer, what kinds, and where each kind would go
download-archaeologist

# what would go where. moves nothing
download-archaeologist sort

# send them home. asks first, overwrites nothing, writes it all down
download-archaeologist sort --apply

# one by one, the ones nobody touched for a year. hear their last words, then keep, trash or skip
download-archaeologist interview

# a shallower dig
download-archaeologist interview --older-than 60

# only the big installers, biggest first
download-archaeologist interview --kind installer --larger-than 100mb

# the ones you downloaded twice, however fresh. compared byte for byte, not by name
download-archaeologist interview --copies

# changed your mind. the last sort or interview, put back exactly where it was found
download-archaeologist undo

# how many old ones are down there, in one line. --weekly says it every monday, --stop ends that
download-archaeologist remind
download-archaeologist remind --weekly

# every find as json, for when you'd rather dig yourself
download-archaeologist dig --json

# a made-up downloads folder in /tmp. everything really happens, just not to your files
download-archaeologist --demo
```

## the rules of the site

- **only the top layer.** files directly in the downloads folder. folders inside it (an extracted zip, a homework folder) are somebody's house and are left alone. so are dotfiles and anything still downloading (`.part`, `.crdownload`).
- **the downloads folder is yours, by name.** it's whatever `~/.config/user-dirs.dirs` says, so `~/İndirilenler` and `~/Downloads` both work, and documents go to `~/Belgeler` or `~/Documents` to match. a folder switched off in there receives nothing.
- **looking isn't touching.** the age of a file is the last time it was opened or changed. reading a pdf's title to get its last words would count as opening it, so files are read with `O_NOATIME` and the dig leaves no footprints.
- **fresh finds stay.** anything touched in the last day is still in use, and `sort` leaves it (`--settle DAYS` to change that).
- **nothing is ever overwritten.** a name that's taken at the destination becomes `name (2).ext`.
- **the trash is the real trash.** `interview`'s trash is the freedesktop one, with a `.trashinfo` for each file, so nautilus can restore them too.
- **everything is written down.** every move goes into a field journal the moment it happens (`~/.local/state/download-archaeologist/journal.jsonl`), and `undo` reads it backwards. if someone moved into a find's old spot in the meantime, that find waits instead of evicting them.

## where the finds go

| kind | examples | home |
| --- | --- | --- |
| documents | pdf, docx, xlsx, csv, pptx, odt, txt, md, epub | documents |
| images | jpg, png, heic, webp, gif, svg | pictures |
| audio | mp3, m4a, flac, wav, ogg | music |
| video | mp4, mkv, mov, webm | videos |
| cad / 3d | step, stl, 3mf, sldprt, f3d, dxf | documents/cad |
| code / data | py, ino, json, yaml, ipynb | stays |
| archives | zip, tar.gz, 7z, rar | stays |
| installers | deb, appimage, iso, run, exe | stays |

the ones that stay are the ones a rule can't judge: an installer you'll need again, a zip with half a project in it. that's what the interview is for.

a zip that is mostly photos is noticed, and if [paper-exorcist](https://github.com/bitkicayi/paper-exorcist) is installed the interview offers to turn it into a pdf first (`p`), so the lecture survives even if the zip doesn't.

## your own rules

the table is what an archaeologist would guess. you know better: write it in `~/.config/download-archaeologist/rules`, one per line, and the first that matches wins over the table.

```
# a name on the left, a folder on the right. * is anything
*fatura*  ->  ~/Belgeler/faturalar
*.ino     ->  ~/Arduino
*.iso     ->  stay
```

big and small letters don't matter, and neither does which i you used, so `*fatura*` finds `FATURASI.PDF` too. folders are made when something moves in. a line that makes no sense stops the dig before anything moves, instead of guessing.

## last words

before each verdict, the find speaks:

| find | its last words |
| --- | --- |
| a pdf | its title, if it has one that isn't just its file name or "Microsoft Word - …" |
| docx, xlsx, pptx, odt, ods, odp | the title in its properties, else the first paragraph, else the sheet names |
| text, markdown, code | the first line that isn't a shebang or an import |
| a zip | how many files, how many photos, and the first few names |
| png | its size, which is usually enough to recognize a screenshot |
| jpg | its size, and when the camera says it was taken |
| epub | the title and the author |
| mp3 | who sings what |
| deb | the package, its version, and what it says it's for |

a `.deb` also admits it when its package is already installed, in this version or a newer one. if an identical twin is still around, any find says so, and where.

files that say nothing are allowed to. some are like that.

## related digs

- [paper-exorcist](https://github.com/bitkicayi/paper-exorcist): makes the pdfs out of the photo zips.
- [partition-therapist](https://github.com/bitkicayi/partition-therapist): asks why the disk is full. it also notices files downloaded twice and downloads nobody opened in a year.
- [port-medium](https://github.com/bitkicayi/port-medium): for the esp32 whose firmware you downloaded three times.

## türkçe

indirilenler klasörünü kazar, her dosyayı en son ne zaman açıldığına ya da değiştirildiğine göre tarihler, buluntuları evlerine gönderir: belgeler `~/Belgeler`'e, fotoğraflar `~/Resimler`'e, cad dosyaları `~/Belgeler/cad`'e. kimsenin yerini bilemediklerini (kurulum dosyaları, ziplar, kod) tek tek sorguya çeker: her dosya önce son sözlerini söyler (pdf başlığı, belgenin ilk satırı, zip'in içindekiler), sonra saklanır, çöpe gider ya da geçilir.

hiçbir şeyi sormadan taşımaz, hiçbir dosyanın üzerine yazmaz, her taşımayı saha günlüğüne yazar ve `undo` ile hepsini geri koyar. çöp, nautilus'un geri getirebildiği gerçek çöp kutusudur. arayüz sistem dili türkçeyse kendiliğinden türkçedir; `--lang tr` ya da `DA_LANG=tr` ile de seçilir. `man download-archaeologist` türkçe man sayfasını da bulur.

iki kere indirdiklerini adına değil içine bakarak bulur (`interview --copies`), en büyüklerden başlatabilir (`--larger-than 100mb`), kurulu bir paketin `.deb`'ini tanır. nereye ne gideceğini `~/.config/download-archaeologist/rules` dosyasına kendin yazabilirsin (`*fatura* -> ~/Belgeler/faturalar`). `remind --weekly` de her pazartesi kaç eski buluntu kaldığını söyler, hiçbir şeyi taşımadan.

## for the next archaeologist

```bash
make test     # unittest, no dependencies, works on a fake home in /tmp
make lint     # pyflakes, bash -n (zsh and fish too, if you have them), man --warnings
make deb      # dist/download-archaeologist_VERSION_all.deb
make demo     # re-records docs/demo.gif with vhs, from --demo
```
