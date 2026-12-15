import Lean

namespace Pollenomics.PollenCodetection
structure Sample where
  id : Nat
  taxa : List Nat
  deriving Lean.FromJson, Repr
structure PairRow where
  left : Nat
  right : Nat
  witnesses : List Nat
  deriving Lean.FromJson, Repr
structure Bin where
  taxa : List Nat
  samples : List Sample
  rows : List PairRow
  deriving Lean.FromJson, Repr

def witnessIds (samples : List Sample) (left right : Nat) : List Nat :=
  samples.filterMap fun s => if s.taxa.contains left && s.taxa.contains right then some s.id else none

def pooled (samples : List Sample) (taxon : Nat) : Bool :=
  samples.any fun s => s.taxa.contains taxon

def sameSample (samples : List Sample) (left right : Nat) : Bool :=
  !(witnessIds samples left right).isEmpty

def pooledPair (samples : List Sample) (left right : Nat) : Bool :=
  pooled samples left && pooled samples right

def pooledOnly (samples : List Sample) (left right : Nat) : Bool :=
  pooledPair samples left right && !sameSample samples left right

theorem same_implies_pooled (samples : List Sample) (left right : Nat)
    (h : sameSample samples left right = true) : pooledPair samples left right = true := by
  cases eq : witnessIds samples left right with
  | nil => simp [sameSample, eq] at h
  | cons id rest =>
    have member : id ∈ witnessIds samples left right := by simp [eq]
    simp only [witnessIds, List.mem_filterMap] at member
    obtain ⟨sample, sampleMem, chosen⟩ := member
    split at chosen
    next detected =>
      simp only [Bool.and_eq_true, List.contains_iff_mem] at detected
      simp only [pooledPair, pooled, Bool.and_eq_true, List.any_eq_true, List.contains_iff_mem]
      exact ⟨⟨sample, sampleMem, detected.1⟩, ⟨sample, sampleMem, detected.2⟩⟩
    next _ => contradiction

theorem pooled_partition (samples : List Sample) (left right : Nat) :
    pooledPair samples left right = true ↔
      sameSample samples left right = true ∨ pooledOnly samples left right = true := by
  unfold pooledOnly
  cases h : sameSample samples left right <;> simp [h, same_implies_pooled samples left right]

theorem partition_disjoint (samples : List Sample) (left right : Nat) :
    ¬ (sameSample samples left right = true ∧ pooledOnly samples left right = true) := by
  cases h : sameSample samples left right <;> simp [pooledOnly, h]

def allPairs : List Nat → List (Nat × Nat)
  | [] => []
  | n :: ns => ns.map (n, ·) ++ allPairs ns

def checkRow (samples : List Sample) (row : PairRow) : Bool :=
  pooledPair samples row.left row.right && (row.witnesses == witnessIds samples row.left row.right)

def checkBin (b : Bin) : Bool :=
  decide (b.taxa.Nodup ∧ (b.samples.map Sample.id).Nodup) &&
  b.samples.all (fun s => decide s.taxa.Nodup && s.taxa.all b.taxa.contains) &&
  b.taxa.all (pooled b.samples) &&
  (b.rows.map (fun row => (row.left,row.right)) == allPairs b.taxa) &&
  b.rows.all (checkRow b.samples)

theorem checked_row (b : Bin) (accepted : checkBin b = true) (row : PairRow)
    (member : row ∈ b.rows) :
    pooledPair b.samples row.left row.right = true ∧ row.witnesses = witnessIds b.samples row.left row.right := by
  simp only [checkBin, Bool.and_eq_true] at accepted
  have h := (List.all_eq_true.mp accepted.2) row member
  simpa only [checkRow, Bool.and_eq_true, beq_iff_eq] using h

theorem witness_membership (samples : List Sample) (left right id : Nat) :
    id ∈ witnessIds samples left right ↔
      ∃ sample ∈ samples, sample.id = id ∧ left ∈ sample.taxa ∧ right ∈ sample.taxa := by
  simp only [witnessIds, List.mem_filterMap]
  constructor
  · intro h
    obtain ⟨sample, member, chosen⟩ := h
    split at chosen
    next detected =>
      simp only [Bool.and_eq_true, List.contains_iff_mem] at detected
      simp only [Option.some.injEq] at chosen
      exact ⟨sample, member, chosen, detected.1, detected.2⟩
    next _ => contradiction
  · intro h
    obtain ⟨sample, member, equal, l, r⟩ := h
    refine ⟨sample, member, ?_⟩
    simp [l, r, equal]

theorem checked_roster (b : Bin) (accepted : checkBin b = true) :
    b.rows.map (fun row => (row.left,row.right)) = allPairs b.taxa := by
  simp only [checkBin, Bool.and_eq_true] at accepted
  simpa only [beq_iff_eq] using accepted.1.2

theorem checked_witness (b : Bin) (accepted : checkBin b = true) (row : PairRow)
    (member : row ∈ b.rows) (id : Nat) :
    id ∈ row.witnesses ↔ ∃ sample ∈ b.samples,
      sample.id = id ∧ row.left ∈ sample.taxa ∧ row.right ∈ sample.taxa := by
  rw [(checked_row b accepted row member).2]
  exact witness_membership b.samples row.left row.right id

#print axioms Pollenomics.PollenCodetection.witness_membership
#print axioms Pollenomics.PollenCodetection.checked_roster
#print axioms Pollenomics.PollenCodetection.checked_witness
#print axioms Pollenomics.PollenCodetection.same_implies_pooled
#print axioms Pollenomics.PollenCodetection.pooled_partition
#print axioms Pollenomics.PollenCodetection.partition_disjoint
#print axioms Pollenomics.PollenCodetection.checked_row
end Pollenomics.PollenCodetection
