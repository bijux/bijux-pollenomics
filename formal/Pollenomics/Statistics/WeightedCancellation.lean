import Pollenomics.Statistics.DirectionalCancellation

namespace Pollenomics
structure WeightedDirection where
  weight : Nat
  positive : Nat
  negative : Nat

def rawDirection (x : WeightedDirection) : Nat := x.weight * (x.positive + x.negative)
def groupDirection (x : WeightedDirection) : Nat := x.weight * ((x.positive - x.negative) + (x.negative - x.positive))
def withinDirection (x : WeightedDirection) : Nat := x.weight * min x.positive x.negative
def positiveDirection (x : WeightedDirection) : Nat := x.weight * (x.positive - x.negative)
def negativeDirection (x : WeightedDirection) : Nat := x.weight * (x.negative - x.positive)
def total (f : WeightedDirection → Nat) (xs : List WeightedDirection) : Nat := (xs.map f).sum

theorem weighted_direction (x : WeightedDirection) :
    rawDirection x = groupDirection x + 2 * withinDirection x := by
  have h := directionalCancellation x.positive x.negative
  simp only [rawDirection, groupDirection, withinDirection]
  rw [← h, Nat.mul_add, Nat.mul_add]
  simp only [Nat.mul_assoc, Nat.mul_comm]

theorem weighted_directions (xs : List WeightedDirection) :
    total rawDirection xs = total groupDirection xs + 2 * total withinDirection xs := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    simp only [total, List.map_cons, List.sum_cons] at *
    have h := weighted_direction x
    omega

theorem group_components (xs : List WeightedDirection) :
    total groupDirection xs = total positiveDirection xs + total negativeDirection xs := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    simp only [total, List.map_cons, List.sum_cons] at *
    simp only [groupDirection, positiveDirection, negativeDirection, Nat.mul_add]
    omega

def positiveGroup (xs : List WeightedDirection) : Nat := total positiveDirection xs
def negativeGroup (xs : List WeightedDirection) : Nat := total negativeDirection xs
def netGroup (xs : List WeightedDirection) : Nat :=
  (positiveGroup xs - negativeGroup xs) + (negativeGroup xs - positiveGroup xs)
def spatialGroup (xs : List WeightedDirection) : Nat := min (positiveGroup xs) (negativeGroup xs)

theorem spatial_cancellation (xs : List WeightedDirection) :
    total groupDirection xs = netGroup xs + 2 * spatialGroup xs := by
  have h := directionalCancellation (positiveGroup xs) (negativeGroup xs)
  have hc := group_components xs
  simp only [netGroup, spatialGroup]
  unfold positiveGroup negativeGroup at h ⊢
  omega

def groupTotal (f : List WeightedDirection → Nat) (groups : List (List WeightedDirection)) : Nat :=
  (groups.map f).sum

theorem weighted_partition (groups : List (List WeightedDirection)) :
    groupTotal (total rawDirection) groups =
      groupTotal (total groupDirection) groups + 2 * groupTotal (total withinDirection) groups := by
  induction groups with
  | nil => simp [groupTotal]
  | cons x xs ih =>
    simp only [groupTotal, List.map_cons, List.sum_cons] at *
    have h := weighted_directions x
    omega

theorem spatial_partition (groups : List (List WeightedDirection)) :
    groupTotal (total groupDirection) groups =
      groupTotal netGroup groups + 2 * groupTotal spatialGroup groups := by
  induction groups with
  | nil => simp [groupTotal]
  | cons x xs ih =>
    simp only [groupTotal, List.map_cons, List.sum_cons] at *
    have h := spatial_cancellation x
    omega

def excessPositive (xs : List WeightedDirection) : Nat := positiveGroup xs - negativeGroup xs
def excessNegative (xs : List WeightedDirection) : Nat := negativeGroup xs - positiveGroup xs

theorem aggregate_components (groups : List (List WeightedDirection)) :
    groupTotal netGroup groups = groupTotal excessPositive groups + groupTotal excessNegative groups := by
  induction groups with
  | nil => simp [groupTotal]
  | cons x xs ih =>
    simp only [groupTotal, List.map_cons, List.sum_cons] at *
    simp only [netGroup, excessPositive, excessNegative]
    omega

