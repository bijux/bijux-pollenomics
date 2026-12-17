import Lean

namespace Pollenomics.RadialOrder

structure Rings where
  first : Int
  second : Int
  third : Int
  fourth : Int
  deriving Lean.FromJson

def total (x : Rings) : Int := x.first + x.second + x.third + x.fourth

def difference (left right : Rings) : Rings :=
  ⟨left.first * total right - right.first * total left,
   left.second * total right - right.second * total left,
   left.third * total right - right.third * total left,
   left.fourth * total right - right.fourth * total left⟩

def Positive (x : Rings) : Prop :=
  0 < x.first ∧ 0 < x.second ∧ 0 < x.third ∧ 0 < x.fourth

def Ordered (left right : Rings) : Prop :=
  let d := difference left right
  0 ≤ d.first ∧ 0 ≤ d.first + d.second ∧
    0 ≤ d.first + d.second + d.third

instance (left right : Rings) : Decidable (Positive left ∧ Positive right ∧ Ordered left right) := by
  unfold Positive Ordered difference
  infer_instance

def check (left right : Rings) : Bool :=
  decide (Positive left ∧ Positive right ∧ Ordered left right)

theorem four_ring_order (d1 d2 d3 d4 w1 w2 w3 w4 : Int)
    (closed : d1+d2+d3+d4 = 0)
    (c1 : 0 ≤ d1) (c2 : 0 ≤ d1+d2) (c3 : 0 ≤ d1+d2+d3)
    (w12 : w2 ≤ w1) (w23 : w3 ≤ w2) (w34 : w4 ≤ w3) :
    0 ≤ d1*w1+d2*w2+d3*w3+d4*w4 := by
  have a := Int.mul_nonneg c1 (show 0 ≤ w1-w2 by omega)
  have b := Int.mul_nonneg c2 (show 0 ≤ w2-w3 by omega)
  have c := Int.mul_nonneg c3 (show 0 ≤ w3-w4 by omega)
  have z : d4 = -(d1+d2+d3) := by omega
  rw [z]
  simp only [Int.mul_sub, Int.add_mul, Int.neg_mul] at a b c ⊢
  omega

theorem check_sound (left right : Rings) (accepted : check left right = true) :
    Positive left ∧ Positive right ∧ Ordered left right ∧
    ∀ w1 w2 w3 w4 : Int, w2 ≤ w1 → w3 ≤ w2 → w4 ≤ w3 →
      let d := difference left right
      0 ≤ d.first*w1 + d.second*w2 + d.third*w3 + d.fourth*w4 := by
  have cert : Positive left ∧ Positive right ∧ Ordered left right := of_decide_eq_true accepted
  refine ⟨cert.1, cert.2.1, cert.2.2, ?_⟩
  intro w1 w2 w3 w4 h12 h23 h34
  have closed : (difference left right).first + (difference left right).second +
      (difference left right).third + (difference left right).fourth = 0 := by
    simp only [difference, total, Int.mul_add, Int.mul_comm]
    omega
  exact four_ring_order _ _ _ _ w1 w2 w3 w4 closed cert.2.2.1 cert.2.2.2.1 cert.2.2.2.2 h12 h23 h34
structure Pair where
  left : Rings
  right : Rings
  deriving Lean.FromJson

def batchCheck (pairs : List Pair) : Bool :=
  !pairs.isEmpty && pairs.length ≤ 128 && pairs.all (fun p => check p.left p.right)

theorem batch_sound (pairs : List Pair) (accepted : batchCheck pairs = true) :
    ∀ p ∈ pairs, Positive p.left ∧ Positive p.right ∧ Ordered p.left p.right ∧
      ∀ w1 w2 w3 w4 : Int, w2 ≤ w1 → w3 ≤ w2 → w4 ≤ w3 →
        let d := difference p.left p.right
        0 ≤ d.first*w1 + d.second*w2 + d.third*w3 + d.fourth*w4 := by
  intro p member
  simp only [batchCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have checks := accepted.2
  exact check_sound p.left p.right ((List.all_eq_true.mp checks) p member)

end Pollenomics.RadialOrder
