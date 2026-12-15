import Pollenomics.Source.Sead.SourceKeyRangesCodec
import Pollenomics.Source.Sead.SourceKeyRangesOrder
namespace Pollenomics.SeadRanges

/-- A nonempty input begins with the first range's lower bound. -/
theorem encode_first (key : Nat) (tail : List Nat) :
    ∃ hi rest, encode (key :: tail) = (key, hi) :: rest := by
  simp only [encode]
  cases h : encode tail with
  | nil => exact ⟨key, [], by simp [prependKey]⟩
  | cons head rest =>
    obtain ⟨lo, hi⟩ := head
    by_cases adjacent : key + 1 = lo
    · exact ⟨hi, rest, by simp [prependKey, adjacent]⟩
    · exact ⟨key, (lo, hi) :: rest, by simp [prependKey, adjacent]⟩

/-- Strictly increasing positive keys encode as canonical inclusive ranges. -/
theorem canonical_encode (keys : List Nat)
    (sorted : keys.Pairwise (· < ·)) (positive : ∀ k ∈ keys, 0 < k) :
    canonical (encode keys) = true := by
  induction keys with
  | nil => rfl
  | cons key tail ih =>
    have keyPos := positive key (by simp)
    have tailPos : ∀ k ∈ tail, 0 < k := by
      intro k member
      exact positive k (by simp [member])
    have tailSorted : tail.Pairwise (· < ·) := (List.pairwise_cons.mp sorted).2
    have hc := ih tailSorted tailPos
    cases tail with
    | nil => simp [encode, prependKey, canonical, wellFormed, keyPos]
    | cons next more =>
      have keyLt : key < next := (List.pairwise_cons.mp sorted).1 next (by simp)
      obtain ⟨hi, rest, he⟩ := encode_first next more
      rw [he] at hc
      change canonical (prependKey key (encode (next :: more))) = true
      rw [he]
      by_cases adjacent : key + 1 = next
      · cases rest with
        | nil =>
          simp [canonical, wellFormed, prependKey, adjacent] at hc ⊢
          exact ⟨keyPos, Nat.le_trans (Nat.le_of_lt keyLt) hc.2⟩
        | cons r rs =>
          obtain ⟨lo, upper⟩ := r
          simp [canonical, wellFormed, separated, prependKey, adjacent] at hc ⊢
          rcases hc with ⟨⟨nextValid, restValid⟩, links⟩
          exact ⟨⟨⟨keyPos, by omega⟩, restValid⟩, links⟩
      · cases rest with
        | nil =>
          simp [canonical, wellFormed, separated, prependKey, adjacent] at hc ⊢
          exact ⟨⟨keyPos, hc⟩, by omega⟩
        | cons r rs =>
          obtain ⟨lo, upper⟩ := r
          simp [canonical, wellFormed, separated, prependKey, adjacent] at hc ⊢
          rcases hc with ⟨⟨nextValid, restValid⟩, links⟩
          exact ⟨⟨keyPos, nextValid, restValid⟩, ⟨by omega, links⟩⟩

end Pollenomics.SeadRanges
