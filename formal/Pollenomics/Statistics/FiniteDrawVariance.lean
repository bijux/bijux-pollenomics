import Lean

/- Sharp finite-draw variance bounds for rational values with a common positive
integer denominator. Each list entry is one equally weighted draw. -/
namespace Pollenomics.FiniteDrawVariance

/-- The gap between an endpoint chord and the square at an integer numerator. -/
def slack (d x : Int) : Int := x * (d - x)

/-- Move the sum of two draws to endpoints and at most one interior value. -/
def compress (d x y : Int) : Int :=
  if x + y < d then x + y else x + y - d

theorem compress_valid (d x y : Int)
    (hx : 0 ≤ x ∧ x < d) (hy : 0 ≤ y ∧ y ≤ d) :
    0 ≤ compress d x y ∧ compress d x y < d := by
  by_cases h : x + y < d
  · simp only [compress, if_pos h]
    exact ⟨by omega, h⟩
  · simp only [compress, if_neg h]
    exact ⟨by omega, by omega⟩

theorem slack_compress (d x y : Int)
    (hx : 0 ≤ x ∧ x ≤ d) (hy : 0 ≤ y ∧ y ≤ d) :
    slack d (compress d x y) ≤ slack d x + slack d y := by
  unfold compress
  split
  · have positive : 0 ≤ x * y := Int.mul_nonneg hx.1 hy.1
    simp only [slack, Int.mul_sub, Int.add_mul, Int.mul_add]
    simp only [Int.mul_comm y x]
    omega
  · have positive : 0 ≤ (d - x) * (d - y) := Int.mul_nonneg (by omega) (by omega)
    simp only [Int.sub_mul, Int.mul_sub] at positive
    simp only [Int.mul_comm x d] at positive
    simp only [slack, Int.mul_sub, Int.add_mul, Int.mul_add, Int.sub_mul]
    simp only [Int.mul_comm x d, Int.mul_comm y d, Int.mul_comm y x]
    omega

def residue (d : Int) : List Int → Int
  | [] => 0
  | x :: xs => compress d (residue d xs) x

def totalSlack (d : Int) (xs : List Int) : Int :=
  (xs.map (slack d)).sum

theorem residue_valid (d : Int) (xs : List Int) (hd : 0 < d)
    (bounded : ∀ x ∈ xs, 0 ≤ x ∧ x ≤ d) :
    0 ≤ residue d xs ∧ residue d xs < d := by
  induction xs with
  | nil => simp [residue, hd]
  | cons x xs ih =>
    have hx := bounded x (by simp)
    have hb : ∀ y ∈ xs, 0 ≤ y ∧ y ≤ d := by
      intro y hy
      exact bounded y (by simp [hy])
    exact compress_valid d (residue d xs) x (ih hb) hx

theorem slack_residue_bound (d : Int) (xs : List Int) (hd : 0 < d)
    (bounded : ∀ x ∈ xs, 0 ≤ x ∧ x ≤ d) :
    slack d (residue d xs) ≤ totalSlack d xs := by
  induction xs with
  | nil => simp [totalSlack, residue, slack]
  | cons x xs ih =>
    have hx := bounded x (by simp)
    have hb : ∀ y ∈ xs, 0 ≤ y ∧ y ≤ d := by
      intro y hy
      exact bounded y (by simp [hy])
    have hr := residue_valid d xs hd hb
    have step := slack_compress d (residue d xs) x ⟨hr.1, by omega⟩ hx
    have tail := ih hb
    change slack d (compress d (residue d xs) x) ≤ slack d x + totalSlack d xs
    omega

theorem compress_mod (d x y : Int) : compress d x y % d = (x + y) % d := by
  unfold compress
  split
  · rfl
  · rw [Int.sub_emod]
    simp only [Int.emod_self, Int.sub_zero, Int.emod_emod]

