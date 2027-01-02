import Std

/-! Cross-multiplied integer controls for a synthetic two-category mixture. -/
namespace Pollenomics.DirichletMultinomialControls

/-- The stated variance is 2/3 after clearing positive denominators. -/
theorem symmetric_variance :
    (2 : Nat) * (2 + 2) * 1 * 1 * 3 = 2 * (1 + 2) * 2 * 2 := by decide

example : (2 : Int) * (2 + 2) * (-1) * 1 * 3 = (-2) * (1 + 2) * 2 * 2 := by decide
example : (2 : Int) + (-2) = 0 := by decide
example : (1 : Nat) * (1 + 2) * 1 * 1 * 4 = 1 * (1 + 2) * 2 * 2 := by decide

end Pollenomics.DirichletMultinomialControls
