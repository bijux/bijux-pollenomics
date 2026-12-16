import Pollenomics.Methods.LOVE.Conditioning

namespace Pollenomics.LoveGroupedConditioning

/-- Group after clamping the constituent signed components. -/
def after (groups : List (List Int)) : List Int :=
  groups.map (fun group => (group.map clampCover).sum)

/-- Group the signed components first, then clamp the resulting groups. -/
def before (groups : List (List Int)) : List Int :=
  groups.map (fun group => clampCover group.sum)

/-- Check both orders with strictly positive surviving mass. -/
def check (groups : List (List Int)) (post pre : List Int) (postTotal preTotal : Int) : Bool :=
  decide (groups ≠ [] ∧ groups.all (fun group => !group.isEmpty) = true ∧
    post = after groups ∧ pre = before groups ∧ postTotal = post.sum ∧
    conditionedCheck groups.flatten (groups.flatten.map clampCover) postTotal = true ∧
    conditionedCheck (groups.map List.sum) pre preTotal = true)

/-- The checked values use the same grouped source and positive denominators. -/
theorem check_sound (groups : List (List Int)) (post pre : List Int) (postTotal preTotal : Int)
    (accepted : check groups post pre postTotal preTotal = true) :
    post = after groups ∧ pre = before groups ∧ postTotal = post.sum ∧
    conditionedCheck groups.flatten (groups.flatten.map clampCover) postTotal = true ∧
    conditionedCheck (groups.map List.sum) pre preTotal = true := by
  have h := of_decide_eq_true accepted
  exact h.2.2

/-- Summing nonnegative represented components remains nonnegative. -/
theorem sum_nonnegative (values : List Int) (h : ∀ x ∈ values, 0 ≤ x) : 0 ≤ values.sum := by
  induction values with
  | nil => simp
  | cons x rest ih =>
    have hx := h x (by simp)
    have hr : ∀ y ∈ rest, 0 ≤ y := by intro y mem; exact h y (by simp [mem])
    simp only [List.sum_cons]
    have tail := ih hr
    omega

/-- Clamping leaves every nonnegative component unchanged. -/
theorem clamp_of_nonnegative (x : Int) (h : 0 ≤ x) : clampCover x = x := by
  unfold clampCover
  split <;> omega

/-- Grouping and clamping commute when all constituents are nonnegative. -/
theorem nonnegative_group_agreement (groups : List (List Int))
    (h : ∀ group ∈ groups, ∀ value ∈ group, 0 ≤ value) : before groups = after groups := by
  unfold before after
  apply List.map_congr_left
  intro group member
  have positive := sum_nonnegative group (h group member)
  rw [clamp_of_nonnegative group.sum positive]
  have eq : group.map clampCover = group := by
    calc
      group.map clampCover = group.map id := by
        apply List.map_congr_left
        intro value inGroup
        exact clamp_of_nonnegative value (h group member value inGroup)
      _ = group := by simp
  rw [eq]


/-- Summing nonpositive represented components remains nonpositive. -/
theorem sum_nonpositive (values : List Int) (h : ∀ x ∈ values, x ≤ 0) : values.sum ≤ 0 := by
  induction values with
  | nil => simp
  | cons x rest ih =>
    have hx := h x (by simp)
    have hr : ∀ y ∈ rest, y ≤ 0 := by intro y mem; exact h y (by simp [mem])
    simp only [List.sum_cons]
    have tail := ih hr
    omega

/-- A nonpositive group has no positive-clamped mass. -/
theorem nonpositive_clamped_sum (values : List Int) (h : ∀ x ∈ values, x ≤ 0) :
    (values.map clampCover).sum = 0 := by
  induction values with
  | nil => simp
  | cons x rest ih =>
    have hx := h x (by simp)
    have hr : ∀ y ∈ rest, y ≤ 0 := by intro y mem; exact h y (by simp [mem])
    have zero : clampCover x = 0 := by unfold clampCover; split <;> omega
    simp [zero, ih hr]

/-- A group with no mixed signs can be clamped before or after grouping. -/
theorem sign_homogeneous_group_agreement (groups : List (List Int))
    (h : ∀ group ∈ groups, (∀ value ∈ group, 0 ≤ value) ∨ (∀ value ∈ group, value ≤ 0)) :
    before groups = after groups := by
  unfold before after
  apply List.map_congr_left
  intro group member
  rcases h group member with nonnegative | nonpositive
  · have positive := sum_nonnegative group nonnegative
    rw [clamp_of_nonnegative group.sum positive]
    have eq : group.map clampCover = group := by
      calc
        group.map clampCover = group.map id := by
          apply List.map_congr_left
          intro value inGroup
          exact clamp_of_nonnegative value (nonnegative value inGroup)
        _ = group := by simp
    rw [eq]
  · have sumBound := sum_nonpositive group nonpositive
    have zero : clampCover group.sum = 0 := by unfold clampCover; split <;> omega
    rw [zero, nonpositive_clamped_sum group nonpositive]


/-- On checked sign-homogeneous groups, both numerators and their positive
    denominators agree, so each represented normalized group share agrees. -/
theorem checked_sign_homogeneous_agreement (groups : List (List Int))
    (post pre : List Int) (postTotal preTotal : Int)
    (accepted : check groups post pre postTotal preTotal = true)
    (h : ∀ group ∈ groups, (∀ value ∈ group, 0 ≤ value) ∨ (∀ value ∈ group, value ≤ 0)) :
    pre = post ∧ preTotal = postTotal ∧ 0 < preTotal := by
  obtain ⟨postEq, preEq, postSum, _, preCheck⟩ := check_sound groups post pre postTotal preTotal accepted
  have same : pre = post := by rw [preEq, postEq]; exact sign_homogeneous_group_agreement groups h
  have preFacts := conditionedCheck_sound (groups.map List.sum) pre preTotal preCheck
  refine ⟨same, ?_, preFacts.2.2.1⟩
  rw [preFacts.2.1, postSum, same]

end Pollenomics.LoveGroupedConditioning
