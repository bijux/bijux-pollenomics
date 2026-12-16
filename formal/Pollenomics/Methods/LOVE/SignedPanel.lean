import Pollenomics.Methods.LOVE.Equation

namespace Pollenomics.LoveSignedPanel

/-- One represented taxon and its common-denominator signed output numerator. -/
structure Entry where
  id : String
  weight : Int
  correction : Int
  result : Int
  deriving Lean.FromJson

/-- Bind each panel row to the existing scalar LOVE equation. -/
def validEntry (total regionSum regionDen : Int) (e : Entry) : Prop :=
  e.id ≠ "" ∧ e.result = e.weight * (regionDen + regionSum) - e.correction * total ∧
  loveEquationCheck e.weight total regionSum e.correction regionDen e.result (total * regionDen) = true

instance (total regionSum regionDen : Int) (e : Entry) : Decidable (validEntry total regionSum regionDen e) := by
  unfold validEntry
  infer_instance

/-- Positive shared denominators and one complete identified ordered roster. -/
def check (entries : List Entry) (total regionSum regionDen : Int) : Bool :=
  decide (entries ≠ [] ∧ (entries.map (·.id)).Nodup ∧ 0 < total ∧ 0 < regionDen ∧
    (entries.map (·.weight)).sum = total ∧
    (entries.map (·.correction)).sum = regionSum ∧
    entries.all (fun e => decide (validEntry total regionSum regionDen e)) = true)

/-- Sum the signed numerator equation across an arbitrary finite panel. -/
theorem sum_expression (entries : List Entry) (total response : Int) :
    (entries.map (fun e => e.weight * response - e.correction * total)).sum =
    (entries.map (·.weight)).sum * response - (entries.map (·.correction)).sum * total := by
  induction entries with
  | nil => simp
  | cons e rest ih =>
    simp only [List.map_cons, List.sum_cons]
    rw [ih]
    simp only [Int.add_mul]
    omega

/-- Accepted signed results close exactly; individual entries may be negative. -/
theorem check_closes (entries : List Entry) (total regionSum regionDen : Int)
    (accepted : check entries total regionSum regionDen = true) :
    0 < total * regionDen ∧
    (entries.map (·.result)).sum = total * regionDen := by
  have checked := of_decide_eq_true accepted
  obtain ⟨_, _, totalPos, regionPos, weights, corrections, valid⟩ := checked
  have same : entries.map (·.result) =
      entries.map (fun e => e.weight * (regionDen + regionSum) - e.correction * total) := by
    apply List.map_congr_left
    intro e member
    have row : validEntry total regionSum regionDen e :=
      of_decide_eq_true ((List.all_eq_true.mp valid) e member)
    exact row.2.1
  refine ⟨Int.mul_pos totalPos regionPos, ?_⟩
  rw [same, sum_expression, weights, corrections]
  simp only [Int.mul_add]
  have comm : regionSum * total = total * regionSum := Int.mul_comm _ _
  omega

end Pollenomics.LoveSignedPanel
