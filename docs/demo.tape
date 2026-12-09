# the excavation gif. run from the repo root: make demo
# the downloads folder is --demo: made up in /tmp, nothing of yours is read or moved.

Output docs/demo.gif

Set Shell "bash"
Set FontSize 15
Set Width 1240
Set Height 800
Set Padding 18
Set Theme "Catppuccin Mocha"
Set TypingSpeed 50ms

Hide
Type "export DA_LANG=en PS1='$ ' && alias archaeologist='python3 -m download_archaeologist' && clear"
Enter
Show

Type "archaeologist --demo"
Sleep 300ms
Enter
Sleep 6s
Type "clear"
Enter

Type "archaeologist sort --demo"
Sleep 300ms
Enter
Sleep 6s
Type "clear"
Enter

Type "archaeologist interview --demo"
Sleep 300ms
Enter
Sleep 3s
Type "t"
Sleep 400ms
Enter
Sleep 2.5s
Type "k"
Sleep 400ms
Enter
Sleep 2.5s
Type "q"
Sleep 400ms
Enter
Sleep 4s
