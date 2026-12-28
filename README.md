# DJI Avata 360 – seamless stitching skill for Claude Code

**[Léeme en español](README.es.md)**

Fixes the ugly "glued together" line and the warping you get when the two lenses of a **DJI Avata 360** (`.OSV` files) are joined with generic tools. It also renders gyro-stabilised flat shots, ready for Reels, Shorts or TikTok.

Use it as a [Claude Code](https://code.claude.com/docs) skill ("make me a vertical Reel from this 360 video") or as a plain Python script. No Python packages to install, only FFmpeg.

## What it fixes

| Problem | Cause | Fix |
|---|---|---|
| Image stretched near the seam | The lens has 5 distortion coefficients and many tools read only 4 | Reads the fifth one (`k5`) from the video itself |
| Doubled edges at the join | The upper lens is tilted more than 1° relative to the lower one, and it varies per video | Measures and corrects the tilt from your own footage |
| Seam across the horizon | Lenses joined at 90° | Seam moved to 95°, normally in the sky |
| Shake and wobble | Vibration and rolling shutter | Uses the drone's gyroscope data line by line |
| Bumps and swaying that the gyro cannot see | Wind, sideways movement, sudden turns | Measures the leftover motion and turns the virtual camera inside the 360 sphere, without cropping |
| The subject jumps while flying fast | The drone pitches forward and the subject crosses the seam | Moves the seam below the subject (86°) |

Measured on our test footage: ignoring `k5` caused a 21 % scale error at 90° and 37 % at 94°. After calibration the median mismatch between lenses was about 0.03–0.08°.

## Requirements

- Original `.OSV` files from the drone (not files already exported from DJI Studio)
- Python 3.9 or newer
- [FFmpeg](https://ffmpeg.org/download.html) **7 or newer, built with OpenCL** (check: `ffmpeg -filters` lists `program_opencl` and `vidstabdetect`)
- A graphics card with OpenCL. NVIDIA also gets faster decoding and encoding; others fall back to the CPU

Tested on Windows 11, Python 3.13, FFmpeg 9.1 and a GTX 1650 (4 GB), with footage from **one** drone. macOS and Linux are untested: reports are welcome.

## Install

### 1. FFmpeg (Windows)

```powershell
winget install Gyan.FFmpeg
```

### 2. The skill

Windows (PowerShell):

```powershell
git clone https://github.com/jaumequelo/avata360-stitch-skill.git
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force avata360-stitch-skill\avata360-union-lentes "$HOME\.claude\skills\"
```

macOS / Linux:

```bash
git clone https://github.com/jaumequelo/avata360-stitch-skill.git
mkdir -p ~/.claude/skills
cp -r avata360-stitch-skill/avata360-union-lentes ~/.claude/skills/
```

No git? Use **Code → Download ZIP** and copy the `avata360-union-lentes` folder into `.claude/skills` in your user folder.

Open a new Claude Code session and ask, for example:

> Use the avata360-union-lentes skill to make a 20-second vertical video from C:\videos\MY_FLIGHT.OSV

## Use without Claude

```bash
cd avata360-union-lentes/scripts
python osv360.py calibrate VIDEO.OSV
python osv360.py still VIDEO.OSV 1500 120 -15 62 test.jpg
python osv360.py check VIDEO.OSV 1500 120 -15 62
python osv360.py flight ../../examples/plan.json out.mp4
```

The four numbers are: frame, heading in degrees, tilt (negative looks down) and vertical field of view.

### Camera plan

```json
{
  "video": "C:/videos/VIDEO.OSV",
  "start": 1000,
  "seconds": 7,
  "speed": [[0, 6], [2, 6], [3, 4], [7, 4]],
  "camera": [[1000, 8, -13, 56], [1500, -20, -20, 61], [1985, -44, -24, 64]],
  "reverse": false
}
```

- `speed`: `[second, source frames per output frame]`. `1` is real time, `4` is four times faster. Whole numbers look smoother.
- `camera`: `[source frame, heading, tilt, field of view]`. The movement between points is smoothed. Do not jump from 360 to 0: use negative headings.

### Stabilisation options

All optional, inside the same plan:

- `"stabilize": 2`: number of correction passes. `0` uses the gyroscope only and is about three times faster, good for drafts.
- `"smooth": 1.0`: seconds of smoothing. Higher values float more; lower values follow your camera plan more closely.
- `"focus": [[1000, 0.35, 0.15]]`: `[source frame, height, half-size]` of the area to keep steady, as fractions of the picture height. Over water, point it at the coast or the horizon, because waves confuse the measurement.
- `"seam": [[1000, 95]]`: forces the seam angle. Normally automatic.
- `"skip": [[975, 1003]]`: source frames to jump over. By default, short sun flashes on the lens are detected and skipped when the footage is sped up. Use `[]` to turn it off.

Each pass prints the remaining jerk in pixels. You also get a warning when the drone itself shakes violently in part of the footage: those frames are blurred, so leave them out. Speeds above 10x multiply every bump.

Output is 1080×1920 at 30 fps, without audio or colour grading.

## Troubleshooting

| Message or symptom | What to do |
|---|---|
| `ffmpeg not found` | Install it, or set the `FF` and `FP` variables to the full paths of `ffmpeg` and `ffprobe` |
| `No such filter: program_opencl` | Your FFmpeg has no OpenCL: use a "full" build |
| `not enough texture` | The video is mostly sky or sea. A default alignment is used; check the result |
| `check` above 3 px | Something is very close to the drone, or recalibration is needed |
| `flight` still shows bumps | Set `focus` on your subject, raise `smooth` to 1.5 or lower the speed |
| You can see the drone | Change the heading: its body hides one side of the view |
| NVIDIA problems | Set `OSV_HW=cpu` to decode and encode on the CPU |

## Limits

- Objects within a few metres can still show a small mismatch, because the lenses are physically apart.
- Gyro timing and sensor read-out were measured on a single drone. Other units should be similar, but this has not been verified.
- Lens protectors, underwater footage and other 360 cameras are not supported.

## Credits

The [OpenOSV](https://github.com/Kemerd/OpenOSV) documentation (Apache-2.0) explains the five-coefficient lens model and the metadata format; it is a great option if you use Premiere or DaVinci Resolve. This project contains no OpenOSV code.

Unofficial project, not affiliated with or endorsed by DJI or Anthropic. DJI and Avata are trademarks of their owner.

## License

[MIT](LICENSE)
