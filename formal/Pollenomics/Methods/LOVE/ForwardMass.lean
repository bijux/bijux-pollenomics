import Lean

namespace Pollenomics

/-- One nonnegative ring weight, with its ordered declared identity. -/
structure ForwardRing where
  name : String
  fraction : Nat
  deriving Repr, DecidableEq, Lean.FromJson

/-- A single taxon on the shared homogeneous-cover axis.
    Regional mass is already productivity-weighted and uses the product scale. -/
structure ForwardTaxon where
  name : String
  cover : Nat
  productivity : Nat
  regional : Nat
  kernels : List Nat
  deriving Repr, DecidableEq, Lean.FromJson

/-- Exact product-scale local plus already weighted regional deposition. -/
def forwardMass (rings : List ForwardRing) (taxa : List ForwardTaxon) : List Nat :=
  taxa.map fun taxon =>
    taxon.regional + taxon.cover * taxon.productivity *
      (List.zipWith (fun ring kernel => ring.fraction * kernel) rings taxon.kernels).sum

/-- The forward numerator axis preserves the supplied ordered taxon count. -/
theorem forwardMass_length (rings : List ForwardRing) (taxa : List ForwardTaxon) :
    (forwardMass rings taxa).length = taxa.length := by
  simp [forwardMass]

/-- Bind the ordered axes, supplied masses and common positive denominator. -/
def forwardMassCheck (rings : List ForwardRing) (taxa : List ForwardTaxon)
    (masses : List Nat) (denominator : Nat) : Bool :=
  decide (rings ≠ [] ∧ taxa ≠ [] ∧
    (rings.map ForwardRing.name).Nodup ∧ (taxa.map ForwardTaxon.name).Nodup ∧
    (∀ ring ∈ rings, ring.name ≠ "") ∧
    (∀ taxon ∈ taxa, taxon.name ≠ "" ∧ taxon.kernels.length = rings.length ∧ 0 < taxon.productivity) ∧
    masses = forwardMass rings taxa ∧ denominator = masses.sum ∧ 0 < denominator)

/-- Accepted integer numerators exactly close against their positive sum. -/
theorem forwardMassCheck_sound (rings : List ForwardRing) (taxa : List ForwardTaxon)
    (masses : List Nat) (denominator : Nat)
    (accepted : forwardMassCheck rings taxa masses denominator = true) :
    rings ≠ [] ∧ taxa ≠ [] ∧
    (rings.map ForwardRing.name).Nodup ∧ (taxa.map ForwardTaxon.name).Nodup ∧
    (∀ ring ∈ rings, ring.name ≠ "") ∧
    (∀ taxon ∈ taxa, taxon.name ≠ "" ∧ taxon.kernels.length = rings.length ∧ 0 < taxon.productivity) ∧
    masses = forwardMass rings taxa ∧ denominator = masses.sum ∧ 0 < denominator := by
  exact of_decide_eq_true accepted

/-- Every accepted numerator vector has one value per taxon and sums to its denominator. -/
theorem forwardMassCheck_closure (rings : List ForwardRing) (taxa : List ForwardTaxon)
    (masses : List Nat) (denominator : Nat)
    (accepted : forwardMassCheck rings taxa masses denominator = true) :
    masses.length = taxa.length ∧ masses.sum = denominator ∧ 0 < denominator := by
  have h := forwardMassCheck_sound rings taxa masses denominator accepted
  obtain ⟨_, _, _, _, _, _, massEq, denominatorEq, positive⟩ := h
  exact ⟨by rw [massEq]; exact forwardMass_length rings taxa, denominatorEq.symm, positive⟩

/-- A zero terrestrial ring contributes no local deposition for any kernel. -/
theorem forward_zero_fraction (cover ppe kernel : Nat) :
    cover * ppe * (0 * kernel) = 0 := by simp

/-- A zero kernel shell contributes no local deposition at any terrestrial weight. -/
theorem forward_zero_kernel (cover ppe fraction : Nat) :
    cover * ppe * (fraction * 0) = 0 := by simp

end Pollenomics
