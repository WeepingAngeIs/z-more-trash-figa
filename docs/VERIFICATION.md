# Sugarcloud v1 verification

## Scope

These are offline checks of the delivered avatar assets and controller, plus renders made directly from the model geometry. **Minecraft and Figura were not launched.** Actual in-game loading, trust limits, multiplayer visibility, and movement appearance remain to be checked in the user's Figura installation.

## Asset checks — passed

The [machine-readable report](evidence/model_verification.json) records the exact model hashes and checks.

| Check | Result |
|---|---|
| Main model graph | 237 elements, 76 groups; every element and animation reference resolves |
| Special-view model graph | 321 elements, 122 groups; every element reference resolves |
| Embedded and adjacent textures | All 16 embedded instances match their PNG files byte-for-byte |
| New front-facing meshes | 41 meshes / 501 faces have correct outward winding |
| Crown hairline triangulation | Valid 11-vertex, 9-triangle manifold disk |
| Retained animations | 26 animations; 744 numeric component comparisons preserve BB5 semantics exactly at Figura float32 precision |
| Special head views | Portrait and Skull each match all 156 revised head elements, translated −21 Y; original root pivots preserved |
| Script entry point | `autoScripts` names the existing `scripts/avatar.lua` |

The source-model comparison used the supplied original main and special-view files. Their hashes are recorded in the report. It checked geometry independence, Bezier value conversion, unchanged timing, and animation flags; it did not claim visual playback in Minecraft.

## Controller checks — passed

All six Lua files parsed with the system Lua 5.4 library. [Controller results](evidence/controller_check.txt) cover the exact delivered group hierarchy under host and viewer scenarios: initial state, two-tick blink, happy/sleepy state, matching special-head expressions, wing/idle toggles, reset, movement ending a sit, periodic state synchronization, and first-person arm restoration.

These use **mocked Figura APIs and library controllers**. They test state logic and model-path use; they do not execute the bundled physics/animation libraries in Figura or simulate a real multiplayer connection.

## Visual inspection

The previews were rendered in Blender from the Blockbench mesh, actual embedded textures, group rotations, and saved visibility. They show the neutral front, three-quarter, back, and face, plus the actual closed-eye group. The eye highlights, blush, smile, clips, bow, braid and ear silhouette were inspected for visibility and consistency.

The preview `.blend` and `.glb` are static exports. They do not carry Figura's runtime rig or Lua behavior; the editable runtime source is in `avatar/Anya_Sugarcloud`.

## Repeating the checks

From the repository root:

```sh
python tools/verify_bbmodel.py avatar/Anya_Sugarcloud
python tools/verify_runtime.py
```

The asset check needs Python's standard library. The controller check additionally uses an already installed `liblua5.4`. Optional `--source-model` and `--source-things` arguments repeat the original-base parity comparisons when those supplied originals are available.

For actual-model renders, use Blender 4.3 or newer:

```sh
blender -b -t 6 --python tools/render_bbmodel.py -- \
  avatar/Anya_Sugarcloud/models/model.bbmodel rendered \
  --size 1200 --samples 64 --views front,three_quarter,back,face
```
