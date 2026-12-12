import Lean

namespace Pollenomics

/-- The represented event age and the literal shared-support identity. -/
structure SharedAgePoint where
  observation : String
  claim : String
  age : Int
  deriving Lean.FromJson

/-- All ages use one positive scale, supplied by the consumer. -/
def sharedAgeCheck (scale : Nat) (points : List SharedAgePoint) : Bool :=
  decide (0 < scale) && points.all fun a => points.all fun b =>
    (a.observation != b.observation) || (a.claim != b.claim) || (a.age == b.age)

/-- A passing finite assignment gives equal represented ages to every repeated key. -/
theorem sharedAgeCheck_sound (scale : Nat) (points : List SharedAgePoint)
    (a b : SharedAgePoint) (ha : a ∈ points) (hb : b ∈ points)
    (accepted : sharedAgeCheck scale points = true)
    (observation : a.observation = b.observation) (claim : a.claim = b.claim) :
    0 < scale ∧ a.age = b.age := by
  simp only [sharedAgeCheck, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at accepted
  have pair := accepted.2 a ha b hb
  simp [observation, claim] at pair
  exact ⟨accepted.1, pair⟩

/-- Equal represented endpoints cannot strictly straddle a middle point. -/
theorem sharedAge_no_strict_cycle (first middle last : Int)
    (same : first = last) (older : first > middle) (younger : middle > last) : False := by
  omega

/-- An accepted repeated key cannot strictly straddle any represented middle. -/
theorem sharedAgeCheck_no_strict_cycle (scale : Nat) (points : List SharedAgePoint)
    (first last : SharedAgePoint) (middle : Int)
    (hfirst : first ∈ points) (hlast : last ∈ points)
    (accepted : sharedAgeCheck scale points = true)
    (observation : first.observation = last.observation)
    (claim : first.claim = last.claim)
    (older : first.age > middle) (younger : middle > last.age) : False := by
  have same := (sharedAgeCheck_sound scale points first last hfirst hlast accepted observation claim).2
  exact sharedAge_no_strict_cycle first.age middle last.age same older younger

end Pollenomics
