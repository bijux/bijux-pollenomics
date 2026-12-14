import Pollenomics.Statistics.ClosedCoverMinimax
#print axioms Pollenomics.ClosedCover.strict_radius_has_executable_witness

example : Pollenomics.ClosedCover.check_candidate 420 20 0 63 315 3 408 63 408 = true := by decide
example : Pollenomics.ClosedCover.check_candidate 420 420 400 63 315 403 408 303 408 = true := by decide
example : Pollenomics.ClosedCover.check_candidate 420 20 0 63 315 3 408 64 408 = false := by decide
