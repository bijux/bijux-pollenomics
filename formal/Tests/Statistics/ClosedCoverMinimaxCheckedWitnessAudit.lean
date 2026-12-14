import Pollenomics.Statistics.ClosedCoverMinimax
#print axioms Pollenomics.ClosedCover.strict_radius_has_checked_witness

example : Pollenomics.ClosedCover.check 420 20 0 63 315 = true := by decide
example : Pollenomics.ClosedCover.check 420 420 400 63 315 = true := by decide
example : Pollenomics.ClosedCover.check 420 421 0 63 315 = false := by decide
