# setup.md — Reproduce the AKA-00 octos demo on a fresh Ubuntu PC (fake HTTP, no hardware)

This is the validated install sequence for driving the **AKA-00** robot through
**octos chat** on a clean Ubuntu box **with no robot attached**. A tiny local
**fake HTTP server** stands in for the AKA-00 control board, so the whole skill —
including the `SKILL.md` lifecycle hooks — runs end-to-end, and every command the
LLM issues is logged to the console as e.g. `turn_left is called`.

```
You type in octos chat:   "move forward a little, then turn left and grab"
Fake server console:      [fake-aka00] move_forward is called (action=up speed=20 time=800ms) -> 200
                          [fake-aka00] turn_left   is called (action=left speed=20 time=800ms) -> 200
                          [fake-aka00] grab        is called (action=grab ...)                 -> 200
```

Unlike the SO-101/reBot bridge demos, AKA-00 needs **no dora, no MuJoCo, no IK** — the
skill talks plain HTTP. The only heavyweight prerequisite is octos itself.

---

## 0. What you'll install

| Component | Why | Weight |
|---|---|---|
| `python3` (≥3.8) | runs the skill `main` **and** the fake server | already on Ubuntu; **stdlib only, no pip** |
| `git`, `curl` | fetch the skill / used by the lifecycle hooks | already on Ubuntu |
| **octos** CLI | the agent OS that hosts the skill and runs `octos chat` | build from source (or prebuilt on 24.04) |
| An **LLM backend** | maps "move left" → the `turn_left` tool | Anthropic API key, or local Ollama |

---

## 1. Install octos

> **glibc gotcha.** The prebuilt octos release is linked against **glibc 2.38**. On
> **Ubuntu 24.04+** the prebuilt binary works; on **Ubuntu 22.04 (glibc 2.35)** it fails
> with `version 'GLIBC_2.38' not found` — **build from source** there.

**Build from source (works on any Ubuntu):**
```bash
sudo apt-get update && sudo apt-get install -y git curl build-essential pkg-config libssl-dev cmake protobuf-compiler
# Rust toolchain (if not present)
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y && . "$HOME/.cargo/env"

mkdir -p ~/octos-deploy && cd ~/octos-deploy
git clone https://github.com/dorarobotics/octos.git
cargo install --path octos/crates/octos-cli --root ~/.octos --force   # ~15–30 min
export PATH="$HOME/.octos/bin:$PATH"        # add to ~/.bashrc to persist
octos --version
```

**LLM backend** (pick one, before `octos serve`):
```bash
export ANTHROPIC_API_KEY=sk-ant-...          # hosted, or:
# local: install Ollama, `ollama serve &`, `ollama pull qwen3:8b`, point octos at it
```

---

## 2. Get the AKA-00 skill and sideload it

```bash
cd ~/octos-deploy
git clone https://github.com/dorarobotics/limin-robot.git

mkdir -p ~/.octos/skills
cp -r limin-robot/skills/aka00 ~/.octos/skills/aka00
chmod +x ~/.octos/skills/aka00/main

octos skills list        # -> aka00, with its 8 tools (move_forward, turn_left, grab, ...)
```

The skill is just three files — `SKILL.md` (lifecycle hooks + agent docs),
`manifest.json` (tool schemas), `main` (per-tool executable). `main` is pure Python
stdlib; nothing to `pip install`.

---

## 3. Start the fake AKA-00 HTTP server

In a **dedicated terminal** (leave it running — this is your output console):

```bash
cd ~/octos-deploy/limin-robot
python3 dev/fake_aka00_server.py
# [fake-aka00] listening on http://127.0.0.1:8080  (set AKA_URL=http://127.0.0.1:8080)
```

