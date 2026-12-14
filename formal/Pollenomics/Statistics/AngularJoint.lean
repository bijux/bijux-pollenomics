import Pollenomics.Statistics.AngularMask
namespace Pollenomics.AngularJoint

structure ResponseChoice where
  capacity : Int
  coefficients : Nat → Int
  selected : Int
  other : Int

def dot (weights : List (Nat × Int)) (v : Nat → Int) : Int :=
  (weights.map fun p => p.2 * v p.1).sum

def response (xs : List ResponseChoice) (axis : Nat) : Int :=
  (xs.map fun x => x.other * x.coefficients axis).sum

def projectedChoice (weights : List (Nat × Int)) (x : ResponseChoice) : Pollenomics.AngularMask.Choice :=
  { sector := { capacity := x.capacity, coefficient := dot weights x.coefficients, selected := x.selected }, other := x.other }

theorem dot_add (weights : List (Nat × Int)) (a b : Nat → Int) :
    dot weights (fun i => a i+b i) = dot weights a+dot weights b := by
  induction weights with
  | nil => simp [dot]
  | cons w ws ih =>
    simp only [dot, List.map_cons, List.sum_cons, Int.mul_add] at ih ⊢
    omega

theorem dot_scale (weights : List (Nat × Int)) (a : Nat → Int) (k : Int) :
    dot weights (fun i => k*a i) = k*dot weights a := by
  induction weights with
  | nil => simp [dot]
  | cons w ws ih =>
    simp only [dot, List.map_cons, List.sum_cons, Int.mul_add] at ih ⊢
    have h : w.2*(k*a w.1) = k*(w.2*a w.1) := by ac_rfl
    rw [h, ih]

theorem projected_other_identity (weights : List (Nat × Int)) (xs : List ResponseChoice) :
    Pollenomics.AngularMask.otherScore (xs.map (projectedChoice weights)) = dot weights (response xs) := by
  induction xs with
  | nil =>
    induction weights with
    | nil => simp [Pollenomics.AngularMask.otherScore, response, dot]
    | cons w ws ih => simpa [Pollenomics.AngularMask.otherScore, response, dot] using ih
  | cons x xs ih =>
    have responseEq : response (x::xs) = fun i => x.other*x.coefficients i+response xs i := by
      funext i
      simp [response]
    rw [responseEq, dot_add, dot_scale]
    simp only [Pollenomics.AngularMask.otherScore, List.map_cons, List.sum_cons,
      List.map_map, Function.comp_def, projectedChoice] at ih ⊢
    rw [ih]

theorem dot_congr (weights : List (Nat × Int)) (a b : Nat → Int)
    (same : ∀ w ∈ weights, a w.1 = b w.1) : dot weights a = dot weights b := by
  induction weights with
  | nil => simp [dot]
  | cons w ws ih =>
    have hw := same w (by simp)
    have hs : ∀ v ∈ ws, a v.1 = b v.1 := by
      intro v hv
      exact same v (by simp [hv])
    simp only [dot, List.map_cons, List.sum_cons] at ih ⊢
    rw [hw, ih hs]

/-- A supplied finite allocation witnesses the target at every named axis. -/
def primalCertificate (weights : List (Nat × Int)) (xs : List ResponseChoice)
    (target : Nat → Int) (mass : Int) : Prop :=
  0 < mass ∧ weights ≠ [] ∧ Pollenomics.AngularMask.otherMass (xs.map (projectedChoice weights)) = mass ∧
    (∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.capacity) ∧
    (∀ w ∈ weights, target w.1 = response xs w.1)

instance (weights : List (Nat × Int)) (xs : List ResponseChoice) (target : Nat → Int) (mass : Int) :
    Decidable (primalCertificate weights xs target mass) := by
  unfold primalCertificate
  infer_instance

def primalCheck (weights : List (Nat × Int)) (xs : List ResponseChoice)
    (target : Nat → Int) (mass : Int) : Bool := decide (primalCertificate weights xs target mass)

theorem primal_check_sound (weights : List (Nat × Int)) (xs : List ResponseChoice)
    (target : Nat → Int) (mass : Int) (accepted : primalCheck weights xs target mass = true) :
    primalCertificate weights xs target mass := of_decide_eq_true accepted

