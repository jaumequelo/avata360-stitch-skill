---
name: avata360-union-lentes
description: Stitches the two lenses of DJI Avata 360 videos (.OSV files) without a visible seam or warping, and renders gyro-stabilised flat shots for Reels, Shorts or TikTok. Une las dos lentes de los vídeos 360 del DJI Avata 360 sin efecto de "pegado" ni deformación. Use it ALWAYS before editing, reframing or exporting any 360 video or .OSV file. Usar SIEMPRE antes de montar, reencuadrar o exportar cualquier vídeo 360.
---

# DJI Avata 360 lens stitching

Always get images out of an `.OSV` with `scripts/osv360.py`. Do not use ffmpeg's `v360` filter or a 4-coefficient fisheye model: both warp the image next to the seam. Reply in the user's language.

## Why naive stitching looks bad
1. The lens has **5 radial coefficients**: k1-k4 in fields 5-8 and **k5 in field 15** of the calibration record. Without k5 the scale near the seam is wrong by 20 % or more.
2. The upper lens is tilted more than 1 degree relative to the lower one, and the tilt changes slightly **from video to video**. `calibrate` measures it from the footage itself.
3. A seam at 90 degrees cuts through the horizon. Here it sits at **95 ± 2 degrees**: with the drone level, buildings and horizon come from the lower lens only and the seam falls in the sky. When the drone flies fast it pitches forward and the subject moves to the upper lens: `flight` then lowers the seam to 86 so the subject never flips between lenses.
4. The gyro removes rotation but not the drone's sideways bumps or a heading that swings left and right. `flight` measures the leftover image motion and cancels it by **turning the virtual camera inside the sphere**: no crop, no black borders.

## Steps
1. `python osv360.py calibrate VIDEO.OSV` (automatic on first use; cached). Median error should be under 0.1 deg.
2. `python osv360.py still VIDEO.OSV FRAME AZ EL FOV out.jpg` to choose the framing. AZ = heading, negative EL = look down, FOV = vertical field of view (54-68 looks natural).
3. Write a plan and render it with `python osv360.py flight plan.json out.mp4`:
```json
{"video": "C:/videos/VIDEO.OSV", "start": 1000, "seconds": 7.2,
 "speed": [[0, 6], [1.7, 6], [2.7, 4], [7.3, 4]],
 "camera": [[1000, 8, -13, 56], [1500, -20, -20, 61], [1985, -44, -24, 64]],
 "reverse": false}
```
   - `speed`: [second, source frames per output frame]. Keep plateaus at **whole numbers**; fractions cause judder.
   - `camera`: [source frame, AZ, EL, FOV]. AZ must not jump from 360 to 0: use negative values.
   - `stabilize`: visual stabilisation passes, default 2 (0 = gyro only, for quick drafts). Each pass renders the shot again.
   - `smooth`: seconds of smoothing, default 1.0. Use 1.5-2 for a floating feel, 0.5 to follow the plan closely.
   - `focus`: [[source frame, height, half-size]] as fractions of the picture height, default [[0, 0.45, 0.22]]. Point it at the subject. **Over water always set it to the castle, coast or horizon**, because waves mislead the measurement.
   - `seam`: [[source frame, degrees]] only to override the automatic seam (86-95).
   - `skip`: [[from, to]] source frames to jump over. By default short sun flashes on the lens are found and skipped, because at high speed they look like a bump; pass `[]` to turn that off.
   - If it warns that the drone shakes in some source frames, end the shot before them or `skip` them: blurred frames cannot be fixed.
   - The command prints the jerk per pass. Aim for p95 below 0.5 px. Avoid speeds above 10x: real bumps get multiplied.
4. `python osv360.py check VIDEO.OSV FRAME AZ EL FOV` at 2-3 points of every shot. Normal median: 0-2 px. Above 3 px, recalibrate and look at the frame before delivering. `areas=0` only means there was no texture to measure.
5. Do not dismiss isolated jerk peaks as "sea glitter": look at those frames. Do not add `vidstab` afterwards.
6. Look at full-size frames around the horizon: no doubled battlements or edges, no tilted horizon.

## Limits
- Objects a few metres from the drone can keep a small unavoidable mismatch (the lenses are physically apart).
- The drone body is visible towards one side: frame away from it.
- With a 4 GB GPU render one shot at a time. Never modify the original `.OSV` files.
- No colour grading, no audio. Lens protectors and underwater use are not modelled.
