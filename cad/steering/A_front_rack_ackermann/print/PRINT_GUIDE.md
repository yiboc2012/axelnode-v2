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
| **T1** `T1_channel_slice` + `T1_rack_end` + `T1_rack_slice` | The channel slice is one of the housing's closed end tunnels. Push the rack end (round pivot end first) through it, then the rack slice. Both should slide freely, with no rocking. | Tight: raise `RACK_CLR` (0.5 mm). Tight only top to bottom: raise `BRIDGE_SAG` (0.3 mm, room for the tunnel roof to droop). Catching at the bottom edges: raise `FOOT_RELIEF` (0.6 mm). Sloppy: lower `RACK_CLR`. |
| **T2** `T2_gear_mesh_jig` + the real `pinion` + `T1_rack_slice` | Put an M3 bolt up through the jig as an axle, drop the pinion on it, and set the rack slice in the slot. The pinion should turn the rack smoothly, with a little play but no binding at any point. | Binds: raise `GEAR["backlash"]` (0.25). Too loose: lower it. |
| **T3** `T3_horn_pocket` | Your servo's arm horn drops into the pocket snugly and can't rotate in it. The arm slot runs out through the side of the hub, so a long arm just overhangs. | Change `HORN` (`hub_d`, `arm_w`, `t`). `arm_w` is 14.5 mm, for your 13.9 mm aluminium horn. |
| **T4** `T4_fork_plate_template` | Take out a front wheel's axle bolt and the lock's pivot bolt (one at a time, so the wheel and pedal stay put), hold the template flat against the outside of the fork's outer side, and push both bolts back through it. Both holes should line up with no forcing, and the notch should sit at the top of the fork. Do both front forks. | Holes don't line up: measure where the two bolts are and change `FORK_PLATE` (`pivot_fwd`, `pivot_drop`, `axle_d`, `pivot_d`) at the top of `build_steering.py`. |
| **T5** `T5_tube_saddle_slice` + `T5_tube_cap_slice` | Clamp the pair around the cart's front base tube with two M4 bolts. The square pockets fit the 16.6 × 31.3 mm tube standing tall: a slight side play front to back, and about a 1 mm gap between the halves before you tighten, so the bolts squeeze the tube top and bottom. | Tube size: `front_rail_w` / `front_rail_h` in `../build_kart_model.py`. Halves touch before they grip: raise `CLAMP_GAP` (1.0 mm). Too loose front to back: lower `CLR`. |
| **T6** `T6_servo_footprint` | Set the servo face-down on it. The body should drop between the fences and sit flat on the rim of the deck, with the output spline centred in the round hole. A 2 mm recess under the middle of the servo's face clears the round nub. | Body: change `SERVO` (`body_w`, `body_l`, `shaft_from_end`). Still rocking on a bump: deepen or widen the recess with `NUB_RELIEF` (3.5 mm rim, 2.0 mm deep). |

The real pinion doubles as part of T2, so it isn't wasted.

## 2. Main parts

PETG is the better choice outdoors (heat, UV, impact). PLA+ is fine for indoor testing. Use 0.2 mm layers.
The solid volume is the plastic each part would use at 100% fill. At the settings below, real use is roughly 60–75% of that.

| Part | Qty | Size (mm) | Solid vol. | Orientation | Settings |
|---|---|---|---|---|---|
| `rack_housing` | 1 | 103 × 112 × 49 | 122 cm³ | As installed: channel floor down, tube cradles up. The tunnel roofs are bridges, so no supports inside the channel | 5 walls, 40% gyroid. Supports only if your slicer flags the nut slots |
| `servo_mount` | 1 | 80 × 112 × 52 | 40 cm³ | Deck down, fences and posts up | 4 walls, 30% |
| `rack` | 1 | 198 × 15 × 14 | 29 cm³ | Flat; the teeth form in every layer | 6 walls, 60%+ |
| `pinion` | 1 | 56 × 56 × 23 | 40 cm³ | Teeth down, horn pocket up | 6 walls, 60%+ |
| `steering_arm_L`, `_R` | 1 each | 132 × 124 × 19 | 44 cm³ each | On its side, the face away from the fork on the bed. No supports | 6 walls, 60%+ |
| `rail_clamp_cap_1`, `_2` | 1 each | 39 × 18 × 19 | 8 cm³ each | Upside down, cradle up. No supports | 5 walls, 40% |
| `servo_strap` | 1 | 61 × 14 × 6 | 5 cm³ | Flat | 4 walls, 40% |
| `tie_rod_end_*` | 4 | 34 × 16 × 8 | 3 cm³ each | Flat, nut slot up. No supports | 5 walls, 60% |

The total solid volume is about 350 cm³, roughly 300–350 g of PETG at these settings.

- **Load-bearing parts:** your servo is a DS51150-12V (150 kg·cm). At stall it pushes the rack with about 570 N, which is near what printed PETG teeth can take. Use the walls and infill below, set soft end points so the servo never stalls against a stop, and if you can, limit its current or run it below 12 V.
- **Arm pivot hole:** the M5 hole at each arm's tip runs sideways in this orientation, so it prints as a small bridge. If it comes out undersized, run a 5.3 mm drill through it.

## 3. Hardware for A

- 2× M5 threaded rod, 171 mm (tie rods: cut a little long and set toe by screwing the ends in or out)
- 8× M5 nuts: 4 captive in the tie rod ends, 4 as jam nuts
- 2× M5×30 (arm tips) + 2× M5×25 (rack ends) pivot bolts, nylock nuts and washers
- 2× axle bolts and 2× lock pivot bolts, each about 11 mm longer than the caster's own, with nylock nuts and washers (they hold the arm plates; take the sizes from your casters)
- 4× M4×35 bolts and nuts (two clamps around the front tube; the nuts sit in side slots in the housing)
- 8× M4×16 screws into the housing pads (tap the 3.4 mm holes, or use M4 heat-set inserts)
- 2× M4 screws or bolts and nuts for the servo strap (or heat-set inserts in the posts)
- 1× M3 (or M4, to suit your servo) screw about 30 mm: up through the pinion and horn into the spline
- 1× M3 bolt for the T2 test jig axle

## 4. Assembly order

1. Check each fork with T4 first. Then fit the arms: L on the left side of the cart (seen from behind), R on the right, each on the outside of its fork's outer side. One bolt at a time, swap the axle bolt and the lock's pivot bolt for the longer ones through the arm plate. Tighten the axle bolt firmly. Leave the pivot bolt just snug, so the lock pedal still moves.
2. Check the wheel still spins and the lock still engages and releases.
3. Clamp `rack_housing` to the front base tube with the two caps. Slide the rack in through one end tunnel, teeth toward the cart.
4. Screw `servo_mount` onto the housing pads. Set the servo face-down on the deck, body pointing forward, and strap it.
5. Centre the servo (1500 µs), centre the rack, and point both wheels straight. Fit the horn on the spline pointing back toward the cart, press the pinion on over it, and secure it with the long centre screw from below.
6. Build the tie rods to length, fit them, set toe, and lock the jam nuts.
7. Before driving, sweep the servo slowly to each side. Check nothing binds, and set your end points in software so the wheels stop at about 30°.
