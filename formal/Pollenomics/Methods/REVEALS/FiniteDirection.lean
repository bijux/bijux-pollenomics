import Lean

namespace Pollenomics.FiniteDirection

def weighted (xs : List (Int × Int)) : Int :=
  (xs.map fun p => p.1 * p.2).sum

theorem weighted_nonneg (xs : List (Int × Int))
    (h : ∀ p ∈ xs, 0 ≤ p.1 ∧ 0 < p.2) : 0 ≤ weighted xs := by
  induction xs with
  | nil => simp [weighted]
  | cons a rest ih =>
    have a_nonneg : 0 ≤ a.1 * a.2 := Int.mul_nonneg (h a (by simp)).1 (Int.le_of_lt (h a (by simp)).2)
    have rest_nonneg : 0 ≤ weighted rest := ih (by
      intro p hp
      exact h p (by simp [hp]))
    simpa [weighted] using Int.add_nonneg a_nonneg rest_nonneg

theorem weighted_pos (xs : List (Int × Int))
    (h : ∀ p ∈ xs, 0 ≤ p.1 ∧ 0 < p.2)
    (exists_pos : ∃ p ∈ xs, 0 < p.1) : 0 < weighted xs := by
  induction xs with
  | nil => simp at exists_pos
  | cons a rest ih =>
    have ah := h a (by simp)
    have rest_h : ∀ p ∈ rest, 0 ≤ p.1 ∧ 0 < p.2 := by
      intro p hp
      exact h p (by simp [hp])
    by_cases ha : 0 < a.1
    · have head_pos : 0 < a.1 * a.2 := Int.mul_pos ha ah.2
      have tail_nonneg := weighted_nonneg rest rest_h
      simpa [weighted] using Int.add_pos_of_pos_of_nonneg head_pos tail_nonneg
    · have tail_pos : ∃ p ∈ rest, 0 < p.1 := by
        obtain ⟨p, hp, pos⟩ := exists_pos
        simp only [List.mem_cons] at hp
        rcases hp with eq | in_rest
        · subst p; contradiction
        · exact ⟨p, in_rest, pos⟩
      have head_nonneg : 0 ≤ a.1 * a.2 := Int.mul_nonneg ah.1 (Int.le_of_lt ah.2)
      have tail_positive := ih rest_h tail_pos
      simpa [weighted] using Int.add_pos_of_nonneg_of_pos head_nonneg tail_positive

def firstTotal (xs : List (Int × Int × Int)) : Int :=
  (xs.map fun p => p.1 * p.2.2).sum

def secondTotal (xs : List (Int × Int × Int)) : Int :=
  (xs.map fun p => p.2.1 * p.2.2).sum

def directionTerms (a b : Int) (xs : List (Int × Int × Int)) : List (Int × Int) :=
  xs.map fun p => (b * p.1 - a * p.2.1, p.2.2)

theorem finite_crossproduct (a b : Int) (xs : List (Int × Int × Int)) :
    b * firstTotal xs - a * secondTotal xs = weighted (directionTerms a b xs) := by
  induction xs with
  | nil => simp [firstTotal, secondTotal, directionTerms, weighted]
  | cons p rest ih =>
    simp only [firstTotal, secondTotal, directionTerms, weighted, List.map_cons, List.sum_cons]
    simp only [Int.mul_add, Int.sub_mul, Int.mul_assoc]
    have ih' := ih
    simp only [firstTotal, secondTotal, directionTerms, weighted] at ih'
    omega

theorem finite_direction_positive (a b : Int) (xs : List (Int × Int × Int))
    (all : ∀ p ∈ xs, 0 ≤ b * p.1 - a * p.2.1 ∧ 0 < p.2.2)
    (some_positive : ∃ p ∈ xs, 0 < b * p.1 - a * p.2.1) :
    a * secondTotal xs < b * firstTotal xs := by
  have all_terms : ∀ q ∈ directionTerms a b xs, 0 ≤ q.1 ∧ 0 < q.2 := by
    intro q hq
    obtain ⟨p, hp, rfl⟩ := List.mem_map.mp hq
    exact all p hp
  have positive_term : ∃ q ∈ directionTerms a b xs, 0 < q.1 := by
    obtain ⟨p, hp, pos⟩ := some_positive
    exact ⟨_, List.mem_map.mpr ⟨p, hp, rfl⟩, pos⟩
  have result := weighted_pos (directionTerms a b xs) all_terms positive_term
  rw [← finite_crossproduct a b xs] at result
  exact Int.sub_pos.mp result

