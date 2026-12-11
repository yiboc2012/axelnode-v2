# Cart DS51150-12V Pitman + Metal Tube Steering Kit

Direct-drive Pitman-arm + 8 mm metal tie-rod tube steering kit for the folding wagon cart, using **no-drill outboard fork side plates** so the factory wheel locks keep working.

![Steering Preview](preview_steered.png)

- **Steering Animation Video:** `cart_ds51150_steering.mp4` (1280×720, 30 fps)

## Key Fit Details
- **Front base cross tube:** Rectangular `16.6 × 31.3 mm` standing tall (`+0.35 mm` side clearance, `1.0 mm` vertical clamp gap).
- **Servo:** DSServo `DS51150-12V` (`65 × 30 × 48 mm`, 165 kg·cm @ 12 V), `75 × 17 mm` M4 mounting ear holes, `2 mm` bottom face-nub recess, and an open-ended `14.5 mm` horn slot in the Pitman arm.
- **No-drill outboard fork plates:** Mount on the outboard face of each front caster fork with a `2 mm` standoff (clears lock pedal arms), held by longer replacements for the existing M8 wheel axle bolt and M6 lock pivot bolt.
- **Link plane:** Flat at `Z = 211.0 mm` (cleanly above the tyres and lock pedals).

## Print-Ready STLs (`print_stl/` — All Watertight, Fits 220×220 Bed)

| File | Qty | Size (mm) | Solid Volume | Notes |
|---|---|---|---|---|
| `T4_outboard_bolt_template.stl` | 1 | `111.1 × 3.0 × 90.6` | 8.5 cm³ | **Print first** (~10 min) to check M8 axle & M6 lock-pivot spacing on the real fork |
| `servo_rail_mount_body.stl` | 1 | `73.0 × 121.5 × 54.0` | 147.8 cm³ | PETG, 5 walls, 40% gyroid |
| `rail_clamp_cap_L.stl` | 1 | `38.0 × 22.0 × 21.5` | 11.6 cm³ | Prints upside-down, no supports |
| `rail_clamp_cap_R.stl` | 1 | `38.0 × 22.0 × 21.5` | 11.6 cm³ | Prints upside-down, no supports |
| `pitman_arm_ds51150.stl` | 1 | `63.5 × 73.0 × 11.0` | 22.5 cm³ | PETG, 6 walls, 60%+ infill |
| `outboard_fork_arm_L.stl` | 1 | `139.1 × 39.9 × 138.0` | 46.2 cm³ | PETG, 6 walls, 60%+ infill |
| `outboard_fork_arm_R.stl` | 1 | `139.1 × 39.9 × 138.0` | 46.2 cm³ | PETG, 6 walls, 60%+ infill |
| `tie_rod_clevis_end.stl` | **4** | `17.0 × 36.5 × 20.0` | 5.3 cm³ ea | PETG, 5 walls, 60%+ infill |

## Metal Tube & Hardware Cut List
- **2× Metal Tie-Rod Tubes:** `8 mm OD × 6 mm ID` aluminum or steel round tube, cut to **`196.0 mm`** each (sockets 14 mm into each clevis end).
- **2× Inner Threaded Cores:** `M5` threaded rod cut to **`212.0 mm`** each + 4× M5 jam nuts + 4× M5 nylock nuts.
- **4× Pivot Bolts:** `M5 × 25` bolts + nylock nuts + washers (2× at Pitman arm, 2× at fork arms).
- **Rail Clamp & Servo Hardware:** 4× `M4 × 45` bolts + nuts (rail clamps), 4× `M4 × 20` bolts + nuts (DS51150-12V ears), 2× `M3 × 16` screws (servo horn to Pitman arm).
- **Caster Bolt Swaps:** 2× `M8` wheel axle bolts (+10 mm longer than stock) + 2× `M6` lock-pivot bolts (+10 mm longer than stock).

## Regenerating STLs
If `T4_outboard_bolt_template.stl` shows the real axle or lock-pivot bolt is shifted, adjust `AXLE_X`/`AXLE_Z` or `LOCK_X`/`LOCK_Z` at the top of `build_kit.py` and re-run with Blender:
```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_kit.py
```
