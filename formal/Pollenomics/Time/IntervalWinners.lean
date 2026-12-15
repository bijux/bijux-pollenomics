import Lean

namespace Pollenomics.IntervalWinners

/-- Independent closed integer intervals admit a tied-or-older candidate exactly
when its upper endpoint reaches every rival's lower endpoint. -/
theorem possible (lower upper : Int) (others : List (Int × Int))
    (candidateValid : lower ≤ upper)
    (othersValid : ∀ p ∈ others, p.1 ≤ p.2) :
    (∃ chosen, lower ≤ chosen ∧ chosen ≤ upper ∧
      ∀ p ∈ others, ∃ age, p.1 ≤ age ∧ age ≤ p.2 ∧ age ≤ chosen) ↔
      ∀ p ∈ others, p.1 ≤ upper := by
  constructor
  · intro ⟨chosen, _, chosenUpper, witnesses⟩ p member
    obtain ⟨age, ageLower, _, ageChosen⟩ := witnesses p member
    omega
  · intro bounded
    refine ⟨upper, candidateValid, (by omega), ?_⟩
    intro p member
    exact ⟨p.1, (by omega), othersValid p member, bounded p member⟩

/-- Strict uniqueness in every completion requires separation from each rival. -/
theorem necessarily_unique (lower upper : Int) (others : List (Int × Int))
    (candidateValid : lower ≤ upper)
    (othersValid : ∀ p ∈ others, p.1 ≤ p.2) :
    (∀ chosen, lower ≤ chosen → chosen ≤ upper →
      ∀ p ∈ others, ∀ age, p.1 ≤ age → age ≤ p.2 → age < chosen) ↔
      ∀ p ∈ others, p.2 < lower := by
  constructor
  · intro all p member
    exact all lower ((by omega)) candidateValid p member p.2 (othersValid p member) ((by omega))
  · intro separated chosen chosenLower _ p member age _ ageUpper
    have limit := separated p member
    omega

end Pollenomics.IntervalWinners

namespace Pollenomics.IntervalWinners

structure Claim where
  lower : Int
  upper : Int
  others : List (Int × Int)
  possible : Bool
  necessary : Bool
  deriving Lean.FromJson

def valid (r : Claim) : Prop :=
  r.lower ≤ r.upper ∧
  (∀ p ∈ r.others, p.1 ≤ p.2) ∧
  r.possible = decide (∀ p ∈ r.others, p.1 ≤ r.upper) ∧
  r.necessary = decide (∀ p ∈ r.others, p.2 < r.lower)

instance (r : Claim) : Decidable (valid r) := by
  unfold valid
  infer_instance

def check (r : Claim) : Bool := decide (valid r)

theorem check_sound (r : Claim) (accepted : check r = true) :
    (r.possible = true ↔ ∃ chosen, r.lower ≤ chosen ∧ chosen ≤ r.upper ∧
      ∀ p ∈ r.others, ∃ age, p.1 ≤ age ∧ age ≤ p.2 ∧ age ≤ chosen) ∧
    (r.necessary = true ↔ ∀ chosen, r.lower ≤ chosen → chosen ≤ r.upper →
      ∀ p ∈ r.others, ∀ age, p.1 ≤ age → age ≤ p.2 → age < chosen) := by
  have h : valid r := of_decide_eq_true accepted
  rcases h with ⟨hlo, hvalid, hp, hn⟩
  constructor
  · rw [hp]
    simp only [decide_eq_true_eq]
    exact (possible r.lower r.upper r.others hlo hvalid).symm
  · rw [hn]
    simp only [decide_eq_true_eq]
    exact (necessarily_unique r.lower r.upper r.others hlo hvalid).symm

end Pollenomics.IntervalWinners

namespace Pollenomics.IntervalWinners

theorem rivals_permutation (upper lower : Int) (left right : List (Int × Int))
    (permutation : left.Perm right) :
    ((∀ p ∈ left, p.1 ≤ upper) ↔ ∀ p ∈ right, p.1 ≤ upper) ∧
    ((∀ p ∈ left, p.2 < lower) ↔ ∀ p ∈ right, p.2 < lower) := by
  constructor <;> constructor <;> intro h p member
  · exact h p (permutation.mem_iff.mpr member)
  · exact h p (permutation.mem_iff.mp member)
  · exact h p (permutation.mem_iff.mpr member)
  · exact h p (permutation.mem_iff.mp member)

end Pollenomics.IntervalWinners
