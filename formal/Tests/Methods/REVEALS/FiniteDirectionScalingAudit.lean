import Pollenomics.Methods.REVEALS.FiniteDirectionScaling

open Pollenomics.FiniteDirection

example : (5 * 2 : Int) * (5 * 3) - (5 * 1) * (5 * 4) =
    (5 * 5) * (2 * 3 - 1 * 4) := scaled_cross_product 1 2 3 4 5

#print axioms Pollenomics.FiniteDirection.scaled_weighted_direction
