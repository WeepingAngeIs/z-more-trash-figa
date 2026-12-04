# Anya's Sugarcloud

A cute, editable **Figura avatar** made from Anya's supplied Jackalope base: soft pink hair, powder-blue bows, floppy ears, little fairy wings, and big blue-and-pink eyes with a gentle smile.

![Sugarcloud — actual model, front, three-quarter and back](previews/Sugarcloud_preview_sheet.png)

## Download and use

1. Download [Anya_Sugarcloud_v1.zip](downloads/Anya_Sugarcloud_v1.zip).
2. Extract the **Anya_Sugarcloud** folder into your existing Minecraft instance's `figura/avatars` folder (normally `.minecraft/figura/avatars`).
3. Open Figura's avatar menu and select **Anya • Sugarcloud**.

The ZIP contains the avatar folder directly. Keep `avatar.json`, `scripts`, `lib`, `models`, and the PNG textures together.

## The design

- Large rounded eyes: powder blue on the viewer's left, pastel pink on the right, with soft plum outlines and bright catchlights.
- A gently shaped chin, pink cheek blush, and a tiny smile.
- Pink floppy ears, the base's long braid and layered dress, a powder-blue waist bow, and heart/star hair clips.
- Matching updated head geometry for the portrait and skull views, plus the base's first-person arms.
- The base's antlers and head wings are hidden by default. The little back wings have their own control.

## Controls

The Figura action wheel has **Sit**, **Sleepy**, **Happy eyes**, **Little wings**, **Idle motion**, and **Reset to default**. The eyes also blink automatically. Walking or changing movement pose exits the cosmetic sit.

[See the happy face](previews/Sugarcloud_happy.png) · [See the rendered blink preview](previews/Sugarcloud_blink.gif)

## Editable source

Open [model.bbmodel](avatar/Anya_Sugarcloud/models/model.bbmodel) in Blockbench for the complete avatar, retained rig, and animation tracks. [things.bbmodel](avatar/Anya_Sugarcloud/models/things.bbmodel) contains the special head views and first-person arms. Both use a legacy-compatible inline group structure, with the original BB5 animation axes converted to match.

The new face is under `whole → body → head → hed → cute_face`. Its `open_eyes` and `closed_eyes` groups are driven by the single [avatar controller](avatar/Anya_Sugarcloud/scripts/avatar.lua). Existing body, hair, ear, and limb paths are preserved for the supplied animation libraries.

The `.glb` and `.blend` in `previews` are **static preview exports** of the actual visible geometry. The Blockbench files and Lua scripts are the editable Figura source.

## What has been checked

The model references, face winding, texture consistency, Lua syntax, expression state logic, and first-person visibility logic were checked. The actual model was rendered and inspected from the front, three-quarter, and back, including the face and happy-eye expression. See [verification notes](docs/VERIFICATION.md).

**A Minecraft/Figura in-game check is still pending.** The preview renders and mocked Lua checks do not establish native runtime compatibility.

Original base and library contributors are retained in [CREDITS.md](CREDITS.md).
