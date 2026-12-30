import Std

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

end Pollenomics.AcceptedEventClock
