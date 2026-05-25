# CSE423 Computer Graphics (OpenGL)

Assignments and a small game project for CSE423 using PyOpenGL + GLUT on Windows.

## Projects

- Task 1: House in rainfall (2D)
- Task 2: The amazing box (2D)
- Assignment 3: Bullet Frenzy (3D)
- Group11 project: 3D Horror Escape (game)
- Misc demos: Hello OpenGL, Lets draw sth

## Repo Structure

- [task1_COMPLETE.py](task1_COMPLETE.py) - Task 1 (2D rainfall scene)
- [task2_global_blink.py](task2_global_blink.py) - Task 2 (blinking box)
- [22201456_WalidMahmood_assignment03_20.py](22201456_WalidMahmood_assignment03_20.py) - Assignment 3 (3D shooter)
- [Group11_SEC20.py](Group11_SEC20.py) - Group11 project (3D horror escape)
- [Hello_openGL.py](Hello_openGL.py) - Minimal OpenGL demo
- [Lets_draw_sth.py](Lets_draw_sth.py) - Extra demo/experiments
- [OpenGL/](OpenGL/) - Local PyOpenGL bundle (ignored by git)
- [OpenGL.zip](OpenGL.zip) - Backup bundle (ignored by git)

## Requirements

- Python 3.11
- PyOpenGL
- PyOpenGL_accelerate
- FreeGLUT installed and available on PATH (Windows)

## Windows GLUT Notes

These scripts use GLUT. On Windows, install FreeGLUT and make sure the DLL is on PATH.

Quick options:

1) Install a prebuilt FreeGLUT package and add its `bin` folder to PATH.
2) Place `freeglut.dll` in `C:\Windows\System32` (not recommended, but works).

If you see `ImportError: DLL load failed` or `GLUT` errors, this is usually the cause.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Run

```powershell
python task1_COMPLETE.py
python task2_global_blink.py
python 22201456_WalidMahmood_assignment03_20.py
python Group11_SEC20.py
python Hello_openGL.py
python Lets_draw_sth.py
```

Tip: Start with the smallest demo to verify GLUT setup:

```powershell
python Hello_openGL.py
```

## Controls

### Task 1 (House in Rainfall)

- D: Day (smoothly brightens the sky colors)
- N: Night (smoothly darkens the sky colors)
- Left arrow: Tilt rain left (angle decreases, min -45)
- Right arrow: Tilt rain right (angle increases, max +45)

### Task 2 (Amazing Box)

- Left click: Toggle global blinking (all points blink in sync)
- Right click: Spawn a new point at the cursor position
- Space: Freeze/unfreeze animation (points stop moving)
- Up arrow: Increase speed
- Down arrow: Decrease speed (won't go below the base speed)

### Assignment 3 (Bullet Frenzy)

- W: Move forward
- S: Move backward
- A: Rotate left
- D: Rotate right
- Left click: Fire a bullet
- Right click: Toggle camera (first/third person)
- Left/Right arrows: Rotate third-person camera around the arena
- Up arrow: Raise camera height
- Down arrow: Lower camera height
- C: Toggle cheat mode (auto-rotate + auto-fire)
- R: Restart (after game over)

### Group11 Project (3D Horror Escape)

- Enter: Start from the main menu
- W: Move forward
- S: Move backward
- A: Turn left
- D: Turn right
- Mouse: Look around (mouse cursor hidden during play)
- Up/Down arrows: Camera pitch (tilt up/down)
- Left/Right arrows: Camera orbit in third person
- Right mouse: Toggle first/third person
- Space: Phase shift
- F: Flashlight on/off
- E: Interact (doors/notes/objects)
- R: Restart (from game over or victory screens)
- Esc: Quit
- C: Toggle cheat menu
- F1/F2/F3: Difficulty (Easy/Normal/Hard)

## Troubleshooting

- `ImportError: DLL load failed`: FreeGLUT is missing from PATH. Install FreeGLUT or copy `freeglut.dll` to a PATH folder.
- Black window / nothing drawn: ensure the window has focus; try resizing once, and verify the GPU driver is up to date.
- Very low FPS: disable any screen capture overlays (Xbox Game Bar, recording software).

## Notes

- This repo uses PyOpenGL with GLUT. If you see missing GLUT errors on Windows, install FreeGLUT and ensure its DLL is on PATH.
- The `OpenGL/` folder is a local bundle for class setups, but git ignores it to keep the repo light.
- No license is included by default.

## Detailed Run Guide

This section gives a step-by-step flow for each script, what you should see, and how to verify controls quickly.

### Quick Sanity Check

1) Run the minimal demo first:

