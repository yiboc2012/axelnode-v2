# Printing steering candidate A

`parts/` holds every printed part, already turned to its printing orientation and sitting at the
origin, so it can go straight into the slicer. `tests/` holds six small coupons. Print those
first: each one checks a fit that the big parts depend on, for about a tenth of the plastic.

Everything fits a 220 × 220 mm bed. The longest part is the 198 mm rack.

## 1. Test prints first

`test_fit_guide.png` shows where each test piece goes on the cart or against the other parts.

Print these in the same filament and settings you'll use for the real parts. Each fix is a
number at the top of `build_steering.py` (or `../build_kart_model.py` for the cart's tube size).
After changing one, re-run `build_steering.py`, then `make_print_pack.py`.

| Test | What to check | If it's off |
|---|---|---|
| **T1** `T1_channel_slice` + `T1_rack_slice` | The rack slice slides through the channel freely, with no rocking. | Tight: raise `RACK_CLR` (now 0.5 mm; 0.3 was too tight). Sloppy: lower it. If it's still tight, check the first layers for elephant's foot. |
| **T2** `T2_gear_mesh_jig` + the real `pinion` + `T1_rack_slice` | Put an M3 bolt up through the jig as an axle, drop the pinion on it, and set the rack slice in the slot. The pinion should turn the rack smoothly, with a little play but no binding at any point. | Binds: raise `GEAR["backlash"]` (0.25). Too loose: lower it. |
| **T3** `T3_horn_pocket` | Your servo's arm horn drops into the pocket snugly and can't rotate in it. | Change `HORN` (`hub_d`, `arm_w`, `t`). |
| **T4** `T4_fork_block_gauge` | With the fork on the cart, slide the gauge into the fork from its open front end (the side away from the wheel's axle), flat against the underside of the top plate. The wheel sits under that end, so it can't go in from below. It should be a snug slide between the two fork sides. Its two holes show where the bolt holes will be drilled. | Tight or loose: change `CHEEK_GAP` (fork outer width `fork_outer_y` and sheet thickness `fork_t` in the cart model). |
| **T5** `T5_tube_saddle_slice` + `T5_tube_cap_slice` | Clamp the pair around the cart's front base tube with two M4 bolts. The square pockets fit the 16.6 × 31.3 mm tube standing tall: a slight side play front to back, and about a 1 mm gap between the halves before you tighten, so the bolts squeeze the tube top and bottom. | Tube size: `front_rail_w` / `front_rail_h` in `../build_kart_model.py`. Halves touch before they grip: raise `CLAMP_GAP` (1.0 mm). Too loose front to back: lower `CLR`. |
| **T6** `T6_servo_footprint` | Set the servo face-down on it. The body should drop between the fences, with the output spline centred in the round hole. | Change `SERVO` (`body_w`, `body_l`, `shaft_from_end`). |

The real pinion doubles as part of T2, so it isn't wasted.

## 2. Main parts

PETG is the better choice outdoors (heat, UV, impact). PLA+ is fine for indoor testing. Use 0.2 mm layers.
The solid volume is the plastic each part would use at 100% fill. At the settings below, real use is roughly 60–75% of that.

| Part | Qty | Size (mm) | Solid vol. | Orientation | Settings |
|---|---|---|---|---|---|
| `rack_housing` | 1 | 101 × 112 × 49 | 124 cm³ | As installed: channel floor down, tube cradles up | 5 walls, 40% gyroid. Supports only if your slicer flags the nut slots |
| `servo_mount` | 1 | 77 × 112 × 52 | 41 cm³ | Deck down, fences and posts up | 4 walls, 30% |
| `rack` | 1 | 198 × 18 × 14 | 29 cm³ | Flat; the teeth form in every layer | 6 walls, 60%+ |
| `pinion` | 1 | 56 × 56 × 23 | 40 cm³ | Teeth down, horn pocket up | 6 walls, 60%+ |
| `steering_arm_L`, `_R` | 1 each | 68 × 80 × 19 | 29 cm³ each | Block down. **Supports from the build plate** under the arm beam and tip (5.5 mm step) | 6 walls, 60%+ |
| `rail_clamp_cap_1`, `_2` | 1 each | 39 × 18 × 19 | 8 cm³ each | Upside down, cradle up. No supports | 5 walls, 40% |
| `servo_strap` | 1 | 61 × 14 × 6 | 5 cm³ | Flat | 4 walls, 40% |
| `tie_rod_end_*` | 4 | 34 × 16 × 8 | 3 cm³ each | Flat, nut slot up. No supports | 5 walls, 60% |
| `fork_drill_jig` | 1 | 34 × 81 × 18 | 28 cm³ | Upside down, all faces flat. No supports | 4 walls, 30% |

The total solid volume is about 353 cm³, roughly 300–350 g of PETG at these settings.

- **Load-bearing parts:** the rack, pinion and steering arms carry the full servo force (about 230 N at stall), so don't skimp on their walls and infill.
- **Arm bolt holes:** the 4.4 mm holes in the arm block run sideways, so they print as small bridges. If one comes out undersized, run a 4.5 mm drill through it.

## 3. Hardware for A

- 2× M5 threaded rod, 171 mm (tie rods: cut a little long and set toe by screwing the ends in or out)
- 8× M5 nuts: 4 captive in the tie rod ends, 4 as jam nuts
- 2× M5×30 (arm tips) + 2× M5×25 (rack ends) pivot bolts, nylock nuts and washers
- 4× M4×80 bolts, nylock nuts and washers (arm blocks through the fork sides)
- 4× M4×35 bolts and nuts (two clamps around the front tube; the nuts sit in side slots in the housing)
- 8× M4×16 screws into the housing pads (tap the 3.4 mm holes, or use M4 heat-set inserts)
- 2× M4 screws or bolts and nuts for the servo strap (or heat-set inserts in the posts)
- 1× M3 (or M4, to suit your servo) screw about 30 mm: up through the pinion and horn into the spline
- 1× M3 bolt for the T2 test jig axle

## 4. Assembly order

1. Drill both front forks with `fork_drill_jig`: slide it on from the open end and push it up against the top plate. The holes go on the side of the stem away from the axle.
2. Bolt a steering arm into each fork with the M4×80 bolts. L goes on the left side of the cart, seen from behind.
3. Clamp `rack_housing` to the front base tube with the two caps. Slide the rack in, teeth toward the cart.
4. Screw `servo_mount` onto the housing pads. Set the servo face-down on the deck, body pointing forward, and strap it.
5. Centre the servo (1500 µs), centre the rack, and point both wheels straight. Fit the horn on the spline pointing back toward the cart, press the pinion on over it, and secure it with the long centre screw from below.
6. Build the tie rods to length, fit them, set toe, and lock the jam nuts.
7. Before driving, sweep the servo slowly to each side. Check nothing binds, and set your end points in software so the wheels stop at about 30°.
