# Local cover under a regional physical-area mean

For total physical area A>0, nested local area 0<a≤A, regional area-weighted
mean R and local and outside fractions L,B∈[0,1], conservation requires
`AR=aL+(A−a)B`. For a<A, the sharp interval is
`max(0,(AR−(A−a))/a) ≤ L ≤ min(1,AR/a)`; each endpoint is attained by
`B=(AR−aL)/(A−a)`. For a=A, L=R and no outside component exists. These
bounds concern an independently qualified area mean on common physical and
temporal support, not an arbitrary pollen-weighted regional result.

With A=10 km², a=2 km² and R=3/10, local L can be anywhere in [0,1]; its
endpoint outside covers are 3/8 and 1/8. The implementation returns both
witnesses, refuses zero local area, inconsistent or undeclared area units and
invalid fractions, and handles complete support without division by zero.
This synthetic result advances #2156; actual Swedish local footprints, regional
area weights and matched periods remain unqualified.
