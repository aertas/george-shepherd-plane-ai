# George Shepherd's 1946 Flying Boat — AI Agent Swarm + Blender 4.5 LTS + Three.js

> **Live Interactive Browser Experiment:** [aertas.com/experiments/1946](https://aertas.com/experiments/1946/)  
> **YouTube Channel (Yörüngemdekiler):** [youtube.com/@aertas](https://www.youtube.com/@aertas)

An open-source recreation of illustrator George Shepherd's retro-futuristic 1946 four-engine, five-deck flying cruise liner — modeled **entirely in modular Python code** inside **Blender 4.5 LTS** via a live local HTTP bridge and a parallel AI agent swarm (zero hand-modeled polygons, zero closed one-click 3D mesh generators), then brought to life as a real-time **Three.js** browser autopilot simulation.

---

## Architecture

```text
Single 1946 Reference Illustration (not redistributed)
   │
   ▼  Google Flow (4 clean orthographic views — prompts in prompts/FLOW_PROMPTS.md)
   │
   ▼  Local Safe Main-Thread HTTP Bridge (127.0.0.1:9876 · bpy.app.timers FIFO queue)
   │
   ▼  Blender 4.5 LTS + Parallel AI Agent Swarm (5,013 LOC across 10 Python modules)
   │    ├─ Coordinator : Lighting, 4 locked verification cameras, concave V-hull bow
   │    ├─ Team 01     : Glass observation canopy, seats, 4 window decks, hinged door & stairs
   │    ├─ Team 02     : 54m wings, 4 radial engines, 3-blade props, X-braced wing floats
   │    └─ Team 03     : Oval tail, chrome winged nose emblem, navigation lights
   │    └─ 4-Camera Visual Feedback Loop (Poster / Side / Front / Top renders after each pass)
   │
   ▼  glTF 2.0 Export (1.37 MB george_shepherd_plane.glb — spinning props & hinged stairs)
   │
   ▼  Three.js Interactive Autopilot Simulation (sim/ · 2,400+ LOC · aertas.com/experiments/1946)
```

---

## Repository Structure

| Path | Description |
| :--- | :--- |
| `prompts/FLOW_PROMPTS.md` | Exact orthographic view generation prompts (`3/4 Isolated`, `Side`, `Front`, `Top`) locked to 3-blade propellers |
| `blender/bridge/live_bridge_addon.py` | Blender 4.5 LTS local HTTP server (`127.0.0.1:9876`) using `bpy.app.timers` main-thread FIFO queue (zero crashes under parallel swarm load) |
| `blender/bridge/client.py` | CLI client to ping, inspect scene, execute scripts, and trigger 4-camera verification renders |
| `blender/AGENTS.md` | Build constitution, coordinate system (`42 m` length · `54 m` wingspan), and visual verification workflow for coding agents |
| `blender/scripts/` | Modular procedural Blender Python scripts (`common.py`, `01_setup_scene.py` … `09_replay_assembly.py`, `render_top_4k.py`) |
| `blender/exports/george_shepherd_plane.glb` | Final exported `1.37 MB` binary glTF 2.0 model with preserved propeller and boarding-ramp pivots |
| `sim/` | Interactive Vite + Three.js ocean cove & autopilot web simulation (one-click takeoff/landing + `A/D` or Arrow flight controls) |

---

## Quick Start

### 1. Run the Three.js Web Simulation Locally

```bash
cd sim
pnpm install
pnpm dev
```

Open `http://localhost:5173` — click **AUTOPILOT TAKEOFF** to close the boarding stairs, start all four radial engines in sequence, release the mooring lines, and lift off over the tropical cove. Use `←` / `→` (or `A` / `D`) to steer in the air, then press **AUTOPILOT LAND** to touch down and dock back at the wooden pier.

### 2. Run the Blender 4.5 LTS Live Bridge & Rebuild the Aircraft

1. Install **Blender 4.5 LTS** (chosen deliberately for stable `bpy` API names and reliable agent execution).
2. Start Blender with the live bridge add-on enabled (`127.0.0.1:9876`):
   ```bash
   blender --python blender/bridge/live_bridge_addon.py
   ```
3. Run the modular build sequence via `blender/bridge/client.py`:
   ```bash
   python blender/bridge/client.py ping
   python blender/bridge/client.py exec blender/scripts/01_setup_scene.py
   python blender/bridge/client.py exec blender/scripts/02_hull.py
   python blender/bridge/client.py exec blender/scripts/03_canopy.py
   python blender/bridge/client.py exec blender/scripts/04_windows.py
   python blender/bridge/client.py exec blender/scripts/05_wings_engines.py
   python blender/bridge/client.py exec blender/scripts/06_tail.py
   python blender/bridge/client.py exec blender/scripts/07_details_materials.py
   python blender/bridge/client.py exec blender/scripts/08_export_glb.py
   ```
4. Optional — play the step-by-step glowing cyan-wireframe-to-paint assembly replay inside Blender:
   ```bash
   python blender/bridge/client.py exec blender/scripts/09_replay_assembly.py
   ```

---

## Historical Tribute & Copyright Note

This project is an independent technical tribute inspired by George Shepherd's classic 1946 retro-futuristic flying boat illustration. **The original 1946 magazine scan and third-party brand marks are intentionally excluded from this repository.** All Python scripts, bridge code, 3D geometry (`george_shepherd_plane.glb`), prompts, and Three.js simulation code in this repository are original works released under the [MIT License](LICENSE).

---

Built by **Ahmet Ertaş** · [aertas.com](https://aertas.com) · [YouTube @aertas](https://www.youtube.com/@aertas) · [X @aertascom](https://x.com/aertascom)
