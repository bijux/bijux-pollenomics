import Pollenomics.Propagation.DeepestResolutionAction

namespace Pollenomics.Deepest

def resolveSelected : List Cell → List Bool → List Cell
  | [], _ => []
  | cells, [] => cells
  | .unknown :: cs, true :: bs => .zero :: resolveSelected cs bs
  | c :: cs, _ :: bs => c :: resolveSelected cs bs

def pendingCount : List Cell → List Bool → Nat
  | [], _ => 0
  | cells, [] => unknownBefore cells
  | .positive :: _, _ => 0
  | .zero :: cs, _ :: bs => pendingCount cs bs
  | .unknown :: cs, true :: bs => pendingCount cs bs
  | .unknown :: cs, false :: bs => 1 + pendingCount cs bs

theorem resolveSelected_reported (cells : List Cell) (mask : List Bool) :
    firstReported (resolveSelected cells mask) = firstReported cells := by
  induction cells generalizing mask with
  | nil => cases mask <;> rfl
  | cons c cs ih =>
    cases mask with
    | nil => rfl
    | cons b bs => cases c <;> cases b <;> simp [resolveSelected, firstReported, ih]

theorem pendingCount_exact (cells : List Cell) (mask : List Bool) :
    unknownBefore (resolveSelected cells mask) = pendingCount cells mask := by
  induction cells generalizing mask with
  | nil => cases mask <;> rfl
  | cons c cs ih =>
    cases mask with
    | nil => rfl
    | cons b bs => cases c <;> cases b <;> simp [resolveSelected, pendingCount, unknownBefore, ih]

theorem selected_unique_iff (cells : List Cell) (mask : List Bool) (index : Nat)
    (reported : firstReported cells = some index) :
    possibilities (resolveSelected cells mask) = [some index] ↔ pendingCount cells mask = 0 := by
  have still : firstReported (resolveSelected cells mask) = some index := by
    rw [resolveSelected_reported]
    exact reported
  rw [unique_reported_iff _ _ still, pendingCount_exact]

def everyEarlierSelected (cells : List Cell) (mask : List Bool) : Prop :=
  ∀ index ∈ earlierUnknownIndices cells, mask[index]?.getD false = true

theorem pending_zero_iff_selected (cells : List Cell) (mask : List Bool) :
    pendingCount cells mask = 0 ↔ everyEarlierSelected cells mask := by
  induction cells generalizing mask with
  | nil => simp [pendingCount, everyEarlierSelected, earlierUnknownIndices]
  | cons c cs ih =>
    cases c with
    | positive =>
      cases mask <;> simp [pendingCount, unknownBefore, everyEarlierSelected, earlierUnknownIndices]
    | zero =>
      cases mask with
      | nil =>
        simp only [pendingCount, unknownBefore, everyEarlierSelected, earlierUnknownIndices,
          List.getElem?_nil, Option.getD_none, Bool.false_eq_true]
        rw [← count_earlier_unknowns]
        constructor
        · intro length index member
          have empty := List.length_eq_zero_iff.mp length
          simp [empty] at member
        · intro absent
          cases eq : earlierUnknownIndices cs with
          | nil => simp
          | cons head tail =>
            exfalso
            apply absent (head + 1)
            rw [eq]
            exact List.mem_map.mpr ⟨head, List.mem_cons_self, rfl⟩
      | cons b bs =>
        simp only [pendingCount, everyEarlierSelected, earlierUnknownIndices, List.mem_map]
        constructor
        · intro zero index mem
          obtain ⟨j, hj, eq⟩ := mem
          subst index
          simpa using (ih bs).mp zero j hj
        · intro all
          apply (ih bs).mpr
          intro j hj
          have := all (j+1) ⟨j, hj, rfl⟩
          simpa using this
    | unknown =>
      cases mask with
      | nil =>
        constructor
        · simp [pendingCount, unknownBefore]
        · intro all
          have bad := all 0 (by simp [earlierUnknownIndices])
          simp at bad
      | cons b bs =>
        cases b with
        | false => simp [pendingCount, everyEarlierSelected, earlierUnknownIndices]
        | true =>
          simp only [pendingCount, everyEarlierSelected, earlierUnknownIndices, List.mem_cons, List.mem_map]
          constructor
          · intro zero index mem
            cases mem with
            | inl eq => subst index; rfl
            | inr h =>
              obtain ⟨j, hj, eq⟩ := h
              subst index
              simpa using (ih bs).mp zero j hj
          · intro all
            apply (ih bs).mpr
            intro j hj
            have := all (j+1) (Or.inr ⟨j, hj, rfl⟩)
            simpa using this

theorem selected_unique_iff_every (cells : List Cell) (mask : List Bool) (index : Nat)
    (reported : firstReported cells = some index) :
    possibilities (resolveSelected cells mask) = [some index] ↔ everyEarlierSelected cells mask := by
  rw [selected_unique_iff cells mask index reported, pending_zero_iff_selected]

def planCheck (cells : List Cell) (mask : List Bool) (remaining : Nat) : Bool :=
  decide (mask.length = cells.length) && pendingCount cells mask == remaining

theorem planCheck_sound (cells : List Cell) (mask : List Bool) (remaining : Nat)
    (accepted : planCheck cells mask remaining = true) :
    mask.length = cells.length ∧ pendingCount cells mask = remaining := by
  simp only [planCheck, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at accepted
  exact accepted

theorem planCheck_unique (cells : List Cell) (mask : List Bool) (remaining index : Nat)
    (accepted : planCheck cells mask remaining = true)
    (reported : firstReported cells = some index) :
    (possibilities (resolveSelected cells mask) = [some index] ↔ remaining = 0) ∧
      (remaining = 0 ↔ everyEarlierSelected cells mask) := by
  obtain ⟨_, count⟩ := planCheck_sound cells mask remaining accepted
  constructor
  · rw [← count]
    exact selected_unique_iff cells mask index reported
  · rw [← count]
    exact pending_zero_iff_selected cells mask

end Pollenomics.Deepest
