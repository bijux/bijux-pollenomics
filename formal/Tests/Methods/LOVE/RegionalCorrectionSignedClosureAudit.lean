import Pollenomics.Methods.LOVE.RegionalCorrection

open Pollenomics

example : FiniteCovariance.total [0, 1] (fun i =>
    ([1, 3][i]?.getD 0 : Int) * 18 - ([8, 2][i]?.getD 0 : Int) * 4) = 32 := by decide
example : (1 : Int) * 18 - 8 * 4 < 0 := by decide

#print axioms Pollenomics.regionalCorrection_signedClosure
