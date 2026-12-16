import Lean

namespace Pollenomics.DistanceIntervals

structure Interval where
  identity : String
  lower : Int
  upper : Int
  deriving DecidableEq, Lean.FromJson

def possibleCandidate (candidate : Interval) (rivals : List Interval) : Prop :=
  ∀ rival ∈ rivals, rival.identity ≠ candidate.identity → candidate.lower ≤ rival.upper

def uniqueCandidate (candidate : Interval) (rivals : List Interval) : Prop :=
  ∀ rival ∈ rivals, rival.identity ≠ candidate.identity → candidate.upper < rival.lower

instance (candidate : Interval) (rivals : List Interval) : Decidable (possibleCandidate candidate rivals) := by
  unfold possibleCandidate
  infer_instance

instance (candidate : Interval) (rivals : List Interval) : Decidable (uniqueCandidate candidate rivals) := by
  unfold uniqueCandidate
  infer_instance

def candidates (intervals : List Interval) : List Interval :=
  intervals.filter fun candidate => decide (possibleCandidate candidate intervals)

theorem candidate_membership (intervals : List Interval) (candidate : Interval) :
    candidate ∈ candidates intervals ↔ candidate ∈ intervals ∧ possibleCandidate candidate intervals := by
  simp [candidates]

theorem possible_permutation (candidate : Interval) (left right : List Interval)
    (h : left.Perm right) : possibleCandidate candidate left ↔ possibleCandidate candidate right := by
  constructor <;> intro bounded rival member distinct
  · exact bounded rival (h.mem_iff.mpr member) distinct
  · exact bounded rival (h.mem_iff.mp member) distinct

/-- Permuting the input preserves membership in the computed candidate set. -/
theorem candidates_permutation (candidate : Interval) (left right : List Interval)
    (h : left.Perm right) : candidate ∈ candidates left ↔ candidate ∈ candidates right := by
  rw [candidate_membership, candidate_membership]
  exact and_congr h.mem_iff (possible_permutation candidate left right h)

theorem unique_permutation (candidate : Interval) (left right : List Interval)
    (h : left.Perm right) : uniqueCandidate candidate left ↔ uniqueCandidate candidate right := by
  constructor <;> intro bounded rival member distinct
  · exact bounded rival (h.mem_iff.mpr member) distinct
  · exact bounded rival (h.mem_iff.mp member) distinct

/-- The endpoint test is exact for independently selectable represented bounds. -/
theorem possible_candidate_sound (candidate : Interval) (rivals : List Interval)
    (candidateValid : candidate.lower ≤ candidate.upper)
    (rivalsValid : ∀ rival ∈ rivals, rival.lower ≤ rival.upper) :
    possibleCandidate candidate rivals ↔
      ∃ chosen, candidate.lower ≤ chosen ∧ chosen ≤ candidate.upper ∧
        ∀ rival ∈ rivals, rival.identity ≠ candidate.identity →
          ∃ distance, rival.lower ≤ distance ∧ distance ≤ rival.upper ∧ chosen ≤ distance := by
  constructor
  · intro bounded
    refine ⟨candidate.lower, (by omega), candidateValid, ?_⟩
    intro rival member distinct
    exact ⟨rival.upper, rivalsValid rival member, (by omega), bounded rival member distinct⟩
  · intro ⟨chosen, lower, _, witnesses⟩ rival member distinct
    obtain ⟨distance, _, upper, least⟩ := witnesses rival member distinct
    omega

/-- The strict endpoint test is exact for uniqueness in every completion. -/
theorem unique_candidate_sound (candidate : Interval) (rivals : List Interval)
    (candidateValid : candidate.lower ≤ candidate.upper)
    (rivalsValid : ∀ rival ∈ rivals, rival.lower ≤ rival.upper) :
    uniqueCandidate candidate rivals ↔
      ∀ chosen, candidate.lower ≤ chosen → chosen ≤ candidate.upper →
        ∀ rival ∈ rivals, rival.identity ≠ candidate.identity →
          ∀ distance, rival.lower ≤ distance → distance ≤ rival.upper → chosen < distance := by
  constructor
  · intro separated chosen _ upper rival member distinct distance lower _
    have bound := separated rival member distinct
    omega
  · intro all rival member distinct
    exact all candidate.upper candidateValid (by omega) rival member distinct
      rival.lower (by omega) (rivalsValid rival member)

structure Claim where
  intervals : List Interval
  possible : List String
  necessary : List String
  deriving Lean.FromJson

def valid (claim : Claim) : Prop :=
  claim.intervals ≠ [] ∧
  (claim.intervals.map Interval.identity).Nodup ∧
  claim.possible.Nodup ∧ claim.necessary.Nodup ∧
  (∀ interval ∈ claim.intervals, 0 ≤ interval.lower ∧ interval.lower ≤ interval.upper) ∧
  (∀ interval ∈ claim.intervals,
    (interval.identity ∈ claim.possible ↔ possibleCandidate interval claim.intervals) ∧
    (interval.identity ∈ claim.necessary ↔ uniqueCandidate interval claim.intervals)) ∧
  (∀ identity ∈ claim.possible, ∃ interval ∈ claim.intervals, interval.identity = identity) ∧
  (∀ identity ∈ claim.necessary, ∃ interval ∈ claim.intervals, interval.identity = identity)

instance (claim : Claim) : Decidable (valid claim) := by
  unfold valid
  infer_instance

def check (claim : Claim) : Bool := decide (valid claim)

theorem check_sound (claim : Claim) (accepted : check claim = true)
    (interval : Interval) (member : interval ∈ claim.intervals) :
    (interval.identity ∈ claim.possible ↔
      ∃ chosen, interval.lower ≤ chosen ∧ chosen ≤ interval.upper ∧
        ∀ rival ∈ claim.intervals, rival.identity ≠ interval.identity →
          ∃ distance, rival.lower ≤ distance ∧ distance ≤ rival.upper ∧ chosen ≤ distance) ∧
    (interval.identity ∈ claim.necessary ↔
      ∀ chosen, interval.lower ≤ chosen → chosen ≤ interval.upper →
        ∀ rival ∈ claim.intervals, rival.identity ≠ interval.identity →
          ∀ distance, rival.lower ≤ distance → distance ≤ rival.upper → chosen < distance) := by
  have validClaim : valid claim := of_decide_eq_true accepted
  rcases validClaim with ⟨_, _, _, _, bounds, result, _, _⟩
  have intervalValid := (bounds interval member).2
  have allValid : ∀ rival ∈ claim.intervals, rival.lower ≤ rival.upper := by
    intro rival present
    exact (bounds rival present).2
  exact ⟨(result interval member).1.trans (possible_candidate_sound interval claim.intervals intervalValid allValid),
    (result interval member).2.trans (unique_candidate_sound interval claim.intervals intervalValid allValid)⟩

end Pollenomics.DistanceIntervals
