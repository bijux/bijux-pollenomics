import Lean

/-! A conditional finite-roster witness. Source decoding and scientific
chronology admission are separate obligations of the caller. -/
namespace Pollenomics.CerealWindowWitness

structure Observation where
  source : Nat
  site : Nat
  collection : Nat
  dataset : Nat
  sample : Nat
  occurrenceSample : Nat
  chronology : Nat
  taxonPolicy : Nat
  taxon : Nat
  ageTenthsBp : Int
  count : Nat
  deriving Lean.FromJson, Repr, DecidableEq

structure Request where
  observations : List Observation
  younger : Observation
  older : Observation
  youngerLower : Int
  youngerUpper : Int
  olderLower : Int
  olderUpper : Int
  deriving Lean.FromJson, Repr

def admitted (o : Observation) : Prop :=
  o.source = 1 ∧ o.site = 28872 ∧ o.collection = 39241 ∧ o.dataset = 54001 ∧
  o.sample > 0 ∧ o.occurrenceSample = o.sample ∧ o.chronology = 38422 ∧
  o.taxonPolicy = 1 ∧ o.taxon = 3926 ∧ o.count > 0

instance (o : Observation) : Decidable (admitted o) := by
  unfold admitted
  infer_instance

def rosterValid (r : Request) : Prop :=
  (r.observations.map Observation.sample).Nodup ∧
  ∀ o ∈ r.observations, admitted o

instance (r : Request) : Decidable (rosterValid r) := by
  unfold rosterValid
  infer_instance

def pairConditions (younger older : Observation) : Prop :=
  younger.sample ≠ older.sample ∧
  0 ≤ younger.ageTenthsBp ∧ younger.ageTenthsBp < 1000 ∧
  1000 ≤ older.ageTenthsBp ∧ older.ageTenthsBp < 3500

instance (younger older : Observation) : Decidable (pairConditions younger older) := by
  unfold pairConditions
  infer_instance

def pairValid (r : Request) : Prop :=
  r.younger ∈ r.observations ∧ r.older ∈ r.observations ∧
  pairConditions r.younger r.older

instance (r : Request) : Decidable (pairValid r) := by
  unfold pairValid
  infer_instance

def boundariesValid (r : Request) : Prop :=
  r.youngerLower = 0 ∧ r.youngerUpper = 1000 ∧
  r.olderLower = 1000 ∧ r.olderUpper = 3500

instance (r : Request) : Decidable (boundariesValid r) := by
  unfold boundariesValid
  infer_instance

def check (r : Request) : Bool :=
  decide (boundariesValid r ∧ rosterValid r ∧ pairValid r)

theorem sound (r : Request) (h : check r = true) :
    boundariesValid r ∧ rosterValid r ∧ pairValid r := of_decide_eq_true h

theorem accepted_observations_admitted (r : Request) (h : check r = true) :
    admitted r.younger ∧ admitted r.older := by
  have verified := sound r h
  exact ⟨verified.2.1.2 r.younger verified.2.2.1,
    verified.2.1.2 r.older verified.2.2.2.1⟩

theorem complete_on_admitted_roster (r : Request)
    (bounds : boundariesValid r) (roster : rosterValid r)
    (pair : pairValid r) : check r = true := by
  exact decide_eq_true ⟨bounds, roster, pair⟩

def hasPair (observations : List Observation) : Bool :=
  observations.any fun younger =>
    observations.any fun older => decide (pairConditions younger older)

theorem has_pair_iff (observations : List Observation) :
    hasPair observations = true ↔
      ∃ younger ∈ observations, ∃ older ∈ observations, pairConditions younger older := by
  simp [hasPair, List.any_eq_true]

#print axioms Pollenomics.CerealWindowWitness.accepted_observations_admitted
#print axioms Pollenomics.CerealWindowWitness.complete_on_admitted_roster
#print axioms Pollenomics.CerealWindowWitness.has_pair_iff
end Pollenomics.CerealWindowWitness