theorem weighted_nonpos (xs : List (Int × Int))
    (h : ∀ p ∈ xs, p.1 ≤ 0 ∧ 0 < p.2) : weighted xs ≤ 0 := by
  induction xs with
  | nil => simp [weighted]
  | cons a rest ih =>
    have ah := h a (by simp)
    have rest_h : ∀ p ∈ rest, p.1 ≤ 0 ∧ 0 < p.2 := by
      intro p hp
      exact h p (by simp [hp])
    have hn : a.1 * a.2 ≤ 0 := Int.mul_nonpos_of_nonpos_of_nonneg ah.1 (Int.le_of_lt ah.2)
    simpa [weighted] using Int.add_nonpos hn (ih rest_h)

theorem weighted_neg (xs : List (Int × Int))
    (h : ∀ p ∈ xs, p.1 ≤ 0 ∧ 0 < p.2)
    (exists_neg : ∃ p ∈ xs, p.1 < 0) : weighted xs < 0 := by
  induction xs with
  | nil => simp at exists_neg
  | cons a rest ih =>
    have ah := h a (by simp)
    have rest_h : ∀ p ∈ rest, p.1 ≤ 0 ∧ 0 < p.2 := by
      intro p hp
      exact h p (by simp [hp])
    by_cases ha : a.1 < 0
    · have head_neg : a.1 * a.2 < 0 := Int.mul_neg_of_neg_of_pos ha ah.2
      have tail_nonpos := weighted_nonpos rest rest_h
      simpa [weighted] using Int.add_neg_of_neg_of_nonpos head_neg tail_nonpos
    · have tail_neg : ∃ p ∈ rest, p.1 < 0 := by
        obtain ⟨p, hp, neg⟩ := exists_neg
        simp only [List.mem_cons] at hp
        rcases hp with eq | in_rest
        · subst p; contradiction
        · exact ⟨p, in_rest, neg⟩
      have head_nonpos : a.1 * a.2 ≤ 0 := Int.mul_nonpos_of_nonpos_of_nonneg ah.1 (Int.le_of_lt ah.2)
      have tail_negative := ih rest_h tail_neg
      simpa [weighted] using Int.add_neg_of_nonpos_of_neg head_nonpos tail_negative

theorem finite_direction_negative (a b : Int) (xs : List (Int × Int × Int))
    (all : ∀ p ∈ xs, b * p.1 - a * p.2.1 ≤ 0 ∧ 0 < p.2.2)
    (some_negative : ∃ p ∈ xs, b * p.1 - a * p.2.1 < 0) :
    b * firstTotal xs < a * secondTotal xs := by
  have all_terms : ∀ q ∈ directionTerms a b xs, q.1 ≤ 0 ∧ 0 < q.2 := by
    intro q hq
    obtain ⟨p, hp, rfl⟩ := List.mem_map.mp hq
    exact all p hp
  have negative_term : ∃ q ∈ directionTerms a b xs, q.1 < 0 := by
    obtain ⟨p, hp, neg⟩ := some_negative
    exact ⟨_, List.mem_map.mpr ⟨p, hp, rfl⟩, neg⟩
  have result := weighted_neg (directionTerms a b xs) all_terms negative_term
  rw [← finite_crossproduct a b xs] at result
  have positive := Int.neg_pos.mpr result
  rw [Int.neg_sub] at positive
  exact Int.sub_pos.mp positive

theorem weighted_zero (xs : List (Int × Int))
    (h : ∀ p ∈ xs, p.1 = 0) : weighted xs = 0 := by
  induction xs with
  | nil => simp [weighted]
  | cons a rest ih =>
    have head := h a (by simp)
    have tail : ∀ p ∈ rest, p.1 = 0 := by
      intro p hp
      exact h p (by simp [hp])
    simp only [weighted, List.map_cons, List.sum_cons, head, Int.zero_mul, Int.zero_add]
    exact ih tail

theorem finite_direction_equal (a b : Int) (xs : List (Int × Int × Int))
    (all : ∀ p ∈ xs, b * p.1 - a * p.2.1 = 0) :
    a * secondTotal xs = b * firstTotal xs := by
  have terms : ∀ q ∈ directionTerms a b xs, q.1 = 0 := by
    intro q hq
    obtain ⟨p, hp, rfl⟩ := List.mem_map.mp hq
    exact all p hp
  have zero := weighted_zero (directionTerms a b xs) terms
  rw [← finite_crossproduct a b xs] at zero
  omega

def validCommon (a b : Int) (xs : List (Int × Int × Int)) : Bool :=
  decide (0 ≤ a ∧ 0 ≤ b ∧ 0 < firstTotal xs ∧ 0 < secondTotal xs) &&
  xs.all (fun p => decide (0 ≤ p.1 ∧ 0 ≤ p.2.1 ∧ 0 < p.2.2)) &&
  xs.any (fun p => decide (p.1 = a ∧ p.2.1 = b))

def increasingCheck (a b : Int) (xs : List (Int × Int × Int)) : Bool :=
  validCommon a b xs &&
  xs.all (fun p => decide (0 ≤ b * p.1 - a * p.2.1)) &&
  xs.any (fun p => decide (0 < b * p.1 - a * p.2.1))

