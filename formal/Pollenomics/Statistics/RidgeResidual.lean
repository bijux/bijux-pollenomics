import Lean

namespace Pollenomics.RidgeResidual

/-- A component at least as large as its rival is bounded by its residual. -/
theorem dominant (margin coupling x y residual maximum : Int)
    (hc : 0 ≤ coupling) (hy : y ≤ x)
    (hr : residual = (margin + coupling) * x - coupling * y)
    (hmax : residual ≤ maximum) : margin * x ≤ maximum := by
  have hmul := Int.mul_le_mul_of_nonneg_left hy hc
  have hexpand : (margin + coupling) * x = margin * x + coupling * x := by
    exact Int.add_mul margin coupling x
  omega

/-- Both coordinates of a diagonally dominant two-variable system are bounded. -/
theorem upper_components (margin coupling x y rx ry maximum : Int)
    (hm : 0 ≤ margin) (hc : 0 ≤ coupling)
    (hx : rx = (margin + coupling) * x - coupling * y)
    (hy : ry = (margin + coupling) * y - coupling * x)
    (hrx : rx ≤ maximum) (hry : ry ≤ maximum) :
    margin * x ≤ maximum ∧ margin * y ≤ maximum := by
  rcases Int.le_total y x with order | reverse
  · have h := dominant margin coupling x y rx maximum hc order hx hrx
    have hmul := Int.mul_le_mul_of_nonneg_left order hm
    exact ⟨h, Int.le_trans hmul h⟩
  · have h := dominant margin coupling y x ry maximum hc reverse hy hry
    have hmul := Int.mul_le_mul_of_nonneg_left reverse hm
    exact ⟨Int.le_trans hmul h, h⟩

/-- Symmetric residual bounds enclose both signed coefficient errors. -/
theorem signed_components (margin coupling x y rx ry maximum : Int)
    (hm : 0 ≤ margin) (hc : 0 ≤ coupling)
    (hx : rx = (margin + coupling) * x - coupling * y)
    (hy : ry = (margin + coupling) * y - coupling * x)
    (hrx : -maximum ≤ rx ∧ rx ≤ maximum)
    (hry : -maximum ≤ ry ∧ ry ≤ maximum) :
    margin * x ≤ maximum ∧ margin * y ≤ maximum ∧
      margin * (-x) ≤ maximum ∧ margin * (-y) ≤ maximum := by
  have upper := upper_components margin coupling x y rx ry maximum hm hc hx hy hrx.2 hry.2
  have negx : -rx = (margin + coupling) * (-x) - coupling * (-y) := by
    simp only [Int.mul_neg]
    omega
  have negy : -ry = (margin + coupling) * (-y) - coupling * (-x) := by
    simp only [Int.mul_neg]
    omega
  have lower := upper_components margin coupling (-x) (-y) (-rx) (-ry) maximum hm hc negx negy (by omega) (by omega)
  exact ⟨upper.1, upper.2, lower.1, lower.2⟩


structure Claim where
  margin : Int
  coupling : Int
  scale : Nat
  beta0 : Int
  beta1 : Int
  solution0 : Int
  solution1 : Int
  rhs0 : Int
  rhs1 : Int
  maximum : Int
  deriving Lean.FromJson

def residual0 (r : Claim) : Int :=
  r.rhs0 - ((r.margin + r.coupling) * r.beta0 - r.coupling * r.beta1)

def residual1 (r : Claim) : Int :=
  r.rhs1 - ((r.margin + r.coupling) * r.beta1 - r.coupling * r.beta0)

def valid (r : Claim) : Prop :=
  0 < r.margin ∧ 0 < r.scale ∧ 0 ≤ r.coupling ∧ 0 ≤ r.maximum ∧
  r.rhs0 = (r.margin + r.coupling) * r.solution0 - r.coupling * r.solution1 ∧
  r.rhs1 = (r.margin + r.coupling) * r.solution1 - r.coupling * r.solution0 ∧
  -r.maximum ≤ residual0 r ∧ residual0 r ≤ r.maximum ∧
  -r.maximum ≤ residual1 r ∧ residual1 r ≤ r.maximum

instance (r : Claim) : Decidable (valid r) := by
  unfold valid
  infer_instance

def check (r : Claim) : Bool := decide (valid r)

