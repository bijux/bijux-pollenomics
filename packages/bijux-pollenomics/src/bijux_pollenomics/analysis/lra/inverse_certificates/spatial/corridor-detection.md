# A finite corridor detection certificate

Use a one-dimensional synthetic grid of three equal cells of width 1 km, baseline cover zero, and cover state x∈[0,1]³. A path is a contiguous set of grid cells, its width is its number of cells times 1 km, and amplitude is a nonnegative cover increment. Width zero means no occupied cell. Each receiver has a nonnegative kernel summing to one and observes its weighted cover; observations are dimensionless. `separation` exhaustively minimizes the L∞ distance between finite null and alternative response families, retaining a single joint state per comparison. Both families must be nonempty. With error at most ε in L∞ for each model, response balls are disjoint exactly when their distance is greater than 2ε; equal or smaller separation permits compatible error realizations. This exact finite minimum is both lower and upper certificate for the specified families, not for unlisted paths or nuisance states.

For kernel (1/2,1/2,0), a one-cell corridor at the third cell has response zero and is undetectable; width zero and amplitude zero also overlap the null. A one-cell first-cell corridor with amplitude 1/10 has separation 1/20, so ε=1/20 allows overlapping error balls. At amplitude 1 it has separation 1/2>2ε and is distinguishable. Adding a receiver (0,0,1) changes the third-cell response, demonstrating geometry dependence. If an alternative family includes amplitude zero, its minimum separation from the zero baseline is zero regardless of other members. No universal threshold by width follows, because path location and amplitude vary.

| Synthetic map | Cell 1 | Cell 2 | Cell 3 |
| --- | ---: | ---: | ---: |
| Null | 0 | 0 | 0 |
| Narrow, visible | 1/10 | 0 | 0 |
| Wide-amplitude control | 1 | 0 | 0 |
| Outside receiver support | 0 | 0 | 1 |

The cells and their order are the complete synthetic map; the third row changes amplitude, not physical width.

For the separate classified-cell question, each admitted boolean state records occupied cells, adjacency is side-by-side along this one-dimensional grid, and width is the longest occupied run in cells. `minimum_max_run` gives the exact minimum of that run over the finite admitted family: all states have a run of width at least w exactly when the returned value is at least w. Empty or nonaligned families are refused. This convention and enumerated family are assumptions, not a general two-dimensional corridor theorem. Synthetic maps can be reproduced directly from the state tuples above. A Swedish application needs source-qualified receiver kernels, paths, amplitudes, errors and land masks; see #2687, #2550 and #2762. Detectability does not establish historical movement.
