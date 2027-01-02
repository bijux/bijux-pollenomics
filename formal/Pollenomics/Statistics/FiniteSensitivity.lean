import Std

namespace Pollenomics.FiniteSensitivity

/-- A source contribution difference and its nonnegative absolute bound,
expressed in the same integer units. -/
structure Term where
  change : Int
  bound : Int

def changeSum : List Term → Int
  | [] => 0
  | t :: ts => t.change + changeSum ts

def boundSum : List Term → Int
  | [] => 0
  | t :: ts => t.bound + boundSum ts

def admitted : List Term → Prop
  | [] => True
  | t :: ts => -t.bound ≤ t.change ∧ t.change ≤ t.bound ∧ admitted ts

/-- The total change of finitely many independently bounded contributions is
bounded by their sum. The premises must be established for the same model,
units, source support and parameter pair; this theorem does not establish them. -/
theorem finite_change_bound (ts : List Term) (h : admitted ts) :
    -boundSum ts ≤ changeSum ts ∧ changeSum ts ≤ boundSum ts := by
  induction ts with
  | nil => simp [boundSum, changeSum]
  | cons t ts ih =>
    simp only [admitted] at h
    have ht := ih h.2.2
    simp only [boundSum, changeSum]
    constructor
    · simpa only [Int.neg_add] using Int.add_le_add h.1 ht.1
    · exact Int.add_le_add h.2.1 ht.2

/-- The exact numerator of the reciprocal chord margin is nonnegative on
the represented unit interval. With x = t/n and n > 0, the margin between
1-x/2 and 1/(1+x) is t(n-t)/(2n(n+t)). -/
theorem reciprocal_chord_margin (n t : Int) (nonnegative : 0 ≤ t)
    (below_one : t ≤ n) : 0 ≤ t * (n - t) :=
  Int.mul_nonneg nonnegative (Int.sub_nonneg.mpr below_one)

end Pollenomics.FiniteSensitivity