theorem weighted_cancellation_attribution (groups : List (List WeightedDirection)) :
    groupTotal (total rawDirection) groups =
      groupTotal netGroup groups + 2 * (groupTotal (total withinDirection) groups +
        groupTotal spatialGroup groups) ∧
    groupTotal netGroup groups =
      ((groupTotal excessPositive groups - groupTotal excessNegative groups) +
        (groupTotal excessNegative groups - groupTotal excessPositive groups)) +
        2 * min (groupTotal excessPositive groups) (groupTotal excessNegative groups) := by
  have h1 := weighted_partition groups
  have h2 := spatial_partition groups
  have h3 := aggregate_components groups
  constructor
  · omega
  · have h4 := directionalCancellation (groupTotal excessPositive groups) (groupTotal excessNegative groups)
    rw [h3]
    exact h4.symm

def cellResidual (x : WeightedDirection) : Int :=
  (x.weight : Int) * ((x.positive : Int) - (x.negative : Int))
def cellNet (x : WeightedDirection) : Int :=
  (x.positive - x.negative : Nat) - (x.negative - x.positive : Nat)

theorem directions_have_same_signed (x : WeightedDirection) :
    ((x.positive - x.negative : Nat) : Int) - ((x.negative - x.positive : Nat) : Int) =
      (x.positive : Int) - (x.negative : Int) := by
  omega

theorem weighted_direction_signed (x : WeightedDirection) :
    ((positiveDirection x : Nat) : Int) - ((negativeDirection x : Nat) : Int) = cellResidual x := by
  simp only [positiveDirection, negativeDirection, cellResidual, Int.natCast_mul]
  rw [← Int.mul_sub, directions_have_same_signed]

def signedCells (xs : List WeightedDirection) : Int := (xs.map cellResidual).sum

theorem summed_signed (xs : List WeightedDirection) :
    ((total positiveDirection xs : Nat) : Int) - ((total negativeDirection xs : Nat) : Int) = signedCells xs := by
  induction xs with
  | nil => simp [total, signedCells]
  | cons x xs ih =>
    simp only [total, signedCells, List.map_cons, List.sum_cons, Int.natCast_add] at *
    have h := weighted_direction_signed x
    omega

def groupResidual (groups : List (List WeightedDirection)) : Int := (groups.map signedCells).sum

theorem group_signed (xs : List WeightedDirection) :
    ((excessPositive xs : Nat) : Int) - ((excessNegative xs : Nat) : Int) = signedCells xs := by
  have h := directions_have_same_signed ⟨1, positiveGroup xs, negativeGroup xs⟩
  have h2 := summed_signed xs
  simp only [excessPositive, excessNegative]
  change (((positiveGroup xs - negativeGroup xs : Nat) : Int) -
    ((negativeGroup xs - positiveGroup xs : Nat) : Int)) = signedCells xs
  exact h.trans h2

theorem aggregate_signed (groups : List (List WeightedDirection)) :
    ((groupTotal excessPositive groups : Nat) : Int) -
      ((groupTotal excessNegative groups : Nat) : Int) = groupResidual groups := by
  induction groups with
  | nil => simp [groupTotal, groupResidual]
  | cons x xs ih =>
    simp only [groupTotal, groupResidual, List.map_cons, List.sum_cons, Int.natCast_add] at *
    have h := group_signed x
    omega

structure TaxonChange where
  before : Nat
  after : Nat

structure WeightedTaxa where
  weight : Nat
  taxa : List TaxonChange

def taxonPositive (x : TaxonChange) : Nat := x.after - x.before
def taxonNegative (x : TaxonChange) : Nat := x.before - x.after
def taxonSigned (x : TaxonChange) : Int := (x.after : Int) - (x.before : Int)
def sumTaxa (f : TaxonChange → Nat) (xs : List TaxonChange) : Nat := (xs.map f).sum
def taxonResidual (xs : List TaxonChange) : Int := (xs.map taxonSigned).sum

theorem taxa_signed (xs : List TaxonChange) :
    ((sumTaxa taxonPositive xs : Nat) : Int) -
      ((sumTaxa taxonNegative xs : Nat) : Int) = taxonResidual xs := by
  induction xs with
  | nil => simp [sumTaxa, taxonResidual]
  | cons x xs ih =>
    simp only [sumTaxa, taxonResidual, List.map_cons, List.sum_cons, Int.natCast_add] at *
    have h := directions_have_same_signed ⟨1, x.after, x.before⟩
    simp only [taxonPositive, taxonNegative, taxonSigned]
    omega

def taxaDirection (x : WeightedTaxa) : WeightedDirection :=
  ⟨x.weight, sumTaxa taxonPositive x.taxa, sumTaxa taxonNegative x.taxa⟩
def originalCellResidual (x : WeightedTaxa) : Int := (x.weight : Int) * taxonResidual x.taxa

