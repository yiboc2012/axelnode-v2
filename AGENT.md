# Notes for agents working on this project

Shared context for anyone (human or agent) working on the cart. Keep it current: if you
measure something, change the design, or learn that a fit doesn't work, update this file.

Last updated: 2026-12-10.

## What the project is

A folding wagon cart (canvas tub on a steel scissor frame, four wheels) being turned into a
servo-steered vehicle. The two front wheels are swivel casters. A servo drives a
rack and pinion that steers them. The two rear wheels are fixed. This repo (`axelnode-v2`) holds the Flutter app
and the Raspberry Pi code (`rpi/`). The CAD lives alongside it.

## Where the CAD lives

- **`cad/` in this repo:** synced from the working copy on 2026-12-10 and current as of then.
  - `build_kart_model.py`: parametric model of the cart. All dimensions are in its `DIMS` table, each tagged with how it was obtained.
  - `steering/build_steering.py`: steering designs, fit checks, STL export.
  - `steering/make_print_pack.py`: print-ready parts and test coupons for design A.
- **Working copy:** `kevin_cart/cad/` on the owner's Mac, next to this repo. It's where changes
  are made first and then synced here. If the two differ, ask which is newer.
- **Clean model:** `kart_model_clean.FCStd` / `.step` at this repo's root, built by `build_kart_model.py`.
- **Original scans:** `kart_model.FCStd` is only in the owner's project folder, not in this repo. Never modify it.
  The scripts run without it; they just skip embedding the scan reference meshes.
- **Paths:** the scripts find their files relative to their own location, so they run from any
  checkout. They write their outputs (STLs, `fit_report.json`, the clean model) back into it.
- **Running the scripts** (FreeCAD 1.1; on macOS `freecadcmd` is
  `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd`), from this repo's root:
  `freecadcmd cad/steering/build_steering.py`, then `freecadcmd cad/steering/make_print_pack.py`.
  `freecadcmd cad/build_kart_model.py` rebuilds the clean cart model.
  - `build_steering.py` sweeps every design through full lock against the cart and writes
    `fit_report.json` (clashes, near misses, gear overlap, watertight STLs).
  - Setting `STEER_ONLY=A` rebuilds one design, but it also rewrites `fit_report.json` and
    `steering_candidates.FCStd` with only that design.

## Coordinates

Millimetres. Origin is the centre of the cart at floor level:
- **+X** is forward (toward the end with the swivel casters).
- **+Y** is the cart's left, seen from behind.
- **+Z** is up; the floor is at Z = 0.

## Measured on the real cart (tape)

| What | Value |
|---|---|
| Overall length | 36.75 in = 933.4 mm (the scans read 856; trust the tape) |
| Axle to axle | about 31.5 in |
| Width over the rim (top rail) binding | 527.05 mm |
| Width over the outside of the front tyres | 533.4 mm |
| Rim (top rail) height, floor to top of binding | 571.5 mm |
| Caster trail (stem axis to axle) | 1.5 in = 38.1 mm, measured three times. Same front and rear |
| Fork drop (top of fork plate to axle) | 122.5 mm |
| Front diagonal's rim pivot from the front cap end | 184.15 mm |
| Rear diagonal's rim pivot from the rear cap end | 209.55 mm |
| Front base cross tube | Rectangular, 16.6 mm front to back × 31.3 mm tall (stands tall) |
| Servo horn arm width | 13.9 mm at its widest |

**Other facts from the owner:**
- **Rear wheels:**
  - They don't swivel.
  - A lock bar with a centre foot pedal runs between them.
  - The rear tyres do not stick out past the rear wall of the tub.
- **Front wheels:**
  - They are swivel casters, so they stick out past the front depending on which way they're pointing.
  - Each front caster has a wheel lock in the fork's open end, on the side of the stem away from the axle: a black LOCK pedal, an orange UNLOCK tab, a pivot bolt through both fork sides, and a brake shoe against the tyre.
- **Frame:**
  - The rear has corner posts.
  - Nothing hangs under the rear floor.
  - The handle has been removed, so it's ignored for steering.
  - **Old handle mount (a possible mounting point):** a forked bracket (two black plastic lugs with a cross hole) on top of the front corner block, just above the caster stem.
    - The removed handle used to pivot in it.
    - The hole runs across the cart.
    - One lug has a hex-shaped recess, likely for a nut.
    - It's fixed to the frame (it does not turn with the caster), so it could carry a bracket for steering parts.
    - It is **not in the cart model yet** and nothing uses it. The model's old handle numbers (`hub_*`, `handle_*` in `DIMS`) came from the scans and may not match it.