```powershell
python Hello_openGL.py
```

2) Expected result:

- A small window with a single yellow point
- No crash or missing DLL errors

If this fails, stop and fix FreeGLUT and PyOpenGL setup before running the bigger projects.

### Task 1: House in Rainfall

```powershell
python task1_COMPLETE.py
```

Expected result:

- A 2D scene with a house, trees, and rainfall
- Rain falls at a constant speed
- Background color changes with day/night keys

Quick checks:

- Press D repeatedly: sky brightens smoothly
- Press N repeatedly: sky darkens smoothly
- Press left/right arrows: rain tilt changes

### Task 2: The Amazing Box

```powershell
python task2_global_blink.py
```

Expected result:

- White box boundary
- Colored points inside the box

Quick checks:

- Right click: new point spawns at click location
- Left click: blinking toggles for all points at once
- Space: points freeze in place
- Up/Down arrows: speed changes

### Assignment 3: Bullet Frenzy

```powershell
python 22201456_WalidMahmood_assignment03_20.py
```

Expected result:

- A 3D arena with a player and enemies
- HUD text showing life, score, and bullets

Quick checks:

- W/S: player moves forward/backward
- A/D: rotate player
- Left click: bullets spawn and travel
- Right click: camera mode toggles
- Arrow keys: camera position changes

### Group11 Project: 3D Horror Escape

```powershell
python Group11_SEC20.py
```

Expected result:

- A menu screen with title and controls
- Press Enter to start
- 3D rooms with walls, doors, and a pursuing enemy

Quick checks:

- Press Enter: start gameplay
- W/S/A/D: movement and turn
- Mouse: look around
- Right click: toggle camera mode
- Space: phase shift (visual transition)
- F: flashlight toggle
- E: interact with nearby items
- F1/F2/F3: difficulty change prints to console

## Control Reference Tables

### Task 1 Controls

| Key | Action | Notes |
| --- | --- | --- |
| D | Day mode | Smoothly increases sky brightness |
| N | Night mode | Smoothly decreases sky brightness |
| Left Arrow | Rain angle left | Min angle -45 |
| Right Arrow | Rain angle right | Max angle +45 |

### Task 2 Controls

| Input | Action | Notes |
| --- | --- | --- |
| Left Click | Toggle blink | All points blink together |
| Right Click | Spawn point | Spawns at cursor |
| Space | Freeze | Stops animation |
| Up Arrow | Speed up | Global speed multiplier |
| Down Arrow | Speed down | Stops at base speed |

### Assignment 3 Controls

| Input | Action | Notes |
| --- | --- | --- |
| W | Move forward | Forward is facing direction |
| S | Move backward | Backwards movement |
| A | Rotate left | Changes player angle |
| D | Rotate right | Changes player angle |
| Left Click | Fire | Bullets spawn from gun |
| Right Click | Toggle camera | First or third person |
| Left Arrow | Camera orbit left | Third-person only |
| Right Arrow | Camera orbit right | Third-person only |
| Up Arrow | Increase camera height | Limits apply |
| Down Arrow | Decrease camera height | Limits apply |
| C | Cheat mode | Auto-rotate and auto-fire |
| R | Restart | Only after game over |

### Group11 Controls

