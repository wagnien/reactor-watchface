# Reactor watch face

A green tech face for Wear OS 5 (OnePlus Watch 3), in Watch Face Format 2.

## What it shows
- Heart rate. The ring fills from 40 to 180 bpm, and the heart beats at your pulse.
- Weather: the current condition (day and night icons), the temperature in your watch's unit, and the chance of rain (the ring).
- Battery gauge, segmented. It turns red at 20% or below.
- Digital time, seconds and date. The time follows the watch's 12/24-hour setting.
- Steps, with a goal bar.
- Two slots. The sun slot shows the next sunrise or sunset, and the other slot is your choice (long-press, then Customise).
- Analog hands.

Animations, in interactive mode only:
- the gears turn
- the bezel fills with the seconds
- the second hand sweeps smoothly
- the heart pulses

Always-on mode is black with outline hands, dim chevrons, and the time and date.

## Build
    python tools/art.py            # draw all images
    python tools/gen_wff.py        # write res/raw/watchface.xml
    python tools/validate_xsd.py <google/watchface clone> 2
    python tools/check_sources.py <google/watchface clone> 2
    python tools/make_preview.py   # animated HTML preview + preview.png
    VC=1 VN=1.0 python tools/pack.py Reactor.apk <keydir>   # signed APK, no Android SDK needed

Fonts: Orbitron and Rajdhani (SIL Open Font License, see OFL-*.txt).

## GitHub Actions
Every push to `main` runs Google's WFF validator (format 2) and builds the Play bundle. The workflow is the same as Imperium's: it uses a plain git clone, and while the upload-key secrets are missing it publishes the unsigned `.aab` to the `builds` branch.
