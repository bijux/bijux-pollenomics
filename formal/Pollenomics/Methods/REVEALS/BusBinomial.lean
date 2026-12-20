import Lean
namespace Pollenomics.BusBinomial

def massSum : List Nat → Nat
  | [] => 0
  | x :: xs => x + massSum xs

def advance (s q : Nat) : List Nat → Nat → List Nat
  | [], carry => [carry]
  | x :: xs, carry => (q*x + carry) :: advance s q xs (s*x)

theorem advance_sum (s q : Nat) (xs : List Nat) (carry : Nat) :
    massSum (advance s q xs carry) = (q+s)*massSum xs + carry := by
  induction xs generalizing carry with
  | nil => simp [advance, massSum]
  | cons x xs ih =>
    simp only [advance, massSum, ih, Nat.mul_add, Nat.add_mul]
    omega

def law (s q : Nat) : Nat → List Nat
  | 0 => [1]
  | n+1 => advance s q (law s q n) 0

theorem law_sum (s q n : Nat) : massSum (law s q n) = (q+s)^n := by
  induction n with
  | zero => simp [law, massSum]
  | succ n ih =>
    simp only [law, advance_sum, Nat.add_zero, ih, Nat.pow_succ]
    exact Nat.mul_comm _ _
end Pollenomics.BusBinomial

namespace Pollenomics.BusBinomial

def dot : List Nat → (Nat → Nat) → Nat → Nat
  | [], _, _ => 0
  | x :: xs, f, k => x * f k + dot xs f (k+1)

theorem advance_dot (s q : Nat) (xs : List Nat) (carry : Nat) (f : Nat → Nat) (k : Nat) :
    dot (advance s q xs carry) f k = q * dot xs f k + s * dot xs f (k+1) + carry * f k := by
  induction xs generalizing carry k with
  | nil => simp [advance, dot]
  | cons x xs ih =>
    simp only [advance, dot, ih, Nat.add_mul, Nat.mul_add, Nat.mul_assoc]
    omega

def tree (s q : Nat) : Nat → (Nat → Nat) → Nat → Nat
  | 0, f, k => f k
  | n+1, f, k => q * tree s q n f k + s * tree s q n f (k+1)

theorem law_is_independent_tree (s q n : Nat) (f : Nat → Nat) (k : Nat) :
    dot (law s q n) f k = tree s q n f k := by
  induction n generalizing k with
  | zero => simp [law, dot, tree]
  | succ n ih => simp [law, advance_dot, ih, tree]
end Pollenomics.BusBinomial

namespace Pollenomics.BusBinomial

structure Request where
  effort : Nat
  success : Nat
  denominator : Nat
  masses : List Nat
  observed : Nat
  inclusiveTail : Nat
  strictTail : Nat
  deriving Lean.FromJson

/-- Check exact integer numerators of one fixed-effort conditional law. -/
def Valid (r : Request) : Prop :=
  0 < r.effort ∧ r.effort ≤ 128 ∧ 0 < r.denominator ∧ r.denominator < 2^64 ∧
  r.success ≤ r.denominator ∧ r.observed ≤ r.effort ∧
  r.masses = law r.success (r.denominator - r.success) r.effort ∧
  r.inclusiveTail = massSum (r.masses.drop r.observed) ∧
  r.strictTail = massSum (r.masses.drop (r.observed + 1))

instance (r : Request) : Decidable (Valid r) := by
  unfold Valid
  infer_instance

def check (r : Request) : Bool := decide (Valid r)

/-- Accepted masses normalize and agree with the independent Bernoulli tree. -/
theorem check_sound (r : Request) (accepted : check r = true) :
    Valid r ∧ massSum r.masses = r.denominator ^ r.effort ∧
      ∀ f : Nat → Nat, dot r.masses f 0 =
        tree r.success (r.denominator - r.success) r.effort f 0 := by
  have v : Valid r := of_decide_eq_true accepted
  refine ⟨v, ?_, ?_⟩
  · rw [v.2.2.2.2.2.2.1, law_sum, Nat.sub_add_cancel v.2.2.2.2.1]
  · intro f
    rw [v.2.2.2.2.2.2.1]
    exact law_is_independent_tree _ _ _ _ _

end Pollenomics.BusBinomial
