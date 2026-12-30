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

/-- Shares using the common panel denominator close exactly to one. -/
theorem common_denominator_closure (entries : List Entry) (scale total : Nat)
    (accepted : panelCheck entries scale total = true)
    (common : ∀ e ∈ entries, e.shareDen = total) :
    (entries.map (fun e => e.shareNum)).sum = total := by
  obtain ⟨_, _, _, _, positive, sum, valid⟩ :=
    panelCheck_sound entries scale total accepted
  have same : entries.map (fun e => e.shareNum) = entries.map (fun e => e.weight) := by
    apply List.map_congr_left
    intro e member
    have checked := (List.all_eq_true.mp valid) e member
    unfold entryValid at checked
    have relation := (of_decide_eq_true checked).2.2.2.2.2.2.2
    apply Nat.mul_right_cancel positive
    simpa [common e member] using relation
  rw [same, ← sum]

/-- Add represented rational shares without reducing their denominators. -/
def shareSum : List Entry → Nat × Nat
  | [] => (0, 1)
  | e :: rest =>
    let tail := shareSum rest
    (e.shareNum * tail.2 + tail.1 * e.shareDen, e.shareDen * tail.2)

/-- The encoded sum retains every individual share equation at a common scale. -/
theorem shareSum_relation (entries : List Entry) (total : Nat)
    (relations : ∀ e ∈ entries, e.shareNum * total = e.weight * e.shareDen) :
    (shareSum entries).1 * total = (shareSum entries).2 * (entries.map (·.weight)).sum := by
  induction entries with
  | nil => simp [shareSum]
  | cons e rest ih =>
    have first := relations e (by simp)
    have remaining : ∀ row ∈ rest, row.shareNum * total = row.weight * row.shareDen := by
      intro row member
      exact relations row (by simp [member])
    have tail := ih remaining
    simp only [shareSum, List.map_cons, List.sum_cons]
    calc
      (e.shareNum * (shareSum rest).2 + (shareSum rest).1 * e.shareDen) * total =
          (e.shareNum * total) * (shareSum rest).2 +
            ((shareSum rest).1 * total) * e.shareDen := by
              simp [Nat.mul_add, Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm]
      _ = (e.weight * e.shareDen) * (shareSum rest).2 +
            ((shareSum rest).2 * (rest.map (·.weight)).sum) * e.shareDen := by
              rw [first, tail]
      _ = (e.shareDen * (shareSum rest).2) *
            (e.weight + (rest.map (·.weight)).sum) := by
              simp [Nat.mul_add, Nat.mul_assoc, Nat.mul_comm]

/-- A finite sum of positive represented denominators has positive denominator. -/
theorem shareSum_den_positive (entries : List Entry)
    (positive : ∀ e ∈ entries, 0 < e.shareDen) : 0 < (shareSum entries).2 := by
  induction entries with
  | nil => simp [shareSum]
  | cons e rest ih =>
    have first := positive e (by simp)
    have remaining : ∀ row ∈ rest, 0 < row.shareDen := by
      intro row member
      exact positive row (by simp [member])
    simp only [shareSum]
    exact Nat.mul_pos first (ih remaining)

/-- Every admitted set of represented shares sums exactly to one, even when
    its positive share denominators differ. -/
theorem arbitrary_denominator_closure (entries : List Entry) (scale total : Nat)
    (accepted : panelCheck entries scale total = true) :
    0 < (shareSum entries).2 ∧ (shareSum entries).1 = (shareSum entries).2 := by
  obtain ⟨_, _, _, _, totalPositive, sum, valid⟩ := panelCheck_sound entries scale total accepted
  have relations : ∀ e ∈ entries, e.shareNum * total = e.weight * e.shareDen := by
    intro e member
    have checked := (List.all_eq_true.mp valid) e member
    unfold entryValid at checked
    exact (of_decide_eq_true checked).2.2.2.2.2.2.2
  have positive : ∀ e ∈ entries, 0 < e.shareDen := by
    intro e member
    have checked := (List.all_eq_true.mp valid) e member
    unfold entryValid at checked
    exact (of_decide_eq_true checked).2.2.2.2.2.1
  refine ⟨shareSum_den_positive entries positive, ?_⟩
  apply Nat.mul_right_cancel totalPositive
  have relation := shareSum_relation entries total relations
  rw [← sum] at relation
  exact relation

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

/-- Scale the original counts and exact weights while preserving supplied shares. -/
def scaledEntry (e : Entry) (k : Nat) : Entry :=
  { e with count := k * e.count, weight := k * e.weight }

