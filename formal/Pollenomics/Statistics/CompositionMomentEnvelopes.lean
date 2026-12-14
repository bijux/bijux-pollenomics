import Pollenomics.Statistics.CompositionMoments

namespace Pollenomics.CompositionMomentEnvelopes
open Pollenomics.CompositionMoments

/-- A uniform moment envelope that contains a witness must meet this bound. -/
theorem horn_error_radius (draws : List WeightedVector) (scale tolerance : Int)
    (valid : ∀ row ∈ draws, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e)
    (aa : moment draws WeightedVector.a WeightedVector.a ≤ 5*scale+tolerance)
    (bb : moment draws WeightedVector.b WeightedVector.b ≤ 5*scale+tolerance)
    (cc : moment draws WeightedVector.c WeightedVector.c ≤ 5*scale+tolerance)
    (dd : moment draws WeightedVector.d WeightedVector.d ≤ 5*scale+tolerance)
    (ee : moment draws WeightedVector.e WeightedVector.e ≤ 5*scale+tolerance)
    (ac : moment draws WeightedVector.a WeightedVector.c ≤ tolerance)
    (ad : moment draws WeightedVector.a WeightedVector.d ≤ tolerance)
    (bd : moment draws WeightedVector.b WeightedVector.d ≤ tolerance)
    (be : moment draws WeightedVector.b WeightedVector.e ≤ tolerance)
    (ce : moment draws WeightedVector.c WeightedVector.e ≤ tolerance)
    (ab : 3*scale-tolerance ≤ moment draws WeightedVector.a WeightedVector.b)
    (bc : 3*scale-tolerance ≤ moment draws WeightedVector.b WeightedVector.c)
    (cd : 3*scale-tolerance ≤ moment draws WeightedVector.c WeightedVector.d)
    (de : 3*scale-tolerance ≤ moment draws WeightedVector.d WeightedVector.e)
    (ea : 3*scale-tolerance ≤ moment draws WeightedVector.e WeightedVector.a) :
    5*scale ≤ 25*tolerance := by
  have lower := weightedHorn_nonnegative draws valid
  have equation := weightedHorn_moments draws
  omega

/-- Separate upper and lower allowances for the Horn certificate entries. -/
structure HornAllowance where
  aa : Int
  bb : Int
  cc : Int
  dd : Int
  ee : Int
  ac : Int
  ad : Int
  bd : Int
  be : Int
  ce : Int
  ab : Int
  bc : Int
  cd : Int
  de : Int
  ea : Int

/-- Asymmetric errors must cover the negative Horn pairing. -/
theorem horn_error_budget (draws : List WeightedVector) (scale : Int) (limits : HornAllowance)
    (valid : ∀ row ∈ draws, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e)
    (aa : moment draws WeightedVector.a WeightedVector.a ≤ 5*scale+limits.aa)
    (bb : moment draws WeightedVector.b WeightedVector.b ≤ 5*scale+limits.bb)
    (cc : moment draws WeightedVector.c WeightedVector.c ≤ 5*scale+limits.cc)
    (dd : moment draws WeightedVector.d WeightedVector.d ≤ 5*scale+limits.dd)
    (ee : moment draws WeightedVector.e WeightedVector.e ≤ 5*scale+limits.ee)
    (ac : moment draws WeightedVector.a WeightedVector.c ≤ limits.ac)
    (ad : moment draws WeightedVector.a WeightedVector.d ≤ limits.ad)
    (bd : moment draws WeightedVector.b WeightedVector.d ≤ limits.bd)
    (be : moment draws WeightedVector.b WeightedVector.e ≤ limits.be)
    (ce : moment draws WeightedVector.c WeightedVector.e ≤ limits.ce)
    (ab : 3*scale-limits.ab ≤ moment draws WeightedVector.a WeightedVector.b)
    (bc : 3*scale-limits.bc ≤ moment draws WeightedVector.b WeightedVector.c)
    (cd : 3*scale-limits.cd ≤ moment draws WeightedVector.c WeightedVector.d)
    (de : 3*scale-limits.de ≤ moment draws WeightedVector.d WeightedVector.e)
    (ea : 3*scale-limits.ea ≤ moment draws WeightedVector.e WeightedVector.a)
    : 5*scale ≤ limits.aa + limits.bb + limits.cc + limits.dd + limits.ee + 2 * (limits.ac + limits.ad +
      limits.bd + limits.be + limits.ce) + 2 * (limits.ab + limits.bc + limits.cd + limits.de +
      limits.ea) := by
  have lower := weightedHorn_nonnegative draws valid
  have equation := weightedHorn_moments draws
  omega

