import Std.Tactic

namespace Pollenomics.RadialRootEnclosure

/-- A finite exact square bracket at the caller's positive scale. -/
def check (u k scale lower upper : Int) : Bool := decide
  (0 < k ∧ 0 < scale ∧ 0 ≤ lower ∧ upper = lower+1 ∧
   lower*lower ≤ (u*u+k)*scale*scale ∧
   (u*u+k)*scale*scale < upper*upper)

/-- Accepted bounds enclose the scaled radicand and have width one unit. -/
theorem check_sound (u k scale lower upper : Int)
    (accepted : check u k scale lower upper = true) :
    0 < k ∧ 0 < scale ∧ 0 ≤ lower ∧ upper = lower+1 ∧
    lower*lower ≤ (u*u+k)*scale*scale ∧
    (u*u+k)*scale*scale < upper*upper := by
  simpa only [check, decide_eq_true_eq] using accepted

/-- Any nonnegative exact integer root of the scaled radicand lies inside
an accepted bracket. The statement does not assert that such a root exists. -/
theorem exact_root_in_bracket (u k scale lower upper root : Int)
    (accepted : check u k scale lower upper = true) (root0 : 0 ≤ root)
    (root_square : root*root = (u*u+k)*scale*scale) :
    lower ≤ root ∧ root < upper := by
  have valid := check_sound u k scale lower upper accepted
  rcases valid with ⟨_, _, lower0, upper_def, lower_square, upper_square⟩
  have upper0 : 0 ≤ upper := by omega
  constructor
  · by_cases inside : lower ≤ root
    · exact inside
    · have smaller := Int.mul_self_lt_mul_self root0 (show root < lower by omega)
      omega
  · by_cases inside : root < upper
    · exact inside
    · have larger := Int.mul_self_le_mul_self upper0 (show upper ≤ root by omega)
      omega

/-- Every nonnegative rational exact root is contained in the bracket. -/
theorem rational_root_in_bracket (u k scale lower upper num den : Int)
    (accepted : check u k scale lower upper = true)
    (num0 : 0 ≤ num) (den0 : 0 < den)
    (root_square : num*num = (u*u+k)*(den*den)) :
    lower*den ≤ num*scale ∧ num*scale < upper*den := by
  have valid := check_sound u k scale lower upper accepted
  rcases valid with ⟨_, scale0, lower0, upper_def, lower_square, upper_square⟩
  have den_sq_pos := Int.mul_pos den0 den0
  have left := Int.mul_le_mul_of_nonneg_right lower_square (show 0 ≤ den*den by omega)
  have right := Int.mul_lt_mul_of_pos_right upper_square den_sq_pos
  have left_identity : (lower*den)*(lower*den) = (lower*lower)*(den*den) := by ac_rfl
  have right_identity : (upper*den)*(upper*den) = (upper*upper)*(den*den) := by ac_rfl
  have middle_identity : (num*scale)*(num*scale) = ((u*u+k)*scale*scale)*(den*den) := by
    calc
      _ = (num*num)*(scale*scale) := by ac_rfl
      _ = ((u*u+k)*(den*den))*(scale*scale) := by rw [root_square]
      _ = ((u*u+k)*scale*scale)*(den*den) := by ac_rfl
  rw [← left_identity, ← middle_identity] at left
  rw [← middle_identity, ← right_identity] at right
  have middle0 := Int.mul_nonneg num0 (show 0 ≤ scale by omega)
  have upper0 : 0 ≤ upper*den := Int.mul_nonneg (by omega) (by omega)
  constructor
  · by_cases inside : lower*den ≤ num*scale
    · exact inside
    · have smaller := Int.mul_self_lt_mul_self middle0 (show num*scale < lower*den by omega)
      omega
  · by_cases inside : num*scale < upper*den
    · exact inside
    · have larger := Int.mul_self_le_mul_self upper0 (show upper*den ≤ num*scale by omega)
      omega

end Pollenomics.RadialRootEnclosure
