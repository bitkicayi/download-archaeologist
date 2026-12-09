PREFIX ?= $(HOME)/.local
LIB := $(DESTDIR)$(PREFIX)/lib/download-archaeologist
BIN := $(DESTDIR)$(PREFIX)/bin
MAN := $(DESTDIR)$(PREFIX)/share/man
COMP := $(DESTDIR)$(PREFIX)/share/bash-completion/completions
MODULES := $(notdir $(wildcard download_archaeologist/*.py))

.PHONY: install uninstall test lint demo

# your own ~/.local: the archaeologist only ever digs in your own home, and never needs root.
# -B: python leaves no __pycache__ behind in the install dir, so uninstall has nothing unexpected to find.
install:
	install -d $(LIB)/download_archaeologist $(BIN) $(MAN)/man1 $(MAN)/tr/man1 $(COMP)
	install -m644 download_archaeologist/*.py $(LIB)/download_archaeologist/
	printf '#!/bin/sh\nPYTHONPATH="%s$${PYTHONPATH:+:$$PYTHONPATH}" exec python3 -B -m download_archaeologist "$$@"\n' \
		"$(PREFIX)/lib/download-archaeologist" > $(BIN)/download-archaeologist
	chmod 755 $(BIN)/download-archaeologist
	ln -sf download-archaeologist $(BIN)/archaeologist
	gzip -9nc man/download-archaeologist.1 > $(MAN)/man1/download-archaeologist.1.gz
	gzip -9nc man/tr/download-archaeologist.1 > $(MAN)/tr/man1/download-archaeologist.1.gz
	install -m644 completion/download-archaeologist.bash $(COMP)/download-archaeologist
	ln -sf download-archaeologist $(COMP)/archaeologist

# removes only what it installed, one file at a time
uninstall:
	rm -f $(addprefix $(LIB)/download_archaeologist/,$(MODULES))
	-rmdir $(LIB)/download_archaeologist $(LIB)
	rm -f $(BIN)/download-archaeologist $(BIN)/archaeologist
	rm -f $(MAN)/man1/download-archaeologist.1.gz $(MAN)/tr/man1/download-archaeologist.1.gz
	rm -f $(COMP)/download-archaeologist $(COMP)/archaeologist

test:
	python3 -m unittest discover -s tests -t . -v

lint:
	python3 -m pyflakes download_archaeologist tests
	bash -n completion/download-archaeologist.bash
	LC_ALL=C.UTF-8 MANWIDTH=80 man --warnings -l man/download-archaeologist.1 >/dev/null
	LC_ALL=C.UTF-8 MANWIDTH=80 man --warnings -l man/tr/download-archaeologist.1 >/dev/null

# needs vhs (https://github.com/charmbracelet/vhs). the downloads are fake, the gif is real.
demo:
	vhs docs/demo.tape
