# limin-robot — AKA-00

AKA-00 is a small **LeKiwi-derived** mobile robot: a wheeled base plus a single
3D-printed arm/gripper. It is **real hardware only** (no simulation) and ships with its
own on-board HTTP control server, documented at
<https://chenlongos.com/AKA-00/05-usage/api.html>:

- `GET /api/ip` → `{"ip": "..."}`
- `GET /api/control?action=<up|down|left|right|stop|grab|release>&speed=<0-50>&time=<ms>`

## octos integration

Because the robot already exposes a complete HTTP control API, it does **not** need the
dora/MuJoCo/IK pipeline used by the arm robots (SO-101, reBot). Instead it's a thin
**octos app-skill** that maps tool calls straight to `/api/control`:

```
skills/aka00/
├── SKILL.md        # lifecycle hooks: ready_check = GET /api/ip; emergency_shutdown = action=stop
├── manifest.json   # 8 tools (see below)
└── main            # main <tool> : JSON stdin -> GET /api/control -> {"output","success"}
```

**Tools:** `move_forward`, `move_backward`, `turn_left`, `turn_right` (each takes `speed`
0–50 default 20, `duration_ms` default 800, max 5000 — motion auto-stops), `stop`,
`grab`, `release`, `get_ip`.

### Use it

```bash
export AKA_URL=http://<robot-ip>          # port 80; default http://192.168.1.100
cp -r skills/aka00 ~/.octos/skills/aka00
octos skills list
octos serve            # with AKA_URL set
octos chat
> move forward briefly, then grab
```

**No hardware? Dry-run.** Set `AKA_DRY_RUN=1` and each tool logs the would-be HTTP call to
the console (stderr) instead of sending it, e.g. for `octos chat: "move up, then left"`:

```
[aka00] DRY-RUN  GET http://192.168.1.100/api/control?action=up&speed=20&time=800
[aka00] DRY-RUN  GET http://192.168.1.100/api/control?action=left&speed=20&time=800
```

### Limitations (per the documented API)
- Open-loop: no odometry / pose / encoder feedback (no localization verb).
- Arm = gripper only (`grab`/`release`); no joint-level arm control / IK, so no `pick_at`.
- Base is forward/back/rotate only — no holonomic strafe exposed.
- A WebSocket interface is referenced in the vendor docs but undocumented; not used here.

### If SPEC interoperability is later needed
Wrap the same HTTP calls in a thin SPEC vendor node mapping
`vendor.dora_nav.base.set_velocity` / `stop` → `/api/control` (+ a gripper verb), so AKA-00
can join a multi-robot dora dataflow. Not needed for standalone use.
