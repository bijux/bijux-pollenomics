import Lean
namespace Pollenomics.AngularMask

structure Sector where
  capacity : Int
  coefficient : Int
  selected : Int
  deriving Lean.FromJson, DecidableEq

structure Choice where
  sector : Sector
  other : Int


def selectedMass (xs : List Choice) : Int := (xs.map (fun x => x.sector.selected)).sum

def otherMass (xs : List Choice) : Int := (xs.map (fun x => x.other)).sum

def selectedScore (xs : List Choice) : Int := (xs.map (fun x => x.sector.selected * x.sector.coefficient)).sum

def otherScore (xs : List Choice) : Int := (xs.map (fun x => x.other * x.sector.coefficient)).sum

def advantage (xs : List Choice) (threshold : Int) : Int :=
  (xs.map (fun x => (x.sector.selected - x.other) * (x.sector.coefficient - threshold))).sum

/-- A threshold-optimal sector cannot be improved by a feasible competitor. -/
theorem sector_nonnegative (x : Choice) (threshold : Int)
    (bounds : 0 ≤ x.sector.selected ∧ x.sector.selected ≤ x.sector.capacity ∧
      0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (high : threshold < x.sector.coefficient → x.sector.selected = x.sector.capacity)
    (low : x.sector.coefficient < threshold → x.sector.selected = 0) :
    0 ≤ (x.sector.selected - x.other) * (x.sector.coefficient - threshold) := by
  by_cases h : threshold < x.sector.coefficient
  · have selected := high h
    exact Int.mul_nonneg (by omega) (by omega)
  · by_cases l : x.sector.coefficient < threshold
    · have selected := low l
      exact Int.mul_nonneg_of_nonpos_of_nonpos (by omega) (by omega)
    · have eq : x.sector.coefficient = threshold := by omega
      simp [eq]

theorem advantage_nonnegative (xs : List Choice) (threshold : Int)
    (each : ∀ x ∈ xs,
      (0 ≤ x.sector.selected ∧ x.sector.selected ≤ x.sector.capacity ∧
       0 ≤ x.other ∧ x.other ≤ x.sector.capacity) ∧
      (threshold < x.sector.coefficient → x.sector.selected = x.sector.capacity) ∧
      (x.sector.coefficient < threshold → x.sector.selected = 0)) :
    0 ≤ advantage xs threshold := by
  induction xs with
  | nil => simp [advantage]
  | cons x xs ih =>
    have hx := each x (by simp)
    have ht := ih (by intro y hy; exact each y (by simp [hy]))
    have h := sector_nonnegative x threshold hx.1 hx.2.1 hx.2.2
    simp only [advantage, List.map_cons, List.sum_cons] at *
    omega

theorem advantage_identity (xs : List Choice) (threshold : Int) :
    advantage xs threshold = selectedScore xs - otherScore xs -
      threshold * (selectedMass xs - otherMass xs) := by
  induction xs with
  | nil => simp [advantage, selectedScore, otherScore, selectedMass, otherMass]
  | cons x xs ih =>
    simp only [advantage, selectedScore, otherScore, selectedMass, otherMass,
      List.map_cons, List.sum_cons, Int.sub_mul, Int.mul_sub] at *
    have a : x.sector.selected * threshold = threshold * x.sector.selected := by ac_rfl
    have b : x.other * threshold = threshold * x.other := by ac_rfl
    rw [a, b]
    simp only [Int.mul_add]
    omega

theorem threshold_optimal (xs : List Choice) (threshold : Int)
    (equalMass : selectedMass xs = otherMass xs)
    (each : ∀ x ∈ xs,
      (0 ≤ x.sector.selected ∧ x.sector.selected ≤ x.sector.capacity ∧
       0 ≤ x.other ∧ x.other ≤ x.sector.capacity) ∧
      (threshold < x.sector.coefficient → x.sector.selected = x.sector.capacity) ∧
      (x.sector.coefficient < threshold → x.sector.selected = 0)) :
    otherScore xs ≤ selectedScore xs := by
  have h := advantage_nonnegative xs threshold each
  rw [advantage_identity, equalMass] at h
  simp only [Int.sub_self, Int.mul_zero, Int.sub_zero] at h
  omega
def certificate (xs : List Sector) (mass threshold : Int) : Prop :=
  0 < mass ∧ (xs.map Sector.selected).sum = mass ∧
    ∀ x ∈ xs, 0 ≤ x.selected ∧ x.selected ≤ x.capacity ∧
      (threshold < x.coefficient → x.selected = x.capacity) ∧
      (x.coefficient < threshold → x.selected = 0)

instance (xs : List Sector) (mass threshold : Int) : Decidable (certificate xs mass threshold) := by
  unfold certificate
  infer_instance

def check (xs : List Sector) (mass threshold : Int) : Bool := decide (certificate xs mass threshold)

/-- A checked threshold allocation is optimal against every allocation over the
same ordered sectors, with the same total and each capacity respected. -/
theorem check_optimal (xs : List Sector) (mass threshold : Int) (choices : List Choice)
    (accepted : check xs mass threshold = true)
    (same : choices.map Choice.sector = xs)
    (bounds : ∀ x ∈ choices, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (massEqual : otherMass choices = mass) :
    otherScore choices ≤ selectedScore choices := by
  have cert : certificate xs mass threshold := of_decide_eq_true accepted
  have selectedEq : selectedMass choices = mass := by
    unfold selectedMass
    have h := cert.2.1
    rw [← same] at h
    simpa only [List.map_map] using h
  apply threshold_optimal choices threshold (selectedEq.trans massEqual.symm)
  intro x present
  have belongs : x.sector ∈ xs := by
    rw [← same]
    exact List.mem_map.mpr ⟨x, present, rfl⟩
  have candidate := cert.2.2 x.sector belongs
  have competitor := bounds x present
  exact ⟨⟨candidate.1, candidate.2.1, competitor.1, competitor.2⟩, candidate.2.2.1, candidate.2.2.2⟩
def reverseSector (x : Sector) : Sector :=
  { capacity := x.capacity, coefficient := -x.coefficient, selected := x.selected }

def reverseChoice (x : Choice) : Choice :=
  { sector := reverseSector x.sector, other := x.other }

theorem reverse_selected (xs : List Choice) :
    selectedScore (xs.map reverseChoice) = -selectedScore xs := by
  induction xs with
  | nil => simp [selectedScore]
  | cons x xs ih =>
    simp only [selectedScore, List.map_cons, List.sum_cons, List.map_map, reverseChoice,
      reverseSector, Int.mul_neg] at *
    omega

theorem reverse_other (xs : List Choice) :
    otherScore (xs.map reverseChoice) = -otherScore xs := by
  induction xs with
  | nil => simp [otherScore]
  | cons x xs ih =>
    simp only [otherScore, List.map_cons, List.sum_cons, List.map_map, reverseChoice,
      reverseSector, Int.mul_neg] at *
    omega

/-- The same certificate applied to negated coefficients proves a minimum. -/
theorem check_minimal (xs : List Sector) (mass threshold : Int) (choices : List Choice)
    (accepted : check (xs.map reverseSector) mass threshold = true)
    (same : choices.map Choice.sector = xs)
    (bounds : ∀ x ∈ choices, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (massEqual : otherMass choices = mass) :
    selectedScore choices ≤ otherScore choices := by
  have sameReverse : (choices.map reverseChoice).map Choice.sector = xs.map reverseSector := by
    rw [← same]
    simp only [List.map_map]
    rfl
  have boundsReverse : ∀ x ∈ choices.map reverseChoice, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity := by
    intro x hx
    obtain ⟨y, member, rfl⟩ := List.mem_map.mp hx
    exact bounds y member
  have massReverse : otherMass (choices.map reverseChoice) = mass := by
    unfold otherMass at *
    simpa only [List.map_map, reverseChoice] using massEqual
  have optimum := check_optimal (xs.map reverseSector) mass threshold (choices.map reverseChoice)
    accepted sameReverse boundsReverse massReverse
  rw [reverse_other, reverse_selected] at optimum
  omega
def scaleSector (factor : Int) (x : Sector) : Sector :=
  { capacity := x.capacity * factor, coefficient := x.coefficient, selected := x.selected * factor }

theorem scaled_mass (xs : List Sector) (factor : Int) :
    ((xs.map (scaleSector factor)).map Sector.selected).sum =
      (xs.map Sector.selected).sum * factor := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.map_cons, List.sum_cons, scaleSector, Int.add_mul] at *
    rw [ih]

/-- A certificate remains valid after any positive exact mass refinement.
This allows rational competitor masses to share a common integer scale. -/
theorem scale_certificate (xs : List Sector) (mass threshold factor : Int)
    (accepted : check xs mass threshold = true) (positive : 0 < factor) :
    check (xs.map (scaleSector factor)) (mass * factor) threshold = true := by
  have cert : certificate xs mass threshold := of_decide_eq_true accepted
  apply decide_eq_true
  unfold certificate
  refine ⟨Int.mul_pos cert.1 positive, ?_, ?_⟩
  · rw [scaled_mass, cert.2.1]
  · intro x member
    obtain ⟨source, present, rfl⟩ := List.mem_map.mp member
    have h := cert.2.2 source present
    refine ⟨Int.mul_nonneg h.1 (Int.le_of_lt positive),
      Int.mul_le_mul_of_nonneg_right h.2.1 (Int.le_of_lt positive), ?_, ?_⟩
    · intro high
      simp only [scaleSector] at high ⊢
      rw [h.2.2.1 high]
    · intro low
      simp only [scaleSector] at low ⊢
      rw [h.2.2.2 low]
      simp
end Pollenomics.AngularMask
