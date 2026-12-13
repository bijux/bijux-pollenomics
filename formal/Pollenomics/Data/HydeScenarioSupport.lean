import Lean

namespace Pollenomics.HydeScenarioSupport
/-- A common cell's zero flags for the named lower, base and upper scenarios. -/
structure Cell where
  l : Bool
  b : Bool
  u : Bool
  deriving DecidableEq

def lowerZeros (xs : List Cell) : Nat := (xs.filter (·.l)).length
def baseZeros (xs : List Cell) : Nat := (xs.filter (·.b)).length
def upperZeros (xs : List Cell) : Nat := (xs.filter (·.u)).length
def supportViolation (x : Cell) : Bool := (!x.l && x.b) || (!x.b && x.u)
def violations (xs : List Cell) : Nat := (xs.filter supportViolation).length

/-- Each support-count difference is bounded by disordered supports. -/
theorem support_bounds (xs : List Cell) :
    baseZeros xs ≤ lowerZeros xs + violations xs ∧
    upperZeros xs ≤ lowerZeros xs + violations xs ∧
    upperZeros xs ≤ baseZeros xs + violations xs := by
  induction xs with
  | nil => simp [lowerZeros, baseZeros, upperZeros, violations]
  | cons c cs ih =>
    cases c with
    | mk l b u =>
      cases l <;> cases b <;> cases u <;>
        simp only [lowerZeros, baseZeros, upperZeros, violations, supportViolation,
          List.filter_cons, Bool.not_false, Bool.not_true, Bool.false_and, Bool.true_and,
          Bool.false_or, Bool.true_or, Bool.false_eq_true, ite_true, ite_false,
          List.length_cons] at *
      all_goals
        rcases ih with ⟨h1, h2, h3⟩
        constructor
        · omega
        · constructor <;> omega

def nestedSupport (n a b c : Nat) : List Cell :=
  (List.range n).map (fun i => ⟨i < a, i < b, i < c⟩)

def zeroBound (a b c : Nat) : Nat := max (max (b-a) (c-a)) (c-b)

theorem bound_sound (xs : List Cell) : zeroBound (lowerZeros xs) (baseZeros xs) (upperZeros xs) ≤ violations xs := by
  have h := support_bounds xs
  simp [zeroBound]
  omega

/-- One represented nonnegative lower/base/upper value triple. -/
structure Point where
  l : Nat
  b : Nat
  u : Nat
  deriving DecidableEq, Lean.FromJson

def zeroMask (x : Point) : Cell := ⟨x.l == 0, x.b == 0, x.u == 0⟩
def orderViolation (x : Point) : Bool := x.l > x.b || x.b > x.u

theorem bad_implies_actual (x : Point) : supportViolation (zeroMask x) = true → orderViolation x = true := by
  cases x with
  | mk l b u =>
    simp [supportViolation, zeroMask, orderViolation]
    omega

theorem support_le_actual (xs : List Point) :
    violations (xs.map zeroMask) ≤ (xs.filter orderViolation).length := by
  induction xs with
  | nil => simp [violations]
  | cons x xs ih =>
    have h := bad_implies_actual x
    simp only [List.map_cons, violations, List.filter_cons] at *
    split <;> split <;> simp_all <;> omega

/-- The zero-count bound holds for any finite nonnegative integer triple. -/
theorem numeric_bound (xs : List Point) :
    zeroBound (lowerZeros (xs.map zeroMask)) (baseZeros (xs.map zeroMask))
      (upperZeros (xs.map zeroMask)) ≤ (xs.filter orderViolation).length := by
  exact Nat.le_trans (bound_sound (xs.map zeroMask)) (support_le_actual xs)

/-- Check host-supplied exact nonnegative values and declared summary counts. -/
def check (xs : List Point) (count low base high observed lowerBound : Nat) : Bool :=
  decide (xs.length = count ∧ lowerZeros (xs.map zeroMask) = low ∧
    baseZeros (xs.map zeroMask) = base ∧ upperZeros (xs.map zeroMask) = high ∧
    (xs.filter orderViolation).length = observed ∧ zeroBound low base high = lowerBound)

/-- Acceptance binds the supplied summaries to the proved numeric bound. -/
theorem check_sound (xs : List Point) (count low base high observed lowerBound : Nat)
    (accepted : check xs count low base high observed lowerBound = true) :
    xs.length = count ∧ lowerZeros (xs.map zeroMask) = low ∧
    baseZeros (xs.map zeroMask) = base ∧ upperZeros (xs.map zeroMask) = high ∧
    (xs.filter orderViolation).length = observed ∧
    zeroBound low base high = lowerBound ∧ lowerBound ≤ observed := by
  have h := of_decide_eq_true accepted
  have bound := numeric_bound xs
  unfold check at accepted
  rcases h with ⟨hcount, hlow, hbase, hhigh, hobserved, hbound⟩
  rw [hlow, hbase, hhigh, hobserved, hbound] at bound
  exact ⟨hcount, hlow, hbase, hhigh, hobserved, hbound, bound⟩


theorem canonical_succ (n a b c : Nat) : nestedSupport (n+1) a b c =
    nestedSupport n a b c ++ [⟨n < a, n < b, n < c⟩] := by
  simp [nestedSupport, List.range_succ]

theorem min_current (n a : Nat) : min n a = if n < a then n else a := by
  split <;> omega

theorem min_next (n a : Nat) : min (n+1) a = if n < a then n+1 else a := by
  split <;> omega

