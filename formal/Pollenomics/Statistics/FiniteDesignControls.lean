import Std

/-! Cleared-denominator check for the two-cell sampling design. -/
namespace Pollenomics.FiniteDesignControls

/-- Sample probabilities are 2/4, 1/4, 1/4 and estimates are 4/3, 0, 4/3. -/
theorem two_cell_unbiased : (2 : Nat) * 4 + 1 * 0 + 1 * 4 = 4 * 3 := by decide

end Pollenomics.FiniteDesignControls