theorem check_sound (r : Claim) (accepted : check r = true) :
    0 < r.margin ∧ 0 < r.scale ∧
    r.margin * (r.solution0 - r.beta0) ≤ r.maximum ∧
    r.margin * (r.solution1 - r.beta1) ≤ r.maximum ∧
    r.margin * (-(r.solution0 - r.beta0)) ≤ r.maximum ∧
    r.margin * (-(r.solution1 - r.beta1)) ≤ r.maximum := by
  have h : valid r := of_decide_eq_true accepted
  rcases h with ⟨hm, hs, hc, _, heq0, heq1, hr0lo, hr0hi, hr1lo, hr1hi⟩
  have eq0 : residual0 r = (r.margin + r.coupling) * (r.solution0 - r.beta0) - r.coupling * (r.solution1 - r.beta1) := by
    simp only [residual0, Int.mul_sub]
    omega
  have eq1 : residual1 r = (r.margin + r.coupling) * (r.solution1 - r.beta1) - r.coupling * (r.solution0 - r.beta0) := by
    simp only [residual1, Int.mul_sub]
    omega
  have bounds := signed_components r.margin r.coupling (r.solution0 - r.beta0) (r.solution1 - r.beta1) (residual0 r) (residual1 r) r.maximum (by omega) hc eq0 eq1 ⟨hr0lo, hr0hi⟩ ⟨hr1lo, hr1hi⟩
  exact ⟨hm, hs, bounds.1, bounds.2.1, bounds.2.2.1, bounds.2.2.2⟩


/-- The diagonal margin lower-bounds the exact quadratic form. -/
theorem quadratic_lower (margin coupling x y : Int) (hc : 0 ≤ coupling) :
    margin * (x*x + y*y) ≤
      ((margin+coupling)*x-coupling*y)*x + ((margin+coupling)*y-coupling*x)*y := by
  have square : 0 ≤ (x-y)*(x-y) := by
    by_cases h : 0 ≤ x-y
    · exact Int.mul_nonneg h h
    · have hn : x-y ≤ 0 := by omega
      exact Int.mul_nonneg_of_nonpos_of_nonpos hn hn
  have extra := Int.mul_nonneg hc square
  have identity : ((margin+coupling)*x-coupling*y)*x + ((margin+coupling)*y-coupling*x)*y =
      margin*(x*x+y*y) + coupling*((x-y)*(x-y)) := by
    simp only [Int.add_mul, Int.sub_mul, Int.mul_add, Int.mul_sub]
    simp only [Int.mul_assoc]
    have commute : coupling*y*x = coupling*x*y := by ac_rfl
    omega
  omega


/-- A positive diagonal margin makes the represented system's solution unique. -/
theorem unique_solution (margin coupling x y otherX otherY rhsX rhsY : Int)
    (hm : 0 < margin) (hc : 0 ≤ coupling)
    (hx : rhsX = (margin+coupling)*x - coupling*y)
    (hy : rhsY = (margin+coupling)*y - coupling*x)
    (hox : rhsX = (margin+coupling)*otherX - coupling*otherY)
    (hoy : rhsY = (margin+coupling)*otherY - coupling*otherX) :
    x = otherX ∧ y = otherY := by
  have eqx : 0 = (margin+coupling)*(x-otherX) - coupling*(y-otherY) := by
    simp only [Int.mul_sub]
    omega
  have eqy : 0 = (margin+coupling)*(y-otherY) - coupling*(x-otherX) := by
    simp only [Int.mul_sub]
    omega
  have bounds := signed_components margin coupling (x-otherX) (y-otherY) 0 0 0 (by omega) hc eqx eqy ⟨by omega, by omega⟩ ⟨by omega, by omega⟩
  have zeroX : x-otherX = 0 := by
    by_cases h : x-otherX = 0
    · exact h
    · by_cases hp : 0 < x-otherX
      · have pos := Int.mul_pos hm hp
        omega
      · have hn : 0 < -(x-otherX) := by omega
        have pos := Int.mul_pos hm hn
        omega
  have zeroY : y-otherY = 0 := by
    by_cases h : y-otherY = 0
    · exact h
    · by_cases hp : 0 < y-otherY
      · have pos := Int.mul_pos hm hp
        omega
      · have hn : 0 < -(y-otherY) := by omega
        have pos := Int.mul_pos hm hn
        omega
  constructor <;> omega

end Pollenomics.RidgeResidual
