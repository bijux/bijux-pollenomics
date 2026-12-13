import Lean

namespace Pollenomics

/-- The greedy lower-envelope schedule at a fixed gap. -/
def depthGapGreedy (lower : Nat → Int) (gap : Int) : Nat → Int
  | 0 => lower 0
  | n + 1 => max (lower (n + 1)) (depthGapGreedy lower gap n + gap)

/-- Each greedy age is attained by one earlier lower-bound constraint. -/
theorem depthGapGreedy_witness (lower : Nat → Int) (gap : Int) (n : Nat) :
    ∃ i, i ≤ n ∧ depthGapGreedy lower gap n =
      lower i + Int.ofNat (n - i) * gap := by
  induction n with
  | zero =>
    refine ⟨0, Nat.le_refl 0, ?_⟩
    simp [depthGapGreedy]
  | succ n ih =>
    rcases ih with ⟨i, hle, heq⟩
    by_cases branch : lower (n+1) ≤ depthGapGreedy lower gap n + gap
    · refine ⟨i, by omega, ?_⟩
      rw [depthGapGreedy, Int.max_eq_right branch, heq]
      have eqn : n+1-i = (n-i)+1 := by omega
      rw [eqn]
      simp only [Int.ofNat_eq_natCast, Int.natCast_succ, Int.add_mul,
        Int.one_mul, Int.add_assoc]
    · have other : depthGapGreedy lower gap n + gap ≤ lower (n+1) := by omega
      refine ⟨n+1, Nat.le_refl _, ?_⟩
      rw [depthGapGreedy, Int.max_eq_left other]
      simp

theorem depthGapGreedy_lower (lower : Nat → Int) (gap : Int) (n : Nat) :
    lower n ≤ depthGapGreedy lower gap n := by
  cases n with
  | zero => simp [depthGapGreedy]
  | succ n => simp [depthGapGreedy, Int.le_max_left]

theorem depthGapGreedy_next (lower : Nat → Int) (gap : Int) (n : Nat) :
    depthGapGreedy lower gap n + gap ≤ depthGapGreedy lower gap (n+1) := by
  simp [depthGapGreedy, Int.le_max_right]

/-- Adjacent lower gaps imply every longer exact index gap. -/
theorem depthGap_chain (ages : Nat → Int) (gap : Int) (limit : Nat)
    (next : ∀ k, k+1 < limit → ages k + gap ≤ ages (k+1)) (i n : Nat)
    (bound : i+n < limit) : ages i + Int.ofNat n * gap ≤ ages (i+n) := by
  induction n with
  | zero => simp
  | succ n ih =>
    have previous : i+n < limit := by omega
    have h := next (i+n) (by omega)
    have step : ages i + Int.ofNat n * gap + gap ≤ ages (i+(n+1)) := by
      have prior := ih previous
      simp only [Nat.add_assoc] at *
      omega
    simpa only [Int.ofNat_eq_natCast, Int.natCast_succ, Int.add_mul,
      Int.one_mul, Int.add_assoc] using step

/-- Feasible represented integer ages on a finite ordered panel. -/
def DepthGapFeasible (lower upper : Nat → Int) (gap : Int) (limit : Nat) : Prop :=
  ∃ ages : Nat → Int,
    (∀ i, i < limit → lower i ≤ ages i ∧ ages i ≤ upper i) ∧
    (∀ i, i+1 < limit → ages i + gap ≤ ages (i+1))

/-- All lower-to-later-upper constraints, including each individual band. -/
def DepthGapPairs (lower upper : Nat → Int) (gap : Int) (limit : Nat) : Prop :=
  ∀ i j, i ≤ j → j < limit → lower i + Int.ofNat (j-i) * gap ≤ upper j