theorem entryValid_scaled (e : Entry) (scale total k : Nat)
    (valid : entryValid scale total e = true) :
    entryValid scale (k * total) (scaledEntry e k) = true := by
  unfold entryValid at valid ⊢
  obtain ⟨id, a, b, c, d, den, weight, share⟩ := of_decide_eq_true valid
  apply decide_eq_true
  refine ⟨id, a, b, c, d, den, ?_, ?_⟩
  · change (k * e.weight) * e.ppeNum * e.depositionNum =
      (k * e.count) * e.ppeDen * e.depositionDen * scale
    have h := congrArg (fun x : Nat => k * x) weight
    simpa only [Nat.mul_assoc] using h
  · change e.shareNum * (k * total) = (k * e.weight) * e.shareDen
    have h := congrArg (fun x : Nat => k * x) share
    simpa only [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm] using h

/-- Scaling every count by the same positive integer preserves admission and shares. -/
theorem panelCheck_scaled (entries : List Entry) (scale total k : Nat)
    (kPositive : 0 < k) (accepted : panelCheck entries scale total = true) :
    panelCheck (entries.map (fun e => scaledEntry e k)) scale (k * total) = true := by
  obtain ⟨nonempty, size, unique, scalePositive, totalPositive, totalEq, valid⟩ :=
    panelCheck_sound entries scale total accepted
  have mappedNonempty : entries.map (fun e => scaledEntry e k) ≠ [] := by
    intro empty
    apply nonempty
    exact List.map_eq_nil_iff.mp empty
  have mappedUnique : ((entries.map (fun e => scaledEntry e k)).map (fun e => e.id)).Nodup := by
    simpa only [List.map_map] using unique
  have mappedValid : (entries.map (fun e => scaledEntry e k)).all (entryValid scale (k * total)) = true := by
    simp only [List.all_eq_true, List.mem_map]
    intro item existsEntry
    obtain ⟨e, member, eq⟩ := existsEntry
    subst item
    apply entryValid_scaled
    exact (List.all_eq_true.mp valid) e member
  unfold panelCheck
  apply decide_eq_true
  refine ⟨mappedNonempty, ?_, mappedUnique, scalePositive, Nat.mul_pos kPositive totalPositive, ?_, mappedValid⟩
  · simpa only [List.length_map] using size
  · simp only [List.map_map]
    change k * total = (entries.map (fun e => k * e.weight)).sum
    have hs := sum_scaled (entries.map (fun e => e.weight)) k
    simp only [List.map_map, Function.comp_def] at hs
    rw [hs]
    exact congrArg (fun x => k * x) totalEq

/-- Apply a common positive rational PPE scale, preserving each represented share. -/
def productivityScaledEntry (e : Entry) (num den : Nat) : Entry :=
  { e with ppeNum := num * e.ppeNum, ppeDen := den * e.ppeDen, weight := den * e.weight }

theorem entryValid_productivityScaled (e : Entry) (scale total num den : Nat)
    (hn : 0 < num) (hd : 0 < den) (valid : entryValid scale total e = true) :
    entryValid (num * scale) (den * total) (productivityScaledEntry e num den) = true := by
  unfold entryValid at valid ⊢
  obtain ⟨id, a, b, c, d, shareDen, weight, share⟩ := of_decide_eq_true valid
  apply decide_eq_true
  refine ⟨id, Nat.mul_pos hn a, Nat.mul_pos hd b, c, d, shareDen, ?_, ?_⟩
  · change (den * e.weight) * (num * e.ppeNum) * e.depositionNum =
      e.count * (den * e.ppeDen) * e.depositionDen * (num * scale)
    have h := congrArg (fun x : Nat => den * num * x) weight
    simpa only [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm] using h
  · change e.shareNum * (den * total) = (den * e.weight) * e.shareDen
    have h := congrArg (fun x : Nat => den * x) share
    simpa only [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm] using h

