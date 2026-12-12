import Lean

namespace Pollenomics.TwoTaxonRelabel

/-- Index every possible net displacement with magnitude below the budget. -/
def shifted (k : Nat) (i : Fin (2*k+1)) : Int := (i.val : Int) - (k : Int)

/-- A net change transfers counts within one panel and keeps both nonnegative. -/
def valid (a b : Nat) (x : Int) : Prop := -(a : Int) ≤ x ∧ x ≤ (b : Int)

/-- Cross-product difference of the two panel shares after net transfers. -/
def determinant (a b c d : Nat) (x y : Int) : Int :=
  ((a : Int) + x) * ((d : Int) - y) - ((c : Int) + y) * ((b : Int) - x)

def retains (a b c d : Nat) (x y : Int) : Prop :=
  (determinant a b c d 0 0 > 0 ∧ determinant a b c d x y > 0) ∨
  (determinant a b c d 0 0 < 0 ∧ determinant a b c d x y < 0)

instance (a b : Nat) (x : Int) : Decidable (valid a b x) := by
  unfold valid
  infer_instance

instance (a b c d : Nat) (x y : Int) : Decidable (retains a b c d x y) := by
  unfold retains determinant
  infer_instance

/-- Exhaustively check each feasible net displacement costing less than k. -/
def noCheaper (a b c d k : Nat) : Prop :=
  ∀ i j : Fin (2*k+1),
    let x := shifted k i
    let y := shifted k j
    valid a b x → valid c d y → x.natAbs + y.natAbs < k → retains a b c d x y

instance (a b c d k : Nat) : Decidable (noCheaper a b c d k) := by
  unfold noCheaper retains valid determinant shifted
  infer_instance

/-- Check positive panels, an initial strict direction, and a net witness. -/
def minimumCheck (a b c d k : Nat) (x y : Int) : Bool :=
  decide (0 < a + b ∧ 0 < c + d ∧ determinant a b c d 0 0 ≠ 0 ∧
    noCheaper a b c d k ∧ valid a b x ∧ valid c d y ∧
    x.natAbs + y.natAbs = k ∧ ¬ retains a b c d x y)

theorem minimumCheck_sound (a b c d k : Nat) (x y : Int)
    (h : minimumCheck a b c d k x y = true) :
    0 < a + b ∧ 0 < c + d ∧ determinant a b c d 0 0 ≠ 0 ∧
    noCheaper a b c d k ∧ valid a b x ∧ valid c d y ∧
    x.natAbs + y.natAbs = k ∧ ¬ retains a b c d x y := by
  exact of_decide_eq_true h

theorem represent (k : Nat) (x : Int) (h : x.natAbs < k) :
    ∃ i : Fin (2*k+1), shifted k i = x := by
  have low : 0 ≤ x + (k : Int) := by omega
  have high : (x + (k : Int)).toNat < 2*k+1 := by omega
  refine ⟨⟨(x + (k : Int)).toNat, high⟩, ?_⟩
  simp [shifted, Int.toNat_of_nonneg low]

theorem minimum_global (a b c d k : Nat) (x y : Int)
    (checked : noCheaper a b c d k)
    (hx : valid a b x) (hy : valid c d y)
    (cost : x.natAbs + y.natAbs < k) : retains a b c d x y := by
  have hxk : x.natAbs < k := by omega
  have hyk : y.natAbs < k := by omega
  obtain ⟨i, hi⟩ := represent k x hxk
  obtain ⟨j, hj⟩ := represent k y hyk
  have result := checked i j
  rw [hi, hj] at result
  exact result hx hy cost

/-- A single grain moves between taxa within the indicated window. -/
inductive Edit where
  | youngerUp | youngerDown | olderUp | olderDown

def first : List Edit → Int
  | [] => 0
  | .youngerUp :: xs => 1 + first xs
  | .youngerDown :: xs => -1 + first xs
  | _ :: xs => first xs

def second : List Edit → Int
  | [] => 0
  | .olderUp :: xs => 1 + second xs
  | .olderDown :: xs => -1 + second xs
  | _ :: xs => second xs

/-- The net distance never exceeds the number of individual edits. -/
theorem net_cost (xs : List Edit) : (first xs).natAbs + (second xs).natAbs ≤ xs.length := by
  induction xs with
  | nil => simp [first, second]
  | cons x xs ih =>
    cases x with
    | youngerUp =>
      have h := Int.natAbs_add_le 1 (first xs)
      simp only [first, second, List.length_cons]
      simp at h
      omega
    | youngerDown =>
      have h := Int.natAbs_add_le (-1) (first xs)
      simp only [first, second, List.length_cons]
      simp at h
      omega
    | olderUp =>
      have h := Int.natAbs_add_le 1 (second xs)
      simp only [first, second, List.length_cons]
      simp at h
      omega
    | olderDown =>
      have h := Int.natAbs_add_le (-1) (second xs)
      simp only [first, second, List.length_cons]
      simp at h
      omega

/-- No cheaper sequence of single-grain panel relabels changes the strict direction. -/
theorem no_shorter_sequence (a b c d k : Nat) (edits : List Edit)
    (checked : noCheaper a b c d k)
    (youngerValid : valid a b (first edits)) (olderValid : valid c d (second edits))
    (shorter : edits.length < k) : retains a b c d (first edits) (second edits) := by
  apply minimum_global a b c d k (first edits) (second edits) checked youngerValid olderValid
  have bound := net_cost edits
  omega

end Pollenomics.TwoTaxonRelabel
