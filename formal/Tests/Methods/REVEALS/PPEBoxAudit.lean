import Pollenomics.Methods.REVEALS.PPEBox

open Pollenomics

-- The denominator for each interior coordinate is independently chosen:
-- the actual PPE is pᵢ/(scale*dᵢ), and each box endpoint is loᵢ/scale or hiᵢ/scale.
example (r : PPEBoxRequest) (accepted : ppeBoxCheck r = true)
    (p0 p1 p2 d0 d1 d2 : Nat) (hd0 : 0 < d0) (hd1 : 0 < d1) (hd2 : 0 < d2)
    (h0 : r.lo0*d0 ≤ p0 ∧ p0 ≤ r.hi0*d0)
    (h1 : r.lo1*d1 ≤ p1 ∧ p1 ≤ r.hi1*d1)
    (h2 : r.lo2*d2 ≤ p2 ∧ p2 ≤ r.hi2*d2) :
    let value := r.a*d0*p1*p2
    let total := value + r.b*d1*p0*p2 + r.c*d2*p0*p1
    0 < r.scale ∧ 0 < r.minimum.den ∧ 0 < r.maximum.den ∧
    (0 < r.lower_0.den ∧ r.lower_0.num*r.scale = r.lo0*r.lower_0.den) ∧
    (0 < r.lower_1.den ∧ r.lower_1.num*r.scale = r.lo1*r.lower_1.den) ∧
    (0 < r.lower_2.den ∧ r.lower_2.num*r.scale = r.lo2*r.lower_2.den) ∧
    (0 < r.upper_0.den ∧ r.upper_0.num*r.scale = r.hi0*r.upper_0.den) ∧
    (0 < r.upper_1.den ∧ r.upper_1.num*r.scale = r.hi1*r.upper_1.den) ∧
    (0 < r.upper_2.den ∧ r.upper_2.num*r.scale = r.hi2*r.upper_2.den) ∧
    (0 < r.left.dep_num ∧ 0 < r.left.dep_den ∧
     0 < r.middle.dep_num ∧ 0 < r.middle.dep_den ∧
     r.a*r.middle.count*r.middle.dep_den*r.left.dep_num =
       r.b*r.left.count*r.left.dep_den*r.middle.dep_num) ∧
    (0 < r.left.dep_num ∧ 0 < r.left.dep_den ∧
     0 < r.right.dep_num ∧ 0 < r.right.dep_den ∧
     r.a*r.right.count*r.right.dep_den*r.left.dep_num =
       r.c*r.left.count*r.left.dep_den*r.right.dep_num) ∧
    r.minimum.num * (r.a*r.lo1*r.lo2 + r.b*r.hi0*r.lo2 + r.c*r.hi0*r.lo1) =
      100 * (r.a*r.lo1*r.lo2) * r.minimum.den ∧
    r.maximum.num * (r.a*r.hi1*r.hi2 + r.b*r.lo0*r.hi2 + r.c*r.lo0*r.hi1) =
      100 * (r.a*r.hi1*r.hi2) * r.maximum.den ∧ 0 < total ∧
    r.minimum.num*total ≤ 100*value*r.minimum.den ∧
      100*value*r.maximum.den ≤ r.maximum.num*total := by
  exact ppeBoxCheck_sound r accepted p0 p1 p2 d0 d1 d2 hd0 hd1 hd2 h0 h1 h2

def validBox : PPEBoxRequest := ⟨9, 2, 1, 1, 1, 1, 1, 2, 2, 2,
  ⟨1, 1⟩, ⟨1, 1⟩, ⟨1, 1⟩, ⟨2, 1⟩, ⟨2, 1⟩, ⟨2, 1⟩,
  ⟨9, 1, 1⟩, ⟨2, 1, 1⟩, ⟨1, 1, 1⟩, ⟨60, 1⟩, ⟨600, 7⟩⟩
example : ppeBoxCheck validBox = true := by decide
example : ppeBoxCheck { validBox with minimum := ⟨61, 1⟩ } = false := by decide
example : ppeBoxCheck { validBox with hi0 := 0 } = false := by decide
example : ppeBoxCheck { validBox with scale := 0 } = false := by decide
example : ppeBoxCheck { validBox with b := 3 } = false := by decide
#print axioms Pollenomics.ppeBoxCheck_sound
