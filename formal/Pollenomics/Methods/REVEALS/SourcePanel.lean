import Pollenomics.Methods.REVEALS.ThreeTaxonNormalization

namespace Pollenomics.SourcePanel

structure AgeOwner where
  sample : Nat
  unit : Nat
  decimal : Int
  binary64 : Int
  selected : Bool
  deriving Lean.FromJson

structure Observation where
  ordinal : Nat
  taxon : Nat
  pollen : Option Nat
  deriving Lean.FromJson

structure CountOwner where
  sample : Nat
  unit : Nat
  first : Nat
  second : Nat
  third : Nat
  observed : Nat
  observationRows : Nat
  pollenRows : Nat
  records : List Observation
  deriving Lean.FromJson

structure Window where
  scale : Nat
  lower : Int
  upper : Int
  shiftLower : Int
  shiftUpper : Int
  deriving Lean.FromJson

structure Request where
  site : Nat
  collection : Nat
  dataset : Nat
  chronology : Nat
  taxa : List Nat
  window : Window
  ages : List AgeOwner
  counts : List CountOwner
  observed : Nat
  observationRows : Nat
  pollenRows : Nat
  panelRows : Nat
  normalization : ThreeTaxonRequest
  reported : List ExactShare
  deriving Lean.FromJson

def ShiftStable (window : Window) (point : Int) (selected : Bool) : Prop :=
  if selected then
    window.lower ≤ point + window.shiftLower ∧ point + window.shiftUpper ≤ window.upper
  else
    point + window.shiftUpper ≤ window.lower ∨ window.upper ≤ point + window.shiftLower

instance (window : Window) (point : Int) (selected : Bool) :
    Decidable (ShiftStable window point selected) := by
  unfold ShiftStable
  infer_instance

theorem shiftStable_membership (window : Window) (point numerator denominator : Int)
    (selected : Bool) (positive : 0 < denominator)
    (stable : ShiftStable window point selected)
    (inShift : window.shiftLower * denominator ≤ numerator ∧
      numerator < window.shiftUpper * denominator) :
    selected = true ↔ window.lower * denominator ≤ point * denominator + numerator ∧
      point * denominator + numerator < window.upper * denominator := by
  have atLeast := Int.add_le_add_left inShift.1 (point * denominator)
  have beforeUpper := Int.add_lt_add_left inShift.2 (point * denominator)
  have scaleOrder {a b : Int} (ordered : a ≤ b) :
      a * denominator ≤ b * denominator :=
    Int.mul_le_mul_of_nonneg_right ordered (Int.le_of_lt positive)
  cases selected with
  | true =>
    change window.lower ≤ point + window.shiftLower ∧ point + window.shiftUpper ≤ window.upper at stable
    have lower := scaleOrder stable.1
    have upper := scaleOrder stable.2
    rw [Int.add_mul] at lower upper
    exact ⟨fun _ => ⟨Int.le_trans lower atLeast, Int.lt_of_lt_of_le beforeUpper upper⟩,
      fun _ => rfl⟩
  | false =>
    change point + window.shiftUpper ≤ window.lower ∨ window.upper ≤ point + window.shiftLower at stable
    constructor
    · intro impossible
      cases impossible
    · intro inWindow
      rcases stable with below | above
      · have upper := scaleOrder below
        rw [Int.add_mul] at upper
        exact False.elim ((Int.not_lt_of_ge inWindow.1) (Int.lt_of_lt_of_le beforeUpper upper))
      · have lower := scaleOrder above
        rw [Int.add_mul] at lower
        exact False.elim ((Int.not_lt_of_ge (Int.le_trans lower atLeast)) inWindow.2)

def ageCheck (window : Window) (row : AgeOwner) : Bool :=
  decide (0 < row.sample ∧ 0 < row.unit ∧
    ShiftStable window row.decimal row.selected ∧ ShiftStable window row.binary64 row.selected)

def panelValues (records : List Observation) (taxon : Nat) : List Nat :=
  (records.filter (·.taxon == taxon)).filterMap (·.pollen)

def OwnerObservations (row : CountOwner) : Prop :=
  (row.records.map (·.ordinal)) = List.range row.observationRows ∧
  row.pollenRows = (row.records.filterMap (·.pollen)).length ∧
  row.observed = (row.records.filterMap (·.pollen)).sum ∧
  panelValues row.records 29 = [row.first] ∧
  panelValues row.records 369 = [row.second] ∧
  panelValues row.records 310 = [row.third] ∧
  row.first + row.second + row.third ≤ row.observed

instance (row : CountOwner) : Decidable (OwnerObservations row) := by
  unfold OwnerObservations
  infer_instance

def countCheck (row : CountOwner) : Bool :=
  decide (OwnerObservations row)

