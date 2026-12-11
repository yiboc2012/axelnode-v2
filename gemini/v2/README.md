# Cart DS51150-12V Pitman + Metal Tube Steering Kit — v2

Cleaned-up version of the kit in `../` (v1).

![Print parts](print_preview.png)
![On the cart](preview_on_cart.png)

## What changed from v1
- **Print orientation fixed.** v1 exported parts without their print rotation (T4 template stood on a 3 mm edge, fork arms stood 138 mm tall). Every part now lies flat in its print pose.
- **Smoother shapes.** Fork arms and Pitman arm are rounded convex-hull plates with lightening windows instead of overlapping boxes. Rounded corners on the mount body, clamp caps and clevis ends.
- **Single flat base** on `servo_rail_mount_body` (v1 had a 2 mm step under the servo tower).
- **Clevis ends print standing** on the eye end, tube socket facing up (no bridged slot).
- Removed stale `fork_steering_arm_L/R` from the old inboard design.
- Added `cart_ds51150_pitman_kit.3mf` (all 11 parts, 4× clevis) — open in Bambu Studio and press **Arrange (A)**; it needs 2 plates because the fork arms are 139 × 139 mm.

## Parts (`print_stl/`, all watertight)

| File | Qty | Print size (mm) | Solid vol. |
|---|---|---|---|
| `T4_outboard_bolt_template.stl` *(print first)* | 1 | 111.1 × 90.6 × 3.0 | 9.7 cm³ |
| `servo_rail_mount_body.stl` | 1 | 73.0 × 121.5 × 54.0 | 150.0 cm³ |
| `rail_clamp_cap_L.stl` / `_R.stl` | 1 each | 38.0 × 22.0 × 21.5 | 11.3 cm³ each |
| `pitman_arm_ds51150.stl` | 1 | 68.0 × 74.0 × 11.0 | 31.4 cm³ |
| `outboard_fork_arm_L.stl` / `_R.stl` | 1 each | 139.1 × 139.0 × 37.0 | 47.2 cm³ each |
| `tie_rod_clevis_end.stl` | 4 | 18.0 × 20.0 × 43.5 | 8.7 cm³ each |

Fit dimensions, metal tube cut list (2× 8 mm OD × 6 mm ID tube @ 196 mm, M5 rod @ 212 mm) and hardware are unchanged from v1 — see `../README.md`.

> The M5 eye hole in each fork-arm tab prints horizontally; run a 5.3 mm drill through it if it comes out tight.

## Regenerate
```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_kit.py
python3 make_3mf.py
```