/-- The same positive rational PPE scale on every axis preserves panel admission. -/
theorem panelCheck_productivityScaled (entries : List Entry) (scale total num den : Nat)
    (hn : 0 < num) (hd : 0 < den) (accepted : panelCheck entries scale total = true) :
    panelCheck (entries.map (fun e => productivityScaledEntry e num den))
      (num * scale) (den * total) = true := by
  obtain ⟨nonempty, size, unique, scalePositive, totalPositive, totalEq, valid⟩ :=
    panelCheck_sound entries scale total accepted
  have mappedNonempty : entries.map (fun e => productivityScaledEntry e num den) ≠ [] :=
    fun h => nonempty (List.map_eq_nil_iff.mp h)
  have mappedUnique : ((entries.map (fun e => productivityScaledEntry e num den)).map
      (fun e => e.id)).Nodup := by
    simpa only [List.map_map] using unique
  have mappedValid : (entries.map (fun e => productivityScaledEntry e num den)).all
      (entryValid (num * scale) (den * total)) = true := by
    simp only [List.all_eq_true, List.mem_map]
    intro item existsEntry
    obtain ⟨e, member, eq⟩ := existsEntry
    subst item
    exact entryValid_productivityScaled e scale total num den hn hd
      ((List.all_eq_true.mp valid) e member)
  unfold panelCheck
  apply decide_eq_true
  refine ⟨mappedNonempty, ?_, mappedUnique, Nat.mul_pos hn scalePositive,
    Nat.mul_pos hd totalPositive, ?_, mappedValid⟩
  · simpa only [List.length_map] using size
  · simp only [List.map_map]
    change den * total = (entries.map (fun e => den * e.weight)).sum
    have hs := sum_scaled (entries.map (fun e => e.weight)) den
    simp only [List.map_map, Function.comp_def] at hs
    rw [hs]
    exact congrArg (fun x => den * x) totalEq

theorem entry_inverse_forward (e : Entry) (scale total : Nat)
    (valid : entryValid scale total e = true) :
    (e.shareNum * e.ppeNum * e.depositionNum) * total =
      (e.count * scale) * (e.shareDen * e.ppeDen * e.depositionDen) := by
  unfold entryValid at valid
  obtain ⟨_, _, _, _, _, _, weight, share⟩ := of_decide_eq_true valid
  calc
    (e.shareNum * e.ppeNum * e.depositionNum) * total =
        (e.shareNum * total) * (e.ppeNum * e.depositionNum) := by
          simp only [Nat.mul_comm, Nat.mul_left_comm]
    _ = (e.weight * e.shareDen) * (e.ppeNum * e.depositionNum) := by rw [share]
    _ = (e.weight * e.ppeNum * e.depositionNum) * e.shareDen := by
          simp only [Nat.mul_comm, Nat.mul_left_comm]
    _ = (e.count * e.ppeDen * e.depositionDen * scale) * e.shareDen := by rw [weight]
    _ = (e.count * scale) * (e.shareDen * e.ppeDen * e.depositionDen) := by
          simp only [Nat.mul_comm, Nat.mul_left_comm]

def forwardNumerator (e : Entry) : Nat := e.shareNum * e.ppeNum * e.depositionNum
def forwardDenominator (e : Entry) : Nat := e.shareDen * e.ppeDen * e.depositionDen

theorem entry_forward_common_scale (e : Entry) (scale total common forward : Nat)
    (valid : entryValid scale total e = true)
    (representation : forward * forwardDenominator e = forwardNumerator e * common) :
    forward * total = (scale * common) * e.count := by
  have original := valid
  unfold entryValid at valid
  obtain ⟨_, _, ppeDenPositive, _, depDenPositive, shareDenPositive, _, _⟩ :=
    of_decide_eq_true valid
  have denPositive : 0 < forwardDenominator e := by
    unfold forwardDenominator
    exact Nat.mul_pos (Nat.mul_pos shareDenPositive ppeDenPositive) depDenPositive
  have forwardRelation : forwardNumerator e * total = (e.count * scale) * forwardDenominator e := by
    exact entry_inverse_forward e scale total original
  apply Nat.eq_of_mul_eq_mul_right denPositive
  calc
    (forward * total) * forwardDenominator e =
        (forward * forwardDenominator e) * total := by
          ac_rfl
    _ = (forwardNumerator e * common) * total := by rw [representation]
    _ = (forwardNumerator e * total) * common := by
          simp only [Nat.mul_comm, Nat.mul_left_comm]
    _ = ((e.count * scale) * forwardDenominator e) * common := by
          rw [forwardRelation]
    _ = ((scale * common) * e.count) * forwardDenominator e := by
          ac_rfl

