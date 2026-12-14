import Pollenomics.Statistics.AngularMask
namespace Pollenomics.AngularRatio

structure ResponseChoice where
  capacity : Int
  a : Int
  b : Int
  selected : Int
  other : Int

def residualChoice (p q : Int) (x : ResponseChoice) : Pollenomics.AngularMask.Choice :=
  { sector := { capacity := x.capacity, coefficient := q*x.a-p*(x.a+x.b), selected := x.selected },
    other := x.other }

def selectedA (xs : List ResponseChoice) : Int := (xs.map fun x => x.selected*x.a).sum
def selectedB (xs : List ResponseChoice) : Int := (xs.map fun x => x.selected*x.b).sum
def otherA (xs : List ResponseChoice) : Int := (xs.map fun x => x.other*x.a).sum
def otherB (xs : List ResponseChoice) : Int := (xs.map fun x => x.other*x.b).sum

theorem selected_residual_identity (xs : List ResponseChoice) (p q : Int) :
    Pollenomics.AngularMask.selectedScore (xs.map (residualChoice p q)) =
      q*selectedA xs-p*(selectedA xs+selectedB xs) := by
  induction xs with
  | nil => simp [Pollenomics.AngularMask.selectedScore, selectedA, selectedB]
  | cons x xs ih =>
    simp only [Pollenomics.AngularMask.selectedScore, selectedA, selectedB, List.map_cons,
      List.sum_cons, List.map_map, Function.comp_def, residualChoice, Int.mul_sub, Int.mul_add] at ih ⊢
    simp only [Int.mul_comm, Int.mul_left_comm] at ih ⊢
    omega

theorem other_residual_identity (xs : List ResponseChoice) (p q : Int) :
    Pollenomics.AngularMask.otherScore (xs.map (residualChoice p q)) =
      q*otherA xs-p*(otherA xs+otherB xs) := by
  induction xs with
  | nil => simp [Pollenomics.AngularMask.otherScore, otherA, otherB]
  | cons x xs ih =>
    simp only [Pollenomics.AngularMask.otherScore, otherA, otherB, List.map_cons,
      List.sum_cons, List.map_map, Function.comp_def, residualChoice, Int.mul_sub, Int.mul_add] at ih ⊢
    simp only [Int.mul_comm, Int.mul_left_comm] at ih ⊢
    omega

/-- A zero residual at the checked maximizer certifies an upper ratio bound
for every same-mass feasible competitor with a positive denominator. -/
theorem certified_ratio_upper (xs : List ResponseChoice) (p q mass threshold : Int)
    (positiveQ : 0 < q)
    (accepted : Pollenomics.AngularMask.check ((xs.map (residualChoice p q)).map Pollenomics.AngularMask.Choice.sector) mass threshold = true)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.capacity)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map (residualChoice p q)) = mass)
    (attains : q*selectedA xs = p*(selectedA xs+selectedB xs))
    (positiveSelected : 0 < selectedA xs+selectedB xs)
    (positiveOther : 0 < otherA xs+otherB xs) :
    0 < q ∧ 0 < selectedA xs+selectedB xs ∧ 0 < otherA xs+otherB xs ∧
      q*otherA xs ≤ p*(otherA xs+otherB xs) := by
  have bc : ∀ x ∈ xs.map (residualChoice p q), 0 ≤ x.other ∧ x.other ≤ x.sector.capacity := by
    intro x member
    obtain ⟨y, hy, rfl⟩ := List.mem_map.mp member
    exact bounds y hy
  have optimal := Pollenomics.AngularMask.check_optimal _ mass threshold _ accepted rfl bc massEqual
  rw [selected_residual_identity, other_residual_identity] at optimal
  exact ⟨positiveQ, positiveSelected, positiveOther, by omega⟩

/-- Negated residuals certify a lower ratio bound under the same admission. -/
theorem certified_ratio_lower (xs : List ResponseChoice) (p q mass threshold : Int)
    (positiveQ : 0 < q)
    (accepted : Pollenomics.AngularMask.check (((xs.map (residualChoice p q)).map Pollenomics.AngularMask.Choice.sector).map Pollenomics.AngularMask.reverseSector) mass threshold = true)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.capacity)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map (residualChoice p q)) = mass)
    (attains : q*selectedA xs = p*(selectedA xs+selectedB xs))
    (positiveSelected : 0 < selectedA xs+selectedB xs)
    (positiveOther : 0 < otherA xs+otherB xs) :
    0 < q ∧ 0 < selectedA xs+selectedB xs ∧ 0 < otherA xs+otherB xs ∧
      p*(otherA xs+otherB xs) ≤ q*otherA xs := by
  have bc : ∀ x ∈ xs.map (residualChoice p q), 0 ≤ x.other ∧ x.other ≤ x.sector.capacity := by
    intro x member
    obtain ⟨y, hy, rfl⟩ := List.mem_map.mp member
    exact bounds y hy
  have optimal := Pollenomics.AngularMask.check_minimal _ mass threshold _ accepted rfl bc massEqual
  rw [selected_residual_identity, other_residual_identity] at optimal
  exact ⟨positiveQ, positiveSelected, positiveOther, by omega⟩

/-- The largest numerator is not the largest normalized response. -/
def threeSectorResponse : List ResponseChoice :=
  [⟨1,9,9,0,1⟩, ⟨1,4,1,1,0⟩, ⟨1,1,9,0,0⟩]

theorem three_sector_ratio_witness :
    selectedA threeSectorResponse < otherA threeSectorResponse ∧
    5*otherA threeSectorResponse < 4*(otherA threeSectorResponse+otherB threeSectorResponse) ∧
    5*otherA threeSectorResponse ≤ 4*(otherA threeSectorResponse+otherB threeSectorResponse) := by
  have certified := certified_ratio_upper threeSectorResponse 4 5 1 0 (by decide) (by decide)
    (by decide) (by decide) (by decide) (by decide) (by decide)
  exact ⟨by decide, by decide, certified.2.2.2⟩
end Pollenomics.AngularRatio
