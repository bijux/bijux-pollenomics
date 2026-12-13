import Lean

namespace Pollenomics.JointCover

structure Weighted where
  first : Nat
  second : Nat
  weight : Nat
  deriving Lean.FromJson

def mass (xs : List Weighted) : Nat := (xs.map (·.weight)).sum
def firstSum (xs : List Weighted) : Nat := (xs.map (fun x => x.weight * x.first)).sum
def secondSum (xs : List Weighted) : Nat := (xs.map (fun x => x.weight * x.second)).sum

/-- Per-cell dual inequalities survive any common nonnegative mixture. -/
theorem weighted_lower (xs : List Weighted) (lambda scale bound : Nat)
    (each : ∀ x ∈ xs, bound * scale ≤ lambda * x.first + (scale-lambda) * x.second) :
    mass xs * (bound * scale) ≤ lambda * firstSum xs + (scale-lambda) * secondSum xs := by
  induction xs with
  | nil => simp [mass, firstSum, secondSum]
  | cons x xs ih =>
    have hx := each x (by simp)
    have rest : ∀ y ∈ xs, bound * scale ≤ lambda * y.first + (scale-lambda) * y.second := by
      intro y hy
      exact each y (by simp [hy])
    have h := Nat.mul_le_mul_left x.weight hx
    have ht := ih rest
    simp only [mass, firstSum, secondSum, List.map_cons, List.sum_cons, Nat.add_mul, Nat.mul_add] at *
    simp only [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm] at *
    omega

/-- A dual-valid lower bound is no larger than the worst common-weight deficit. -/
theorem minimax_lower (xs : List Weighted) (lambda scale bound : Nat)
    (positive : 0 < scale) (admitted : lambda ≤ scale)
    (each : ∀ x ∈ xs, bound * scale ≤ lambda * x.first + (scale-lambda) * x.second) :
    mass xs * bound ≤ max (firstSum xs) (secondSum xs) := by
  have lower := weighted_lower xs lambda scale bound each
  have firstBound := Nat.mul_le_mul_left lambda (Nat.le_max_left (firstSum xs) (secondSum xs))
  have secondBound := Nat.mul_le_mul_left (scale-lambda) (Nat.le_max_right (firstSum xs) (secondSum xs))
  have upper := Nat.add_le_add firstBound secondBound
  have summed : lambda * max (firstSum xs) (secondSum xs) +
      (scale-lambda) * max (firstSum xs) (secondSum xs) = scale * max (firstSum xs) (secondSum xs) := by
    rw [← Nat.add_mul, Nat.add_sub_of_le admitted]
  rw [summed] at upper
  have h : (mass xs * bound) * scale ≤ max (firstSum xs) (secondSum xs) * scale := by
    have combined := Nat.le_trans lower upper
    simpa only [Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm] using combined
  exact Nat.le_of_mul_le_mul_right h positive

/-- Finite certificate: common weights attain a dual lower bound. -/
def certificate (xs : List Weighted) (lambda scale bound : Nat) : Prop :=
  0 < scale ∧ lambda ≤ scale ∧ 0 < mass xs ∧
  firstSum xs ≤ mass xs * bound ∧ secondSum xs ≤ mass xs * bound ∧
  (∀ x ∈ xs, bound * scale ≤ lambda * x.first + (scale-lambda) * x.second)

instance (xs : List Weighted) (lambda scale bound : Nat) : Decidable (certificate xs lambda scale bound) := by
  unfold certificate
  infer_instance

def check (xs : List Weighted) (lambda scale bound : Nat) : Bool :=
  decide (certificate xs lambda scale bound)

/-- Every competitor over the same cells has at least the certified shortfall. -/
theorem check_optimal (xs other : List Weighted) (lambda scale bound : Nat)
    (accepted : check xs lambda scale bound = true)
    (sameCells : ∀ x ∈ other, ∃ y ∈ xs, x.first = y.first ∧ x.second = y.second) :
    firstSum xs ≤ mass xs * bound ∧ secondSum xs ≤ mass xs * bound ∧
    mass other * bound ≤ max (firstSum other) (secondSum other) := by
  have cert : certificate xs lambda scale bound := of_decide_eq_true accepted
  rcases cert with ⟨positive, admitted, _, first, second, each⟩
  refine ⟨first, second, ?_⟩
  apply minimax_lower other lambda scale bound positive admitted
  intro x hx
  obtain ⟨y, hy, eq1, eq2⟩ := sameCells x hx
  simpa only [eq1, eq2] using each y hy


def pureCertificate (xs : List Weighted) (bound : Nat) : Prop :=
  (∃ x ∈ xs, max x.first x.second = bound) ∧
  ∀ x ∈ xs, bound ≤ max x.first x.second

instance (xs : List Weighted) (bound : Nat) : Decidable (pureCertificate xs bound) := by
  unfold pureCertificate
  infer_instance

def checkPure (xs : List Weighted) (bound : Nat) : Bool := decide (pureCertificate xs bound)

theorem checkPure_minimum (xs : List Weighted) (bound : Nat)
    (accepted : checkPure xs bound = true) :
    (∃ x ∈ xs, max x.first x.second = bound) ∧
    ∀ x ∈ xs, bound ≤ max x.first x.second := of_decide_eq_true accepted


end Pollenomics.JointCover
