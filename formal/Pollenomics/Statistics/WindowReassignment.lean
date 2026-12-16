import Lean

namespace Pollenomics.WindowReassignment

/-- Reported count mass in one named window under two assignments. -/
structure Window where
  name : String
  old : Nat
  new : Nat
  deriving Lean.FromJson

def loss (rows : List Window) : Nat := (rows.map (fun row => row.old - row.new)).sum

/-- Check the full supplied window axis, conserved mass and stated lower bound. -/
def check (rows : List Window) (bound : Nat) : Bool :=
  decide (rows ≠ [] ∧ (rows.map (·.name)).Nodup ∧
    (∀ row ∈ rows, row.name ≠ "") ∧
    (rows.map (·.old)).sum = (rows.map (·.new)).sum ∧ bound = loss rows)

/-- A source-window departure mass bounds that window's positive net loss. -/
theorem window_loss_le_departure (old new departure : Nat)
    (covers : old ≤ new + departure) : old - new ≤ departure := by omega

/-- Summed positive net loss lower-bounds any compatible per-window departures. -/
theorem loss_le_departures (rows : List Window) (departures : Window → Nat)
    (covers : ∀ row ∈ rows, row.old ≤ row.new + departures row) :
    loss rows ≤ (rows.map departures).sum := by
  induction rows with
  | nil => simp [loss]
  | cons row rest ih =>
    have first := window_loss_le_departure row.old row.new (departures row) (covers row (by simp))
    have tail : ∀ item ∈ rest, item.old ≤ item.new + departures item := by
      intro item member
      exact covers item (by simp [member])
    simp only [loss, List.map_cons, List.sum_cons] at *
    have restBound := ih tail
    omega

/-- The checked bound is valid for every supplied compatible departure assignment. -/
theorem check_lower_bound (rows : List Window) (bound : Nat) (departures : Window → Nat)
    (accepted : check rows bound = true)
    (covers : ∀ row ∈ rows, row.old ≤ row.new + departures row) :
    bound = loss rows ∧ bound ≤ (rows.map departures).sum := by
  have verified := of_decide_eq_true accepted
  exact ⟨verified.2.2.2.2, by rw [verified.2.2.2.2]; exact loss_le_departures rows departures covers⟩


/-- Conditional on a complete retained/departed/arrived partition per window,
    the checked net-loss bound cannot exceed total departing count mass. -/
theorem partition_lower_bound (rows : List Window) (bound : Nat)
    (retained departed arrived : Window → Nat) (accepted : check rows bound = true)
    (oldPartition : ∀ row ∈ rows, row.old = retained row + departed row)
    (newPartition : ∀ row ∈ rows, row.new = retained row + arrived row) :
    bound ≤ (rows.map departed).sum := by
  have covers : ∀ row ∈ rows, row.old ≤ row.new + departed row := by
    intro row member
    have old := oldPartition row member
    have new := newPartition row member
    omega
  exact (check_lower_bound rows bound departed accepted covers).2

end Pollenomics.WindowReassignment
