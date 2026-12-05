# Live Item Route Check 0.3.0 validation

The local build compiles the two isolated classes, merges them plus four function insertions/controller selector into a copied game fixture, checks references, decompiles the result, verifies source hashes, and validates the native five-file 7z archive. The hook preparation verifies that removing the inserted calls recovers every original source statement.

The exact allowed original export changes are BioItemEquippable.OnEquip, BioItemEquippable.OnUnequip, BioWeaponRanged.FireOn, BioWeaponRanged.FireOff, and Default__BioPlayerController (CheatClass only). Every other existing export must remain byte-identical. New exports must belong to WAR_LiveRouteState or WAR_LiveCheatManager. The existing 0.2.1 class and its scratch command are inherited without modification. See work/reports/live-route-member-diff.json, live-route-script-refs.json, and live-route-source-integrity.json.

InitializeWeapon was deliberately excluded: the toolkit also changed its local Item property's flag from None to Component when compiling that function. The exact-diff guard rejected that attempt. First-shot reconciliation happens before the existing native TickFire call in FireOn instead; original initialization/stat binding remains byte-identical.

WAR_LiveRouteState compiles as Transient. Its references and the cheat manager's mode reference are transient. BioItem.m_oAppearance is Editable without BioSave; save-object schemas have no appearance field. Native BioDuplicate accepts the source object and requested Outer. The duplicate's own object flags and actual save/load behavior are not yet verified, so the first live test requires no save.

Runtime update — 2026-11-06: 31 post-native-TickFire observations selected private/current branches during player firing (13 Avenger / 18 Mattock), with three successful restorations across switching/disable. A subsequent original Avenger shot and a same-item handoff to NPC BioPawn_4 selected the original cache. The NPC did not fire (shots=0). Evidence: work/reports/live-route-runtime-20261106.json and live-route-handoff-20261106.json. Direct live muzzle/cue lines were absent; native VFX selection is confirmed, not restored audio.

The later native/schema persistence audit passes; see docs/PERSISTENCE_AUDIT.md and work/reports/persistence-audit.json. Actual NPC firing, save/restart, duplicate RF_Transient, and authentic audio remain unverified. The existing 0.3.0 archive is preserved unchanged; no new install is required for the protected persistence gate.
