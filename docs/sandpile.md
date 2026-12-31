# Sandpile

An animated [Abelian sandpile](https://en.wikipedia.org/wiki/Abelian_sandpile_model).
Several grain sources compete for territory and draw coloured fractal patterns.
The display updates every 30 seconds and the chip deep-sleeps in between.

## Algorithm

### Sandpile (sandpile.h/cpp)
A flat `uint8_t grid[120×72]` holds the grain count per cell.  When a cell reaches 4 grains it **topples**: it loses 4 grains and each orthogonal neighbour gains 1.  Grains that fall off the edge are discarded (open boundary).

### Sources (sources.h/cpp)
Each generation picks 1–8 sources placed equidistantly on a circle (random phase, random weighted drops).  Every frame `DROPS_PER_FRAME` grains are distributed according to the normalised per-source weights.

### Territory (territory.h/cpp)
A **Voronoi map** (`uint8_t owner[120×72]`) is precomputed once per generation by assigning each cell to its nearest source.  A compact **union-find** structure tracks territory merges: when occupied cells from two different Voronoi regions become adjacent, their territories are unioned and rendered with the same colour.

### Renderer (renderer.h/cpp)
A shuffled colour palette assigns one of four non-background Spectra 6 colours (red, blue, green, yellow) to each source.  Merged territories share the canonical root's colour.  Cells with 1 grain render as black (edge/shadow effect); cells with 2–3 grains render in the source colour.  The 120×72 grid is scaled to the full display resolution via nearest-neighbour interpolation and packed into a 4-bit-per-pixel buffer.

### Lifecycle (main.cpp)
```
boot/wake
  │
  ├─ first boot → new_generation()
  │
  loop:
  ├─ fill > 82%? → new_generation()
  ├─ drop DROPS_PER_FRAME grains (weighted)
  ├─ topple to stability
  ├─ check territory collisions → merge
  ├─ render → push to display
  └─ deep sleep 30 s  (display holds image at zero power)
```

`RTC_DATA_ATTR` variables survive deep sleep so the RNG seed and frame counter persist across cycles.

## Configuration

Key tunables at the top of `src/main.cpp`:

| Constant | Default | Description |
|----------|---------|-------------|
| `FILL_THRESHOLD` | `0.82` | Occupied-cell fraction that triggers a new generation |
| `DROPS_PER_FRAME` | `2000` | Grains dropped per refresh cycle |
| `SLEEP_DURATION_US` | `30 000 000` | Deep-sleep duration in microseconds (30 s) |
| `NUM_SOURCES_MIN/MAX` | `1` / `8` | Range for random source count |
| `CIRCLE_RADIUS_FRAC` | `0.35` | Source-circle radius as a fraction of `min(GRID_W, GRID_H)` |

Display resolution is set in `platformio.ini` via `-DDISP_W` and `-DDISP_H` build flags.
