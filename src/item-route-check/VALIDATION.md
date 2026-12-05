# Item Route Check 0.2.1 — validation boundary

This diagnostic is built locally against LE1 and the supplied AWM 2.4 Full reference. It is not an audio restoration release.

Offline build checks:

- Inspector and isolated UnrealScript class compile without errors. The class's declared outer is `BioPlayerController`, matching the native parent.
- Installation preflight compares all serialized original appearance fields against the captured 16-variant stack baseline using resolved object paths rather than package-local export indexes. It rejects a Full-table-only setup with a different merged appearance. A mismatch is inspectable before any game launch.
- Partition fixture preserves original export data and non-routing appearance/VFX properties. Per-model export sets are disjoint.
- Standalone metadata package contains exactly 27 exports: 12 muzzle templates, 12 weapon VFX appearances, two weapon appearances, and one Bio2DA. All model/texture/audio payloads remain external imports.
- Porting reports no relinking issues or unresolved private-source imports. The routing table is rewritten to the standalone package's actual object paths.
- Native ME3Tweaks merge applies to a local fixture. Exactly one original export changes: `Default__BioPlayerController`, and within its properties only `CheatClass` changes. All existing cheat/weapon/gameplay function payloads remain byte-identical. Added exports belong only to the isolated class, its command, local variables, and class default object.
- Reopening/decompiling the result confirms `AWARCheck` is an exec function on the isolated subclass.
- Resulting script package and standalone metadata pass reference validation without blocking errors, significant issues, or information warnings.
- Release build hashes source game packages before/after, checks the six-file archive allowlist, and requires one valid mod / zero failures from native archive discovery.

Evidence is under `work/reports/`: `partition-prototype.json`, `partition-port.json`, `partition-port-refs.json`, `isolated-route-class.json`, `item-route-member-diff.json`, `item-route-script-refs.json`, and release archive/integrity reports after a successful build.

Runtime evidence applies to 0.2.0 only: its DLC loaded and command executed, then the strict baseline guard rejected 16 original variants / 11 specs before scratch allocation. The source AWM appearance and a fresh native Full merge both have 15 variants. After the user's stack reinstall, disk inspection confirmed that all 15 match the reference and only one variant was added (index/label 15; ASLp mesh; ASLb material 7a; null animation/tree/physics). The modifying mod's identity remains unknown. Revision 0.2.1 rebuilds both private branches from that exact merged 16-variant baseline, preserves every extra-entry field, uses a strict 16/11 guard, and adds bounded variant logging before it.

Not yet performed: installation/startup of 0.2.1, native property assignment in the game, automatic restoration validation at runtime, live firing, NPC/save/load tests, decoding/mixing/ISACT conversion, or authentic audio playback. A passing offline build is not a passing runtime check.

An earlier candidate that added a method directly to the stock cheat class was rejected: the toolkit recompiled 105 original exports. The shipped candidate uses a separate subclass and a one-property selector update instead.
