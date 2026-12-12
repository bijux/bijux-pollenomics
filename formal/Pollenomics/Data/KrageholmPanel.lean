import Lean
namespace Pollenomics.KrageholmPanel
/-- Selected source age and literal panel and full pollen counts for one owner. -/
structure Owner where
  id : Nat
  age : Int
  focal : Option Nat
  other : Option Nat
  total : Option Nat
  deriving DecidableEq, Lean.FromJson
/-- A claimed half-open window, ordered owner list and exact count totals. -/
structure Window where
  lower : Int
  upper : Int
  ids : List Nat
  focal : Nat
  other : Nat
  total : Nat
  deriving DecidableEq, Lean.FromJson

def selected (w : Window) (r : Owner) : Bool := w.lower ≤ r.age && r.age < w.upper

def windowMatches (rows : List Owner) (w : Window) : Prop :=
  let inside := rows.filter (selected w)
  w.lower < w.upper ∧ inside ≠ [] ∧
  w.ids = inside.map Owner.id ∧
  inside.all (fun r => r.focal.isSome && r.other.isSome && r.total.isSome &&
    r.focal.getD 0 + r.other.getD 0 ≤ r.total.getD 0) = true ∧
  0 < w.focal + w.other ∧ 0 < w.total ∧
  w.focal = (inside.map (fun r => r.focal.getD 0)).sum ∧
  w.other = (inside.map (fun r => r.other.getD 0)).sum ∧
  w.total = (inside.map (fun r => r.total.getD 0)).sum
instance (rows : List Owner) (w : Window) : Decidable (windowMatches rows w) := by
  unfold windowMatches
  infer_instance

def panelDelta (a b : Window) : Int :=
  (a.focal : Int) * (b.focal + b.other) - (b.focal : Int) * (a.focal + a.other)

def fullDelta (a b : Window) : Int :=
  (a.focal : Int) * b.total - (b.focal : Int) * a.total

def opposite (a b : Window) : Bool :=
  (panelDelta a b < 0 && fullDelta a b > 0) ||
    (panelDelta a b > 0 && fullDelta a b < 0)

def reversals : List Window → Nat
  | a :: b :: xs => (if opposite a b then 1 else 0) + reversals (b :: xs)
  | _ => 0

def centralReversal : List Window → Bool
  | [_, _, younger, older, _, _] => panelDelta younger older < 0 && fullDelta younger older > 0
  | _ => false

/-- Check the declared roster, all six windows, dispositions and reversal. -/
def check (rows : List Owner) (windows : List Window) (outside : Nat) : Bool :=
  decide ((rows.map Owner.id).Nodup ∧ windows.map (fun w => (w.lower, w.upper)) =
    [(2700,3200),(3200,3700),(3700,4200),(4200,4700),(4700,5200),(5200,5700)] ∧
    (∀ w ∈ windows, windowMatches rows w) ∧
    reversals windows = 1 ∧ centralReversal windows = true ∧
    (rows.filter (fun r => !windows.any (fun w => selected w r))).length = outside)

/-- Acceptance binds the supplied decoded owners to each window claim. -/
theorem sound (rows : List Owner) (windows : List Window) (outside : Nat)
    (accepted : check rows windows outside = true) :
    (rows.map Owner.id).Nodup ∧ windows.map (fun w => (w.lower, w.upper)) =
    [(2700,3200),(3200,3700),(3700,4200),(4200,4700),(4700,5200),(5200,5700)] ∧
    (∀ w ∈ windows, windowMatches rows w) ∧
    reversals windows = 1 ∧ centralReversal windows = true ∧
    (rows.filter (fun r => !windows.any (fun w => selected w r))).length = outside := by
  exact of_decide_eq_true accepted
end Pollenomics.KrageholmPanel
