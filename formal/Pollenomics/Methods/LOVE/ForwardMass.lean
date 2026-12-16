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


/-- A taxon's represented regional and other-shell mass plus one shell kernel. -/
structure SplitShellTaxon where
  regional : Nat
  cover : Nat
  productivity : Nat
  other : Nat
  parentKernel : Nat
  leftKernel : Nat
  rightKernel : Nat

/-- Original and split numerators retain the same regional and other-shell terms. -/
def parentShellMass (fraction : Nat) (row : SplitShellTaxon) : Nat :=
  row.regional + row.cover * row.productivity * (row.other + fraction * row.parentKernel)

def splitShellMass (fraction : Nat) (row : SplitShellTaxon) : Nat :=
  row.regional + row.cover * row.productivity *
    (row.other + fraction * row.leftKernel + fraction * row.rightKernel)

/-- An additive kernel split preserves every represented taxon mass. -/
theorem additive_shell_mass (fraction : Nat) (row : SplitShellTaxon)
    (additive : row.parentKernel = row.leftKernel + row.rightKernel) :
    parentShellMass fraction row = splitShellMass fraction row := by
  simp [parentShellMass, splitShellMass, additive, Nat.mul_add, Nat.add_assoc]

/-- The full numerator axis and its sum are unchanged under per-taxon additive splits. -/
theorem additive_shell_panel (fraction : Nat) (rows : List SplitShellTaxon)
    (additive : ∀ row ∈ rows, row.parentKernel = row.leftKernel + row.rightKernel) :
    rows.map (parentShellMass fraction) = rows.map (splitShellMass fraction) ∧
    (rows.map (parentShellMass fraction)).sum = (rows.map (splitShellMass fraction)).sum := by
  have same : rows.map (parentShellMass fraction) = rows.map (splitShellMass fraction) := by
    apply List.map_congr_left
    intro row member
    exact additive_shell_mass fraction row (additive row member)
  exact ⟨same, by rw [same]⟩

/-- Equal positive totals retain each represented normalized response. -/
theorem additive_shell_normalized (fraction : Nat) (rows : List SplitShellTaxon)
    (additive : ∀ row ∈ rows, row.parentKernel = row.leftKernel + row.rightKernel)
    (positive : 0 < (rows.map (parentShellMass fraction)).sum)
    (row : SplitShellTaxon) (member : row ∈ rows) :
    0 < (rows.map (splitShellMass fraction)).sum ∧
    parentShellMass fraction row * (rows.map (splitShellMass fraction)).sum =
      splitShellMass fraction row * (rows.map (parentShellMass fraction)).sum := by
  have panel := additive_shell_panel fraction rows additive
  have one := additive_shell_mass fraction row (additive row member)
  rw [← panel.2, ← one]
  exact ⟨positive, rfl⟩

end Pollenomics
