import Std.Tactic

namespace Pollenomics.RadialMonotonicity

/-- Cross-squared differences eliminate the common positive offset. -/
theorem cross_square_identity (u1 u2 s1 s2 k : Int)
    (root1 : s1*s1 = u1*u1+k) (root2 : s2*s2 = u2*u2+k) :
    (u2*s1)*(u2*s1) - (u1*s2)*(u1*s2) = k*(u2-u1)*(u2+u1) := by
  have left : (u2*s1)*(u2*s1) = (u2*u2)*(s1*s1) := by ac_rfl
  have right : (u1*s2)*(u1*s2) = (u1*u1)*(s2*s2) := by ac_rfl
  rw [left, right, root1, root2]
  simp only [Int.mul_add, Int.mul_sub, Int.mul_comm, Int.mul_left_comm]
  omega

/-- Positive roots preserve strict order when both arguments are nonnegative. -/
theorem ordered_nonnegative (u1 u2 s1 s2 k : Int)
    (u0 : 0 ≤ u1) (order : u1 < u2) (s10 : 0 < s1) (k0 : 0 < k)
    (root1 : s1*s1 = u1*u1+k) (root2 : s2*s2 = u2*u2+k) :
    u1*s2 < u2*s1 := by
  have diff : 0 < u2-u1 := by omega
  have total : 0 < u2+u1 := by omega
  have pos := Int.mul_pos (Int.mul_pos k0 diff) total
  have identity := cross_square_identity u1 u2 s1 s2 k root1 root2
  have nonneg := Int.mul_nonneg (show 0 ≤ u2 by omega) (show 0 ≤ s1 by omega)
  by_cases conclusion : u1*s2 < u2*s1
  · exact conclusion
  · have square := Int.mul_self_le_mul_self nonneg (show u2*s1 ≤ u1*s2 by omega)
    omega

/-- Exact positive roots preserve strict order on either side of zero. -/
theorem ordered (u1 u2 s1 s2 k : Int)
    (order : u1 < u2) (s10 : 0 < s1) (s20 : 0 < s2) (k0 : 0 < k)
    (root1 : s1*s1 = u1*u1+k) (root2 : s2*s2 = u2*u2+k) :
    u1*s2 < u2*s1 := by
  by_cases nonnegative : 0 ≤ u1
  · exact ordered_nonnegative u1 u2 s1 s2 k nonnegative order s10 k0 root1 root2
  · by_cases nonpositive : u2 ≤ 0
    · have first : s2*s2 = (-u2)*(-u2)+k := by simpa only [Int.neg_mul_neg] using root2
      have second : s1*s1 = (-u1)*(-u1)+k := by simpa only [Int.neg_mul_neg] using root1
      have reverse := ordered_nonnegative (-u2) (-u1) s2 s1 k (by omega) (by omega) s20 k0 first second
      simp only [Int.neg_mul] at reverse
      omega
    · have lower := Int.mul_neg_of_neg_of_pos (show u1 < 0 by omega) s20
      have upper := Int.mul_pos (show 0 < u2 by omega) s10
      omega

/-- The radial parameter increases strictly for ordered nonnegative radii. -/
theorem radial_parameter_order (r1 r2 dot : Int)
    (nonnegative : 0 ≤ r1) (order : r1 < r2) :
    2*(r1*r1-dot) < 2*(r2*r2-dot) := by
  have product := Int.mul_pos (show 0 < r2-r1 by omega) (show 0 < r2+r1 by omega)
  have identity : (r2-r1)*(r2+r1) = r2*r2-r1*r1 := by
    simp only [Int.sub_mul, Int.mul_add]
    simp only [Int.mul_comm]
    omega
  rw [identity] at product
  omega

/-- Strict radial order for supplied exact positive root representations. -/
theorem radial_ratio_order (r1 r2 dot s1 s2 k : Int)
    (nonnegative : 0 ≤ r1) (order : r1 < r2) (s10 : 0 < s1) (s20 : 0 < s2) (k0 : 0 < k)
    (root1 : s1*s1 = (2*(r1*r1-dot))*(2*(r1*r1-dot))+k)
    (root2 : s2*s2 = (2*(r2*r2-dot))*(2*(r2*r2-dot))+k) :
    (2*(r1*r1-dot))*s2 < (2*(r2*r2-dot))*s1 := by
  exact ordered _ _ s1 s2 k (radial_parameter_order r1 r2 dot nonnegative order) s10 s20 k0 root1 root2

