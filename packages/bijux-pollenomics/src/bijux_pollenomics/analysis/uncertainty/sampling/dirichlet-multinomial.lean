import Std

-- Exact rational controls for the two-category Dirichlet(1,1) model.
example : (2 : Rat) * (2 + 2) / (1 + 2) * (1 / 2) * (1 - 1 / 2) = 2 / 3 := by native_decide
example : (2 : Rat) * (2 + 2) / (1 + 2) * (-(1 / 2) * (1 / 2)) = -(2 / 3) := by native_decide
example : (2 / 3 : Rat) + (-(2 / 3)) = 0 := by native_decide
example : (1 : Rat) * (1 + 2) / (1 + 2) * (1 / 2) * (1 - 1 / 2) = 1 / 4 := by native_decide
