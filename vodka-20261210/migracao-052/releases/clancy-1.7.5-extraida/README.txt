Clancy - how to install and play   (em portugues: LEIA-ME.txt)
================================

Clancy runs the Xbox Series game on Windows, using YOUR copy of the game
(the folder with game_scarlett_master.exe). The game is not included.

1. Double-click  Clancy Launcher.exe
   The first time it asks to download DirectX 12 (from Microsoft) and FSR
   (from AMD), and checks the files are the genuine ones. Answer Yes.
   You only do this once.

2. NVIDIA cards only (GeForce GTX / RTX) - DO NOT SKIP:
   right-click  nvidia-shader-heap.cmd  > Run as administrator, once.
   It raises the driver's shader heap for clancy.exe to 2048 MB. Without it
   the game closes after a while with "Device Lost" (0x887A0005).
   AMD and Intel cards skip this step.

3. In the Clancy Launcher window, on the "Game" page, press "Browse..." and pick the folder of your copy of
   the game. In the "Status" panel every dot should turn green.

4. Press  PLAY

   The first time takes 10 to 30 minutes: Clancy prepares the game's shaders
   for your graphics card (a counter shows at the top of the window). This
   happens only once; afterwards the game starts in seconds.

If Windows says "Windows protected your PC": click "More info", then
"Run anyway".

In the game: F10 opens Clancy's menu, F9 shows the performance panel.
Your saves stay in the data\ folder here.

Full guide and help: https://github.com/ka1qux/clancy-larp#install-and-play