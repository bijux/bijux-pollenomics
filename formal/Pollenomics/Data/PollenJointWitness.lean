import Pollenomics.Data.PollenCodetection

namespace Pollenomics.PollenJointWitness
open Pollenomics.PollenCodetection

structure Query where
  bin : Nat
  taxa : List Nat
  witnesses : List Nat
  deriving Lean.FromJson, Repr

def witnessIds (samples : List Sample) (taxa : List Nat) : List Nat :=
  samples.filterMap fun s => if taxa.all s.taxa.contains then some s.id else none

def checkQuery (bins : List Bin) (query : Query) : Bool :=
  match bins[query.bin]? with
  | none => false
  | some bin =>
    decide (query.taxa.length = 3 ∧ query.taxa.Nodup) &&
      query.taxa.all (fun taxon => decide (0 < taxon)) &&
      query.taxa.all bin.taxa.contains &&
      (query.witnesses == witnessIds bin.samples query.taxa)

theorem witness_membership (samples : List Sample) (taxa : List Nat) (id : Nat) :
    id ∈ witnessIds samples taxa ↔ ∃ sample ∈ samples,
      sample.id = id ∧ ∀ taxon ∈ taxa, taxon ∈ sample.taxa := by
  simp only [witnessIds, List.mem_filterMap]
  constructor
  · rintro ⟨sample, member, chosen⟩
    split at chosen
    next detected =>
      simp only [List.all_eq_true, List.contains_iff_mem] at detected
      simp only [Option.some.injEq] at chosen
      exact ⟨sample, member, chosen, detected⟩
    next _ => contradiction
  · rintro ⟨sample, member, equal, detected⟩
    refine ⟨sample, member, ?_⟩
    have all : taxa.all sample.taxa.contains = true := by
      simpa only [List.all_eq_true, List.contains_iff_mem] using detected
    simp [all, equal]

theorem checked_witness (bins : List Bin) (query : Query) (bin : Bin)
    (index : bins[query.bin]? = some bin) (accepted : checkQuery bins query = true)
    (id : Nat) : id ∈ query.witnesses ↔ ∃ sample ∈ bin.samples,
      sample.id = id ∧ ∀ taxon ∈ query.taxa, taxon ∈ sample.taxa := by
  simp only [checkQuery, index, Bool.and_eq_true, beq_iff_eq] at accepted
  rw [accepted.2]
  exact witness_membership bin.samples query.taxa id

end Pollenomics.PollenJointWitness