/-- Sum of all entries of the symmetric second-moment numerator. -/
def momentMass (draws : List WeightedVector) : Int :=
  moment draws WeightedVector.a WeightedVector.a + moment draws WeightedVector.b WeightedVector.b +
      moment draws WeightedVector.c WeightedVector.c + moment draws WeightedVector.d WeightedVector.d +
      moment draws WeightedVector.e WeightedVector.e + 2 * (moment draws WeightedVector.a WeightedVector.c +
      moment draws WeightedVector.a WeightedVector.d + moment draws WeightedVector.b WeightedVector.d +
      moment draws WeightedVector.b WeightedVector.e + moment draws WeightedVector.c WeightedVector.e) +
      2 * (moment draws WeightedVector.a WeightedVector.b + moment draws WeightedVector.b WeightedVector.c +
      moment draws WeightedVector.c WeightedVector.d + moment draws WeightedVector.d WeightedVector.e +
      moment draws WeightedVector.e WeightedVector.a)

theorem momentMass_row (row : WeightedVector) :
    row.weight * (row.a+row.b+row.c+row.d+row.e) * (row.a+row.b+row.c+row.d+row.e) = (row.weight * row.a * row.a) +
      (row.weight * row.b * row.b) + (row.weight * row.c * row.c) + (row.weight * row.d * row.d) +
      (row.weight * row.e * row.e) + 2 * ((row.weight * row.a * row.c) + (row.weight * row.a * row.d) +
      (row.weight * row.b * row.d) + (row.weight * row.b * row.e) +
      (row.weight * row.c * row.e)) + 2 * ((row.weight * row.a * row.b) + (row.weight * row.b * row.c) +
      (row.weight * row.c * row.d) + (row.weight * row.d * row.e) + (row.weight * row.e * row.a)) := by
  simp only [Int.mul_add, Int.add_mul, Int.mul_assoc, Int.mul_left_comm, Int.mul_comm]
  simp only [← Int.mul_assoc, Int.mul_comm _ (2 : Int)]
  simp only [Int.mul_assoc]
  omega


/-- The total moment numerator is the weighted sum of squared coordinate totals. -/
theorem momentMass_weighted_totals (draws : List WeightedVector) :
    momentMass draws = (draws.map fun row => row.weight *
      (row.a+row.b+row.c+row.d+row.e) * (row.a+row.b+row.c+row.d+row.e)).sum := by
  induction draws with
  | nil => simp [momentMass, moment]
  | cons row rest ih =>
    simp only [momentMass, moment, List.map_cons, List.sum_cons] at ih ⊢
    have rowEq := momentMass_row row
    omega

/-- Equal composition totals bind the closed moment mass to the source weights. -/
theorem momentMass_fixed_total (draws : List WeightedVector) (total : Int)
    (closed : ∀ row ∈ draws, row.a+row.b+row.c+row.d+row.e = total) :
    momentMass draws = (draws.map fun row => row.weight).sum * total * total := by
  rw [momentMass_weighted_totals]
  induction draws with
  | nil => simp
  | cons row rest ih =>
    have rowClosed := closed row (by simp)
    have restClosed : ∀ item ∈ rest, item.a+item.b+item.c+item.d+item.e = total := by
      intro item member
      exact closed item (by simp [member])
    simp only [List.map_cons, List.sum_cons]
    rw [rowClosed, ih restClosed]
    simp only [Int.add_mul]

