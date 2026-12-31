import Lean

namespace Pollenomics.AcceptedEventClock

/-- One incoming column of a finite accepted-event kernel on integer scales.
The accepted entry and row rate share a scale. The jump probability uses the
same scale across rows, supplied to the stationarity theorem. -/
structure Term where
  mass : Nat
  rate : Nat
  entry : Nat
  jump : Nat

def incoming (column : List Term) : Nat :=
  (column.map (fun term => term.mass * term.entry)).sum

def jumpFlux (column : List Term) : Nat :=
  (column.map (fun term => term.mass * term.rate * term.jump)).sum

private theorem conditional_flux (column : List Term) (scale : Nat)
    (conditional : ∀ term ∈ column, term.rate * term.jump = term.entry * scale) :
    jumpFlux column = incoming column * scale := by
  induction column with
  | nil => simp [jumpFlux, incoming]
  | cons term rest ih =>
    simp only [jumpFlux, incoming, List.map_cons, List.sum_cons] at *
    rw [Nat.mul_assoc, conditional term (by simp), ← Nat.mul_assoc]
    rw [ih (fun other member => conditional other (by simp [member])), Nat.add_mul]

/-- Given fixed-proposal stationarity and the row-conditional jump kernel,
the weight mass times rate is invariant on the accepted-event clock.
Dividing the invariant weights by their positive sum normalizes them.
The stay term is the rejected diagonal flux. A zero-rate row contributes zero,
including when its jump transition is padded with a self-loop. -/
theorem stationary_accepted (column : List Term) (mass rate stay scale : Nat)
    (conditional : ∀ term ∈ column, term.rate * term.jump = term.entry * scale)
    (fixed : incoming column + stay = mass * rate + stay) :
    jumpFlux column = mass * rate * scale := by
  rw [conditional_flux column scale conditional, Nat.add_right_cancel fixed]

/-- One row on common integer scales for masses, accepted events and jumps. -/
structure Row where
  mass : Nat
  accepted : List Nat
  jump : List Nat
  eventMass : Nat
  deriving Lean.FromJson

structure Request where
  rows : List Row
  massScale : Nat
  acceptedScale : Nat
  jumpScale : Nat
  eventScale : Nat
  deriving Lean.FromJson

def column (rows : List Row) (j : Nat) : List Term :=
  rows.map (fun row => ⟨row.mass, row.accepted.sum,
    row.accepted[j]?.getD 0, row.jump[j]?.getD 0⟩)

def eventWeight (row : Row) : Nat := row.mass * row.accepted.sum

def ColumnValid (request : Request) (j : Nat) (row : Row) : Prop :=
  incoming (column request.rows j) = eventWeight row ∧
  (∀ term ∈ column request.rows j, term.rate * term.jump = term.entry * request.jumpScale)

instance (request : Request) (j : Nat) (row : Row) : Decidable (ColumnValid request j row) :=
  inferInstanceAs (Decidable (_ ∧ _))

def check (request : Request) : Bool :=
  let total := (request.rows.map eventWeight).sum
  decide (0 < total ∧ 0 < request.jumpScale ∧ 0 < request.eventScale ∧
    (request.rows.map (·.mass)).sum = request.massScale ∧
    (request.rows.map (·.eventMass)).sum = request.eventScale ∧
    (∀ row ∈ request.rows,
      row.accepted.length = request.rows.length ∧
      row.jump.length = request.rows.length ∧
      row.accepted.sum ≤ request.acceptedScale ∧
      row.jump.sum = request.jumpScale ∧
      row.eventMass * total = eventWeight row * request.eventScale) ∧
    ∀ pair ∈ request.rows.zipIdx, ColumnValid request pair.2 pair.1)

/-- A checked matrix satisfies the accepted-event stationarity identity at
 each destination on its declared integer scales. -/
theorem check_stationarity (request : Request) (accepted : check request = true) :
    ∀ pair ∈ request.rows.zipIdx,
      jumpFlux (column request.rows pair.2) = eventWeight pair.1 * request.jumpScale := by
  have valid := of_decide_eq_true accepted
  intro pair member
  have columnValid := valid.2.2.2.2.2.2 pair member
  exact stationary_accepted (column request.rows pair.2) _ _ 0 _ columnValid.2
    (congrArg (· + 0) columnValid.1)

end Pollenomics.AcceptedEventClock