def ReportedWithin (reported exact : ExactShare) : Prop :=
  0 < reported.den ∧ 0 < exact.den ∧
    (Int.natAbs (((reported.num * exact.den : Nat) : Int) - ((exact.num * reported.den : Nat) : Int))
      * 10000000000 ≤ 5000001 * reported.den * exact.den)

instance (reported exact : ExactShare) : Decidable (ReportedWithin reported exact) := by
  unfold ReportedWithin
  infer_instance

def ReportedPanel (r : Request) : Prop :=
  match r.reported with
  | [first, second, third] =>
    ReportedWithin first r.normalization.share_0 ∧
    ReportedWithin second r.normalization.share_1 ∧
    ReportedWithin third r.normalization.share_2
  | _ => False

instance (r : Request) : Decidable (ReportedPanel r) := by
  unfold ReportedPanel
  split <;> infer_instance

def ageKeys (rows : List AgeOwner) : List (Nat × Nat) :=
  (rows.filter (·.selected)).map fun row => (row.sample, row.unit)

def countKeys (rows : List CountOwner) : List (Nat × Nat) :=
  rows.map fun row => (row.sample, row.unit)

def Cardinality (r : Request) : Prop :=
  r.ages.length = 52 ∧ r.counts.length = 3 ∧
  (r.ages.map (·.sample)).eraseDups.length = r.ages.length ∧
  ageKeys r.ages = countKeys r.counts ∧
  r.observed = (r.counts.map (·.observed)).sum ∧
  r.observationRows = (r.counts.map (·.observationRows)).sum ∧
  r.pollenRows = (r.counts.map (·.pollenRows)).sum ∧
  r.panelRows = (r.counts.map fun row =>
    ((panelValues row.records 29).length + (panelValues row.records 369).length +
      (panelValues row.records 310).length)).sum ∧
  r.normalization.left.count = (r.counts.map (·.first)).sum ∧
  r.normalization.middle.count = (r.counts.map (·.second)).sum ∧
  r.normalization.right.count = (r.counts.map (·.third)).sum

instance (r : Request) : Decidable (Cardinality r) := by
  unfold Cardinality
  infer_instance

def DeclaredScope (r : Request) : Prop :=
  r.site = 28872 ∧ r.collection = 39241 ∧ r.dataset = 54001 ∧ r.chronology = 38422 ∧
  r.taxa = [29, 369, 310] ∧
  r.observationRows = 91 ∧ r.pollenRows = 67 ∧ r.panelRows = 9 ∧
  0 < r.window.scale ∧
  r.window.lower = 2700 * (r.window.scale : Int) ∧
  r.window.upper = 3200 * (r.window.scale : Int) ∧
  r.window.shiftLower ≤ 0 ∧ 0 < r.window.shiftUpper

instance (r : Request) : Decidable (DeclaredScope r) := by
  unfold DeclaredScope
  infer_instance

def check (r : Request) : Bool :=
  decide (DeclaredScope r ∧ Cardinality r ∧ ReportedPanel r) &&
  r.ages.all (ageCheck r.window) && r.counts.all countCheck && threeTaxonCheck r.normalization

/-- Acceptance conserves the represented owner roster, pooled observations and panel values. -/
theorem checked_composition (r : Request) (accepted : check r = true) :
    DeclaredScope r ∧ Cardinality r ∧ ThreeTaxonRelation r.normalization ∧ ReportedPanel r ∧
    (∀ row ∈ r.counts, OwnerObservations row) ∧
    (∀ row ∈ r.ages, ∀ numerator denominator : Int,
      0 < denominator →
      r.window.shiftLower * denominator ≤ numerator ∧
        numerator < r.window.shiftUpper * denominator →
      (row.selected = true ↔ r.window.lower * denominator ≤ row.decimal * denominator + numerator ∧
        row.decimal * denominator + numerator < r.window.upper * denominator) ∧
      (row.selected = true ↔ r.window.lower * denominator ≤ row.binary64 * denominator + numerator ∧
        row.binary64 * denominator + numerator < r.window.upper * denominator)) := by
  simp only [check, Bool.and_eq_true] at accepted
  have declared := of_decide_eq_true accepted.1.1.1
  refine ⟨declared.1, declared.2.1, threeTaxonCheck_sound _ accepted.2, declared.2.2, ?_, ?_⟩
  · intro row member
    exact of_decide_eq_true (List.all_eq_true.mp accepted.1.2 row member)
  · intro row member numerator denominator positive inShift
    have checked := of_decide_eq_true (List.all_eq_true.mp accepted.1.1.2 row member)
    exact ⟨shiftStable_membership _ _ _ _ _ positive checked.2.2.1 inShift,
      shiftStable_membership _ _ _ _ _ positive checked.2.2.2 inShift⟩

end Pollenomics.SourcePanel
