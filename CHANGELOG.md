# Changelog

## 2.1.4 — 2026-12-03

- Give the Lancer and the supported WAC Frontier Lancer the matching LE3 firing sound with all three source alternatives.
- Add two subtle pitch and level alternatives to each existing weapon sound. Retain the original take and select from three takes without replacement.

- Shorten the rifle and N7 Piranha tails with a smooth fade to test whether overlapping shots contribute to automatic-fire audio dropout. Retain all three takes for each affected cue. In-game validation is pending.

## 2.1.4 Personal — 2026-12-03

- Restore automatic Mako Upgrades compatibility on the latest LE1 WAR installer. Preserve chemical ammo preparation and WAR audio routing in the shared firing function.
- Use a separate Mod Manager library name and omit public Nexus update metadata.
- Support installing over WAR 1.0 and standard 2.1.3. The installer removes the legacy WAR DLC during the 1.0 upgrade.

## Optional uninstaller launcher — 2026-12-03

- Added a separate batch launcher that applies the existing Uninstall entry through ME3Tweaks. The Uninstall entry retains its WAC and Mako Upgrades restrictions.

## Uninstaller 1.0.0 - 2026-12-02

- Added a standalone uninstall download for the public WAR builds. It supports both WAR DLC folder names and restores the original weapon audio functions.
- The public download excludes the private WAC and SWL appearance rollback. Mako Upgrades and WAC setups are excluded from this release.

## Uninstaller 1.0.0 (private) - 2026-12-02

- Added a separate ME3Tweaks Uninstall entry alongside WAR 2.1.3. It restores four original weapon audio functions and removes the WAR DLC folders.
- Restores four weapon appearance lists when the installed WAR profile used WAC and SWL. Blocks uninstall with Mako Upgrades installed because it shares the firing function.

## 2.1.3 personal revision — 2026-12-01

- Removed automatic Mako Upgrades detection and its firing merge from the installer. Retained standalone SWL, WAC, and combined WAC + SWL compatibility.

## 2.1.3 — 2026-12-01

- Added automatic support for LE1 Weapon & Armor Consistency 1.0, replacing the separate Hahne-Kedar Weapons Repainted and Alliance Frontier Weapons profiles.
- Routed the standalone N7 Typhoon to its own LE3 firing sound and preserved the N7 Valkyrie, N7 Piranha and Frontier assignments.
- Preserved Streamlined Weapon Loadouts' invisible appearances alongside the unified WAC weapon lineup.
- Added automatic Mako Upgrades compatibility for the shared firing function, including setups with the Mako Upgrades–WAC patch.

## 2.1.2 — 2026-11-30

- Added automatic Alliance Frontier Weapons 1.0 support for the Frontier Lancer, Kessler, Storm and Avenger.
- Preserved Frontier weapons, the standalone N7 Piranha and SWL invisible weapons in the combined Repainted 2.0 and SWL AWM profile.
- Added Hahne-Kedar Weapons Repainted 2.0 support, including the matching LE3 firing audio for the standalone N7 Piranha.
- Preserved the Piranha and invisible shotgun appearances when Repainted 2.0 and the Streamlined Weapon Loadouts AWM patch are both installed.

## 2.1.1 — 2026-11-24

- Clarified the installer labels and status messages for standalone SWL and the combined SWL + Repainted profile.

## 2.1 — 2026-11-23

- Detect Hahne-Kedar Weapons Repainted and route the four HK Shadow Works items to the Valkyrie, Eagle, Crusader, and Valiant cues for Shepard and NPCs.
- When the installed SWL records its AWM patch option, combine Repainted's 15 visible appearance variants with SWL's invisible variant.

## 2.0 — 2026-11-20

- Renamed the mod and DLC display name to Weapon Audio Restoration.
- Packaged the 1.7 weapon audio and NPC routing as 2.0 with standard and SWL profiles. Source archive validated; official deployment and runtime testing remain pending.

## Unreleased

### Full Player 1.1.1 — private focused candidate, 2026-11-07

- Applied the source-authored static voice pitch for Indra and the retained Shuriken layers. Added per-node/parent pitch tracing and dependency-free, signal-validated resampling; random pitch and live Wwise DSP remain outside this correction.
- Removed Shuriken's explicitly scheduled extra burst tails/restart and invalid generated-delay branch from LE1 per-bullet playback. Retained complete initial voice layers and one tail. The other 35 model sounds, including Black Widow, are byte-identical to 1.1.0.
- Verified the 1.1.0 user log (10 route selections, 9 restores, no explicit route failures; no Indra route in this session). The installed sound/routing PCCs match 1.1.0. User reports substantial improvement with remaining timbre/aftersound concerns.
- Both new pairs passed one ISACT batch and conversion/headroom checks. Only two wave exports differ; unchanged routing/merge reapplied to a local copy of the current target with zero export changes/additions. Exact verified-current preflight, references and native archive import pass. Not installed or approved by listening. See docs/FOCUSED_AUDIO_REVIEW.md.

### Full Player 1.1.0 — private test candidate, 2026-11-07

