import Lean

namespace Pollenomics.OnsetLag

/-- A negative and a positive observation at independently chosen integer ages. -/
def Compatible (positiveYounger negativeOlder onset : Int) : Prop :=
  positiveYounger ≤ onset ∧ onset < negativeOlder

/-- An integer onset is compatible exactly when it lies in the stated bracket. -/
theorem bracket_iff (positiveYounger negativeOlder onset : Int) :
    Compatible positiveYounger negativeOlder onset ↔
    positiveYounger ≤ onset ∧ onset ≤ negativeOlder - 1 := by
  unfold Compatible
  constructor <;> intro h <;> constructor <;> omega

/-- Independent integer ages can realize the perfect-detection observations
exactly when the positive lower and negative upper endpoints admit onset. -/
theorem independent_sample_ages (pl pu nl nu onset : Int)
    (hp : pl ≤ pu) (hn : nl ≤ nu) :
    (∃ p n : Int, pl ≤ p ∧ p ≤ pu ∧ nl ≤ n ∧ n ≤ nu ∧
       p ≤ onset ∧ onset < n) ↔ Compatible pl nu onset := by
  constructor
  · rintro ⟨p, n, hp1, hp2, hn1, hn2, hpos, hneg⟩
    unfold Compatible
    constructor <;> omega
  · intro h
    unfold Compatible at h
    by_cases k : nl ≤ onset + 1
    · refine ⟨pl, onset + 1, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;> omega
    · refine ⟨pl, nl, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;> omega

/-- Every compatible pair has a lag within the endpoint differences. -/
theorem lag_bounds (sl su tl tu s t : Int)
    (hs : sl ≤ s ∧ s ≤ su) (ht : tl ≤ t ∧ t ≤ tu) :
    sl - tu ≤ s - t ∧ s - t ≤ su - tl := by constructor <;> omega

/-- Every integer in the endpoint-difference interval is attained. -/
theorem lag_attained (sl su tl tu lag : Int)
    (hs : sl ≤ su) (ht : tl ≤ tu)
    (hl : sl - tu ≤ lag ∧ lag ≤ su - tl) :
    ∃ s t : Int, sl ≤ s ∧ s ≤ su ∧ tl ≤ t ∧ t ≤ tu ∧ s - t = lag := by
  by_cases h : sl ≤ lag + tl
  · refine ⟨lag + tl, tl, ?_, ?_, ?_, ?_, ?_⟩ <;> omega
  · refine ⟨sl, sl - lag, ?_, ?_, ?_, ?_, ?_⟩ <;> omega

structure Case where
  sourceLower : Int
  sourceUpper : Int
  targetLower : Int
  targetUpper : Int
  minimum : Int
  maximum : Int
  limit : Int
  reversal : Bool
  guaranteed : Bool
  deriving Lean.FromJson

def Valid (c : Case) : Prop :=
  c.sourceLower ≤ c.sourceUpper ∧ c.targetLower ≤ c.targetUpper ∧
  c.minimum = c.sourceLower - c.targetUpper ∧
  c.maximum = c.sourceUpper - c.targetLower ∧ 0 ≤ c.limit ∧
  c.reversal = decide (c.minimum < 0) ∧
  c.guaranteed = decide (0 ≤ c.minimum ∧ c.maximum ≤ c.limit)

instance (c : Case) : Decidable (Valid c) := by unfold Valid; infer_instance

def check (c : Case) : Bool := decide (Valid c)

/-- Accepted endpoints are exactly the attainable lag support of the brackets. -/
theorem check_sound (c : Case) (accepted : check c = true) :
    Valid c ∧ ∀ lag : Int,
      (∃ s t : Int, c.sourceLower ≤ s ∧ s ≤ c.sourceUpper ∧
        c.targetLower ≤ t ∧ t ≤ c.targetUpper ∧ s - t = lag) ↔
      c.minimum ≤ lag ∧ lag ≤ c.maximum := by
  have v : Valid c := of_decide_eq_true accepted
  refine ⟨v, ?_⟩
  intro lag
  constructor
  · rintro ⟨s, t, hs1, hs2, ht1, ht2, rfl⟩
    have bounds := lag_bounds _ _ _ _ s t ⟨hs1, hs2⟩ ⟨ht1, ht2⟩
    rw [v.2.2.1, v.2.2.2.1]
    exact bounds
  · intro h
    apply lag_attained _ _ _ _ lag v.1 v.2.1
    rw [v.2.2.1, v.2.2.2.1] at h
    exact h

/-- A negative minimum is an attained reversal, not merely an outer bound. -/
theorem checked_reversal (c : Case) (accepted : check c = true)
    (reported : c.reversal = true) :
    ∃ s t : Int, c.sourceLower ≤ s ∧ s ≤ c.sourceUpper ∧
      c.targetLower ≤ t ∧ t ≤ c.targetUpper ∧ s - t < 0 := by
  have sound := check_sound c accepted
  have negative : c.minimum < 0 := by
    have eq := sound.1.2.2.2.2.2.1
    rw [reported] at eq
    exact of_decide_eq_true eq.symm
  have endpoints := sound.1
  unfold Valid at endpoints
  have existsLag := (sound.2 c.minimum).2 (by constructor <;> omega)
  obtain ⟨s, t, hs1, hs2, ht1, ht2, lag⟩ := existsLag
  exact ⟨s, t, hs1, hs2, ht1, ht2, by omega⟩

/-- The reported guarantee holds simultaneously for every admitted pair. -/
theorem checked_guarantee (c : Case) (accepted : check c = true)
    (reported : c.guaranteed = true) :
    ∀ s t : Int, c.sourceLower ≤ s → s ≤ c.sourceUpper →
      c.targetLower ≤ t → t ≤ c.targetUpper → 0 ≤ s - t ∧ s - t ≤ c.limit := by
  have sound := check_sound c accepted
  have limits : 0 ≤ c.minimum ∧ c.maximum ≤ c.limit := by
    have eq := sound.1.2.2.2.2.2.2
    rw [reported] at eq
    exact of_decide_eq_true eq.symm
  intro s t hs1 hs2 ht1 ht2
  have bounds := (sound.2 (s - t)).1 ⟨s, t, hs1, hs2, ht1, ht2, rfl⟩
  constructor <;> omega

def batchCheck (cases : List Case) : Bool :=
  !cases.isEmpty && cases.length ≤ 256 && cases.all check

theorem batch_sound (cases : List Case) (accepted : batchCheck cases = true) :
    ∀ c ∈ cases, Valid c ∧ ∀ lag : Int,
      (∃ s t : Int, c.sourceLower ≤ s ∧ s ≤ c.sourceUpper ∧
        c.targetLower ≤ t ∧ t ≤ c.targetUpper ∧ s - t = lag) ↔
      c.minimum ≤ lag ∧ lag ≤ c.maximum := by
  intro c member
  simp only [batchCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact check_sound c ((List.all_eq_true.mp accepted.2) c member)

end Pollenomics.OnsetLag