## From scans and photos (estimates, not measured)

| What | Value |
|---|---|
| Wheel radius / tread width | 98 / 48 mm |
| Front fork | Sheet steel about 3 mm thick. Top plate about 61 mm long; about 69 mm across the outside of the two sides |
| Axle bolt | About 8 mm (model guess) |
| Lock pivot bolt | About 6 mm. About 47 mm ahead of the stem centre and 41 mm below the top of the fork plate (rough, from photos) |
| Base frame rail centre height | 246 mm |
| Rear base cross tube | Modelled as round 25 mm. Not measured; it may be rectangular like the front one |

## Steering: the chosen design (A)

A rack in a printed housing clamped to the front base tube. The servo lies along the cart on a
deck above the pinion, between the rack and the tube. M5 threaded-rod tie rods run to a steering arm on each front caster.

- **Steering geometry:** Ackermann, within 1.8° up to 30° of lock. Rack travel ±34.6 mm. Servo swing ±76°.
- **Gear:** module 2, 26-tooth pinion (pitch radius 26 mm), 20° pressure angle, 14 mm face.
- **Link plane:** Z 207–215 mm, between the tyre top (about 196) and the fork plate top (220.5).
- **Servo:** DSServo **DS51150-12V** (150 kg·cm), with an 18-tooth aluminium clamp horn.
  - The body fits the default 65 × 30 × 48 mm footprint.
  - Its face has a round nub about 1 mm tall, so the deck has a recess for it.
  - At stall it pushes the rack with about 570 N, which is near what printed PETG teeth can take. Use soft end points in software so it never stalls against a stop, and limit current or voltage if possible.
- **Printed fit clearances** (top of `build_steering.py`):
  - `CLR` 0.3 mm general
  - `RACK_CLR` 0.5 mm rack in channel
  - `BRIDGE_SAG` 0.3 mm extra room under the channel's tunnel roofs
  - `FOOT_RELIEF` 0.6 mm notches in the channel's floor corners
  - `CLAMP_GAP` 1.0 mm between tube saddle and cap
  - `HORN.arm_w` 14.5 mm
- **Other designs** B, C and D are in the same script, for comparison only. Their arms still use
  the old in-fork block, which does not fit the real casters (see below).

## Test print history (what failed and what changed)

1. **Rack in channel too tight at 0.3 mm:** raised to 0.5 mm.
2. **Front tube clamp:** it was modelled as a round 25 mm tube, but the real tube is the 16.6 × 31.3 mm rectangle. The clamp now has square pockets.
3. **Rack couldn't enter the housing:**
   - The round pivot ends were wider than the rack, and the housing's roof overhung with nothing under it and sagged.
   - Now the pivots are centred in the rack and no wider than it.
   - The housing has closed tunnels at each end with bridged roofs, and the middle is open for the pinion.
4. **Servo didn't sit flat** (nub on its face): the deck now has a 2 mm recess.
5. **Horn didn't fit the pinion:**
   - A 1 mm wall closed the end of the horn slot, and the slot was too narrow.
   - The slot now runs out through the hub and is 14.5 mm wide.
6. **Steering arm mount didn't work on the real casters:**
   - The original arm block slid into the fork's open end and was bolted through holes drilled in the fork sides.
   - The wheel lock fills that space.
   - **Replacement (designed, not yet test-fitted; chosen by the owner):** a printed plate on the outside of each fork's outboard side. It is held by two bolts already on the caster, swapped for longer ones: the wheel axle bolt and the lock's pivot bolt. No drilling, and the lock keeps working.
   - This passes the fit check in the model, but the bolt positions are estimates. Test T4 is a flat template to hold against the real fork and check them before printing the arms. Measured positions go in `FORK_PLATE` in `build_steering.py`.

## Still unknown (measure if you can)

- **Axle bolt and lock pivot bolt:**
  - diameters
  - whether the pivot is a bolt or a rivet
  - centre-to-centre distance
  - each one's position: how far ahead of or behind the stem centre, and how far below the top of the fork plate
  - how far the heads and nuts stick out
- **Lock pedal:** whether its side arms sit outside the fork sides, and if so how thick they are. The side plate stands 2 mm off the fork side.
- **Horn:** hub size, thickness, centre-to-tip length (only the arm width is measured).
- **Rear base cross tube:** its section.
- **Old handle mount** (if it gets used):
  - whether there is one at both front corners
  - the hole diameter and the gap between the lugs
  - the lug thickness
  - the hole's height off the floor and its position relative to the caster stem
