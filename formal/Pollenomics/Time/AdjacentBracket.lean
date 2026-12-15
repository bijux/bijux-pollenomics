import Lean

namespace Pollenomics.AdjacentBracket

/-- Check strict order using only neighboring entries. -/
def increasing : List Int → Bool
  | [] => true
  | [_] => true
  | a :: b :: rest => decide (a < b) && increasing (b :: rest)

/-- Neighbor order implies strict order for every earlier/later pair. -/
theorem increasing_pairwise : ∀ (axis : List Int), increasing axis = true → axis.Pairwise (· < ·)
  | [], _ => by simp
  | [_], _ => by simp
  | a :: b :: rest, accepted => by
      simp only [increasing, Bool.and_eq_true, decide_eq_true_eq] at accepted
      have tail := increasing_pairwise (b :: rest) accepted.2
      apply List.pairwise_cons.mpr
      refine ⟨?_, tail⟩
      intro item member
      rcases List.mem_cons.mp member with rfl | inRest
      · exact accepted.1
      · have later := (List.pairwise_cons.mp tail).1 item inRest
        exact Int.lt_trans accepted.1 later

/-- The endpoint convention uses the last interval at the last knot. -/
def Valid (axis : List Int) (index : Nat) (lower upper point : Int) : Prop :=
  increasing axis = true ∧ axis[index]? = some lower ∧ axis[index + 1]? = some upper ∧
    lower ≤ point ∧ point ≤ upper ∧ (point < upper ∨ index + 2 = axis.length)

instance (axis : List Int) (index : Nat) (lower upper point : Int) :
    Decidable (Valid axis index lower upper point) := by
  unfold Valid
  infer_instance

def check (axis : List Int) (index : Nat) (lower upper point : Int) : Bool :=
  decide (Valid axis index lower upper point)

/-- A checked bracket is made of neighboring source knots on a strictly ordered axis. -/
theorem check_sound (axis : List Int) (index : Nat) (lower upper point : Int)
    (accepted : check axis index lower upper point = true) :
    axis.Pairwise (· < ·) ∧ axis[index]? = some lower ∧ axis[index + 1]? = some upper ∧
      lower ≤ point ∧ point ≤ upper ∧ (point < upper ∨ index + 2 = axis.length) := by
  have valid : Valid axis index lower upper point := of_decide_eq_true accepted
  exact ⟨increasing_pairwise axis valid.1, valid.2⟩

/-- Earlier indexed knots are strictly smaller on a checked source axis. -/
theorem lookup_lt (axis : List Int) (i j : Nat) (x y : Int)
    (ordered : axis.Pairwise (· < ·)) (before : i < j)
    (left : axis[i]? = some x) (right : axis[j]? = some y) : x < y := by
  obtain ⟨hi, hx⟩ := List.getElem?_eq_some_iff.mp left
  obtain ⟨hj, hy⟩ := List.getElem?_eq_some_iff.mp right
  rw [← hx, ← hy]
  exact (List.pairwise_iff_getElem.mp ordered) i j hi hj before

/-- The interior endpoint convention admits at most one adjacent source pair. -/
theorem valid_unique (axis : List Int) (i j : Nat) (li ui lj uj point : Int)
    (first : Valid axis i li ui point) (second : Valid axis j lj uj point) : i = j := by
  rcases first with ⟨ascending, left, right, lower, upper, endpoint⟩
  rcases second with ⟨_, otherLeft, otherRight, otherLower, otherUpper, otherEndpoint⟩
  have ordered := increasing_pairwise axis ascending
  obtain ⟨ibound, _⟩ := List.getElem?_eq_some_iff.mp right
  obtain ⟨jbound, _⟩ := List.getElem?_eq_some_iff.mp otherRight
  by_cases before : i < j
  · by_cases adjacent : i + 1 = j
    · rw [← adjacent] at otherLeft
      have same : ui = lj := Option.some.inj (right.symm.trans otherLeft)
      have strict : point < ui := endpoint.resolve_right (by omega)
      omega
    · have strict := lookup_lt axis (i + 1) j ui lj ordered (by omega) right otherLeft
      omega
  · by_cases after : j < i
    · by_cases adjacent : j + 1 = i
      · rw [← adjacent] at left
        have same : uj = li := Option.some.inj (otherRight.symm.trans left)
        have strict : point < uj := otherEndpoint.resolve_right (by omega)
        omega
      · have strict := lookup_lt axis (j + 1) i uj li ordered (by omega) otherRight left
        omega
    · omega

/-- A checked bracket is the unique adjacent pair satisfying the endpoint rule. -/
theorem check_unique (axis : List Int) (i j : Nat) (li ui lj uj point : Int)
    (accepted : check axis i li ui point = true) (other : Valid axis j lj uj point) : i = j := by
  exact valid_unique axis i j li ui lj uj point (of_decide_eq_true accepted) other

end Pollenomics.AdjacentBracket