/-- Fixed total moment mass strengthens the uniform error threshold. -/
theorem closed_horn_error_radius (draws : List WeightedVector) (scale tolerance : Int)
    (valid : ∀ row ∈ draws, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e)
    (closed : momentMass draws = 55*scale)
    (ab : 3*scale-tolerance ≤ moment draws WeightedVector.a WeightedVector.b)
    (bc : 3*scale-tolerance ≤ moment draws WeightedVector.b WeightedVector.c)
    (cd : 3*scale-tolerance ≤ moment draws WeightedVector.c WeightedVector.d)
    (de : 3*scale-tolerance ≤ moment draws WeightedVector.d WeightedVector.e)
    (ea : 3*scale-tolerance ≤ moment draws WeightedVector.e WeightedVector.a)
    : 5*scale ≤ 20*tolerance := by
  have lower := weightedHorn_nonnegative draws valid
  have equation := weightedHorn_moments draws
  unfold momentMass at closed
  omega

/-- A closed finite composition with equal means at the uniform threshold. -/
def closedBoundaryWitness : List WeightedVector := [
  ⟨7,2,2,0,0,0⟩, ⟨7,0,2,2,0,0⟩, ⟨7,0,0,2,2,0⟩,
  ⟨7,0,0,0,2,2⟩, ⟨7,2,0,0,0,2⟩,
  ⟨4,1,2,1,0,0⟩, ⟨4,0,1,2,1,0⟩, ⟨4,0,0,1,2,1⟩,
  ⟨4,1,0,0,1,2⟩, ⟨4,2,1,0,0,1⟩]

/-- All support vectors, means, and fifteen independent moments are exact. -/
theorem closed_boundary_witness :
    (closedBoundaryWitness.map (fun row => row.weight)).sum = 55 ∧
    (∀ row ∈ closedBoundaryWitness, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e ∧ row.a+row.b+row.c+row.d+row.e=4) ∧
    momentMass closedBoundaryWitness = 55*16 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.a)).sum = 44 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.b)).sum = 44 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.c)).sum = 44 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.d)).sum = 44 ∧
    (closedBoundaryWitness.map (fun row => row.weight * row.e)).sum = 44 ∧
    moment closedBoundaryWitness WeightedVector.a WeightedVector.a = 80 ∧
    moment closedBoundaryWitness WeightedVector.b WeightedVector.b = 80 ∧
    moment closedBoundaryWitness WeightedVector.c WeightedVector.c = 80 ∧
    moment closedBoundaryWitness WeightedVector.d WeightedVector.d = 80 ∧
    moment closedBoundaryWitness WeightedVector.e WeightedVector.e = 80 ∧
    moment closedBoundaryWitness WeightedVector.a WeightedVector.b = 44 ∧
    moment closedBoundaryWitness WeightedVector.b WeightedVector.c = 44 ∧
    moment closedBoundaryWitness WeightedVector.c WeightedVector.d = 44 ∧
    moment closedBoundaryWitness WeightedVector.d WeightedVector.e = 44 ∧
    moment closedBoundaryWitness WeightedVector.e WeightedVector.a = 44 ∧
    moment closedBoundaryWitness WeightedVector.a WeightedVector.c = 4 ∧
    moment closedBoundaryWitness WeightedVector.a WeightedVector.d = 4 ∧
    moment closedBoundaryWitness WeightedVector.b WeightedVector.d = 4 ∧
    moment closedBoundaryWitness WeightedVector.b WeightedVector.e = 4 ∧
    moment closedBoundaryWitness WeightedVector.c WeightedVector.e = 4 := by decide

end Pollenomics.CompositionMomentEnvelopes
