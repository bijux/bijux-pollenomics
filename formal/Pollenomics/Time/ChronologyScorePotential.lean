import Lean

namespace Pollenomics.ChronologyScore

inductive Path (initial : Nat → Prop) (edge : Nat → Nat → Prop) : Nat → List Nat → Prop where
  | start (n : Nat) (admitted : initial n) : Path initial edge n [n]
  | extend {n : Nat} {nodes : List Nat} (next : Nat)
      (prior : Path initial edge n nodes) (joined : edge n next) :
      Path initial edge next (nodes ++ [next])

def cost (weight : Nat → Int) (nodes : List Nat) : Int :=
  (nodes.map weight).sum

theorem cost_append (weight : Nat → Int) (nodes : List Nat) (next : Nat) :
    cost weight (nodes ++ [next]) = cost weight nodes + weight next := by
  induction nodes with
  | nil => simp [cost]
  | cons n ns ih =>
    simp only [List.cons_append, cost, List.map_cons, List.sum_cons] at ih ⊢
    omega

theorem lower_potential (initial : Nat → Prop) (edge : Nat → Nat → Prop)
    (weight lower : Nat → Int)
    (start : ∀ n, initial n → lower n ≤ weight n)
    (step : ∀ n m, edge n m → lower m ≤ lower n + weight m)
    (n : Nat) (nodes : List Nat) (path : Path initial edge n nodes) :
    lower n ≤ cost weight nodes := by
  induction path with
  | start n admitted => simpa [cost] using start n admitted
  | @extend n nodes next prior joined ih =>
    have advance := step n next joined
    have prefixBound := Int.add_le_add_right ih (weight next)
    have bound := Int.le_trans advance prefixBound
    simpa only [cost_append] using bound

theorem upper_potential (initial : Nat → Prop) (edge : Nat → Nat → Prop)
    (weight upper : Nat → Int)
    (start : ∀ n, initial n → weight n ≤ upper n)
    (step : ∀ n m, edge n m → upper n + weight m ≤ upper m)
    (n : Nat) (nodes : List Nat) (path : Path initial edge n nodes) :
    cost weight nodes ≤ upper n := by
  induction path with
  | start n admitted => simpa [cost] using start n admitted
  | @extend n nodes next prior joined ih =>
    have advance := step n next joined
    have prefixBound := Int.add_le_add_right ih (weight next)
    have bound := Int.le_trans prefixBound advance
    simpa only [cost_append] using bound

theorem global_lower (initial final : Nat → Prop) (edge : Nat → Nat → Prop)
    (weight lower : Nat → Int) (bound : Int)
    (start : ∀ n, initial n → lower n ≤ weight n)
    (step : ∀ n m, edge n m → lower m ≤ lower n + weight m)
    (terminal : ∀ n, final n → bound ≤ lower n)
    (n : Nat) (nodes : List Nat) (path : Path initial edge n nodes) (last : final n) :
    bound ≤ cost weight nodes := by
  exact Int.le_trans (terminal n last) (lower_potential initial edge weight lower start step n nodes path)

theorem global_upper (initial final : Nat → Prop) (edge : Nat → Nat → Prop)
    (weight upper : Nat → Int) (bound : Int)
    (start : ∀ n, initial n → weight n ≤ upper n)
    (step : ∀ n m, edge n m → upper n + weight m ≤ upper m)
    (terminal : ∀ n, final n → upper n ≤ bound)
    (n : Nat) (nodes : List Nat) (path : Path initial edge n nodes) (last : final n) :
    cost weight nodes ≤ bound := by
  exact Int.le_trans (upper_potential initial edge weight upper start step n nodes path) (terminal n last)

#print axioms Pollenomics.ChronologyScore.lower_potential
#print axioms Pollenomics.ChronologyScore.upper_potential
#print axioms Pollenomics.ChronologyScore.global_lower
#print axioms Pollenomics.ChronologyScore.global_upper
end Pollenomics.ChronologyScore
