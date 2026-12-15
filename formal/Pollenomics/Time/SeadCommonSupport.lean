import Pollenomics.Time.SeadIntervals

namespace Pollenomics.SeadCommonSupport

open Pollenomics.SeadIntervals

/-- All nonempty pairwise intersections of two closed interval families. -/
def intersect (left right : List (Nat × Nat)) : List (Nat × Nat) :=
  left.flatMap fun a => right.filterMap fun b =>
    let lo := max a.1 b.1
    let hi := min a.2 b.2
    if lo ≤ hi then some (lo, hi) else none

/-- A label occurs in the computed intersections exactly when both inputs support it. -/
theorem intersect_support (left right : List (Nat × Nat)) (x : Nat) :
    support (intersect left right) x ↔ support left x ∧ support right x := by
  simp only [support_iff_member, intersect, List.mem_flatMap, List.mem_filterMap]
  constructor
  · rintro ⟨interval, ⟨a, ha, b, hb, eq⟩, covered⟩
    split at eq
    next valid =>
      cases eq
      simp only [covers] at covered ⊢
      exact ⟨⟨a, ha, ⟨by omega, by omega⟩⟩, ⟨b, hb, ⟨by omega, by omega⟩⟩⟩
    next _ => contradiction
  · rintro ⟨⟨a, ha, ac⟩, ⟨b, hb, bc⟩⟩
    have valid : max a.1 b.1 ≤ min a.2 b.2 := by
      simp only [covers] at ac bc
      omega
    refine ⟨(max a.1 b.1, min a.2 b.2), ⟨a, ha, b, hb, ?_⟩, ?_⟩
    · simp [valid]
    · simp only [covers] at ac bc ⊢
      exact ⟨by omega, by omega⟩

/-- Check an emitted intersection against the complete interval-pair construction. -/
def intersectionCheck (left right reported : List (Nat × Nat)) : Bool :=
  decide (reported = intersect left right)

/-- Accepted labels are exactly those supported by both input families. -/
theorem intersectionCheck_sound (left right reported : List (Nat × Nat))
    (accepted : intersectionCheck left right reported = true) (x : Nat) :
    support reported x ↔ support left x ∧ support right x := by
  have equal : reported = intersect left right := of_decide_eq_true accepted
  rw [equal]
  exact intersect_support left right x

/-- Intersect a nonempty roster, represented by its first family and remaining families. -/
def common (first : List (Nat × Nat)) (rest : List (List (Nat × Nat))) : List (Nat × Nat) :=
  rest.foldl intersect first

/-- The iterated intersection contains exactly the labels supported by every family. -/
theorem common_support (first : List (Nat × Nat)) (rest : List (List (Nat × Nat)))
    (x : Nat) :
    support (common first rest) x ↔ support first x ∧ ∀ family ∈ rest, support family x := by
  induction rest generalizing first with
  | nil => simp [common]
  | cons family tail ih =>
    simp only [common, List.foldl_cons] at *
    rw [ih, intersect_support]
    simp only [List.mem_cons, forall_eq_or_imp]
    exact ⟨fun h => ⟨h.1.1, h.1.2, h.2⟩, fun h => ⟨⟨h.1, h.2.1⟩, h.2.2⟩⟩

end Pollenomics.SeadCommonSupport