theorem residue_mod (d : Int) (xs : List Int) : residue d xs % d = xs.sum % d := by
  induction xs with
  | nil => simp [residue]
  | cons x xs ih =>
    change compress d (residue d xs) x % d = (x + xs.sum) % d
    rw [compress_mod, Int.add_emod (residue d xs) x d, Int.add_emod x xs.sum d, ih]
    rw [Int.add_comm]

theorem residue_eq_mod (d : Int) (xs : List Int) (hd : 0 < d)
    (bounded : ∀ x ∈ xs, 0 ≤ x ∧ x ≤ d) : residue d xs = xs.sum % d := by
  have limits := residue_valid d xs hd bounded
  have equation := residue_mod d xs
  rw [Int.emod_eq_of_lt limits.1 limits.2] at equation
  exact equation

def squareSum (xs : List Int) : Int := (xs.map fun x => x * x).sum

theorem slack_sum_equation (d : Int) (xs : List Int) :
    totalSlack d xs + squareSum xs = d * xs.sum := by
  induction xs with
  | nil => simp [totalSlack, squareSum]
  | cons x xs ih =>
    simp only [totalSlack, squareSum, List.map_cons, List.sum_cons] at ih ⊢
    simp only [slack, Int.mul_sub, Int.mul_add]
    rw [Int.mul_comm x d]
    omega

theorem square_bound (d : Int) (xs : List Int) (hd : 0 < d)
    (bounded : ∀ x ∈ xs, 0 ≤ x ∧ x ≤ d) :
    squareSum xs + slack d (xs.sum % d) ≤ d * xs.sum := by
  have inequality := slack_residue_bound d xs hd bounded
  have equation := slack_sum_equation d xs
  rw [residue_eq_mod d xs hd bounded] at inequality
  omega

theorem variance_numerator_bound (d : Int) (xs : List Int) (hd : 0 < d)
    (bounded : ∀ x ∈ xs, 0 ≤ x ∧ x ≤ d) :
    (xs.length : Int) * squareSum xs + (xs.length : Int) * slack d (xs.sum % d) ≤
      (xs.length : Int) * (d * xs.sum) := by
  have bound := square_bound d xs hd bounded
  have nonnegative : 0 ≤ (xs.length : Int) := by omega
  have scaled := Int.mul_le_mul_of_nonneg_left bound nonnegative
  simp only [Int.mul_add] at scaled
  exact scaled

/-- Endpoints plus one possible interior draw attain the bound. -/
def extremalValues (d remainder : Int) (ones zeros : Nat) : List Int :=
  List.replicate ones d ++ [remainder] ++ List.replicate zeros 0

theorem sum_zeros (n : Nat) : (List.replicate n (0 : Int)).sum = 0 := by
  induction n with
  | zero => rfl
  | succ n ih => simp [List.replicate_succ, ih]

theorem extremal_slack (d remainder : Int) (ones zeros : Nat) :
    totalSlack d (extremalValues d remainder ones zeros) = slack d remainder := by
  induction ones with
  | zero => simp [extremalValues, totalSlack, slack, List.map_replicate, sum_zeros]
  | succ n ih =>
    simp only [extremalValues, List.replicate_succ, List.cons_append, totalSlack,
      List.map_cons, List.sum_cons, slack] at ih ⊢
    simp only [Int.sub_self, Int.mul_zero, Int.zero_add] at ih ⊢
    exact ih

theorem extremal_sum (d remainder : Int) (ones zeros : Nat) :
    (extremalValues d remainder ones zeros).sum = (ones : Int) * d + remainder := by
  induction ones with
  | zero => simp [extremalValues, sum_zeros]
  | succ n ih =>
    simp only [extremalValues, List.replicate_succ, List.cons_append, List.sum_cons] at ih ⊢
    simp only [Int.natCast_succ, Int.add_mul, Int.one_mul]
    omega

theorem extremal_length (d remainder : Int) (ones zeros : Nat) :
    (extremalValues d remainder ones zeros).length = ones + 1 + zeros := by
  simp only [extremalValues, List.length_append, List.length_replicate, List.length_cons, List.length_nil]

