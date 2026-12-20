import Lean
namespace Pollenomics.SpatialSeparation

structure Edge where
  left : Nat
  right : Nat
  leftFold : Nat
  rightFold : Nat
  distance : Nat
  deriving DecidableEq, Lean.FromJson

structure Certificate where
  edges : List Edge
  upper : Edge
  threshold : Nat
  deriving Lean.FromJson

def validEdge (c : Certificate) (e : Edge) : Bool :=
  decide (e.left < e.right ∧ e.right < 128 ∧ e.leftFold < 3 ∧ e.rightFold < 3 ∧
    e.distance < 2^2200 ∧
    (e.leftFold ≠ e.rightFold → c.threshold ≤ e.distance))

def check (c : Certificate) : Bool :=
  decide (0 < c.threshold ∧ c.edges.length ≤ 8192 ∧ c.upper ∈ c.edges ∧
    c.upper.distance = c.threshold ∧ c.upper.leftFold ≠ c.upper.rightFold) &&
  c.edges.all (validEdge c)

theorem check_sound (c : Certificate) (h : check c = true) :
    0 < c.threshold ∧ c.upper ∈ c.edges ∧ c.upper.distance = c.threshold ∧
    c.upper.leftFold ≠ c.upper.rightFold ∧
    ∀ e ∈ c.edges, e.leftFold ≠ e.rightFold → c.threshold ≤ e.distance := by
  have hh := Bool.and_eq_true_iff.mp h
  have facts := of_decide_eq_true hh.1
  obtain ⟨positive, _, member, distance, cross⟩ := facts
  refine ⟨positive, member, distance, cross, ?_⟩
  intro e member cross
  have valid := of_decide_eq_true ((List.all_eq_true.mp hh.2) e member)
  exact valid.2.2.2.2.2 cross

theorem optimum {α : Type} (d : α → α → Nat) (pool : α → Prop)
    (i j : α) (hi : pool i) (hj : pool j) (ne : i ≠ j)
    (g : α → Nat) (t : Nat)
    (uniqueFold : ∀ a b, pool a → pool b → g a = g b → a = b)
    (alternative : ∀ a b, g a ≠ g b → t ≤ d a b) :
    t ≤ d i j := by
  exact alternative i j (fun e => ne (uniqueFold i j hi hj e))
theorem checked_optimal {α : Type} (c : Certificate) (checked : check c = true)
    (d : α → α → Nat) (pool : α → Prop) (i j : α)
    (hi : pool i) (hj : pool j) (ne : i ≠ j)
    (sourcePair : d i j = c.upper.distance) (g : α → Nat) (t : Nat)
    (uniqueFold : ∀ a b, pool a → pool b → g a = g b → a = b)
    (alternative : ∀ a b, g a ≠ g b → t ≤ d a b) :
    t ≤ c.threshold := by
  have upper := optimum d pool i j hi hj ne g t uniqueFold alternative
  have facts := check_sound c checked
  rw [sourcePair, facts.2.2.1] at upper
  exact upper
end Pollenomics.SpatialSeparation
