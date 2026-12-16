import Pollenomics.Data.PollenMissingCompletion

namespace Pollenomics.PollenFrequencyBounds
open Pollenomics.PollenMissingCompletion

def lower (observation : Option Bool) : Bool := observation.getD false
def upper (observation : Option Bool) : Bool := observation.getD true

theorem lower_compatible (observation : Option Bool) :
    compatible observation (lower observation) = true := by
  cases observation <;> simp [compatible, lower]

theorem upper_compatible (observation : Option Bool) :
    compatible observation (upper observation) = true := by
  cases observation <;> simp [compatible, upper]

theorem lower_forced (observation : Option Bool) (completion : Bool)
    (admitted : compatible observation completion = true)
    (positive : lower observation = true) : completion = true := by
  cases observation with
  | none => simp [lower] at positive
  | some known => cases known <;> cases completion <;> simp_all [lower, compatible]

theorem upper_permits (observation : Option Bool) (completion : Bool)
    (admitted : compatible observation completion = true)
    (positive : completion = true) : upper observation = true := by
  cases observation with
  | none => rfl
  | some known => cases known <;> cases completion <;> simp_all [upper, compatible]

def count (samples : List Sample) (left right : Sample → Bool) : Nat :=
  samples.countP fun sample => left sample && right sample

theorem count_bounds (samples : List Sample) (left right : Nat)
    (l r : Sample → Bool)
    (admitted : ∀ sample ∈ samples,
      compatible (value sample left) (l sample) = true ∧
      compatible (value sample right) (r sample) = true) :
    count samples (fun s => lower (value s left)) (fun s => lower (value s right)) ≤ count samples l r ∧
    count samples l r ≤ count samples (fun s => upper (value s left)) (fun s => upper (value s right)) := by
  constructor
  · apply List.countP_mono_left
    intro sample member positive
    simp only [Bool.and_eq_true] at positive ⊢
    exact ⟨lower_forced _ _ (admitted sample member).1 positive.1,
      lower_forced _ _ (admitted sample member).2 positive.2⟩
  · apply List.countP_mono_left
    intro sample member positive
    simp only [Bool.and_eq_true] at positive ⊢
    exact ⟨upper_permits _ _ (admitted sample member).1 positive.1,
      upper_permits _ _ (admitted sample member).2 positive.2⟩

end Pollenomics.PollenFrequencyBounds

namespace Pollenomics.PollenFrequencyBounds
open Pollenomics.PollenMissingCompletion

structure Assignment where
  id : Nat
  left : Bool
  right : Bool
  deriving Lean.FromJson, Repr, DecidableEq

structure Claim where
  bin : Nat
  row : Nat
  denominator : Nat
  minimum : Nat
  maximum : Nat
  lowerCompletion : List Assignment
  upperCompletion : List Assignment
  deriving Lean.FromJson

def roster (samples : List Sample) (left right : Nat) (resolve : Option Bool → Bool) : List Assignment :=
  samples.map fun sample => ⟨sample.id, resolve (value sample left), resolve (value sample right)⟩

def check (bins : List Bin) (claim : Claim) : Bool :=
  match bins[claim.bin]? with
  | none => false
  | some bin => match bin.rows[claim.row]? with
    | none => false
    | some row =>
      decide (row.left ≠ row.right ∧ 0 < bin.samples.length ∧
        claim.denominator = bin.samples.length ∧
        claim.minimum = count bin.samples (fun s => lower (value s row.left)) (fun s => lower (value s row.right)) ∧
        claim.maximum = count bin.samples (fun s => upper (value s row.left)) (fun s => upper (value s row.right)) ∧
        claim.lowerCompletion = roster bin.samples row.left row.right lower ∧
        claim.upperCompletion = roster bin.samples row.left row.right upper)

theorem checked_bounds (bins : List Bin) (claim : Claim) (bin : Bin) (row : Pair)
    (selectedBin : bins[claim.bin]? = some bin) (selectedRow : bin.rows[claim.row]? = some row)
    (accepted : check bins claim = true) (l r : Sample → Bool)
    (admitted : ∀ sample ∈ bin.samples,
      compatible (value sample row.left) (l sample) = true ∧
      compatible (value sample row.right) (r sample) = true) :
    claim.denominator = bin.samples.length ∧
    claim.lowerCompletion = roster bin.samples row.left row.right lower ∧
    claim.upperCompletion = roster bin.samples row.left row.right upper ∧
    (∀ sample ∈ bin.samples,
      compatible (value sample row.left) (lower (value sample row.left)) = true ∧
      compatible (value sample row.right) (lower (value sample row.right)) = true ∧
      compatible (value sample row.left) (upper (value sample row.left)) = true ∧
      compatible (value sample row.right) (upper (value sample row.right)) = true) ∧
    claim.minimum ≤ count bin.samples l r ∧ count bin.samples l r ≤ claim.maximum := by
  simp only [check, selectedBin, selectedRow, decide_eq_true_eq] at accepted
  obtain ⟨_, _, denom, lo, hi, lowRoster, highRoster⟩ := accepted
  have bounds := count_bounds bin.samples row.left row.right l r admitted
  rw [lo, hi]
  refine ⟨denom, lowRoster, highRoster, ?_, bounds⟩
  intro sample _
  exact ⟨lower_compatible _, lower_compatible _, upper_compatible _, upper_compatible _⟩

end Pollenomics.PollenFrequencyBounds
