import Pollenomics.Source.Sead.SourceKeyRangesCodec
import Pollenomics.Source.Sead.SourceKeyRangesOrder
namespace Pollenomics.SeadRanges

/-- A contiguous key block joins its own range and remains separate from its tail. -/
theorem encode_block (lo n : Nat) (rest : List Nat)
    (gap : match encode rest with
      | [] => True
      | (next, _) :: _ => lo + n + 1 < next) :
    encode (List.range' lo (n + 1) ++ rest) = (lo, lo + n) :: encode rest := by
  induction n generalizing lo with
  | zero =>
    simp only [List.range'_succ, List.range'_zero, List.nil_append, List.cons_append, encode]
    cases h : encode rest with
    | nil => simp [prependKey]
    | cons head tail =>
      obtain ⟨next, hi⟩ := head
      simp only [h] at gap
      have ne : lo + 1 ≠ next := by omega
      simp [prependKey, ne]
  | succ n ih =>
    rw [List.range'_succ]
    simp only [List.cons_append]
    change prependKey lo (encode (List.range' (lo + 1) (n + 1) ++ rest)) = _
    have nextGap : match encode rest with
      | [] => True
      | (next, _) :: _ => (lo + 1) + n + 1 < next := by
      cases h : encode rest with
      | nil => trivial
      | cons head tail =>
        obtain ⟨next, hi⟩ := head
        simp only [h] at gap ⊢
        omega
    rw [ih (lo + 1) nextGap]
    simp [prependKey, Nat.add_left_comm, Nat.add_comm]

/-- Canonical inclusive ranges are recovered exactly after decoding and re-encoding. -/
theorem encode_decode_canonical (ranges : List Range) (hc : canonical ranges = true) :
    encode (decode ranges) = ranges := by
  induction ranges with
  | nil => rfl
  | cons head rest ih =>
    obtain ⟨lo, hi⟩ := head
    have tailCanonical : canonical rest = true := by
      cases rest with
      | nil => rfl
      | cons next tail =>
        simp [canonical, wellFormed, separated] at hc ⊢
        exact ⟨⟨hc.1.2.1, hc.1.2.2⟩, hc.2.2⟩
    have valid : lo ≤ hi := by
      have parts := hc
      simp [canonical, wellFormed, separated] at parts
      exact parts.1.1.2
    have gap : match encode (decode rest) with
      | [] => True
      | (next, _) :: _ => lo + (hi - lo) + 1 < next := by
      rw [ih tailCanonical]
      cases rest with
      | nil => trivial
      | cons next tail =>
        obtain ⟨nlo, nhi⟩ := next
        simp [canonical, wellFormed, separated] at hc
        simp only
        omega
    have lengthEq : hi + 1 - lo = (hi - lo) + 1 := by omega
    have endpointEq : lo + (hi - lo) = hi := by omega
    change encode (List.range' lo (hi + 1 - lo) ++ decode rest) = _
    rw [lengthEq, encode_block lo (hi - lo) (decode rest) gap, endpointEq, ih tailCanonical]

end Pollenomics.SeadRanges
