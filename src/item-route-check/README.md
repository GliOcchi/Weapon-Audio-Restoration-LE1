# AWM Full Item Route Check 0.2.1

Personal development diagnostic for AWM **2.4 Full only**. This is not restored weapon audio. It tests table-driven appearance assignment on two temporary, unattached weapon objects. It neither equips them nor adds them to inventory.

## Installation and one-command test

1. Close LE1. Have a restorable backup. Install AWM 2.4 Full; no full gameplay batch or DAO installation is required for this test. Do not reinstall the old 0.1.0 proxy probe.
2. Before installing this diagnostic, run the project's `tools/check_item_route_baseline.ps1`. It checks the installed Full table, every serialized field of the merged assault-rifle appearance against this build's captured stack baseline using resolved object paths, and the stock cheat selector. Both `FULL_APPEARANCE_CONFIRMED` and `STOCK_CHEAT_SELECTOR_CONFIRMED` are required. A mismatch produces local comparison dumps: inspect them before installing or launching the game. Another mod's custom cheat manager must be preserved.
3. Import `WeaponAudioRestoration-ItemRouteCheck-0.2.1.7z` into ME3Tweaks Mod Manager and install on LE1 after AWM Full. Keep it outside the normal batch.
4. Enable LE1 Debug Logger through ASI management if needed, and use the enabled console previously used for GiveItem. The logger is not bundled or automatically installed by this diagnostic.
5. Start LE1, load any existing save, open the console, and enter **`AWARCheck`** once. No specific weapons, shots, switching, or saving are needed.
6. Tell the agent the command has run. The agent can read `Game/ME1/Binaries/Win64/Logs/DebugLogger.log` directly, even if active-file directory metadata still reports zero bytes. A normal game exit can flush pending writes.

Expected successful output: `AWAR2|result=PASS|restored=TRUE|inventory_changed=FALSE|audio_changed=FALSE`. Stage messages identify asset loading, assignment, and reference/variant validation. A failure is useful evidence; do not repeat indefinitely or change the save.

## What the test does

- Loads the diagnostic routing table and its two private appearances.
- Logs bounded, read-only variant details for the original and both private appearances before allocating scratch objects. The first 64 variants / 16 materials per variant are logged, including labels, meshes, materials, animations, and physics.
- Requires all three appearances to have this build's expected structure: 16 model variants and 11 VFX-spec entries. Both private branches are cloned from the captured merged appearance, including its extra variant. This guard remains strict.
- Creates two temporary `BioItemWeaponRanged` UObjects outside the inventory/world weapon system.
- Uses native `BioGameEffectSetProperty` to assign the Avenger route (row 326) and Mattock route (row 324) to those objects.
- Checks distinct appearance/VFX/muzzle references, retained labels/meshes/materials/animations/physics, and unchanged original firing cues.
- Explicitly restores both scratch appearance pointers. It does not rely on native Unapply, which clears a property rather than restoring its former object.

This does not validate live firing, automatic/burst timing, NPC behavior, save/load lifecycle, or ISACT conversion. No sound has been replaced.

The first 0.2.0 runtime check loaded the DLC and recognized the command, but stopped at an original appearance with 16 variants / 11 specs, before scratch allocation. A fresh local native AWM Full merge has 15 variants. After the user reinstalled their mod stack, disk inspection confirmed those 15 entries unchanged and an additional index/label 15: the ASLp mesh, ASLb material 7a, and null animation/tree/physics references. The modifying mod's identity is unproven. Version 0.2.1 preserves all 16 entries exactly and is specific to that merged appearance, rather than universally compatible with every AWM Full stack. If the disk preflight detects a mismatch, no diagnostic installation/game cycle is needed to inspect it.

## Scope of the installation

The package adds its own `WAR_CheatManager` subclass and changes only the controller default's `CheatClass` selector to use it. The original `BioCheatManager` and its existing function bodies remain unchanged; the new class inherits them. It adds no per-frame logic, weapon-event patches, or native hooks. An independent DLC contains 27 appearance/VFX/table metadata exports and imports existing AWM/game assets. It contains no mesh, texture, waveform, or bank payloads.

This is personal local testing material, not a public release. Some reference metadata is derived from the supplied AWM Full context; redistribution permissions for a finished release remain unresolved. Do not share the archive publicly.

## Removal

Close the game. Remove `DLC_MOD_WAR_ItemRouteCheck` through Mod Manager and restore/rebuild the affected `SFXGame.pcc` from its pre-test baseline using the manager's modified-basegame-file workflow. Removing the DLC alone does not undo the selector/new class. If other mods also changed that file, reapply them in their established order; never overwrite their changes with a random vanilla PCC or a local fixture. Remove Debug Logger through ASI management if it was enabled solely for testing.

No save change is required. See `VALIDATION.md` for the offline checks and runtime limitations.