- Corrected source silence durations that the reconstruction tool had replaced with one second; rebuilt all player sources. Adapted Argus/Tempest/Shuriken/EGM Gladius repeats to one source iteration per LE1 bullet without cropping sample tails.
- Restored the Typhoon dry shot from its actual start event, alongside its fire tail. Added HMWA/Gladius using the player event in the user-supplied EGM source (bank identical to Argus).
- Adjusted per-model levels against original LE1 category references with sample headroom and compressed-output clipping checks. Compiled all 37 pairs in one batch with zero errors/warnings.
- Added explicit owned RouteItem updating so the Gladius route also reaches prior-player installations. All three native fixture paths, exact boundaries, properties/references, actual-target preflight and eight-file archive import pass. Packaged privately; not installed or approved by in-game listening. See docs/AUDIO_FIDELITY_AUDIT.md.

### Full Player 1.0.0 — local build

Known issues from user test (2026-11-07): Diamond Back silence; incorrect/delayed aftersounds on Breaker, Python, Tornado, Cobra and Razer; low overall level. Expanded auditory fidelity is not accepted. Superseded by the private 1.1.0 correction candidate above; renewed listening approval remains pending.

- Implemented automatic player-only firing audio for 36 AWM Full models across all four categories, including special-ammo muzzle variants. Preserved all 64 installed appearance variants; custom Gladius retains existing audio. NPCs remain excluded.
- Added restartable source extraction/rendering and one-shot ISACT batch compilation, 36-case decode/embedded-payload checks, complete metadata property audits, and current-target preflight.
- Added isolated runtime state with three hooks and safe upgrade from the old console-gated experiment. Clean/upgrade native fixtures and archive import pass. Expanded in-game validation remains pending.

- User confirmed the first audible 0.4.0-r1 Avenger/Mattock proof in LE1. Installed files match the build; 43 logged native firing observations retain private/current selection, with valid restoration and disable evidence. Broader audio/NPC/ammo validation remains pending.

- Built private Audio Proof 0.4.0-r1 for generic Avenger/Crossfire-Mattock audio: separate embedded ISACT pairs, two isolated cue chains and two metadata cue changes. Includes prior routing diagnostics unchanged. Native fixture/allowlist/reference/archive checks pass; not installed or tested audibly. See docs/AUDIO_PROOF.md.

- Created six isolated ISACT project/content/sample pairs, compiled Ogg Vorbis at quality 1 and verified exact decoded duration/rate/channels. Runtime identity allocation and LE1 integration remain pending.
- Fixed compilation launcher selection from SAC-only to all matching bank/project files; retained prior failed attempts.

- Prepared a Portuguese manual ISACT conversion kit with six organized WAV jobs, exact bank/event paths, offline tutorial, compilation launchers and local return staging. Two default cases are prioritized for the initial model pair; automatic checks remain structural only.
- Verified installed ISACT and sample-bank Ogg compilation. Use integer BankBuilder quality `-q1`: this installed version reported zero quality for fractional 0.8/0,8 arguments. No restored-audio mod package is built yet.

- Added validated PCM16 ISACT authoring inputs for all six source-reference cases, preserving channels/rate/duration with bounded quantization error, plus a two-bank authoring plan and tool provenance. Banks and restored in-game audio are not yet built.

- Added a read-only package/native persistence auditor, reconstruction-path checks, and hash-verified local save snapshots for the disposable save/restart gate. No save/load runtime claim or new diagnostic installation.
- Added reproducible local LE3 source-event preparation: initialization-bus context, 19 decoded media, six switch-case float reference renders with original recipe delays/gains, and finite-sample/peak/RMS/duration reports. No ISACT or in-game audio replacement is included.

- Built Live Item Route Check 0.3.0: explicitly enabled player-item routing for the supported manufacturer/model pair, per-item original-appearance restoration, equip/unequip and first-shot reconciliation, and observation of native cache/effect/cue selection. Default disabled; no audio replacement. Runtime live routing/restoration remains pending.
- Added four-function/appearance/metadata/selector installation preflight, a five-file native archive, and reproducible local fixture validation with an exact four-hook/controller export allowlist.
- Built Item Route Check 0.2.1 against the user's complete merged appearance, preserving its extra 16th variant in both private branches. Added complete appearance preflight, bounded runtime variant logging, and checks for retained labels/materials/animations/physics. Native scratch assignment/restoration passed on 2026-11-06.
- Built Item Route Check 0.2.0, a separately installable personal diagnostic with one console command, two scratch item objects, a 27-export metadata DLC, and explicit pointer restoration. It retains original sounds and does not add items to inventory. Its first runtime execution stopped at the baseline guard before assignment.
- Added a Full 2.4 table/stock cheat-selector preflight. The isolated cheat subclass preserves original function payloads; local merge, reference, source-integrity, and native archive checks pass.

- Added a local-only two-model appearance/VFX partition fixture and routing table, with original-data comparisons and saved-package reference validation. It retains original audio and is not an installable mod.

- Added a Full-only weapon/model/source-event mapping with explicit provisional and unresolved identities.
- Added routing probe 0.1.0: player-only diagnostic logging in two existing weapon events, preserving original playback and gameplay statements. No audio replacement.
- Added a function-baseline preflight, reproducible build/fixture validation, and native Mod Manager archive checks.
- Added local source-bank extraction reports and compatibility, installation/removal, build, and validation documentation.
