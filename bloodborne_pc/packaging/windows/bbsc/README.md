# BBSC 0.0.2 with this port's co-op fixes

`bbsc.dll` here is BBSC's mod for BBport (Bloodborne Seamless Co-op by CLS_AMG,
https://github.com/CLSAMG22/BBSC, GPL-2.0-or-later) built from BBSC 0.0.2, commit `4f11faf`, with
these patches applied in this order:

1. `0001-loading-screen-close-a-shown-screen-the-games-way.patch`
2. `0002-coop-wipe-after-respawn-scaling-and-bell-tables.patch`

- `bbsc.dll`: SHA-256 `d921558906330a795b76b44ee911f5600b95bd78c6c6dc96d24bca24a98848bf`, 1,708,544 bytes
- The launcher (`launcher/bbport_coop.py` `apply_bbsc_fix`) puts it where `bbsc-launch.exe` loads it,
  before every co-op launch, and keeps BBSC's own as `bbsc.dll.before-bbport-fix`.

## What 0001 changes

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

## What 0002 changes

**Not yet checked in play.** It has been built and its rules tested, nothing more.

No change to the network protocol: no packet, field or message type is added or altered, so a player
on an older `bbsc.dll` can still connect. The behaviour below is only that of the machines that have
this build. With an older host, a wipe after a respawn in place still revives the host at the lamp,
and a guest on this build then reloads beside the host.

- **Wipe after a respawn in place** (`core/bbsc_death_rules.h`): the game's death script runs once
  per load, so a later death in the same load is BBSC's to handle, and it revived the player at the
  lamp even with nobody left alive: a boss kept its HP through a wipe. Now, with no living partner,
  the host gets the game's reload and a guest waits for it. This includes a host whose guest has
  left or is still loading, as for the first death of a load.
- **Scaling:** the rows are written to the tables the game itself reads, ready seconds after
  start-up, instead of waiting for the memory scan (76-149 s in the logs, once never finished). The
  scan still runs afterwards and adds every other copy it finds (`core/bbsc_scaling_rules.h`).
- **Bells:** the Silencing Blank, invasion and Duel Bell checks no longer wait for the scan, and
  they match the player's effects by id. The scan still writes every table copy.
- **Diagnostics:** `BBSC boss HP` during a boss fight (does the scaling reach the boss?) and
  `BBSC bell effects` when the bells' effects on the local player change. The latter is there to find
  why the bell icon on screen is gone after a boss-room death; this patch does not fix that.

Known gaps: a guest that waits for the host's reload and gets none keeps its echoes; a repeat-death
reload goes to the respawn point the load's first death step picked.

Tests: `mod/tests/test_bbsc_death_rules.cpp` and `mod/tests/test_bbsc_scaling_rules.cpp`.

## How it was built

`build-bbsc-mod.cmd <BBSC source> <output> <fmt include> <xbyak>`, from a BBSC 0.0.2 tree with both
patches applied (`git apply`, in order). It used VS 2022 Build Tools, MSVC 14.44.35207 (MSVC
libraries and `link.exe`), MSYS2 CLANG64's clang 22.1.8 in cl mode with BBSC's own flags, fmt 12.2.0
headers (MSYS2, copied to a folder of their own) and xbyak from `bloodborne_pc/gpu/third_party/xbyak`.
The DLL keeps the fmt and xbyak folders' paths in its strings, so give paths without a user or
workspace name in them (here a `subst` drive).

The same toolchain builds a tree with only 0001 with the same 6 warnings, all in code the patches
don't touch. Against the 0001-only DLL shipped before (565317b2..., built with clang 23), this one
imports the same four DLLs and one more function, `KERNEL32.dll` `HeapQueryInformation`, which the
0001-only build with this toolchain imports too. Neither has exports.
