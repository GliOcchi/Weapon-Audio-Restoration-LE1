# Live Item Route Check 0.3.0

Personal development test for the verified AWM 2.4 Full merged stack and installed Item Route Check 0.2.1 metadata. It exercises real weapon items and native VFX selection. No sound is replaced; the expected audible result is unchanged.

Runtime update — 2026-11-06: the initial no-save player firing/switch/disable and same-item handoff-state gates passed. NPC firing, persistence, and authentic audio remain unverified. The next protected disposable save/restart gate is in `../../docs/PERSISTENCE_AUDIT.md`, using the existing installation; do not repeat the initial tests below. The delivered archive remains unchanged.

## Installation

Close LE1. Run the project's `tools/check_live_route_baseline.ps1` before installation. It requires the exact 16-variant appearance, Full table, 0.2.1 metadata, four current function baselines, and `WAR_CheatManager` selector. A mismatch must be inspected without launching the game. Keep the current known-good backup and 0.2.1 installed.

Import `WeaponAudioRestoration-LiveRouteCheck-0.3.0.7z` into Mod Manager and install after the current stack/0.2.1. This changes four script functions and the cheat selector in SFXGame, and adds only two isolated script classes. The routing is disabled until enabled explicitly. Debug Logger is required for evidence and is not bundled.

## Focused test

1. Load an existing save with the known Avenger (Elkoss 326 / ASLa) and Crossfire (Armax 324 / ASLd) available. Enter `AWARLiveOn` once.
2. Equip/fire a short and a held burst with Avenger, switch to Crossfire and fire, then return to Avenger. Normal model, heat, firing, ammo effects, and sounds should remain unchanged. Enter `AWARLiveStatus` after releasing the trigger to record the native cache and accumulated shot count.
3. In the equipment screen, move one tested rifle to a squadmate and equip the other on Shepard; fire Shepard's weapon again. This checks restoration on handoff and reapplication on equip. NPC first-shot reconciliation also restores a stale route defensively. Report any visual/gameplay difference and stop.
4. Enter `AWARLiveOff`. Fire the current tested weapon once, then enter `AWARLiveStatus`. The agent checks matching restoration and native selection of the original branch on that subsequent shot. No saving is needed for this first gate. A save/load gate follows only if routing/restoration passes.

Expected evidence includes `stage=route`, `stage=post_native_tickfire|...selected_private=True|selected_current=True`, the actual muzzle effect/cue, and `stage=restore|...valid=True` when transferring/disabling. Status independently classifies the actual cache against both private branches, even after the item's original pointer is restored. An inactive weapon may retain its previous private cache until its next native resolution; this is reported, not treated as successful cache restoration. After the post-disable shot, the tested weapon should be unrouted with selected_private=False and selected_current=True. Successful console execution or pointer assignment alone is insufficient. If duplication validation fails, the original item appearance is retained. Do not rerun the old scratch command for this gate.

## Behavior and boundaries

OnEquip routes only a human-controlled BioPlayerController's assault-rifle item when both manufacturer and its actual resolved model match the supported pair. It duplicates the appropriate private appearance under a transient per-item state, preserving all inherited fields, all 16 variants/materials/animations/physics, all 11 VFX specs, and original cues. Shared package objects are never modified. No item class, stats, heat, handling, inventory contents, or table is changed.

OnUnequip restores the original item appearance before original unequip logic. FireOn reconciles ownership/selection before the original native TickFire call, covering the first shot after actor reconstruction without modifying InitializeWeapon or adding per-frame work. FireOff logs the resulting native state. Route transitions invalidate only the old primary muzzle effect so the native resolver recreates it from the current item's branch. The mode object and restoration state are transient and scoped to the cheat manager/item; no global object registry or rooted actor list is used.

The duplicate is a native BioAppearanceItemWeapon under a transient state Outer; its own RF_Transient flag is not yet measured. Static schemas show m_oAppearance is Editable, not BioSave; the item class and save-object schema remain unchanged. This is evidence for investigating persistence, not a completed save/load certification. Do not save during the first routing gate.

## Disable/removal

Run `AWARLiveOff` and let the agent verify restoration before closing the game. Removing files alone cannot undo a merged SFXGame change. Use Mod Manager's modified-basegame-file restore/reapply workflow to return to the pre-0.3.0 baseline, preserving other mods. The separate 0.2.1 metadata DLC remains installed unless intentionally removed with its own restoration procedure. No save migration is implemented or required by this first test.

This archive is personal local testing material. It contains code and baseline/report instructions only, with no commercial audio, mesh, texture, full game PCC, or ASI. Authentic ISACT conversion and a finished audio release remain separate work.