theorem canonical_counts (n a b c : Nat) :
    lowerZeros (nestedSupport n a b c) = min n a ∧
    baseZeros (nestedSupport n a b c) = min n b ∧
    upperZeros (nestedSupport n a b c) = min n c ∧
    violations (nestedSupport n a b c) = zeroBound (min n a) (min n b) (min n c) := by
  induction n with
  | zero => simp [nestedSupport, lowerZeros, baseZeros, upperZeros, violations, zeroBound]
  | succ n ih =>
    rw [canonical_succ]
    simp only [lowerZeros, baseZeros, upperZeros, violations, List.filter_append, List.length_append] at *
    by_cases ha : n < a <;> by_cases hb : n < b <;> by_cases hc : n < c <;>
      simp [ha, hb, hc, supportViolation, zeroBound, min_next, min_current,
        -List.filter_eq_nil_iff] at ih ⊢
    all_goals
      rcases ih with ⟨h1, h2, h3, h4⟩
      refine ⟨h1, h2, h3, ?_⟩
      first | exact h4 | omega

def witnessPoint (x : Cell) : Point := ⟨if x.l then 0 else 1, if x.b then 0 else 1, if x.u then 0 else 1⟩
theorem mask_witness (x : Cell) : zeroMask (witnessPoint x) = x := by
  cases x with
  | mk l b u => cases l <;> cases b <;> cases u <;> decide

theorem actual_witness (x : Cell) : orderViolation (witnessPoint x) = supportViolation x := by
  cases x with
  | mk l b u => cases l <;> cases b <;> cases u <;> decide

theorem witness_masks (xs : List Cell) : (xs.map witnessPoint).map zeroMask = xs := by
  simp [List.map_map, Function.comp_def, mask_witness]

theorem witness_actual (xs : List Cell) : ((xs.map witnessPoint).filter orderViolation).length = violations xs := by
  simp [violations, List.filter_map, Function.comp_def, actual_witness]

/-- Nested zero supports attain the bound with 0/1 values, not measured amounts. -/
theorem sharp (n a b c : Nat) (ha : a ≤ n) (hb : b ≤ n) (hc : c ≤ n) :
    ∃ xs : List Point,
      xs.length = n ∧
      lowerZeros (xs.map zeroMask) = a ∧ baseZeros (xs.map zeroMask) = b ∧ upperZeros (xs.map zeroMask) = c ∧
      (xs.filter orderViolation).length = zeroBound a b c := by
  refine ⟨(nestedSupport n a b c).map witnessPoint, ?_, ?_⟩
  · simp [nestedSupport]
  · rw [witness_masks, witness_actual]
    simpa [Nat.min_eq_right ha, Nat.min_eq_right hb, Nat.min_eq_right hc] using canonical_counts n a b c
end Pollenomics.HydeScenarioSupport

namespace Pollenomics.HydeScenarioSupport

structure OrderedPoint (α : Type) where
  lower : α
  base : α
  upper : α

variable {α : Type} [OfNat α 0] [DecidableEq α] [LT α] [DecidableRel (fun a b : α => a < b)]

def orderedMask (x : OrderedPoint α) : Cell :=
  ⟨decide (x.lower = 0), decide (x.base = 0), decide (x.upper = 0)⟩
def orderedViolation (x : OrderedPoint α) : Bool :=
  decide (x.base < x.lower ∨ x.upper < x.base)

theorem ordered_support_implies_violation (x : OrderedPoint α)
    (lowerPositive : x.lower ≠ 0 → 0 < x.lower)
    (basePositive : x.base ≠ 0 → 0 < x.base)
    (h : supportViolation (orderedMask x) = true) : orderedViolation x = true := by
  by_cases hl : x.lower = 0 <;> by_cases hb : x.base = 0 <;> by_cases hu : x.upper = 0 <;>
    simp [supportViolation, orderedMask, orderedViolation, hl, hb, hu] at h ⊢
  all_goals first | exact lowerPositive hl | exact basePositive hb | exact Or.inl (lowerPositive hl) | exact Or.inr (basePositive hb)


theorem ordered_support_le_actual (xs : List (OrderedPoint α))
    (positive : ∀ x ∈ xs, (x.lower ≠ 0 → 0 < x.lower) ∧ (x.base ≠ 0 → 0 < x.base)) :
    violations (xs.map orderedMask) ≤ (xs.filter orderedViolation).length := by
  induction xs with
  | nil => simp [violations]
  | cons x xs ih =>
    have hp := positive x (by simp)
    have h := ordered_support_implies_violation x hp.1 hp.2
    have ht : ∀ y ∈ xs, (y.lower ≠ 0 → 0 < y.lower) ∧ (y.base ≠ 0 → 0 < y.base) := by
      intro y hy
      exact positive y (by simp [hy])
    have bound := ih ht
    simp only [List.map_cons, violations, List.filter_cons] at *
    split <;> split <;> simp_all <;> omega

/-- All supplied values have the nonnegative-zero property; no linear-order axiom is assumed. -/
theorem ordered_numeric_bound (xs : List (OrderedPoint α))
    (positive : ∀ x ∈ xs, (x.lower ≠ 0 → 0 < x.lower) ∧ (x.base ≠ 0 → 0 < x.base)) :
    zeroBound (lowerZeros (xs.map orderedMask)) (baseZeros (xs.map orderedMask))
      (upperZeros (xs.map orderedMask)) ≤ (xs.filter orderedViolation).length := by
  exact Nat.le_trans (bound_sound (xs.map orderedMask)) (ordered_support_le_actual xs positive)
end Pollenomics.HydeScenarioSupport