/-- Normalizing any exact common-scale forward vector recovers count shares. -/
theorem panel_inverse_forward (entries : List Entry) (scale total common : Nat)
    (forward : Entry → Nat) (accepted : panelCheck entries scale total = true)
    (represented : ∀ e ∈ entries,
      forward e * forwardDenominator e = forwardNumerator e * common)
    (row : Entry) (member : row ∈ entries) :
    forward row * (entries.map (fun e => e.count)).sum =
      row.count * (entries.map forward).sum := by
  obtain ⟨_, _, _, _, totalPositive, _, valid⟩ :=
    panelCheck_sound entries scale total accepted
  have relation : ∀ e ∈ entries, forward e * total = (scale * common) * e.count := by
    intro e he
    exact entry_forward_common_scale e scale total common (forward e)
      ((List.all_eq_true.mp valid) e he) (represented e he)
  have h := inverse_forward entries (fun e => forward e * total) (fun e => e.count)
    (scale * common) relation row member
  have hs := sum_scaled (entries.map forward) total
  simp only [List.map_map, Function.comp_def] at hs
  have sums : (entries.map (fun e => forward e * total)).sum =
      total * (entries.map forward).sum := by
    simpa only [Nat.mul_comm] using hs
  rw [sums] at h
  apply Nat.eq_of_mul_eq_mul_right totalPositive
  simpa only [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm] using h

/-- Positive counts and common encoding imply positive forward mass. -/
theorem panel_forward_total_positive (entries : List Entry) (scale total common : Nat)
    (forward : Entry → Nat) (accepted : panelCheck entries scale total = true)
    (represented : ∀ e ∈ entries,
      forward e * forwardDenominator e = forwardNumerator e * common)
    (commonPositive : 0 < common) (countPositive : 0 < (entries.map (fun e => e.count)).sum) :
    0 < (entries.map forward).sum := by
  obtain ⟨_, _, _, scalePositive, _, _, valid⟩ :=
    panelCheck_sound entries scale total accepted
  have relation : ∀ e ∈ entries, forward e * total = (scale * common) * e.count := by
    intro e he
    exact entry_forward_common_scale e scale total common (forward e)
      ((List.all_eq_true.mp valid) e he) (represented e he)
  have summed := response_sum entries (fun e => forward e * total) (fun e => e.count)
    (scale * common) relation
  have hs := sum_scaled (entries.map forward) total
  simp only [List.map_map, Function.comp_def] at hs
  have sums : (entries.map (fun e => forward e * total)).sum =
      total * (entries.map forward).sum := by
    simpa only [Nat.mul_comm] using hs
  rw [sums] at summed
  have positive : 0 < total * (entries.map forward).sum := by
    rw [summed]
    exact Nat.mul_pos (Nat.mul_pos scalePositive commonPositive) countPositive
  exact Nat.pos_of_mul_pos_left positive

theorem list_sum_pos (values : List Nat) :
    0 < values.sum ↔ ∃ x ∈ values, 0 < x := by
  induction values with
  | nil => simp
  | cons value tail ih =>
    simp only [List.sum_cons]
    constructor
    · intro positive
      by_cases valuePositive : 0 < value
      · exact ⟨value, by simp, valuePositive⟩
      · have tailPositive : 0 < tail.sum := by omega
        obtain ⟨x, member, xPositive⟩ := ih.mp tailPositive
        exact ⟨x, by simp [member], xPositive⟩
    · intro h
      obtain ⟨x, member, xPositive⟩ := h
      simp only [List.mem_cons] at member
      cases member with
      | inl equality => subst x; omega
      | inr inTail => have tailPositive := ih.mpr ⟨x, inTail, xPositive⟩; omega

/-- Positive checked weight total forces at least one positive input count. -/
theorem panel_count_total_positive (entries : List Entry) (scale total : Nat)
    (accepted : panelCheck entries scale total = true) :
    0 < (entries.map (fun e => e.count)).sum := by
  obtain ⟨_, _, _, _, totalPositive, totalEq, valid⟩ :=
    panelCheck_sound entries scale total accepted
  have weightSumPositive : 0 < (entries.map (fun e => e.weight)).sum := by
    rw [← totalEq]
    exact totalPositive
  obtain ⟨_, weightMember, weightPositive⟩ := (list_sum_pos _).mp weightSumPositive
  obtain ⟨e, member, equality⟩ := List.mem_map.mp weightMember
  subst equality
  have entry := (List.all_eq_true.mp valid) e member
  unfold entryValid at entry
  obtain ⟨_, ppePositive, _, depPositive, _, _, weightEq, _⟩ := of_decide_eq_true entry
  have countPositive : 0 < e.count := by
    by_cases zero : e.count = 0
    · have positive : 0 < e.weight * e.ppeNum * e.depositionNum :=
        Nat.mul_pos (Nat.mul_pos weightPositive ppePositive) depPositive
      rw [weightEq, zero] at positive
      simp at positive
    · omega
  apply (list_sum_pos _).mpr
  exact ⟨e.count, List.mem_map.mpr ⟨e, member, rfl⟩, countPositive⟩


end Pollenomics.FinitePanelNormalization