It answers `GET /api/ip` (so the skill's `init`/`ready_check` hooks pass) and
`GET /api/control?action=...` (every drive/grip command), logging each in plain English.
Stdlib only, no install.

> Port 8080 avoids needing root (the real board uses port 80). Override with
> `AKA_FAKE_PORT=9000 python3 dev/fake_aka00_server.py`.

---

## 4. Run octos against the fake server

In a **second terminal**, point the skill at the fake server and serve:

```bash
export PATH="$HOME/.octos/bin:$PATH"
export ANTHROPIC_API_KEY=sk-ant-...          # or your Ollama setup
export AKA_URL=http://127.0.0.1:8080         # <-- the fake server, not a robot
octos serve
```

`AKA_URL` is read by both the skill's `main` (control calls) and every `SKILL.md`
lifecycle hook (`init`/`ready_check`/`shutdown`/`emergency_shutdown` all curl
`${AKA_URL}/api/...`), so the fake server satisfies the whole lifecycle.

In a **third terminal**:
```bash
export PATH="$HOME/.octos/bin:$PATH"
octos chat
> move forward a little, then turn left and grab
```

Watch the **fake-server terminal** (step 3):
```
[fake-aka00] GET /api/ip  ->  200 (health check)
[fake-aka00] move_forward is called  (action=up   speed=20 time=800ms)  ->  200
[fake-aka00] turn_left    is called  (action=left speed=20 time=800ms)  ->  200
[fake-aka00] grab         is called  (action=grab speed=- time=-ms)     ->  200
```

That's the demo reproduced — natural language in, the right `/api/control` calls out,
no hardware.

---

## 5. (Alternative) No server at all — skill-side dry-run

If you only want to confirm the **prompt → tool** mapping and don't want to run the fake
server, the skill has a built-in dry-run: `AKA_DRY_RUN=1` makes `main` log the would-be
GET to its stderr and return synthetic success.

```bash
AKA_DRY_RUN=1 AKA_URL=http://192.168.1.100 octos serve   # control calls are logged, never sent
```
```
[aka00] DRY-RUN  GET http://192.168.1.100/api/control?action=left&speed=20&time=800
```
> Caveat: in pure dry-run the `SKILL.md` `init`/`ready_check` hooks still `curl`
> `${AKA_URL}/api/ip` for real. If your octos build enforces those before serving, run
> the **fake server (step 3)** instead — it satisfies the hooks too. The fake-server path
> is the more faithful reproduction; dry-run is the quick mapping check.

You can also drive a single tool exactly the way octos does (handy for CI / debugging):
```bash
echo '{"speed":15,"duration_ms":600}' | AKA_DRY_RUN=1 python3 ~/.octos/skills/aka00/main move_forward
# stdout: {"output": "move_forward: action=up speed=15 time=600ms -> HTTP 200 (dry-run; no request sent)", "success": true}
```

---

## 6. Going to real hardware

Drop the fake server / dry-run and point `AKA_URL` at the board (port 80):

```bash
export AKA_URL=http://<robot-ip>     # e.g. http://192.168.1.50
octos serve
```
Confirm reachability first: `curl -fsS http://<robot-ip>/api/ip`. The skill's tools and
the lifecycle hooks are identical — only `AKA_URL` changes.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `octos: GLIBC_2.38 not found` | Ubuntu 22.04 — build octos from source (§1), don't use the prebuilt binary. |
| `octos skills list` doesn't show `aka00` | Check the copy landed at `~/.octos/skills/aka00/` and `main` is executable (`chmod +x`). |
| octos chat answers but nothing logs on the fake server | `AKA_URL` wasn't exported in the **`octos serve`** shell (the skill inherits serve's env, not the chat shell's). |
| `init`/`ready_check` fails on startup | The fake server isn't running, or `AKA_URL` points elsewhere. Start `dev/fake_aka00_server.py` and set `AKA_URL` to it. |
| LLM picks the wrong tool | Backend issue — verify `ANTHROPIC_API_KEY` (or Ollama model) and that `octos skills list` shows all 8 tools with descriptions. |
| Want a different port | `AKA_FAKE_PORT=9000 python3 dev/fake_aka00_server.py` and `export AKA_URL=http://127.0.0.1:9000`. |

---

## Why this is lighter than the bridge demos

The SO-101/reBot/UR5e demos run octos → HTTP bridge → **dora 0.2.1 dataflow** → vendor
node → **MuJoCo** (Linux-only, version-pinned, with venv/ZENOH/PYTHONPATH gotchas — see
`octos-dora-bridge/DEPLOYMENT.md`). AKA-00 has its **own HTTP server on the board**, so
the skill calls it directly: no dora, no sim, no IK, no version pinning. The only
real install is octos + an LLM backend — everything robot-side is stdlib Python.