/-- A strict projected separation excludes any common-mask realization. -/
theorem separation_excludes (weights : List (Nat × Int)) (xs : List ResponseChoice)
    (target : Nat → Int) (mass threshold : Int)
    (accepted : Pollenomics.AngularMask.check ((xs.map (projectedChoice weights)).map Pollenomics.AngularMask.Choice.sector) mass threshold = true)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.capacity)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map (projectedChoice weights)) = mass)
    (separates : Pollenomics.AngularMask.selectedScore (xs.map (projectedChoice weights)) < dot weights target) :
    ¬ (∀ w ∈ weights, target w.1 = response xs w.1) := by
  intro targetMatches
  have bc : ∀ x ∈ xs.map (projectedChoice weights), 0 ≤ x.other ∧ x.other ≤ x.sector.capacity := by
    intro x member
    obtain ⟨y, hy, rfl⟩ := List.mem_map.mp member
    exact bounds y hy
  have optimal := Pollenomics.AngularMask.check_optimal _ mass threshold _ accepted rfl bc massEqual
  rw [projected_other_identity, ← dot_congr weights target (response xs) targetMatches] at optimal
  omega

/-- A sound primal acceptance cannot coexist with a strict dual separation. -/
theorem primal_dual_exclusive (weights : List (Nat × Int)) (xs : List ResponseChoice)
    (target : Nat → Int) (mass threshold : Int)
    (primal : primalCheck weights xs target mass = true)
    (dual : Pollenomics.AngularMask.check ((xs.map (projectedChoice weights)).map Pollenomics.AngularMask.Choice.sector) mass threshold = true)
    (separates : Pollenomics.AngularMask.selectedScore (xs.map (projectedChoice weights)) < dot weights target) : False := by
  have admitted := primal_check_sound weights xs target mass primal
  exact separation_excludes weights xs target mass threshold dual admitted.2.2.2.1 admitted.2.2.1 separates admitted.2.2.2.2

def twoSectorContrast : List (Nat × Int) := [(0,1), (1,1)]
def twoSectorChoices : List ResponseChoice :=
  [⟨5, (fun i => if i = 0 then 1 else 0), 5, 3⟩,
   ⟨5, (fun i => if i = 1 then 1 else 0), 0, 2⟩]
def twoAxisTarget (_ : Nat) : Int := 4
def twoAxisAchieved (i : Nat) : Int := if i = 0 then 3 else 2

theorem feasible_allocation_accepted :
    primalCheck twoSectorContrast twoSectorChoices twoAxisAchieved 5 = true := by decide

/-- Both target coordinates lie within their marginal range, but their sum
exceeds the shared-mass bound. -/
theorem marginal_box_not_joint :
    0 ≤ twoAxisTarget 0 ∧ twoAxisTarget 0 ≤ 5 ∧
    0 ≤ twoAxisTarget 1 ∧ twoAxisTarget 1 ≤ 5 ∧
    primalCheck twoSectorContrast twoSectorChoices twoAxisTarget 5 = false ∧
    ¬ (∀ w ∈ twoSectorContrast, twoAxisTarget w.1 = response twoSectorChoices w.1) := by
  refine ⟨by decide, by decide, by decide, by decide, by decide, ?_⟩
  apply separation_excludes twoSectorContrast twoSectorChoices twoAxisTarget 5 1 <;> decide

def twoSectorAllocation (first second : Int) : List ResponseChoice :=
  [⟨5, (fun i => if i = 0 then 1 else 0), 5, first⟩,
   ⟨5, (fun i => if i = 1 then 1 else 0), 0, second⟩]

/-- The separating certificate rejects every feasible two-sector allocation. -/
theorem marginal_box_excludes_all (first second : Int)
    (hf : 0 ≤ first ∧ first ≤ 5) (hs : 0 ≤ second ∧ second ≤ 5)
    (mass : first+second = 5) :
    ¬ (∀ w ∈ twoSectorContrast, twoAxisTarget w.1 = response (twoSectorAllocation first second) w.1) := by
  apply separation_excludes twoSectorContrast (twoSectorAllocation first second) twoAxisTarget 5 1
  · change Pollenomics.AngularMask.check ((twoSectorChoices.map (projectedChoice twoSectorContrast)).map Pollenomics.AngularMask.Choice.sector) 5 1 = true
    decide
  · intro x member
    simp only [twoSectorAllocation, List.mem_cons, List.not_mem_nil, or_false] at member
    rcases member with rfl | rfl <;> assumption
  · simp only [Pollenomics.AngularMask.otherMass, twoSectorAllocation, List.map_cons, List.map_nil,
      List.sum_cons, List.sum_nil, projectedChoice, Int.add_zero]
    exact mass
  · change Pollenomics.AngularMask.selectedScore (twoSectorChoices.map (projectedChoice twoSectorContrast)) < dot twoSectorContrast twoAxisTarget
    decide
end Pollenomics.AngularJoint
