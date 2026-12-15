import Pollenomics.Propagation.DeepestResolution

namespace Pollenomics.Deepest

def earlierUnknownIndices : List Cell → List Nat
  | [] => []
  | .positive :: _ => []
  | .zero :: cs => (earlierUnknownIndices cs).map Nat.succ
  | .unknown :: cs => 0 :: (earlierUnknownIndices cs).map Nat.succ

def resolveZero : List Cell → Nat → List Cell
  | [], _ => []
  | .unknown :: cs, 0 => .zero :: cs
  | c :: cs, 0 => c :: cs
  | c :: cs, n + 1 => c :: resolveZero cs n

def resolvePositive : List Cell → Nat → List Cell
  | [], _ => []
  | .unknown :: cs, 0 => .positive :: cs
  | c :: cs, 0 => c :: cs
  | c :: cs, n + 1 => c :: resolvePositive cs n

theorem resolve_positive_leads (cells : List Cell) (index : Nat)
    (member : index ∈ earlierUnknownIndices cells) :
    firstReported (resolvePositive cells index) = some index := by
  induction cells generalizing index with
  | nil => simp [earlierUnknownIndices] at member
  | cons c cs ih =>
    cases c with
    | positive => simp [earlierUnknownIndices] at member
    | zero =>
      simp only [earlierUnknownIndices, List.mem_map] at member
      obtain ⟨j, hj, eq⟩ := member
      subst index
      simp [resolvePositive, firstReported, ih j hj]
    | unknown =>
      simp only [earlierUnknownIndices, List.mem_cons, List.mem_map] at member
      cases member with
      | inl h => subst index; rfl
      | inr h =>
        obtain ⟨j, hj, eq⟩ := h
        subst index
        simp [resolvePositive, firstReported, ih j hj]

theorem count_earlier_unknowns (cells : List Cell) :
    (earlierUnknownIndices cells).length = unknownBefore cells := by
  induction cells with
  | nil => rfl
  | cons c cs ih => cases c <;> simp [earlierUnknownIndices, unknownBefore, ih, Nat.add_comm]

theorem resolve_preserves_reported (cells : List Cell) (index : Nat) :
    firstReported (resolveZero cells index) = firstReported cells := by
  induction cells generalizing index with
  | nil => cases index <;> rfl
  | cons c cs ih =>
    cases c <;> cases index <;> simp [resolveZero, firstReported, ih]

theorem resolve_relevant_decreases (cells : List Cell) (index : Nat)
    (member : index ∈ earlierUnknownIndices cells) :
    unknownBefore (resolveZero cells index) + 1 = unknownBefore cells := by
  induction cells generalizing index with
  | nil => simp [earlierUnknownIndices] at member
  | cons c cs ih =>
    cases c with
    | positive => simp [earlierUnknownIndices] at member
    | zero =>
      simp only [earlierUnknownIndices, List.mem_map] at member
      obtain ⟨j, hj, eq⟩ := member
      subst index
      simpa [resolveZero, unknownBefore] using ih j hj
    | unknown =>
      simp only [earlierUnknownIndices, List.mem_cons, List.mem_map] at member
      cases member with
      | inl h =>
        subst index
        simp [resolveZero, unknownBefore, Nat.add_comm]
      | inr h =>
        obtain ⟨j, hj, eq⟩ := h
        subst index
        have prev := ih j hj
        simp only [resolveZero, unknownBefore]
        omega

theorem resolve_irrelevant_preserves (cells : List Cell) (index : Nat)
    (absent : index ∉ earlierUnknownIndices cells) :
    unknownBefore (resolveZero cells index) = unknownBefore cells := by
  induction cells generalizing index with
  | nil => cases index <;> rfl
  | cons c cs ih =>
    cases c with
    | positive => cases index <;> rfl
    | zero =>
      cases index with
      | zero => rfl
      | succ j =>
        have notTail : j ∉ earlierUnknownIndices cs := by
          intro member
          apply absent
          simp only [earlierUnknownIndices, List.mem_map]
          exact ⟨j, member, rfl⟩
        simpa [resolveZero, unknownBefore] using ih j notTail
    | unknown =>
      cases index with
      | zero => simp [earlierUnknownIndices] at absent
      | succ j =>
        have notTail : j ∉ earlierUnknownIndices cs := by
          intro member
          apply absent
          simp only [earlierUnknownIndices, List.mem_cons, List.mem_map]
          exact Or.inr ⟨j, member, rfl⟩
        simpa [resolveZero, unknownBefore] using ih j notTail

theorem resolve_relevant_unique (cells : List Cell) (index reported : Nat)
    (known : firstReported cells = some reported)
    (member : index ∈ earlierUnknownIndices cells) :
    possibilities (resolveZero cells index) = [some reported] ↔ unknownBefore cells = 1 := by
  have stillKnown : firstReported (resolveZero cells index) = some reported := by
    rw [resolve_preserves_reported]
    exact known
  rw [unique_reported_iff _ _ stillKnown]
  have reduced := resolve_relevant_decreases cells index member
  constructor
  · intro h
    rw [h] at reduced
    exact reduced.symm
  · intro h
    have eq : unknownBefore (resolveZero cells index) + 1 = 0 + 1 := by
      rw [reduced, h]
    exact Nat.add_right_cancel eq

def indicesCheck (cells : List Cell) (indices : List Nat) : Bool :=
  earlierUnknownIndices cells == indices

theorem indicesCheck_sound (cells : List Cell) (indices : List Nat)
    (accepted : indicesCheck cells indices = true) :
    earlierUnknownIndices cells = indices := by
  simpa only [indicesCheck, beq_iff_eq] using accepted

theorem indicesCheck_resolution (cells : List Cell) (indices : List Nat) (index : Nat)
    (accepted : indicesCheck cells indices = true) (member : index ∈ indices) :
    firstReported (resolvePositive cells index) = some index ∧
      firstReported (resolveZero cells index) = firstReported cells ∧
      unknownBefore (resolveZero cells index) + 1 = unknownBefore cells := by
  have relevant : index ∈ earlierUnknownIndices cells := by
    rw [indicesCheck_sound cells indices accepted]
    exact member
  exact ⟨resolve_positive_leads cells index relevant, resolve_preserves_reported cells index,
    resolve_relevant_decreases cells index relevant⟩

end Pollenomics.Deepest
