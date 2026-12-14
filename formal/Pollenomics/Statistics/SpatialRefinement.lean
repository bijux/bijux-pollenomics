import Lean

namespace Pollenomics.SpatialRefinement

structure Ring where
  mass : Nat
  lower : Nat
  upper : Nat
  deriving Lean.FromJson

/-- A checked split uses one common denominator for masses and one for bounds. -/
def splitValid (parent : Ring) (children : List Ring) : Prop :=
  children ≠ [] ∧ parent.lower ≤ parent.upper ∧
  (children.map Ring.mass).sum = parent.mass ∧
  children.all (fun c => parent.lower ≤ c.lower && c.lower ≤ c.upper && c.upper ≤ parent.upper) = true

instance (parent : Ring) (children : List Ring) : Decidable (splitValid parent children) := by
  unfold splitValid
  infer_instance

def check (parent : Ring) (children : List Ring) : Bool := decide (splitValid parent children)

theorem check_sound (parent : Ring) (children : List Ring) (h : check parent children = true) :
    splitValid parent children := of_decide_eq_true h

/-- Every exact-mass finite refinement raises the lower weighted bound. -/
theorem list_lower_nests (items : List (Nat × Nat)) (lo : Nat)
    (bounds : ∀ item ∈ items, lo ≤ item.2) :
    (items.map Prod.fst).sum * lo ≤ (items.map (fun item => item.1 * item.2)).sum := by
  induction items with
  | nil => simp
  | cons item rest ih =>
    have head := bounds item (by simp)
    have tail : ∀ x ∈ rest, lo ≤ x.2 := by
      intro x hx
      exact bounds x (by simp [hx])
    have factor := Nat.mul_le_mul_left item.1 head
    have later := ih tail
    simp only [List.map_cons, List.sum_cons, Nat.add_mul]
    exact Nat.add_le_add factor later

/-- Every exact-mass finite refinement lowers the upper weighted bound. -/
theorem list_upper_nests (items : List (Nat × Nat)) (hi : Nat)
    (bounds : ∀ item ∈ items, item.2 ≤ hi) :
    (items.map (fun item => item.1 * item.2)).sum ≤ (items.map Prod.fst).sum * hi := by
  induction items with
  | nil => simp
  | cons item rest ih =>
    have head := bounds item (by simp)
    have tail : ∀ x ∈ rest, x.2 ≤ hi := by
      intro x hx
      exact bounds x (by simp [hx])
    have factor := Nat.mul_le_mul_left item.1 head
    have later := ih tail
    simp only [List.map_cons, List.sum_cons, Nat.add_mul]
    exact Nat.add_le_add factor later

/-- An accepted split nests both weighted endpoints. -/
theorem check_nests (parent : Ring) (children : List Ring)
    (accepted : check parent children = true) :
    parent.mass * parent.lower ≤ (children.map (fun c => c.mass * c.lower)).sum ∧
    (children.map (fun c => c.mass * c.upper)).sum ≤ parent.mass * parent.upper := by
  have valid := check_sound parent children accepted
  rcases valid with ⟨_, _, masses, contained⟩
  have every : ∀ c ∈ children, parent.lower ≤ c.lower ∧ c.lower ≤ c.upper ∧ c.upper ≤ parent.upper := by
    simpa only [List.all_eq_true, Bool.and_eq_true, decide_eq_true_eq, and_assoc] using contained
  constructor
  · have bound : ∀ item ∈ children.map (fun c => (c.mass, c.lower)), parent.lower ≤ item.2 := by
      intro item present
      obtain ⟨c, member, rfl⟩ := List.mem_map.mp present
      exact (every c member).1
    have result := list_lower_nests (children.map (fun c => (c.mass, c.lower))) parent.lower bound
    simpa only [List.map_map, Function.comp_def, masses] using result
  · have bound : ∀ item ∈ children.map (fun c => (c.mass, c.upper)), item.2 ≤ parent.upper := by
      intro item present
      obtain ⟨c, member, rfl⟩ := List.mem_map.mp present
      exact (every c member).2.2
    have result := list_upper_nests (children.map (fun c => (c.mass, c.upper))) parent.upper bound
    simpa only [List.map_map, Function.comp_def, masses] using result


/-- The executable checks the actual lower and upper weighted totals. -/
def checkCandidate (parent : Ring) (children : List Ring) (lower upper : Nat) : Bool :=
  check parent children && decide
    (lower = (children.map (fun c => c.mass * c.lower)).sum ∧
     upper = (children.map (fun c => c.mass * c.upper)).sum)

/-- Accepted totals are exactly the finite sums and nest in the parent. -/
theorem checkCandidate_sound (parent : Ring) (children : List Ring) (lower upper : Nat)
    (accepted : checkCandidate parent children lower upper = true) :
    lower = (children.map (fun c => c.mass * c.lower)).sum ∧
    upper = (children.map (fun c => c.mass * c.upper)).sum ∧
    parent.mass * parent.lower ≤ lower ∧ upper ≤ parent.mass * parent.upper := by
  simp only [checkCandidate, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨valid, low, high⟩
  refine ⟨low, high, ?_⟩
  rw [low, high]
  exact check_nests parent children valid

end Pollenomics.SpatialRefinement