/-- Check a pair of exact radial roots and the strict comparison premises. -/
def check (r1 r2 dot s1 s2 k : Int) : Bool := decide
  (0 ≤ r1 ∧ r1 < r2 ∧ 0 < s1 ∧ 0 < s2 ∧ 0 < k ∧
   s1*s1 = (2*(r1*r1-dot))*(2*(r1*r1-dot))+k ∧
   s2*s2 = (2*(r2*r2-dot))*(2*(r2*r2-dot))+k)

/-- Every accepted pair has strictly ordered exact normalized radial values. -/
theorem check_sound (r1 r2 dot s1 s2 k : Int)
    (accepted : check r1 r2 dot s1 s2 k = true) :
    (2*(r1*r1-dot))*s2 < (2*(r2*r2-dot))*s1 := by
  simp only [check, decide_eq_true_eq] at accepted
  rcases accepted with ⟨nonnegative, order, s10, s20, k0, root1, root2⟩
  exact radial_ratio_order r1 r2 dot s1 s2 k nonnegative order s10 s20 k0 root1 root2

/-- The supplied signed contrast fixes the sign of the normalized ratio gap. -/
theorem checked_anchor_direction (r1 r2 dot s1 s2 k delta : Int)
    (accepted : check r1 r2 dot s1 s2 k = true) :
    let gap := (2*(r2*r2-dot))*s1 - (2*(r1*r1-dot))*s2
    (0 < delta → 0 < delta*gap) ∧
    (delta < 0 → delta*gap < 0) ∧
    (delta = 0 → delta*gap = 0) := by
  have order := check_sound r1 r2 dot s1 s2 k accepted
  have positive : 0 < (2*(r2*r2-dot))*s1 - (2*(r1*r1-dot))*s2 := by omega
  constructor
  · intro delta0
    exact Int.mul_pos delta0 positive
  · constructor
    · intro delta0
      exact Int.mul_neg_of_neg_of_pos delta0 positive
    · intro zero
      rw [zero]
      simp

/-- Bind the actual output fractions to the checked radial parameters. -/
def check_candidate (r1 r2 dot s1 s2 k n1 d1 n2 d2 : Int) : Bool :=
  check r1 r2 dot s1 s2 k && decide
    (0 < d1 ∧ 0 < d2 ∧ n1*s1 = d1*(2*(r1*r1-dot)) ∧
      n2*s2 = d2*(2*(r2*r2-dot)))

/-- Every accepted pair of returned fractions is strictly ordered. -/
theorem check_candidate_sound (r1 r2 dot s1 s2 k n1 d1 n2 d2 : Int)
    (accepted : check_candidate r1 r2 dot s1 s2 k n1 d1 n2 d2 = true) :
    n1*d2 < n2*d1 := by
  simp only [check_candidate, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨valid, d10, d20, first, second⟩
  have order := check_sound r1 r2 dot s1 s2 k valid
  simp only [check, decide_eq_true_eq] at valid
  rcases valid with ⟨_, _, s10, s20, _, _, _⟩
  have denominator := Int.mul_pos d10 d20
  have roots := Int.mul_pos s10 s20
  have compared := Int.mul_lt_mul_of_pos_left order denominator
  have left : (d1*d2)*((2*(r1*r1-dot))*s2) = (n1*d2)*(s1*s2) := by
    calc
      _ = (d2*s2)*(d1*(2*(r1*r1-dot))) := by ac_rfl
      _ = (d2*s2)*(n1*s1) := by rw [first]
      _ = (n1*d2)*(s1*s2) := by ac_rfl
  have right : (d1*d2)*((2*(r2*r2-dot))*s1) = (n2*d1)*(s1*s2) := by
    calc
      _ = (d1*s1)*(d2*(2*(r2*r2-dot))) := by ac_rfl
      _ = (d1*s1)*(n2*s2) := by rw [second]
      _ = (n2*d1)*(s1*s2) := by ac_rfl
  rw [left, right] at compared
  exact Int.lt_of_mul_lt_mul_right compared (by omega)

end Pollenomics.RadialMonotonicity