| Input | Action | Notes |
| --- | --- | --- |
| Enter | Start | From menu |
| W | Move forward | Uses held-key movement |
| S | Move backward | Uses held-key movement |
| A | Turn left | Changes yaw |
| D | Turn right | Changes yaw |
| Mouse | Look | Mouse is locked to center |
| Right Click | Toggle camera mode | First or third person |
| Up Arrow | Camera pitch up | Tilt in third person |
| Down Arrow | Camera pitch down | Tilt in third person |
| Left Arrow | Camera orbit left | Third person only |
| Right Arrow | Camera orbit right | Third person only |
| Space | Phase shift | Normal <-> shadow |
| F | Flashlight | Affects visibility |
| E | Interact | Notes, doors, objects |
| R | Restart | From game over or victory |
| Esc | Quit | Immediate exit |
| C | Cheat menu | Toggles cheat mode flow |
| F1 | Difficulty Easy | Tweaks enemy behavior |
| F2 | Difficulty Normal | Default tuning |
| F3 | Difficulty Hard | Aggressive tuning |

## Implementation Notes

This is a concise technical overview to help future edits.

### Task 1 Implementation

- Uses a simple orthographic projection
- Rain is a list of 2D points updated in the idle loop
- Rain angle is a global offset applied per drop
- Background color values are clamped by key input

### Task 2 Implementation

- Each point is a list: x, y, vx, vy, r, g, b, blink_timer
- Blink mode uses a synchronized timer across all points
- Movement is clamped within box bounds
- Speed is applied via a global multiplier

### Assignment 3 Implementation

- 3D scene rendered with a perspective camera
- Player model uses GLUT primitives
- Bullets are simple position + velocity lists
- Enemy movement is a simple chase vector
- HUD text rendered in orthographic projection over 3D

### Group11 Project Implementation

- Large state machine: menu, playing, game over, victory
- Multi-room layout with doors and keys
- Shadow/normal reality state affects visibility and rules
- Enemy AI uses vision + hearing with line-of-sight checks
- Cheat system toggles debug and physics shortcuts

## Gameplay Walkthroughs

### Assignment 3 Walkthrough

1) Start the game and wait for enemies to spawn.
2) Use W/S and A/D to move and rotate.
3) Use left click to fire bullets at enemies.
4) Avoid collisions or you lose life.
5) When life is 0, press R to restart.

### Group11 Walkthrough (Short)

1) Press Enter on the menu to start.
2) Explore rooms and collect keys.
3) Read notes for a code hint.
4) Enter the code to unlock the exit.
5) Avoid the enemy and escape.

## Common Errors and Fixes

### Error: ImportError: DLL load failed

Cause: FreeGLUT DLL not found.
Fix: Install FreeGLUT and add its bin folder to PATH.

### Error: No OpenGL context / blank window

Cause: Driver issues or window not in focus.
Fix: Update GPU driver, click the window, resize once.

### Error: Black screen with running loop

Cause: Projection or display callback not running.
Fix: Verify the script ran the correct main and display function.

## FAQ

Q: Why is the OpenGL folder ignored?
A: It is a heavy local bundle and is not needed for pip-based installs.

Q: Can I run this on macOS or Linux?
A: Yes, but you must install GLUT or FreeGLUT for your platform.

Q: Why are some scripts very large?
A: The Group11 project includes all gameplay logic in one file for class submission.

Q: Can I change the resolution?
A: Yes, search for `WINDOW_WIDTH` and `WINDOW_HEIGHT` in each script.

Q: Does the game support sound?
A: No, these projects focus on graphics and input only.

## Development Tips

- Keep the window focused or input events will not fire.
- If mouse look feels too fast, adjust sensitivity in the script.
- Avoid running multiple GLUT windows at once.
- Use a virtual environment to avoid global package conflicts.

## Future Work (Optional)

- Add audio to the game project
- Add a pause menu to Assignment 3
- Refactor Group11 into multiple files
- Add screenshot assets and a short demo video
- Add CI linting for Python formatting

## Changelog (Manual)

- 2026-05-25: Added detailed README for publishing

## Credits

- Course: CSE423 Computer Graphics
- Libraries: PyOpenGL, FreeGLUT