theorem extremal_attains (d remainder : Int) (ones zeros : Nat)
    (hr : 0 ≤ remainder ∧ remainder < d) :
    squareSum (extremalValues d remainder ones zeros) +
      slack d ((extremalValues d remainder ones zeros).sum % d) =
      d * (extremalValues d remainder ones zeros).sum := by
  have hmod : ((extremalValues d remainder ones zeros).sum % d) = remainder := by
    rw [extremal_sum, Int.add_emod, Int.mul_emod]
    simp [Int.emod_eq_of_lt hr.1 hr.2]
  rw [hmod]
  have h := slack_sum_equation d (extremalValues d remainder ones zeros)
  rw [extremal_slack] at h
  omega

theorem extremal_bounded (d remainder : Int) (ones zeros : Nat)
    (hd : 0 ≤ d) (hr : 0 ≤ remainder ∧ remainder ≤ d) :
    ∀ x ∈ extremalValues d remainder ones zeros, 0 ≤ x ∧ x ≤ d := by
  intro x hx
  simp only [extremalValues, List.mem_append, List.mem_replicate, List.mem_cons,
    List.not_mem_nil, or_false] at hx
  rcases hx with (⟨_, h⟩ | h) | ⟨_, h⟩
  · subst x
    exact ⟨hd, Int.le_refl d⟩
  · subst x
    exact hr
  · subst x
    exact ⟨Int.le_refl 0, hd⟩

/-- The centered numerator is `n * sum(x²) - sum(x)²`. Divide by `n²*d²`
for population variance when `n > 0`, or by `n*(n-1)*d²` for sample variance
when `n > 1`. -/
theorem centered_variance_bound (d : Int) (xs : List Int) (hd : 0 < d)
    (bounded : ∀ x ∈ xs, 0 ≤ x ∧ x ≤ d) :
    (xs.length : Int) * squareSum xs - xs.sum * xs.sum ≤
      (xs.length : Int) * (d * xs.sum) - xs.sum * xs.sum -
        (xs.length : Int) * slack d (xs.sum % d) := by
  have bound := variance_numerator_bound d xs hd bounded
  omega

theorem sum_full_endpoints (d : Int) (n : Nat) :
    (List.replicate n d).sum = (n : Int) * d := by
  induction n with
  | zero => simp
  | succ n ih =>
    simp only [List.replicate_succ, List.sum_cons, ih, Int.natCast_succ,
      Int.add_mul, Int.one_mul]
    omega

theorem slack_full_endpoints (d : Int) (n : Nat) :
    totalSlack d (List.replicate n d) = 0 := by
  induction n with
  | zero => rfl
  | succ n ih =>
    simp only [List.replicate_succ, totalSlack, List.map_cons, List.sum_cons] at ih ⊢
    simp only [slack, Int.sub_self, Int.mul_zero, Int.zero_add]
    exact ih

theorem full_endpoints_attain (d : Int) (n : Nat) :
    squareSum (List.replicate n d) + slack d ((List.replicate n d).sum % d) =
      d * (List.replicate n d).sum := by
  have rem : (List.replicate n d).sum % d = 0 := by
    rw [sum_full_endpoints, Int.mul_emod]
    simp
  rw [rem]
  have h := slack_sum_equation d (List.replicate n d)
  rw [slack_full_endpoints] at h
  simp [slack] at h ⊢
  exact h

theorem extremal_centered_attains (d remainder : Int) (ones zeros : Nat)
    (hr : 0 ≤ remainder ∧ remainder < d) :
    let xs := extremalValues d remainder ones zeros
    (xs.length : Int) * squareSum xs - xs.sum * xs.sum =
      (xs.length : Int) * (d * xs.sum) - xs.sum * xs.sum -
        (xs.length : Int) * slack d (xs.sum % d) := by
  dsimp
  have equality := congrArg
    (fun x => ((extremalValues d remainder ones zeros).length : Int) * x)
    (extremal_attains d remainder ones zeros hr)
  simp only [Int.mul_add] at equality
  omega

end Pollenomics.FiniteDrawVariance
