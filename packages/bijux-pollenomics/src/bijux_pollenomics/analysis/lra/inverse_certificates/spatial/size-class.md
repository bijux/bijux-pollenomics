# Source-owned radius class alternatives

A lake-size response threshold must belong to a named method and a source
that identifies its physical quantity. This synthetic control accepts only an
explicit threshold **radius** and source-owned radius intervals in metres;
it does not reinterpret an undocumented diameter, area or published cutoff.
The declared convention is `small` for `r<t` and `large` for `r≥t`, where
`t` is the method's threshold. An interval crossing or reaching the threshold
from below admits both classes, while an interval exactly equal to the
threshold admits only `large`. Other methods may choose different equality
rules and need a separately qualified implementation.

With a hypothetical 100 m threshold, source-labelled 80 m and 239 m
alternatives produce distinct small and large scenarios; separately labelled
70 m and 600 m alternatives do the same. These numbers are individually
retained values, not evidence that all intermediate radii are possible.
An independently stated synthetic interval `[90,110] m` admits both classes.
A radius of `1/10 km` converts to 100 m. The original source and geometry
labels and their exact radius bounds are retained for each option instead of
selecting one to fit a result. The returned threshold retains its source and
method identity. A `conditional` status means only that the stated model
inputs were classified; it does not authenticate either source.

Missing method threshold and missing geometry are explicit, distinct states;
neither establishes a class. The method-specific meaning, source and physical
basis of proposed 50 m or 500 m thresholds remain unresolved. A reported
radius is not an area-derived equivalent-circle radius, basin outline, core
position or dated shoreline. The geometry alternatives and threshold in
these tests are synthetic controls; no actual Swedish receiver history or
response class is established. See #2168 and the post-fit sensitivity in
#2157.
