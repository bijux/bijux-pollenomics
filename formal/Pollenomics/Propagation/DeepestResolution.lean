import Pollenomics.Propagation.DeepestDetection

namespace Pollenomics.Deepest

def firstReported : List Cell → Option Nat
  | [] => none
  | .positive :: _ => some 0
  | _ :: cs => (firstReported cs).map Nat.succ

def unknownBefore : List Cell → Nat
  | [] => 0
  | .positive :: _ => 0
  | .zero :: cs => unknownBefore cs
  | .unknown :: cs => 1 + unknownBefore cs

theorem possibilities_nonempty (cells : List Cell) : possibilities cells ≠ [] := by
  obtain ⟨values, completion⟩ := inhabited cells
  have member := (exact_possibilities cells (first values)).mpr ⟨values, completion, rfl⟩
  intro h
  rw [h] at member
  simp at member

theorem unique_reported_iff (cells : List Cell) (index : Nat)
    (reported : firstReported cells = some index) :
    possibilities cells = [some index] ↔ unknownBefore cells = 0 := by
  induction cells generalizing index with
  | nil => simp [firstReported] at reported
  | cons cell cs ih =>
    cases cell with
    | positive =>
      simp [firstReported] at reported
      subst index
      simp [possibilities, unknownBefore]
    | zero =>
      cases h : firstReported cs with
      | none => simp [firstReported, h] at reported
      | some i =>
        simp [firstReported, h] at reported
        subst index
        simp only [possibilities, unknownBefore, List.map_eq_singleton_iff]
        constructor
        · rintro ⟨x, hx, image⟩
          cases x with
          | none => simp at image
          | some j =>
            simp only [Option.map, Option.some.injEq, Nat.succ.injEq] at image
            subst j
            exact (ih i h).mp hx
        · intro done
          exact ⟨some i, (ih i h).mpr done, rfl⟩
    | unknown =>
      cases h : firstReported cs with
      | none => simp [firstReported, h] at reported
      | some i =>
        simp [firstReported, h] at reported
        subst index
        simp only [unknownBefore, Nat.add_eq_zero_iff, Nat.one_ne_zero, false_and, iff_false]
        intro equality
        have length := congrArg List.length equality
        change ((possibilities cs).map (Option.map Nat.succ)).length + 1 = 0 + 1 at length
        rw [List.length_map] at length
        have empty : possibilities cs = [] := List.length_eq_zero_iff.mp (Nat.add_right_cancel length)
        exact possibilities_nonempty cs empty

def resolutionCheck (cells : List Cell) (reported : Option Nat) (unknown : Nat) : Bool :=
  firstReported cells == reported && unknownBefore cells == unknown

theorem resolutionCheck_sound (cells : List Cell) (reported : Option Nat) (unknown : Nat)
    (accepted : resolutionCheck cells reported unknown = true) :
    firstReported cells = reported ∧ unknownBefore cells = unknown := by
  simp only [resolutionCheck, Bool.and_eq_true, beq_iff_eq] at accepted
  exact accepted

theorem resolutionCheck_unique (cells : List Cell) (index unknown : Nat)
    (accepted : resolutionCheck cells (some index) unknown = true) :
    possibilities cells = [some index] ↔ unknown = 0 := by
  obtain ⟨reported, count⟩ := resolutionCheck_sound cells (some index) unknown accepted
  rw [← count]
  exact unique_reported_iff cells index reported

end Pollenomics.Deepest
