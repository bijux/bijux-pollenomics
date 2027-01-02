import Pollenomics.Time.SharedCalibration

example : (4 + 9 : Int) + (5 + 9) - 2 * 9 = 9 := by
  exact Pollenomics.SharedCalibration.equal_shared_error_cancels 4 5 9

#print axioms Pollenomics.SharedCalibration.equal_shared_error_cancels