def decreasingCheck (a b : Int) (xs : List (Int × Int × Int)) : Bool :=
  validCommon a b xs &&
  xs.all (fun p => decide (b * p.1 - a * p.2.1 ≤ 0)) &&
  xs.any (fun p => decide (b * p.1 - a * p.2.1 < 0))

def equalCheck (a b : Int) (xs : List (Int × Int × Int)) : Bool :=
  validCommon a b xs && xs.all (fun p => decide (b * p.1 - a * p.2.1 = 0))

theorem increasingCheck_sound (a b : Int) (xs : List (Int × Int × Int))
    (accepted : increasingCheck a b xs = true) :
    0 < firstTotal xs ∧ 0 < secondTotal xs ∧ a * secondTotal xs < b * firstTotal xs := by
  simp only [increasingCheck, Bool.and_eq_true] at accepted
  obtain ⟨⟨common, all⟩, some_pos⟩ := accepted
  simp only [validCommon, Bool.and_eq_true] at common
  obtain ⟨⟨totals, weights⟩, _focal⟩ := common
  have totals' : 0 ≤ a ∧ 0 ≤ b ∧ 0 < firstTotal xs ∧ 0 < secondTotal xs := of_decide_eq_true totals
  have all' : ∀ p ∈ xs, 0 ≤ b * p.1 - a * p.2.1 ∧ 0 < p.2.2 := by
    intro p hp
    have h1 : 0 ≤ b * p.1 - a * p.2.1 := of_decide_eq_true (List.all_eq_true.mp all p hp)
    have h2 : 0 ≤ p.1 ∧ 0 ≤ p.2.1 ∧ 0 < p.2.2 := of_decide_eq_true (List.all_eq_true.mp weights p hp)
    exact ⟨h1, h2.2.2⟩
  have some' : ∃ p ∈ xs, 0 < b * p.1 - a * p.2.1 := by
    obtain ⟨p, hp, h⟩ := List.any_eq_true.mp some_pos
    exact ⟨p, hp, of_decide_eq_true h⟩
  exact ⟨totals'.2.2.1, totals'.2.2.2, finite_direction_positive a b xs all' some'⟩

theorem decreasingCheck_sound (a b : Int) (xs : List (Int × Int × Int))
    (accepted : decreasingCheck a b xs = true) :
    0 < firstTotal xs ∧ 0 < secondTotal xs ∧ b * firstTotal xs < a * secondTotal xs := by
  simp only [decreasingCheck, Bool.and_eq_true] at accepted
  obtain ⟨⟨common, all⟩, some_neg⟩ := accepted
  simp only [validCommon, Bool.and_eq_true] at common
  obtain ⟨⟨totals, weights⟩, _focal⟩ := common
  have totals' : 0 ≤ a ∧ 0 ≤ b ∧ 0 < firstTotal xs ∧ 0 < secondTotal xs := of_decide_eq_true totals
  have all' : ∀ p ∈ xs, b * p.1 - a * p.2.1 ≤ 0 ∧ 0 < p.2.2 := by
    intro p hp
    have h1 : b * p.1 - a * p.2.1 ≤ 0 := of_decide_eq_true (List.all_eq_true.mp all p hp)
    have h2 : 0 ≤ p.1 ∧ 0 ≤ p.2.1 ∧ 0 < p.2.2 := of_decide_eq_true (List.all_eq_true.mp weights p hp)
    exact ⟨h1, h2.2.2⟩
  have some' : ∃ p ∈ xs, b * p.1 - a * p.2.1 < 0 := by
    obtain ⟨p, hp, h⟩ := List.any_eq_true.mp some_neg
    exact ⟨p, hp, of_decide_eq_true h⟩
  exact ⟨totals'.2.2.1, totals'.2.2.2, finite_direction_negative a b xs all' some'⟩

theorem equalCheck_sound (a b : Int) (xs : List (Int × Int × Int))
    (accepted : equalCheck a b xs = true) :
    0 < firstTotal xs ∧ 0 < secondTotal xs ∧ a * secondTotal xs = b * firstTotal xs := by
  simp only [equalCheck, Bool.and_eq_true] at accepted
  obtain ⟨common, all⟩ := accepted
  simp only [validCommon, Bool.and_eq_true] at common
  obtain ⟨⟨totals, _weights⟩, _focal⟩ := common
  have totals' : 0 ≤ a ∧ 0 ≤ b ∧ 0 < firstTotal xs ∧ 0 < secondTotal xs := of_decide_eq_true totals
  have all' : ∀ p ∈ xs, b * p.1 - a * p.2.1 = 0 := by
    intro p hp
    exact of_decide_eq_true (List.all_eq_true.mp all p hp)
  exact ⟨totals'.2.2.1, totals'.2.2.2, finite_direction_equal a b xs all'⟩

end Pollenomics.FiniteDirection