/-- Joint feasibility is equivalent to every global pairwise bound. -/
theorem depthGap_feasible_iff_pairs (lower upper : Nat → Int) (gap : Int) (limit : Nat) :
    DepthGapFeasible lower upper gap limit ↔ DepthGapPairs lower upper gap limit := by
  constructor
  · intro ⟨ages, bounds, next⟩ i j hij hj
    have chain := depthGap_chain ages gap limit next i (j-i) (by omega)
    have lo := (bounds i (by omega)).1
    have hi := (bounds j hj).2
    have index : i + (j-i) = j := by omega
    rw [index] at chain
    omega
  · intro pairs
    refine ⟨depthGapGreedy lower gap, ?_, ?_⟩
    · intro j hj
      constructor
      · exact depthGapGreedy_lower lower gap j
      · obtain ⟨i, hle, heq⟩ := depthGapGreedy_witness lower gap j
        rw [heq]
        exact pairs i j hle hj
    · intro i _
      exact depthGapGreedy_next lower gap i


/-- One closed integer BP band supplied by the source adapter. -/
structure DepthGapBand where
  lower : Int
  upper : Int
  deriving DecidableEq, Repr, Lean.FromJson

def depthGapLower (bands : List DepthGapBand) (i : Nat) : Int :=
  ((bands[i]?).getD ⟨0, 0⟩).lower

def depthGapUpper (bands : List DepthGapBand) (i : Nat) : Int :=
  ((bands[i]?).getD ⟨0, 0⟩).upper

def depthGapAge (ages : List Int) (i : Nat) : Int := (ages[i]?).getD 0

/-- A finite constructive schedule and a violating pair at the next integer gap. -/
def DepthGapCertificate (bands : List DepthGapBand) (ages : List Int)
    (gap : Int) (i j : Nat) : Prop :=
  2 ≤ bands.length ∧ 0 ≤ gap ∧ ages.length = bands.length ∧
  (∀ k ∈ List.range bands.length,
    depthGapLower bands k ≤ depthGapAge ages k ∧
    depthGapAge ages k ≤ depthGapUpper bands k) ∧
  (∀ k ∈ List.range (bands.length - 1),
    depthGapAge ages k + gap ≤ depthGapAge ages (k+1)) ∧
  i < j ∧ j < bands.length ∧
  depthGapUpper bands j < depthGapLower bands i + Int.ofNat (j-i) * (gap+1)

instance (bands : List DepthGapBand) (ages : List Int) (gap : Int) (i j : Nat) :
    Decidable (DepthGapCertificate bands ages gap i j) := by
  unfold DepthGapCertificate
  infer_instance

def depthGapCheck (bands : List DepthGapBand) (ages : List Int)
    (gap : Int) (i j : Nat) : Bool :=
  decide (DepthGapCertificate bands ages gap i j)

/-- Acceptance proves feasibility at the claimed gap and infeasibility at its successor. -/
theorem depthGapCheck_sound (bands : List DepthGapBand) (ages : List Int)
    (gap : Int) (i j : Nat)
    (accepted : depthGapCheck bands ages gap i j = true) :
    DepthGapFeasible (depthGapLower bands) (depthGapUpper bands) gap bands.length ∧
    ¬ DepthGapFeasible (depthGapLower bands) (depthGapUpper bands) (gap+1) bands.length := by
  have cert : DepthGapCertificate bands ages gap i j := of_decide_eq_true accepted
  rcases cert with ⟨_, _, _, bounds, next, hij, hj, violated⟩
  constructor
  · refine ⟨depthGapAge ages, ?_, ?_⟩
    · intro k hk
      exact bounds k (List.mem_range.mpr hk)
    · intro k hk
      exact next k (List.mem_range.mpr (by omega))
  · intro feasible
    have pairs := (depthGap_feasible_iff_pairs _ _ _ _).mp feasible
    have bounded := pairs i j (by omega) hj
    omega


/-- No larger integer gap can be feasible after the checked successor is refused. -/
theorem depthGapCheck_maximal (bands : List DepthGapBand) (ages : List Int)
    (gap : Int) (i j : Nat)
    (accepted : depthGapCheck bands ages gap i j = true) (other : Int)
    (larger : gap < other) :
    ¬ DepthGapFeasible (depthGapLower bands) (depthGapUpper bands) other bands.length := by
  have refused := (depthGapCheck_sound bands ages gap i j accepted).2
  intro ⟨candidate, bounds, next⟩
  apply refused
  refine ⟨candidate, bounds, ?_⟩
  intro k hk
  have h := next k hk
  omega

end Pollenomics
