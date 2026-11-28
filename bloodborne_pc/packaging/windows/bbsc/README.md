# BBSC 0.0.2 with the guest loading-screen fix

`bbsc.dll` here is BBSC's mod for BBport (Bloodborne Seamless Co-op by CLS_AMG,
https://github.com/CLSAMG22/BBSC, GPL-2.0-or-later) built from BBSC 0.0.2, commit `4f11faf`, with
`0001-loading-screen-close-a-shown-screen-the-games-way.patch` applied.

- `bbsc.dll`: SHA-256 `565317b27d3f9ff5f82d4bac01efd76b8fb407fb5e4e56a6149e66b75b4b546a`, 1,682,432 bytes
- The launcher (`launcher/bbport_coop.py` `apply_bbsc_fix`) puts it where `bbsc-launch.exe` loads it,
  before every co-op launch, and keeps BBSC's own as `bbsc.dll.before-bbport-fix`.

## What the patch changes

After a boss wipe, the guest came back alive in the host's world while the guest's screen stayed
on the game's "Bloodborne" loading screen, until the host used a Silencing Blank (co-op
2026-11-28, three Vicar Amelia wipes). The game's loading screen keeps its state in a handshake
with its menu script (MenuMan+0x804: 0 idle, 1 asked, 2 shown, 3 close asked, 4 closing). Only the
script takes a shown screen back to 0, and a 0 written while it is shown leaves it up for good.

- **Death curtain:** it wrote 0 whenever its own open call hadn't reported the screen up and the state
  wasn't 4. A guest's wipe reload or the load cover could have the screen up, so a shown screen
  could be set to 0. Now a screen that showed since it was last idle (2 or 4 seen) is closed the
  game's way. One that never showed still gets the 0 it always got, as every host curtain does.
  The curtain also asks for the screen only while it is idle or already asked for, not while a
  reload's own screen is up or closing.
- **Load cover:** a guest's loads run under it. After a load it asks for the screen again, with
  one call that never reports it shown, so it never counted the screen as its own. A wipe cover
  then took its own request for a running load and ran to its 75 s limit. When it ended it
  closed nothing, even if the screen had come up since. Now each request it makes is its own, and
  one that showed is closed the game's way when the cover ends, unless a load or a death curtain
  has the screen. A wipe cover no longer asks again: the wipe reload already puts the guest beside
  the host, so it ends 2 s after the guest respawns. Joins and summons, where the screen never
  shows, end as before.
- Both decisions are logged with the state (`BBSC death curtain: loading screen not closed after`,
  `BBSC load cover: ending with the loading screen it asked for`).

Not yet confirmed in play: the guest's own log from that night wasn't available. The rule has its own
test, `mod/tests/test_bbsc_loading_rules.cpp`, and static_asserts in `core/bbsc_loading_rules.h`.
Only the guest's own screen changes, and nothing on the network, so a player on BBSC's own build
still plays with this one.

## How it was built

`build-bbsc-mod.cmd <BBSC source> <output> <fmt include> <xbyak>`, from a BBSC 0.0.2 tree with the
patch applied (`git apply`). It uses VS 2022 Build Tools 14.44 (MSVC libraries and `link.exe`), MSYS2
CLANG64's clang 23 in cl mode with BBSC's own flags, fmt 12.2 headers (MSYS2, copied to a folder of
their own) and xbyak from `bloodborne_pc/gpu/third_party/xbyak`. It builds with the same 6 warnings
as the unpatched tree, all in code the patch doesn't touch.
