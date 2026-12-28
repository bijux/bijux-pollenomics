import Lean

/-! Finite point-window evidence over one explicitly owned profile and literal
reported taxon. Source authentication remains in the calling producer. -/
namespace Pollenomics.CerealWindowWitness.Scoped

structure Profile where
  snapshotSha256 : String
  responseSha256 : String
  site : Nat
  collection : Nat
  dataset : Nat
  chronology : Nat
  taxon : Nat
  taxonPolicy : String
  deriving Lean.FromJson, Lean.ToJson, Repr, DecidableEq

structure Observation where
  profile : Profile
  sample : Nat
  occurrenceSample : Nat
  ageTenthsBp : Int
  count : Nat
  deriving Lean.FromJson, Lean.ToJson, Repr, DecidableEq

structure Request where
  schemaVersion : Nat
  profile : Profile
  observations : List Observation
  younger : Option Observation
  older : Option Observation
  youngerLower : Int
  youngerUpper : Int
  olderLower : Int
  olderUpper : Int
  deriving Lean.FromJson, Lean.ToJson, Repr

def profileValid (profile : Profile) : Prop :=
  profile.snapshotSha256 ≠ "" ∧ profile.responseSha256 ≠ "" ∧
  profile.site > 0 ∧ profile.collection > 0 ∧ profile.dataset > 0 ∧
  profile.chronology > 0 ∧ profile.taxon > 0 ∧
  profile.taxonPolicy = "literal-native-pollen-nisp.v1"

instance (profile : Profile) : Decidable (profileValid profile) := by
  unfold profileValid
  infer_instance

def admitted (profile : Profile) (o : Observation) : Prop :=
  o.profile = profile ∧ o.sample > 0 ∧ o.occurrenceSample = o.sample ∧
  0 ≤ o.ageTenthsBp ∧ o.count > 0

instance (profile : Profile) (o : Observation) : Decidable (admitted profile o) := by
  unfold admitted
  infer_instance

def rosterValid (r : Request) : Prop :=
  (r.observations.map Observation.sample).Nodup ∧
  ∀ o ∈ r.observations, admitted r.profile o

instance (r : Request) : Decidable (rosterValid r) := by
  unfold rosterValid
  infer_instance

def boundariesValid (r : Request) : Prop :=
  0 ≤ r.youngerLower ∧ r.youngerLower < r.youngerUpper ∧
  r.youngerUpper ≤ r.olderLower ∧ r.olderLower < r.olderUpper

instance (r : Request) : Decidable (boundariesValid r) := by
  unfold boundariesValid
  infer_instance

def pairConditions (r : Request) (younger older : Observation) : Prop :=
  younger.sample ≠ older.sample ∧
  r.youngerLower ≤ younger.ageTenthsBp ∧ younger.ageTenthsBp < r.youngerUpper ∧
  r.olderLower ≤ older.ageTenthsBp ∧ older.ageTenthsBp < r.olderUpper

instance (r : Request) (younger older : Observation) : Decidable (pairConditions r younger older) := by
  unfold pairConditions
  infer_instance

def pairValid (r : Request) : Prop :=
  match r.younger, r.older with
  | some younger, some older =>
    younger ∈ r.observations ∧ older ∈ r.observations ∧ pairConditions r younger older
  | _, _ => False

instance (r : Request) : Decidable (pairValid r) := by
  unfold pairValid
  split <;> infer_instance

def requestValid (r : Request) : Prop :=
  r.schemaVersion = 1 ∧ profileValid r.profile ∧ boundariesValid r ∧ rosterValid r

instance (r : Request) : Decidable (requestValid r) := by
  unfold requestValid
  infer_instance

def check (r : Request) : Bool :=
  decide (requestValid r ∧ pairValid r)

def hasPair (r : Request) : Bool :=
  r.observations.any fun younger =>
    r.observations.any fun older => decide (pairConditions r younger older)

inductive Verdict where
  | accepted | noPair | emptyRoster | rejected
  deriving Repr, DecidableEq

def evaluate (r : Request) : Verdict :=
  if check r then .accepted
  else if !(decide (requestValid r)) then .rejected
  else if r.younger.isSome || r.older.isSome then .rejected
  else if r.observations.isEmpty then .emptyRoster
  else if hasPair r then .rejected
  else .noPair

theorem accepted_sound (r : Request) (h : evaluate r = .accepted) :
    requestValid r ∧ pairValid r := by
  unfold evaluate at h
  split at h
  · apply of_decide_eq_true
    assumption
  · split at h
    · contradiction
    · split at h
      · contradiction
      · split at h
        · contradiction
        · split at h <;> contradiction

theorem accepted_observations (r : Request) (h : evaluate r = .accepted)
    (y o : Observation) (hy : r.younger = some y) (ho : r.older = some o) :
    admitted r.profile y ∧ admitted r.profile o ∧ pairConditions r y o := by
  have checked := accepted_sound r h
  have pair : y ∈ r.observations ∧ o ∈ r.observations ∧ pairConditions r y o := by
    simpa [pairValid, hy, ho] using checked.2
  exact ⟨checked.1.2.2.2.2 y pair.1, checked.1.2.2.2.2 o pair.2.1, pair.2.2⟩

theorem complete_on_admitted_roster (r : Request)
    (valid : requestValid r) (pair : pairValid r) : evaluate r = .accepted := by
  have checked : check r = true := decide_eq_true ⟨valid, pair⟩
  simp [evaluate, checked]

theorem has_pair_iff (r : Request) :
    hasPair r = true ↔
      ∃ younger ∈ r.observations, ∃ older ∈ r.observations, pairConditions r younger older := by
  simp [hasPair, List.any_eq_true]

theorem no_pair_sound (r : Request) (h : evaluate r = .noPair) :
    requestValid r ∧ r.observations ≠ [] ∧
    ¬ ∃ younger ∈ r.observations, ∃ older ∈ r.observations, pairConditions r younger older := by
  unfold evaluate at h
  split at h
  · contradiction
  · split at h
    · contradiction
    · rename_i hv
      have valid : requestValid r := by simpa using hv
      split at h
      · contradiction
      · split at h
        · contradiction
        · rename_i hn
          split at h
          · contradiction
          · rename_i hp
            exact ⟨valid, by simpa using hn, fun pair => hp ((has_pair_iff r).2 pair)⟩

end Pollenomics.CerealWindowWitness.Scoped