theorem source_cell_signed (x : WeightedTaxa) :
    cellResidual (taxaDirection x) = originalCellResidual x := by
  simp only [cellResidual, taxaDirection, originalCellResidual]
  rw [taxa_signed]

def originalGroupResidual (cells : List WeightedTaxa) : Int := (cells.map originalCellResidual).sum

theorem source_group_signed (cells : List WeightedTaxa) :
    signedCells (cells.map taxaDirection) = originalGroupResidual cells := by
  induction cells with
  | nil => simp [signedCells, originalGroupResidual]
  | cons x xs ih =>
    simp only [signedCells, originalGroupResidual, List.map_cons, List.sum_cons] at *
    rw [source_cell_signed, ih]

def originalResidual (groups : List (List WeightedTaxa)) : Int := (groups.map originalGroupResidual).sum

theorem source_total_signed (groups : List (List WeightedTaxa)) :
    groupResidual (groups.map (List.map taxaDirection)) = originalResidual groups := by
  induction groups with
  | nil => simp [groupResidual, originalResidual]
  | cons x xs ih =>
    simp only [groupResidual, originalResidual, List.map_cons, List.sum_cons] at *
    rw [source_group_signed, ih]

/-- Integer numerators over a strictly positive common denominator. -/
structure ExactQuotient where
  numerator : Int
  denominator : Nat
  denominator_positive : 0 < denominator

def QuotientEqual (left right : ExactQuotient) : Prop :=
  left.numerator * (right.denominator : Int) = right.numerator * (left.denominator : Int)

def quotient (n : Int) (d : Nat) (positive : 0 < d) : ExactQuotient := ⟨n, d, positive⟩

theorem normalized_and_signed (groups : List (List WeightedDirection))
    (weights : List Nat) (valueScale : Nat)
    (hscale : 0 < valueScale) (hweights : 0 < weights.sum)
    (hmatch : ∀ row ∈ groups, row.map WeightedDirection.weight = weights) :
    ∃ hden : 0 < valueScale * weights.sum,
    (∀ row ∈ groups, row.map WeightedDirection.weight = weights) ∧
    QuotientEqual
      (quotient (groupTotal (total rawDirection) groups) (valueScale * weights.sum) hden)
      (quotient ((groupTotal netGroup groups + 2 * (groupTotal (total withinDirection) groups +
        groupTotal spatialGroup groups) : Nat) : Int) (valueScale * weights.sum) hden) ∧
    QuotientEqual
      (quotient (groupTotal netGroup groups) (valueScale * weights.sum) hden)
      (quotient ((((groupTotal excessPositive groups - groupTotal excessNegative groups) +
        (groupTotal excessNegative groups - groupTotal excessPositive groups)) +
        2 * min (groupTotal excessPositive groups) (groupTotal excessNegative groups) : Nat) : Int)
        (valueScale * weights.sum) hden) ∧
    QuotientEqual
      (quotient (((groupTotal excessPositive groups : Nat) : Int) -
        ((groupTotal excessNegative groups : Nat) : Int)) (valueScale * weights.sum) hden)
      (quotient (groupResidual groups) (valueScale * weights.sum) hden) := by
  refine ⟨Nat.mul_pos hscale hweights, hmatch, ?_, ?_, ?_⟩
  · simp only [QuotientEqual, quotient]
    rw [(weighted_cancellation_attribution groups).1]
  · simp only [QuotientEqual, quotient]
    rw [(weighted_cancellation_attribution groups).2]
  · simp only [QuotientEqual, quotient]
    rw [aggregate_signed groups]

theorem normalized_source_residual (groups : List (List WeightedTaxa))
    (weights : List Nat) (valueScale : Nat)
    (hscale : 0 < valueScale) (hweights : 0 < weights.sum)
    (hmatch : ∀ row ∈ groups, row.map WeightedTaxa.weight = weights) :
    ∃ hden : 0 < valueScale * weights.sum,
    (∀ row ∈ groups, row.map WeightedTaxa.weight = weights) ∧
    QuotientEqual
      (quotient (((groupTotal excessPositive (groups.map (List.map taxaDirection)) : Nat) : Int) -
        ((groupTotal excessNegative (groups.map (List.map taxaDirection)) : Nat) : Int))
        (valueScale * weights.sum) hden)
      (quotient (originalResidual groups) (valueScale * weights.sum) hden) := by
  refine ⟨Nat.mul_pos hscale hweights, hmatch, ?_⟩
  simp only [QuotientEqual, quotient]
  rw [aggregate_signed, source_total_signed]

end Pollenomics
