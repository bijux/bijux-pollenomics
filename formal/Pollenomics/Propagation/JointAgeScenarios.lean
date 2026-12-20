import Lean
namespace Pollenomics.JointAge

/-- A complete caller-declared age triple, without interpolating missing ages. -/
structure Scenario where
  older : Int
  middle : Int
  younger : Int
  firstAllowed : Bool
  secondAllowed : Bool
  deriving Repr, DecidableEq, Lean.FromJson

def feasible (limit : Int) (s : Scenario) : Bool :=
  s.firstAllowed && s.secondAllowed &&
  decide (0 < s.older - s.middle ∧ s.older - s.middle ≤ limit ∧
    0 < s.middle - s.younger ∧ s.middle - s.younger ≤ limit)

def hasWitness (limit : Int) (scenarios : List Scenario) : Bool :=
  scenarios.any (feasible limit)

theorem witness_iff (limit : Int) (scenarios : List Scenario) :
    hasWitness limit scenarios = true ↔ ∃ s ∈ scenarios,
      s.firstAllowed = true ∧ s.secondAllowed = true ∧
      0 < s.older - s.middle ∧ s.older - s.middle ≤ limit ∧
      0 < s.middle - s.younger ∧ s.middle - s.younger ≤ limit := by
  simp [hasWitness, feasible, List.any_eq_true, and_assoc]

/-- Integer middle ages for fixed endpoints satisfy both positive lag limits. -/
theorem middleAge (lo hi old young limit : Int) :
    (∃ m : Int, lo ≤ m ∧ m ≤ hi ∧ 0 < old-m ∧ old-m ≤ limit ∧
        0 < m-young ∧ m-young ≤ limit) ↔
    max lo (max (old-limit) (young+1)) ≤ min hi (min (old-1) (young+limit)) := by
  constructor
  · rintro ⟨m, h⟩
    simp only [Int.max_le, Int.le_min]
    repeat first | constructor | omega
  · intro h
    let m := max lo (max (old-limit) (young+1))
    refine ⟨m, ?_⟩
    dsimp [m] at *
    simp only [Int.max_le, Int.le_min] at *
    repeat first | constructor | omega
end Pollenomics.JointAge

namespace Pollenomics.JointAge

structure Edge where
  source : Nat
  target : Nat
  admitted : Bool
  deriving Repr, DecidableEq, Lean.FromJson

def active (ages : List Int) (limit : Int) (e : Edge) : Bool :=
  e.admitted && decide (0 < ages.getD e.source 0 - ages.getD e.target 0 ∧
    ages.getD e.source 0 - ages.getD e.target 0 ≤ limit)

def countActive (ages : List Int) (limit : Int) (edges : List Edge) : Nat :=
  (edges.filter (active ages limit)).length

def countNoIncoming (ages : List Int) (limit : Int) (edges : List Edge) : Nat :=
  ((List.range ages.length).filter fun i => !(edges.any fun e =>
    active ages limit e && e.target == i)).length

structure Census where
  ages : List Int
  edges : List Edge
  limit : Int
  activeCount : Nat
  noIncomingCount : Nat
  deriving Lean.FromJson

def censusCheck (c : Census) : Bool :=
  decide (0 < c.ages.length ∧ c.ages.length ≤ 32 ∧ c.edges.length ≤ 128 ∧
    0 ≤ c.limit ∧ c.activeCount = countActive c.ages c.limit c.edges ∧
    c.noIncomingCount = countNoIncoming c.ages c.limit c.edges) &&
  c.edges.all (fun e => decide (e.source < c.ages.length ∧ e.target < c.ages.length ∧ e.source ≠ e.target))

theorem census_sound (c : Census) (checked : censusCheck c = true) :
    c.activeCount = countActive c.ages c.limit c.edges ∧
    c.noIncomingCount = countNoIncoming c.ages c.limit c.edges ∧
    ∀ e ∈ c.edges, e.source < c.ages.length ∧ e.target < c.ages.length ∧ e.source ≠ e.target := by
  have h := Bool.and_eq_true_iff.mp checked
  have v := of_decide_eq_true h.1
  refine ⟨v.2.2.2.2.1, v.2.2.2.2.2, ?_⟩
  intro e mem
  exact of_decide_eq_true ((List.all_eq_true.mp h.2) e mem)

end Pollenomics.JointAge

namespace Pollenomics.JointAge

structure Request where
  cases : List Census
  pathScenarios : List Scenario
  pathLimit : Int
  pathPossible : Bool
  deriving Lean.FromJson

def requestCheck (r : Request) : Bool :=
  decide (0 < r.cases.length ∧ r.cases.length ≤ 128 ∧ r.pathScenarios.length ≤ 128 ∧
    0 ≤ r.pathLimit ∧ r.pathPossible = hasWitness r.pathLimit r.pathScenarios) &&
  r.cases.all censusCheck

theorem request_sound (r : Request) (checked : requestCheck r = true) :
    (r.pathPossible = true ↔ ∃ s ∈ r.pathScenarios,
      s.firstAllowed = true ∧ s.secondAllowed = true ∧
      0 < s.older - s.middle ∧ s.older - s.middle ≤ r.pathLimit ∧
      0 < s.middle - s.younger ∧ s.middle - s.younger ≤ r.pathLimit) ∧
    ∀ c ∈ r.cases, c.activeCount = countActive c.ages c.limit c.edges ∧
      c.noIncomingCount = countNoIncoming c.ages c.limit c.edges ∧
      ∀ e ∈ c.edges, e.source < c.ages.length ∧ e.target < c.ages.length ∧ e.source ≠ e.target := by
  have h := Bool.and_eq_true_iff.mp checked
  have v := of_decide_eq_true h.1
  constructor
  · rw [v.2.2.2.2]
    exact witness_iff r.pathLimit r.pathScenarios
  · intro c member
    exact census_sound c ((List.all_eq_true.mp h.2) c member)
end Pollenomics.JointAge
