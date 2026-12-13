# OpticalCursorTrail

A lightweight, transparent desktop overlay written in Python that renders a smooth Bézier mouse trail and real-time optical refraction shockwaves on click.

Built with **PySide6**, **NumPy**, and **pynput**.

![Demo](demo.gif) <!-- Replace with a short screen recording GIF of the shockwave distorting text! -->

## Features

- **Click-Through Transparent Overlay**: Frameless, always-on-top desktop canvas (`WA_TranslucentBackground` + `WindowTransparentForInput`) that never interferes with your workflow.
- **Smooth Bézier Ribbon Trail**: Combines high-frequency global mouse polling (`pynput`) with quadratic Bézier curve interpolation and timestamp-based decay for fluid motion at any cursor speed.
- **Real-Time Optical Refraction Shockwave**: Captures local screen pixels on click and applies polar-coordinate sinusoidal displacement via NumPy to bend underlying text and UI elements like a physical lens.
- **High-DPI & Performance Optimized**: Automatically adapts to fractional display scaling (125%, 150%, 200%), uses dirty-rectangle partial repaints, and drops to **0% CPU usage** when idle.

## Requirements

- Python 3.10 or later
- PySide6
- NumPy
- pynput

## Quick Start

1. Install dependencies:
   ```bash
   pip install PySide6 numpy pynput
   ```

2. Run the overlay:
   ```bash
   python trail.py
   ```

3. Move your mouse to draw trails, click anywhere to trigger an optical shockwave, and press **`Esc`** to exit cleanly.

## Customization

You can tweak the visual physics directly at the top of `OpticalCursorTrail` in `trail.py`:

- `self.trail_lifetime`: Controls how long the ribbon trail persists in seconds (default: `0.45`).
- `logic_r`: Adjusts the maximum radius of the click shockwave (default: `140`).
- `strength` & `phys_band`: Tunes the lens distortion intensity and wave ring thickness.

## Notes

- **macOS Users**: Grant **Screen Recording** and **Accessibility** permissions to your terminal/IDE so the shockwave can sample live window contents instead of the wallpaper.

## License

MIT
