import Lean

namespace Pollenomics.FinitePanelNormalization

/-- Exact common-denominator normalization on an ordered nonnegative weight axis. -/
def Panel (weights : List Nat) (total : Nat) : Prop :=
  weights ≠ [] ∧ total = weights.sum ∧ 0 < total

/-- Every nonnegative weight is bounded by the sum of the axis. -/
theorem member_le_sum (weights : List Nat) (x : Nat)
    (member : x ∈ weights) : x ≤ weights.sum := by
  induction weights with
  | nil => simp at member
  | cons a tail ih =>
    simp only [List.mem_cons] at member
    simp only [List.sum_cons]
    cases member with
    | inl eq => subst x; omega
    | inr mem => have h := ih mem; omega

/-- Every normalized numerator is bounded by its positive common denominator. -/
theorem member_le_total (weights : List Nat) (total x : Nat)
    (panel : Panel weights total) (member : x ∈ weights) : x ≤ total := by
  rw [panel.2.1]
  exact member_le_sum weights x member

/-- A supplied rational share for one weight has a unique value by cross multiplication. -/
theorem share_unique (weight total num₁ den₁ num₂ den₂ : Nat)
    (positive : 0 < total)
    (first : num₁ * total = weight * den₁)
    (second : num₂ * total = weight * den₂) :
    num₁ * den₂ = num₂ * den₁ := by
  apply Nat.eq_of_mul_eq_mul_right positive
  calc
    (num₁ * den₂) * total = (num₁ * total) * den₂ := by simp [Nat.mul_comm, Nat.mul_left_comm]
    _ = (weight * den₁) * den₂ := by rw [first]
    _ = (weight * den₂) * den₁ := by simp [Nat.mul_comm, Nat.mul_left_comm]
    _ = (num₂ * total) * den₁ := by rw [second]
    _ = (num₂ * den₁) * total := by simp [Nat.mul_comm, Nat.mul_left_comm]

/-- Permuting an ordered axis preserves its exact total. -/
theorem perm_sum {a b : List Nat} (p : a.Perm b) : a.sum = b.sum := by
  induction p with
  | nil => rfl
  | cons x p ih => simp [ih]
  | swap x y l => simp [Nat.add_left_comm]
  | trans p q ih₁ ih₂ => exact ih₁.trans ih₂

/-- Simultaneous axis permutation preserves panel admission. -/
theorem perm_panel {a b : List Nat} (p : a.Perm b) (total : Nat)
    (panel : Panel a total) : Panel b total := by
  obtain ⟨nonempty, sum, positive⟩ := panel
  refine ⟨?_, ?_, positive⟩
  · intro empty
    have length := p.length_eq
    rw [empty] at length
    cases a with
    | nil => exact nonempty rfl
    | cons head tail => simp at length
  · rw [← perm_sum p]
    exact sum

/-- A common count scale commutes with the sum of represented weights. -/
theorem sum_scaled (weights : List Nat) (scale : Nat) :
    (weights.map (fun w => scale * w)).sum = scale * weights.sum := by
  induction weights with
  | nil => simp
  | cons x tail ih => simp [ih, Nat.mul_add]

/-- Common positive scaling preserves each normalized share as an exact ratio. -/
theorem common_scale (weight total scale : Nat) :
    (scale * weight) * total = weight * (scale * total) := by
  simp [Nat.mul_comm, Nat.mul_left_comm]

/-- Finite sums preserve a shared exact response/count relation. -/
theorem response_sum (rows : List α) (forward count : α → Nat) (scale : Nat)
    (relation : ∀ row ∈ rows, forward row = scale * count row) :
    (rows.map forward).sum = scale * (rows.map count).sum := by
  induction rows with
  | nil => simp
  | cons row tail ih =>
    have first := relation row (by simp)
    have rest : ∀ item ∈ tail, forward item = scale * count item := by
      intro item member
      exact relation item (by simp [member])
    simp only [List.map_cons, List.sum_cons]
    rw [first, ih rest, Nat.mul_add]

/-- Closing a forward response that is proportional to the counts recovers their share. -/
theorem inverse_forward (rows : List α) (forward count : α → Nat) (scale : Nat)
    (relation : ∀ row ∈ rows, forward row = scale * count row)
    (row : α) (member : row ∈ rows) :
    forward row * (rows.map count).sum = count row * (rows.map forward).sum := by
  rw [relation row member, response_sum rows forward count scale relation]
  simp [Nat.mul_left_comm, Nat.mul_assoc]

/-- One ordered source taxon, its exact response factors and supplied share. -/
structure Entry where
  id : String
  count : Nat
  ppeNum : Nat
  ppeDen : Nat
  depositionNum : Nat
  depositionDen : Nat
  weight : Nat
  shareNum : Nat
  shareDen : Nat
  deriving Lean.FromJson

def entryValid (scale total : Nat) (e : Entry) : Bool :=
  decide (e.id ≠ "" ∧ 0 < e.ppeNum ∧ 0 < e.ppeDen ∧
    0 < e.depositionNum ∧ 0 < e.depositionDen ∧ 0 < e.shareDen ∧
    e.weight * e.ppeNum * e.depositionNum =
      e.count * e.ppeDen * e.depositionDen * scale ∧
    e.shareNum * total = e.weight * e.shareDen)

/-- Check exact weight and share relations on a bounded, uniquely named axis. -/
def panelCheck (entries : List Entry) (scale total : Nat) : Bool :=
  decide (entries ≠ [] ∧ entries.length ≤ 64 ∧
    (entries.map (fun e => e.id)).Nodup ∧ 0 < scale ∧ 0 < total ∧
    total = (entries.map (fun e => e.weight)).sum ∧
    entries.all (entryValid scale total) = true)

/-- An accepted panel has its declared exact closure and per-taxon relations. -/
theorem panelCheck_sound (entries : List Entry) (scale total : Nat)
    (accepted : panelCheck entries scale total = true) :
    entries ≠ [] ∧ entries.length ≤ 64 ∧
    (entries.map (fun e => e.id)).Nodup ∧ 0 < scale ∧ 0 < total ∧
    total = (entries.map (fun e => e.weight)).sum ∧
    entries.all (entryValid scale total) = true := by
  exact of_decide_eq_true accepted

/-- Permuting complete taxon records preserves the checked shares and admission. -/
theorem panelCheck_permuted {left right : List Entry} (p : left.Perm right)
    (scale total : Nat) (accepted : panelCheck left scale total = true) :
    panelCheck right scale total = true := by
  obtain ⟨nonempty, size, unique, scalePositive, totalPositive, sum, valid⟩ :=
    panelCheck_sound left scale total accepted
  have rightNonempty : right ≠ [] := by
    intro empty
    have lengths := p.length_eq
    rw [empty] at lengths
    cases left with
    | nil => exact nonempty rfl
    | cons head tail => simp at lengths
  have rightSize : right.length ≤ 64 := by rw [← p.length_eq]; exact size
  have rightUnique : (right.map (fun e => e.id)).Nodup :=
    ((p.map (fun e => e.id)).nodup_iff).mp unique
  have rightSum : total = (right.map (fun e => e.weight)).sum := by
    rw [← perm_sum (p.map (fun e => e.weight))]
    exact sum
  have rightValid : right.all (entryValid scale total) = true := by
    rw [← p.all_eq]
    exact valid
  unfold panelCheck
  exact decide_eq_true ⟨rightNonempty, rightSize, rightUnique, scalePositive,
    totalPositive, rightSum, rightValid⟩

end Pollenomics.FinitePanelNormalization
