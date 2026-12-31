import Lean

namespace Pollenomics.SharedLakeGap

/-- One measured window with two lake intervals on a common integer scale. -/
structure Row where
  bin : Int
  firstLo : Int
  firstHi : Int
  secondLo : Int
  secondHi : Int
  first : Int
  second : Int
  deriving Lean.FromJson

def lower (row : Row) : Int := row.firstLo - row.secondHi

def upper (row : Row) : Int := row.firstHi - row.secondLo

def containsGap (row : Row) (lo hi : Int) : Prop :=
  lower row ≤ hi ∧ lo ≤ upper row

/-- Check endpoint witnesses and a feasible realization of the shortest band. -/
def check (rows : List Row) (greatestLower leastUpper : Int) : Bool :=
  decide ((rows.map (·.bin)).Nodup ∧
    (rows.any (fun row => decide (lower row = greatestLower))) = true ∧
    (rows.any (fun row => decide (upper row = leastUpper))) = true ∧
    (∀ row ∈ rows,
      row.firstLo ≤ row.first ∧ row.first ≤ row.firstHi ∧
      row.secondLo ≤ row.second ∧ row.second ≤ row.secondHi ∧
      min greatestLower leastUpper ≤ row.first - row.second ∧
      row.first - row.second ≤ greatestLower))

/-- The narrowest band meeting every observed gap interval has the checked width. -/
theorem check_minimum (rows : List Row) (greatestLower leastUpper : Int)
    (accepted : check rows greatestLower leastUpper = true) :
    (∀ row ∈ rows,
      row.firstLo ≤ row.first ∧ row.first ≤ row.firstHi ∧
      row.secondLo ≤ row.second ∧ row.second ≤ row.secondHi ∧
      min greatestLower leastUpper ≤ row.first - row.second ∧
      row.first - row.second ≤ greatestLower) ∧
    (∀ a b : Int, a ≤ b → (∀ row ∈ rows, containsGap row a b) →
      greatestLower - min greatestLower leastUpper ≤ b - a) := by
  have evidence := of_decide_eq_true accepted
  refine ⟨evidence.2.2.2, ?_⟩
  intro a b ordered intersects
  obtain ⟨rowL, inL, eqL⟩ := List.any_eq_true.mp evidence.2.1
  obtain ⟨rowU, inU, eqU⟩ := List.any_eq_true.mp evidence.2.2.1
  have hL : lower rowL = greatestLower := of_decide_eq_true eqL
  have hU : upper rowU = leastUpper := of_decide_eq_true eqU
  have lo : greatestLower ≤ b := hL ▸ (intersects rowL inL).1
  have hi : a ≤ leastUpper := hU ▸ (intersects rowU inU).2
  omega

end Pollenomics.SharedLakeGap
