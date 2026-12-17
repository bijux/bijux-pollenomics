import Lean

namespace Pollenomics.HellingerPanel

structure Term where
  weight : Nat
  panelRoot : Nat
  oldA : Nat
  oldB : Nat
  newA : Nat
  newB : Nat
  deriving Lean.FromJson

def oldA (xs : List Term) : Nat := (xs.map fun x => x.weight * x.oldA).sum
def oldB (xs : List Term) : Nat := (xs.map fun x => x.weight * x.oldB).sum
def newA (xs : List Term) : Nat := (xs.map fun x => x.weight * x.panelRoot * x.newA).sum
def newB (xs : List Term) : Nat := (xs.map fun x => x.weight * x.panelRoot * x.newB).sum

def Valid (scale : Nat) (xs : List Term) : Prop :=
  0 < scale ∧ xs ≠ [] ∧ (∃ x ∈ xs, 0 < x.weight) ∧
  (∀ x ∈ xs, 0 < x.panelRoot ∧ x.panelRoot ≤ scale ∧
     x.oldA * x.oldA + x.oldB * x.oldB = x.panelRoot * x.panelRoot ∧
     x.newA * x.newA + x.newB * x.newB = scale * scale ∧
     x.oldA * scale = x.newA * x.panelRoot ∧
     x.oldB * scale = x.newB * x.panelRoot) ∧ 0 < oldA xs + oldB xs

instance (scale : Nat) (xs : List Term) : Decidable (Valid scale xs) := by
  unfold Valid
  infer_instance

theorem scaledA (scale : Nat) (xs : List Term)
    (h : ∀ x ∈ xs, x.oldA * scale = x.newA * x.panelRoot) :
    oldA xs * scale = newA xs := by
  induction xs with
  | nil => simp [oldA, newA]
  | cons x xs ih =>
    have hx := h x (by simp)
    have ht : ∀ y ∈ xs, y.oldA * scale = y.newA * y.panelRoot := by
      intro y hy
      exact h y (by simp [hy])
    simp only [oldA, newA, List.map_cons, List.sum_cons, Nat.add_mul]
    have tail := ih ht
    simp only [oldA, newA] at tail
    rw [tail]
    have hh : x.weight * x.oldA * scale = x.weight * x.panelRoot * x.newA := by
      calc
        x.weight * x.oldA * scale = x.weight * (x.oldA * scale) := by simp [Nat.mul_assoc]
        _ = x.weight * (x.newA * x.panelRoot) := by rw [hx]
        _ = x.weight * x.panelRoot * x.newA := by ac_rfl
    rw [hh]

theorem scaledB (scale : Nat) (xs : List Term)
    (h : ∀ x ∈ xs, x.oldB * scale = x.newB * x.panelRoot) :
    oldB xs * scale = newB xs := by
  induction xs with
  | nil => simp [oldB, newB]
  | cons x xs ih =>
    have hx := h x (by simp)
    have ht : ∀ y ∈ xs, y.oldB * scale = y.newB * y.panelRoot := by
      intro y hy
      exact h y (by simp [hy])
    simp only [oldB, newB, List.map_cons, List.sum_cons, Nat.add_mul]
    have tail := ih ht
    simp only [oldB, newB] at tail
    rw [tail]
    have hh : x.weight * x.oldB * scale = x.weight * x.panelRoot * x.newB := by
      calc
        x.weight * x.oldB * scale = x.weight * (x.oldB * scale) := by simp [Nat.mul_assoc]
        _ = x.weight * (x.newB * x.panelRoot) := by rw [hx]
        _ = x.weight * x.panelRoot * x.newB := by ac_rfl
    rw [hh]

def check (scale : Nat) (xs : List Term) : Bool := decide (Valid scale xs)

theorem check_sound (scale : Nat) (xs : List Term) (h : check scale xs = true) :
    Valid scale xs ∧ oldA xs * scale = newA xs ∧ oldB xs * scale = newB xs := by
  have v : Valid scale xs := of_decide_eq_true h
  refine ⟨v, ?_, ?_⟩
  · apply scaledA
    intro x hx
    exact (v.2.2.2.1 x hx).2.2.2.2.1
  · apply scaledB
    intro x hx
    exact (v.2.2.2.1 x hx).2.2.2.2.2

/-- The represented squared-root sums give the same closed first share. -/
theorem closed_identity (scale : Nat) (xs : List Term) (h : check scale xs = true) :
    oldA xs * oldA xs * (newA xs * newA xs + newB xs * newB xs) =
    newA xs * newA xs * (oldA xs * oldA xs + oldB xs * oldB xs) := by
  have verified := check_sound scale xs h
  rw [← verified.2.1, ← verified.2.2]
  simp only [Nat.mul_add]
  ac_rfl

/-- A claimed first component of the closed represented panel. -/
def Accepted (scale : Nat) (xs : List Term) (num den : Nat) : Prop :=
  Valid scale xs ∧ 0 < den ∧
  num * (oldA xs * oldA xs + oldB xs * oldB xs) = den * (oldA xs * oldA xs)

instance (scale : Nat) (xs : List Term) (num den : Nat) : Decidable (Accepted scale xs num den) := by
  unfold Accepted
  infer_instance

def checkShare (scale : Nat) (xs : List Term) (num den : Nat) : Bool :=
  decide (Accepted scale xs num den)

theorem checkShare_sound (scale : Nat) (xs : List Term) (num den : Nat)
    (h : checkShare scale xs num den = true) :
    Accepted scale xs num den ∧
    num * (newA xs * newA xs + newB xs * newB xs) = den * (newA xs * newA xs) := by
  have verified : Accepted scale xs num den := of_decide_eq_true h
  have valid : check scale xs = true := decide_eq_true verified.1
  have roots := check_sound scale xs valid
  refine ⟨verified, ?_⟩
  rw [← roots.2.1, ← roots.2.2]
  calc
    num * (oldA xs * scale * (oldA xs * scale) + oldB xs * scale * (oldB xs * scale)) =
        (num * (oldA xs * oldA xs + oldB xs * oldB xs)) * (scale * scale) := by
      simp only [Nat.mul_add, Nat.add_mul]
      ac_rfl
    _ = (den * (oldA xs * oldA xs)) * (scale * scale) := by rw [verified.2.2]
    _ = den * (oldA xs * scale * (oldA xs * scale)) := by ac_rfl

end Pollenomics.HellingerPanel
