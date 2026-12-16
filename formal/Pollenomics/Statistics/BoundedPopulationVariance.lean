import Lean

namespace Pollenomics.BoundedPopulationVariance

/-- Integer weights and bounded values are nonnegative and share a value scale. -/
def weightSum (rows : List (Int × Int)) : Int := (rows.map Prod.fst).sum
def valueSum (rows : List (Int × Int)) : Int := (rows.map (fun r => r.1 * r.2)).sum
def squareSum (rows : List (Int × Int)) : Int := (rows.map (fun r => r.1 * r.2 * r.2)).sum

theorem square_le_bound (limit x : Int) (valid : 0 ≤ x ∧ x ≤ limit) : x * x ≤ limit * x := by
  have p := Int.mul_nonneg valid.1 (show 0 ≤ limit - x by omega)
  simp only [Int.mul_sub, Int.mul_comm x limit] at p
  omega

theorem weighted_square_bound (limit : Int) (rows : List (Int × Int))
    (valid : ∀ r ∈ rows, 0 ≤ r.1 ∧ 0 ≤ r.2 ∧ r.2 ≤ limit) :
    squareSum rows ≤ limit * valueSum rows := by
  induction rows with
  | nil => simp [squareSum, valueSum]
  | cons row rest ih =>
    have h := valid row (by simp)
    have tail : ∀ r ∈ rest, 0 ≤ r.1 ∧ 0 ≤ r.2 ∧ r.2 ≤ limit := by
      intro r hr
      exact valid r (by simp [hr])
    have point := Int.mul_le_mul_of_nonneg_left (square_le_bound limit row.2 h.2) h.1
    have inductionBound := ih tail
    simp only [squareSum, valueSum, List.map_cons, List.sum_cons] at inductionBound ⊢
    simp only [Int.mul_add, Int.mul_comm, Int.mul_left_comm] at point inductionBound ⊢
    omega

/-- Population variance numerator is bounded by mean times remaining capacity.
Divide by the square of positive total weight and coordinate scale. -/
theorem population_bound (limit : Int) (rows : List (Int × Int))
    (valid : ∀ r ∈ rows, 0 ≤ r.1 ∧ 0 ≤ r.2 ∧ r.2 ≤ limit)
    (positive : 0 < weightSum rows) :
    weightSum rows * squareSum rows - valueSum rows * valueSum rows ≤
      valueSum rows * (weightSum rows * limit - valueSum rows) := by
  have bound := weighted_square_bound limit rows valid
  have scaled := Int.mul_le_mul_of_nonneg_left bound (show 0 ≤ weightSum rows by omega)
  simp only [Int.mul_sub, Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] at scaled ⊢
  omega

/-- A declared decimal mean and SD are screened at one positive common scale. -/
def check (mean sd scale : Int) : Bool :=
  decide (0 < scale ∧ 0 ≤ mean ∧ mean ≤ 100 * scale ∧ 0 ≤ sd ∧
    sd * sd ≤ mean * (100 * scale - mean))

theorem check_sound (mean sd scale : Int) (accepted : check mean sd scale = true) :
    0 < scale ∧ 0 ≤ mean ∧ mean ≤ 100 * scale ∧ 0 ≤ sd ∧
      sd * sd ≤ mean * (100 * scale - mean) := of_decide_eq_true accepted

/-- A finite law represented on this exact common scale passes the screen. -/
theorem law_implies_check (d sd : Int) (rows : List (Int × Int))
    (dpositive : 0 < d) (positive : 0 < weightSum rows)
    (sd_nonnegative : 0 ≤ sd)
    (valid : ∀ r ∈ rows, 0 ≤ r.1 ∧ 0 ≤ r.2 ∧ r.2 ≤ 100 * d)
    (mean_nonnegative : 0 ≤ valueSum rows)
    (mean_bounded : valueSum rows ≤ 100 * (weightSum rows * d))
    (sd_squared : sd * sd = weightSum rows * squareSum rows - valueSum rows * valueSum rows) :
    check (valueSum rows) sd (weightSum rows * d) = true := by
  have scale_positive := Int.mul_pos positive dpositive
  have bound := population_bound (100 * d) rows valid positive
  have goal : sd * sd ≤ valueSum rows * (100 * (weightSum rows * d) - valueSum rows) := by
    rw [sd_squared]
    simp only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] at bound ⊢
    exact bound
  exact decide_eq_true ⟨scale_positive, mean_nonnegative, mean_bounded, sd_nonnegative, goal⟩

/-- A failed screen excludes a finite law encoded at the declared common scale. -/
theorem violation_excludes_law (d sd : Int) (rows : List (Int × Int))
    (dpositive : 0 < d) (positive : 0 < weightSum rows) (sd_nonnegative : 0 ≤ sd)
    (valid : ∀ r ∈ rows, 0 ≤ r.1 ∧ 0 ≤ r.2 ∧ r.2 ≤ 100 * d)
    (mean_nonnegative : 0 ≤ valueSum rows)
    (mean_bounded : valueSum rows ≤ 100 * (weightSum rows * d))
    (sd_squared : sd * sd = weightSum rows * squareSum rows - valueSum rows * valueSum rows)
    (rejected : check (valueSum rows) sd (weightSum rows * d) = false) : False := by
  have admitted := law_implies_check d sd rows dpositive positive sd_nonnegative valid mean_nonnegative mean_bounded sd_squared
  rw [admitted] at rejected
  contradiction

end Pollenomics.BoundedPopulationVariance
