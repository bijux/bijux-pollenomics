import Pollenomics.Time.SeadCapturePosture

open Pollenomics.SeadCapturePosture

example : captured 0 0 0 0 0 0 = false := by decide
example : captured 0 0 0 1 0 0 = true := by decide
example : captured 1 0 0 0 0 0 = true := by decide
#print axioms Pollenomics.SeadCapturePosture.captured_of_positive_family
