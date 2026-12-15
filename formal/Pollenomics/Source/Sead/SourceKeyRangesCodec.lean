import Pollenomics.Source.Sead.SourceKeyRanges
namespace Pollenomics.SeadRanges

def prependKey (key : Nat) : List Range → List Range
  | [] => [(key, key)]
  | (lo, hi) :: tail =>
      if key + 1 = lo then (key, hi) :: tail else (key, key) :: (lo, hi) :: tail

def encode : List Nat → List Range
  | [] => []
  | key :: tail => prependKey key (encode tail)

theorem expand_singleton (key : Nat) : expand (key,key) = [key] := by
  simp [expand]

theorem expand_predecessor (key hi : Nat) (h : key + 1 ≤ hi) :
    expand (key, hi) = key :: expand (key + 1, hi) := by
  simp only [expand]
  have n : hi + 1 - key = (hi + 1 - (key + 1)) + 1 := by omega
  rw [n, List.range'_succ]

theorem encode_wellformed (keys : List Nat) :
    ∀ r ∈ encode keys, r.1 ≤ r.2 := by
  induction keys with
  | nil => simp [encode]
  | cons key tail ih =>
    cases h : encode tail with
    | nil => simp [encode, prependKey, h]
    | cons head rest =>
      obtain ⟨lo, hi⟩ := head
      by_cases adjacent : key + 1 = lo
      · simp [encode, prependKey, h, adjacent] at ih ⊢
        have lower : key ≤ lo := by rw [← adjacent]; exact Nat.le_succ key
        exact ⟨Nat.le_trans lower ih.1, ih.2⟩
      · simp [encode, prependKey, h, adjacent] at ih ⊢
        exact ih
theorem decode_encode (keys : List Nat) : decode (encode keys) = keys := by
  induction keys with
  | nil => rfl
  | cons key tail ih =>
    simp only [encode]
    cases h : encode tail with
    | nil =>
      simp [h, decode] at ih
      simp [prependKey, decode, expand_singleton, ih]
    | cons head rest =>
      obtain ⟨lo, hi⟩ := head
      have valid : lo ≤ hi := encode_wellformed tail (lo, hi) (by rw [h]; simp)
      by_cases adjacent : key + 1 = lo
      · simp only [prependKey, adjacent, if_true, decode, List.flatMap_cons] at ih ⊢
        rw [h, List.flatMap_cons] at ih
        have validNext : key + 1 ≤ hi := by simpa [adjacent] using valid
        rw [expand_predecessor key hi validNext, adjacent]
        simpa only [List.cons_append] using congrArg (List.cons key) ih
      · simp [prependKey, adjacent, decode, expand_singleton, h] at ih ⊢
        exact ih

/-- The executable additionally checks its ranges against the Lean encoder. -/
def codecCheck (c : Certificate) : Bool :=
  check c && decide (c.ranges = encode c.roster)

/-- Accepted ranges match the modeled encoding, whose decoding returns the roster. -/
theorem codecCheck_sound (c : Certificate) (accepted : codecCheck c = true) :
    c.ranges = encode c.roster ∧ decode (encode c.roster) = c.roster := by
  simp only [codecCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact ⟨accepted.2, decode_encode c.roster⟩
end Pollenomics.SeadRanges
