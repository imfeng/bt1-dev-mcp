Output benchmark.mp4
Set Shell bash
Set Width 1920
Set Height 1080
Set FontSize 30
Set FontFamily "Menlo, monospace"
Set Padding 48
Set Margin 26
Set MarginFill "#0b1121"
Set BorderRadius 16
Set WindowBar Rings
Set Theme "Catppuccin Mocha"
Set Framerate 15
Set TypingSpeed 35ms
Set CursorBlink false

Hide
Type 'export PS1="$ "; clear'
Enter
Sleep 400ms
Show
Type "cat benchmark.txt"
Enter
Wait+Screen@8s /bt11-dev-mcp/
Sleep 3s
