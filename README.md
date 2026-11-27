# Environment Turntable for Substance 3D Painter

Painter plug-in for capturing a two-axis environment turntable without moving the camera.

## Get it on Gumroad

Capture consistent look-development references from inside Substance 3D Painter. EnvTiltX runs a 72-step Y rotation followed by a 72-step X-axis tilt, keeping the camera fixed throughout.

**You can buy EnvTiltX on my [Gumroad](https://gumroad.com/).**

The download includes the Painter plug-in, the 72 pre-rotated EXR environment maps needed for the X-axis pass, and installation instructions. The maps take roughly 286 MB on disk; check the compatibility and setup notes below before installing.

## What it does

- Rotates the active environment through 72 positions around Painter's native Y rotation.
- Then tilts the environment through 72 pre-rotated EXR maps on the X axis.
- Saves one viewport PNG after each position, with a configurable wait between steps.
- Shows progress and a visual countdown; stop with the button or Escape.
- Writes frames to `eje_Y/paso_001.png` … `paso_072.png` and `eje_X/paso_001.png` … `paso_072.png`.

The X rotation is implemented by switching between precomputed environment maps because Painter's built-in Environment Rotation control only rotates around its up axis. The camera remains fixed.

## Install

1. Copy `EnvTiltX.py` and the `EnvTiltX_maps` folder to Painter's user Python plugins folder:
   `%USERPROFILE%\Documents\Adobe\Adobe Substance 3D Painter\python\plugins\`
2. In Painter, choose **Python → Reload Plugins Folder**, then **Python → EnvTiltX**.
3. Choose an output folder in the panel, set the delay, and click **Iniciar Y → X**.

The 72 EXR maps are 2K and were generated from Painter's bundled `Soft 1LowContrastFront 2Backs.exr` environment.

## Compatibility

Windows and Substance 3D Painter with its Python plug-in API. The Y-axis interaction targets the Environment Rotation control in Painter's Display Settings panel; keep that panel in its standard right-side location while running the sequence.
