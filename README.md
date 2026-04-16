# SGEmu (Python)

This repository is a **fork** of [sinni800/sgemu](https://github.com/sinni800/sgemu) on GitHub—the upstream Shattered Galaxy server emulator (Go). This fork is a **Python 3.10+** port developed separately from that Go codebase. It runs **login** and **game** TCP servers in a **single process** with a shared in-memory login queue (no RPC).

## Requirements

- Python 3.10+
- MongoDB (local default: `mongodb://localhost:27017/`)
- Game data XML files under `sgemu-py/bin/` (included in this tree; `main.py` falls back to `../bin` if missing)

## Setup

```bash
cd sgemu-py
pip install -r requirements.txt
```

Ensure MongoDB is running. If `bin/` is missing, copy from the parent repo:

```bash
xcopy /E /I /Y ..\bin bin
```

## Run

```bash
python main.py
```

- Login server: `127.0.0.1:3000` (from `config.xml`)
- Game server: `127.0.0.1:13010`

Point the game client at your machine (hosts file or patched client) so it connects to this login port.

## Tests

```bash
pip install pytest
pytest tests/
```
