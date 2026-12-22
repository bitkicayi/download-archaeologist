PREFIX ?= $(HOME)/.local
LIB := $(DESTDIR)$(PREFIX)/lib/download-archaeologist
BIN := $(DESTDIR)$(PREFIX)/bin
MAN := $(DESTDIR)$(PREFIX)/share/man
COMP := $(DESTDIR)$(PREFIX)/share/bash-completion/completions
ZSH := $(DESTDIR)$(PREFIX)/share/zsh/site-functions
FISH := $(DESTDIR)$(PREFIX)/share/fish/vendor_completions.d
VERSION := $(shell sed -n 's/^__version__ = "\(.*\)"/\1/p' download_archaeologist/__init__.py)
DEB := dist/download-archaeologist_$(VERSION)_all.deb
MODULES := $(notdir $(wildcard download_archaeologist/*.py))

.PHONY: install uninstall test lint demo deb

# your own ~/.local: the archaeologist only ever digs in your own home, and never needs root.
install:
	install -d $(LIB)/download_archaeologist $(BIN) $(MAN)/man1 $(MAN)/tr/man1 $(COMP) $(ZSH) $(FISH)
	install -m644 download_archaeologist/*.py $(LIB)/download_archaeologist/
	sed 's|@LIB@|$(PREFIX)/lib/download-archaeologist|' packaging/launcher.sh > $(BIN)/download-archaeologist
	chmod 755 $(BIN)/download-archaeologist
	ln -sf download-archaeologist $(BIN)/archaeologist
	gzip -9nc man/download-archaeologist.1 > $(MAN)/man1/download-archaeologist.1.gz
	gzip -9nc man/tr/download-archaeologist.1 > $(MAN)/tr/man1/download-archaeologist.1.gz
	install -m644 completion/download-archaeologist.bash $(COMP)/download-archaeologist
	ln -sf download-archaeologist $(COMP)/archaeologist
	install -m644 completion/_download-archaeologist $(ZSH)/_download-archaeologist
	install -m644 completion/download-archaeologist.fish $(FISH)/download-archaeologist.fish
	ln -sf download-archaeologist.fish $(FISH)/archaeologist.fish

# removes only what it installed, one file at a time
uninstall:
	rm -f $(addprefix $(LIB)/download_archaeologist/,$(MODULES))
	-rmdir $(LIB)/download_archaeologist $(LIB)
	rm -f $(BIN)/download-archaeologist $(BIN)/archaeologist
	rm -f $(MAN)/man1/download-archaeologist.1.gz $(MAN)/tr/man1/download-archaeologist.1.gz
	rm -f $(COMP)/download-archaeologist $(COMP)/archaeologist
	rm -f $(ZSH)/_download-archaeologist $(FISH)/download-archaeologist.fish $(FISH)/archaeologist.fish

# the same files, for all users, in a package apt can install and remove
deb:
	rm -rf build/deb
	umask 022 && $(MAKE) install DESTDIR=build/deb PREFIX=/usr ZSH=build/deb/usr/share/zsh/vendor-completions
	install -Dm644 LICENSE build/deb/usr/share/doc/download-archaeologist/copyright
	install -d build/deb/DEBIAN dist
	sed 's/@VERSION@/$(VERSION)/' packaging/control > build/deb/DEBIAN/control
	dpkg-deb --root-owner-group --build build/deb $(DEB)

test:
	python3 -m unittest discover -s tests -t . -v

lint:
	python3 -m pyflakes download_archaeologist tests
	bash -n completion/download-archaeologist.bash
	if command -v zsh >/dev/null; then zsh -n completion/_download-archaeologist; fi
	if command -v fish >/dev/null; then fish --no-execute completion/download-archaeologist.fish; fi
	LC_ALL=C.UTF-8 MANWIDTH=80 man --warnings -l man/download-archaeologist.1 >/dev/null
	LC_ALL=C.UTF-8 MANWIDTH=80 man --warnings -l man/tr/download-archaeologist.1 >/dev/null

# needs vhs (https://github.com/charmbracelet/vhs). the downloads are fake, the gif is real.
demo:
	vhs docs/demo.tape
