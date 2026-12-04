# Sugarcloud v1 build notes

## Source

The input was Anya's supplied version-4 Jackalope avatar. Input ZIP SHA-256:

`e7a07913c197bb82c828ed7fc9772c55665b84aabc17683298d37c402e83492a`

The main Blockbench model's embedded PNG payloads were selected as the canonical base artwork. The original external PNGs and the older special-head model contained different texture versions. Both output models now embed the same canonical textures, and each embedded payload matches its adjacent PNG file.

## Geometry and appearance

The original main rig, body, dress, braid, ears, arms, legs, and animation group UUIDs are retained. The original narrow eye geometry is hidden. A new `cute_face` subtree supplies rounded eyes, large irises and pupils, two catchlights per eye, independent closed-eye arcs, cheek blush, subtle brows, and a small smile.

The original head cube is replaced at the same UUID by a chamfered head mesh. Bang tips are raised to clear the eyes. A pink hairline fills the crown, and a separate 64×64 color atlas supplies the newly authored mesh faces. Waist-bow faces use powder-blue shades; heart and star details are added as geometry.

Portrait and Skull are regenerated from the exact revised head, with a -21-unit Y translation and the original special-view root pivots. First-person arms are retained from the base, with the consistent texture set.

## File format and runtime

The supplied main model used Blockbench 5's separate group table. The revision uses a hydrated inline group tree labeled 4.10. Animation rotation X/Y and position X values, including Bezier value handles, are negated to preserve the BB5 runtime semantics under legacy parsing. Bezier time handles, scale, and geometry rotations are unchanged.

The only entry point is `scripts/avatar.lua`, selected explicitly by `avatar.json`'s `autoScripts`. Five base libraries remain bundled. The older type-color, invisibility, particle, and head-wing controllers are omitted from the installed revision to keep this avatar's controls focused on its new appearance.

No source script sends chat messages, executes Minecraft commands, or makes network requests. Toggle state is synchronized through Figura pings. Automatic blinking is local cosmetic timing; the happy and sleepy states synchronize.

## Reference implementation sources

- [Figura's Blockbench setup guide](https://docs.figuramc.org/start_here/BlockBench)
- [Figura's BB5 animation conversion](https://github.com/FiguraMC/Figura/blob/1.20/common/src/main/java/org/figuramc/figura/parsers/BlockbenchCommonTypes.java)
- [Figura 0.1.5 metadata parser](https://github.com/FiguraMC/Figura/blob/0.1.5/common/src/main/java/org/figuramc/figura/parsers/AvatarMetadataParser.java)
- [Figura 0.1.5 script-path normalization](https://github.com/FiguraMC/Figura/blob/0.1.5/common/src/main/java/org/figuramc/figura/utils/PathUtils.java)
