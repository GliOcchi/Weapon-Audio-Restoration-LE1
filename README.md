# LE1 Weapon Audio Restoration

Version 2.1 supports Hahne-Kedar Weapons Repainted 1.0 with AWM Full 2.4. Apply WAR after Repainted and the other weapon mods. When SWL 4.3.1 is installed with its Advanced Weapon Models Patch, WAR automatically combines the Repainted appearance tables with SWL's invisible weapon variant. Repainted lists Black Market License as a requirement.

Independent development project for authentic model-specific weapon audio with **Advanced Weapon Models 2.4 Full**. Lite is excluded.

Current user-test status: Full Player 1.0.0-r1 has multiple reported audio regressions and is pending a full source/event/fidelity audit. Diamond Back is silent; several other models have incorrect delayed sounds and levels are low. See docs/PLAYER_FULL.md and work/player-full-feedback-20261107/feedback.json. Offline checks are not proof of correct audible results.

Current player milestone: Full player build 1.0.0-r1 is implemented, built and validated offline: 36 model-specific LE3 firing sounds (10 assault, 9 pistol/SMG, 9 shotgun, 8 sniper), automatic player-only routing, all 64 current appearance variants preserved and all private ammo muzzle templates mapped. The custom EGM Gladius retains existing audio because no original LE2/LE3 counterpart is identified; NPCs/squad remain excluded. One successful ISACT batch compiled all 36 pairs with zero errors/warnings; all decoded frames/rates/channels and embedded Ogg payloads pass. Native clean and 0.4-upgrade fixtures, exact script/property boundaries, references, actual-target preflight and archive import pass. Artifact: `work/player-full-delivery/WeaponAudioRestoration-AWM-Full-Player-1.0.0-r1-PRIVATE.7z` (5,024,608 bytes, SHA-256 483641518496BF2FF0DDA0625069AF3FED91DBF98214826C046E286ABCE60C44). Not installed by the agent; first expanded runtime gate is pending. The two-model 0.4.0-r1 remains user-confirmed and hash-preserved. See `docs/PLAYER_FULL.md`.

Existing delivery: Live Item Route Check 0.3.0 is verified for player firing/switching, disable/restoration, NPC handoff-state selection, and the observed Avenger restart/load cycle. NPC firing, broader persistence cases and restored audio remain untested. A standalone sample-bank compilation has been verified, and six isolated content/sample pairs are built; no installed audio proof exists. Existing diagnostic archives are preserved.

- [Current project snapshot](PROJECT_CONTEXT.md)
- [Full weapon/model/audio-source mapping](docs/WEAPON_MAPPING.md)
- [Audio implementation research](docs/AUDIO_WORKFLOW.md)
- [Probe installation, short test, and removal](docs/ROUTING_PROBE.md)
- [Performed checks and validation limits](docs/PROBE_VALIDATION.md)
- [Compatibility and rights](docs/COMPATIBILITY.md)
- [Reproducible local builds](docs/BUILD.md)
- [Current one-command item route check](src/item-route-check/README.md)
- [Current live item route test and disable/removal](src/live-route/README.md)
- [Persistence audit and protected save/restart gate](docs/PERSISTENCE_AUDIT.md)
- [Two-model partition prototype](docs/PARTITION_PROTOTYPE.md)

Next: first expanded runtime check for 1.0.0-r1 (four categories and one special-ammo case), with automatic activation. NPC work remains deferred. See docs/PLAYER_FULL.md; prior 0.4.0-r1 remains the audible baseline.


## Copyright

Copyright © 2026 GliOcchi. All rights reserved.

Except as permitted by applicable law or GitHub's Terms of Service, obtain
prior written permission from GliOcchi before publishing or redistributing
this project's original source code, modified forks, rebuilds, or binaries.

Third-party components remain subject to their respective licenses.
