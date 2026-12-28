import Lean

namespace Pollenomics.SupportSignReversal

/-- Four represented means on one positive common denominator. -/
structure Comparison where
  denominator : Nat
  older : Int
  olderShared : Int
  youngerShared : Int
  younger : Int
  net : Int
  matched : Int
  support : Int
  reversed : Bool
  deriving Lean.FromJson

/-- Check the exact telescoping terms and the represented sign-reversal flag. -/
def valid (r : Comparison) : Prop :=
  0 < r.denominator ∧ r.net = r.younger - r.older ∧
  r.matched = r.youngerShared - r.olderShared ∧
  r.support = (r.olderShared - r.older) + (r.younger - r.youngerShared) ∧
  (r.reversed = true ↔ (r.matched > 0 ∧ r.net < 0) ∨ (r.matched < 0 ∧ r.net > 0))

instance (r : Comparison) : Decidable (valid r) := by unfold valid; infer_instance

def check (rows : List Comparison) : Bool :=
  decide (rows ≠ []) && rows.all (fun row => decide (valid row))

/-- For an admitted row, strict opposite signs are exactly the relevant support
    contribution exceeding the matched change in the opposite direction. -/
theorem check_sound (rows : List Comparison) (row : Comparison)
    (accepted : check rows = true) (member : row ∈ rows) :
    0 < row.denominator ∧
    row.net = row.matched + row.support ∧
    (row.reversed = true ↔
      (row.matched > 0 ∧ row.support < -row.matched) ∨
      (row.matched < 0 ∧ row.support > -row.matched)) := by
  simp only [check, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have checked := accepted.2
  have h : valid row := of_decide_eq_true ((List.all_eq_true.mp checked) row member)
  obtain ⟨positive, net, matched, support, reversal⟩ := h
  have identity : row.net = row.matched + row.support := by omega
  refine ⟨positive, identity, ?_⟩
  constructor
  · intro yes
    rcases reversal.mp yes with first | second
    · left; exact ⟨first.1, by omega⟩
    · right; exact ⟨second.1, by omega⟩
  · intro conditions
    apply reversal.mpr
    rcases conditions with first | second
    · left; exact ⟨first.1, by omega⟩
    · right; exact ⟨second.1, by omega⟩

/-- Inclusive net and matched-contrast bounds on one positive scale.
    Verdict 0 certifies reversal, 1 rules it out, 2 leaves it unresolved. -/
structure EnclosedComparison where
  denominator : Nat
  netLower : Int
  netUpper : Int
  matchedLower : Int
  matchedUpper : Int
  verdict : Nat
  deriving Lean.FromJson

def guaranteedOpposition (r : EnclosedComparison) : Prop :=
  (r.matchedLower > 0 ∧ r.netUpper < 0) ∨ (r.matchedUpper < 0 ∧ r.netLower > 0)

def excludesOpposition (r : EnclosedComparison) : Prop :=
  (r.matchedUpper ≤ 0 ∨ r.netLower ≥ 0) ∧ (r.matchedLower ≥ 0 ∨ r.netUpper ≤ 0)

def validEnclosure (r : EnclosedComparison) : Prop :=
  0 < r.denominator ∧ r.netLower ≤ r.netUpper ∧ r.matchedLower ≤ r.matchedUpper ∧
  ((r.verdict = 0 ∧ guaranteedOpposition r) ∨ (r.verdict = 1 ∧ excludesOpposition r) ∨
   (r.verdict = 2 ∧ ¬ guaranteedOpposition r ∧ ¬ excludesOpposition r))

instance (r : EnclosedComparison) : Decidable (validEnclosure r) := by
  unfold validEnclosure guaranteedOpposition excludesOpposition
  infer_instance

def checkEnclosures (rows : List EnclosedComparison) : Bool :=
  decide (rows ≠ []) && rows.all (fun row => decide (validEnclosure row))

/-- Certified verdicts hold for any represented contrasts within the submitted
    bounds. The source owner checks how the geometric bounds were obtained. -/
theorem check_enclosures_sound (rows : List EnclosedComparison) (row : EnclosedComparison)
    (accepted : checkEnclosures rows = true) (member : row ∈ rows)
    (net matched : Int)
    (netBound : row.netLower ≤ net ∧ net ≤ row.netUpper)
    (matchedBound : row.matchedLower ≤ matched ∧ matched ≤ row.matchedUpper) :
    0 < row.denominator ∧
    (row.verdict = 0 → (matched > 0 ∧ net < 0) ∨ (matched < 0 ∧ net > 0)) ∧
    (row.verdict = 1 → ¬ ((matched > 0 ∧ net < 0) ∨ (matched < 0 ∧ net > 0))) := by
  simp only [checkEnclosures, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have checked : validEnclosure row := of_decide_eq_true ((List.all_eq_true.mp accepted.2) row member)
  obtain ⟨positive, _, _, verdict⟩ := checked
  refine ⟨positive, ?_, ?_⟩
  · intro exactVerdict
    rcases verdict with ⟨_, opposite⟩ | ⟨other, _⟩ | ⟨other, _⟩
    · rcases opposite with ⟨matchedPos, netNeg⟩ | ⟨matchedNeg, netPos⟩
      · exact Or.inl ⟨Int.lt_of_lt_of_le matchedPos matchedBound.1,
          Int.lt_of_le_of_lt netBound.2 netNeg⟩
      · exact Or.inr ⟨Int.lt_of_le_of_lt matchedBound.2 matchedNeg,
          Int.lt_of_lt_of_le netPos netBound.1⟩
    · exact False.elim ((by decide : (0 : Nat) ≠ 1) (exactVerdict.symm.trans other))
    · exact False.elim ((by decide : (0 : Nat) ≠ 2) (exactVerdict.symm.trans other))
  · intro exactVerdict
    rcases verdict with ⟨other, _⟩ | ⟨_, impossible⟩ | ⟨other, _⟩
    · exact False.elim ((by decide : (1 : Nat) ≠ 0) (exactVerdict.symm.trans other))
    · intro reversal
      obtain ⟨noMatchedPosNetNeg, noMatchedNegNetPos⟩ := impossible
      rcases reversal with ⟨matchedPos, netNeg⟩ | ⟨matchedNeg, netPos⟩
      · rcases noMatchedPosNetNeg with matchedLimit | netLimit
        · exact (Int.not_lt.mpr (Int.le_trans matchedBound.2 matchedLimit)) matchedPos
        · exact (Int.not_lt.mpr (Int.le_trans netLimit netBound.1)) netNeg
      · rcases noMatchedNegNetPos with matchedLimit | netLimit
        · exact (Int.not_lt.mpr (Int.le_trans matchedLimit matchedBound.1)) matchedNeg
        · exact (Int.not_lt.mpr (Int.le_trans netBound.2 netLimit)) netPos
    · exact False.elim ((by decide : (1 : Nat) ≠ 2) (exactVerdict.symm.trans other))

end Pollenomics.SupportSignReversal
