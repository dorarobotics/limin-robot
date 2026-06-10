---
name: aka00
description: AKA-00 — a small LeKiwi-derived mobile robot (wheeled base + 3D-printed arm/gripper), driven over its on-board HTTP control API. Real hardware only (no simulation).
version: 0.1.0
robot_type: aka00
required_safety_tier: safe_motion
hardware_requirements: AKA-00 control board reachable over HTTP on port 80 (set AKA_URL to its address)
init:
  - label: verify robot reachable
    command: curl -fsS -m 3 "${AKA_URL:-http://192.168.1.100}/api/ip"
    timeout_secs: 5
    critical: true
ready_check:
  - label: robot HTTP responds
    command: curl -fsS -m 2 "${AKA_URL:-http://192.168.1.100}/api/ip"
    timeout_secs: 3
    retries: 5
    critical: true
shutdown:
  - label: stop all motion
    command: curl -fsS -m 2 "${AKA_URL:-http://192.168.1.100}/api/control?action=stop"
    timeout_secs: 5
    critical: false
emergency_shutdown:
  - label: estop (halt all motion)
    command: curl -fsS -m 2 "${AKA_URL:-http://192.168.1.100}/api/control?action=stop"
    timeout_secs: 5
    critical: true
---

# AKA-00 mobile robot skill

AKA-00 is a small mobile robot derived from **LeKiwi** — a wheeled base plus a single
3D-printed arm ending in a gripper. Unlike the SO-101/reBot arm skills (which run a dora
dataflow + MuJoCo IK behind a SPEC bridge), AKA-00 **already exposes its own HTTP control
server on the board**, so this skill talks to it directly — no dora, no simulation, no IK.

## Configuration

Set the robot's base URL (port 80) before `octos serve`:

```bash
export AKA_URL=http://<robot-ip>      # e.g. http://192.168.1.50  (default: http://192.168.1.100)
```

The skill's `main` reads `AKA_URL` and issues `GET /api/control?...` requests.

### Dry-run (no hardware)

Set `AKA_DRY_RUN=1` to exercise the skill **without a robot**: each tool logs the
would-be request to the console (stderr, where `octos serve` runs) and reports success,
instead of sending it. Useful for validating that `octos chat` maps your prompts to the
right calls.

```bash
AKA_DRY_RUN=1 octos serve
# octos chat: "move up, then left"  ->  console shows:
#   [aka00] DRY-RUN  GET http://192.168.1.100/api/control?action=up&speed=20&time=800
#   [aka00] DRY-RUN  GET http://192.168.1.100/api/control?action=left&speed=20&time=800
```

## Tools

Motion is **time-bounded**: each move runs at `speed` (0–50) for `duration_ms`, then the
board auto-stops — so every command is self-terminating and safe for an agent to issue.

| Tool | Action sent | Args |
|------|-------------|------|
| `move_forward`  | `action=up`     | `speed` (0–50, default 20), `duration_ms` (default 800, max 5000) |
| `move_backward` | `action=down`   | same |
| `turn_left`     | `action=left`   | same (rotate in place) |
| `turn_right`    | `action=right`  | same |
| `stop`          | `action=stop`   | — (halt immediately) |
| `grab`          | `action=grab`   | — (close gripper) |
| `release`       | `action=release`| — (open gripper) |
| `get_ip`        | `GET /api/ip`   | — (health / diagnostic) |

## Limitations (per the documented API)

- **Open-loop**: the API exposes no odometry, pose, or encoder feedback — motion is
  dead-reckoned by `speed`×`duration_ms`. There is no `get_pose`/localization verb.
- **Arm = gripper only**: the documented control surface for the arm is just `grab`/
  `release`. There is no joint-level arm control, so no `pick_at`/IK verbs.
- **No strafe**: the base API is forward/back/rotate only (a differential abstraction over
  the LeKiwi omni base); lateral motion is not exposed.
- A WebSocket interface is referenced in the vendor docs but is undocumented; not used here.

## Install (sideload into octos)

```bash
cp -r limin-robot/skills/aka00 ~/.octos/skills/aka00
octos skills list      # -> aka00 with its tools
AKA_URL=http://<robot-ip> octos serve
octos chat
> move forward a little, then grab
```
