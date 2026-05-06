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

## Switching between local and online mode

The game client (`SG.exe` in the parent folder) connects to whatever hostname / IP it resolves at startup. There are **two independent ways** to redirect it to this emulator, and going back to the official KRU servers means undoing whichever one you used.

All helper scripts referenced below live in the **parent** folder (`..`, i.e. the SG install dir), not inside `sgemu-py/`.

### Method A — Hosts-file redirect (recommended; non-destructive)

This leaves `SG.exe` untouched and just makes Windows resolve `sg0.kru.com` (and friends) to `127.0.0.1`.

**Switch to LOCAL:**

1. Start the emulator: `python main.py` (or `..\sgemu-py\RunServer.bat`).
2. From an **elevated** PowerShell:

   ```powershell
   cd "..\"
   powershell -ExecutionPolicy Bypass -File .\SetupHostsRedirect.ps1
   ```

   Adds a managed block to `C:\Windows\System32\drivers\etc\hosts` mapping `sg0.kru.com`, `sg1.kru.com`, `sg0.sgalaxy.com`, `sg1.sgalaxy.com` → `127.0.0.1`, then flushes DNS.
3. Launch the game with `..\StartGameLocal.bat` (forces this folder's `SG.exe`).

**Switch back to ONLINE:**

1. Stop the emulator (close the `python main.py` window so nothing is bound to ports `3000` / `13010`).
2. From an **elevated** PowerShell:

   ```powershell
   cd "..\"
   powershell -ExecutionPolicy Bypass -File .\RemoveHostsRedirect.ps1
   ```

   Strips the managed block and flushes DNS.
3. Launch the game normally (`..\runsg.lnk` or `..\SG.exe`).

### Method B — Binary patch of `SG.exe` (persistent, harder to undo)

`ReapplyLocalPatch.ps1` overwrites the hostname string at offset `0x24EAD4` in `SG.exe` with `127.0.0.1`. The original is preserved as `SG.exe.bak` the first time the patch is applied.

**Switch to LOCAL:**

```powershell
cd "..\"
powershell -ExecutionPolicy Bypass -File .\ReapplyLocalPatch.ps1
powershell -ExecutionPolicy Bypass -File .\VerifyLocalPatch.ps1   # should print "OK: Client is patched for localhost."
```

Then start the emulator and launch via `..\StartGameLocal.bat`.

**Switch back to ONLINE:**

```bat
..\RestoreSGClientFromBackup.bat
```

This copies `SG.exe.bak` back over `SG.exe`, restoring the original `sg0.kru.com` hostname. Re-running `VerifyLocalPatch.ps1` afterwards should warn that it is **not** patched to `127.0.0.1` — that is what you want for online play.

### Verifying which server you hit

After launching the game, in a separate PowerShell:

```powershell
cd "..\"
powershell -ExecutionPolicy Bypass -File .\CheckSGConnection.ps1
```

It samples `SG.exe`'s outbound TCP connections for 60 s and tags each as `[LOCAL]` (`127.0.0.1`) or `[REMOTE]` (anything else). For local play you want to see `[LOCAL] 127.0.0.1:3000`; for online play you want `[REMOTE] <kru-ip>:3000` and **no** `[LOCAL]` lines.

You can also use the slower-but-definitive test described in `..\TestLocalVsOfficial.txt`: stop the emulator, then try logging in. If login fails, the client was talking to LOCAL (good). If it still succeeds with your real account, the client is still reaching KRU.

### Important caveats

- Accounts created against the local emulator live in your local MongoDB only; they do **not** exist on KRU. Likewise, your real KRU account does not exist in the local DB. Switching modes also switches the entire account universe.
- If you used **both** methods (hosts redirect *and* binary patch), you must undo **both** to fully return to online mode.
- Hosts-file edits require **Administrator**; both setup/remove scripts assert this and exit otherwise.
- After changing the hosts file, a DNS flush (`ipconfig /flushdns`, already done by the scripts) and closing any running `SG.exe` is enough — no reboot needed in normal cases.

## Tests

```bash
pip install pytest
pytest tests/
```

## Extracting game assets

The Shattered Galaxy client ships assets in `.dat` archives next to `SG.exe` (parent of `sgemu-py/`). This repo includes a small unpacker that writes each file to its native extension (`.wav`, `.jpg`, `.bik`, `.txt`, `.nm`, `.POR`, `.xpf`, etc.).

From `sgemu-py/`:

```bash
python -m tools.extract_dat
```

- **`--game-dir PATH`** — directory containing `*.dat` (default: parent of `sgemu-py`, i.e. the game install folder).
- **`--out PATH`** — output root (default: `sgemu-py/extracted/`).
- **`--only NAME`** — process only matching archive stem(s), e.g. `--only oml` or `--only tc.dat` (repeatable).

Example layout after extraction:

| Folder   | Typical contents                          |
|----------|---------------------------------------------|
| `dns/`   | `.WAV` sound / voice                        |
| `odv/`, `ODVB/` | `.BIK` Bink video                    |
| `tc/`, `tc2/` | `.JPG` / `.jpg` images               |
| `ntt/`, `hlp/`, `oml/` | `.TXT` dialogs / help          |
| `pam/`, `pam3/` | `.nm` unit meshes (proprietary)   |
| `pam2/`  | `.POR` portraits (proprietary)             |
| `NTF2/`, `NTFB/` | `.xpf` UI / `.jpg`               |

`.nm`, `.POR`, and `.xpf` are game-specific formats; use a Bink-capable player or FFmpeg for `.BIK` files.

## Unit XPF catalog & viewer

After extracting assets, you can build a browsable HTML catalog that
cross-references every unit-code XPF (`A001AT.XPF`, `G042ST.XPF`, ...) with
the unit records in `bin/sg_units.xml` and the portrait JPGs.

```bash
python -m tools.xpf_catalog          # builds extracted/catalog/units.html + units.json
python -m tools.xpf_viewer           # per-XPF HTML inspector pages (header, offsets, hex)
python -m tools.xpf_render           # renders grayscale frame previews + sprite sheets
```

Open `extracted/catalog/units.html` in a browser. Each unit shows its
portrait JPG (real color), the list of XPF variants (AT/MO/ST/DA/...), and
a sprite-sheet preview of the decoded frames.

### XPF format (reverse-engineering status)

Confirmed:

- Header: `u16 width, u16 height, u16 hotspot_x, u16 hotspot_y, u16 flag_a, u16 flag_b, u16 frame_count` (14 bytes).
- Offset table: `frame_count + 1` little-endian `u32` values; last entry is EOF.
- Per-frame bbox table (between offset table and first frame): `u16 x1, y1, x2, y2` per frame, followed by a 4-byte footer.
- Frame payload is framed by u8 row-length prefixes: `[u8 rlen][rlen bytes of row data]` — this consumes 100% of every frame we tested.

Not yet confirmed:

- **Inner RLE scheme**: best guess is `(skip:u8, count:u8, pixels[count]:u8)*` inside each row. Produces recognizable silhouettes but rows can appear laterally offset.
- **Palette**: not found in `SG.exe` and not embedded per-XPF. Likely in a shared game resource we haven't yet identified.

See `tools/xpf_decode.py` for the current decoder.
