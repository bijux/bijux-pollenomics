import Lean

namespace Pollenomics.AnchorShare

/-- Ordered nonnegative numerator and complementary mass order their shares. -/
theorem fraction_order (x y X Y : Int)
    (hx : 0 ≤ x) (hy : 0 ≤ y)
    (xOrder : x ≤ X) (yOrder : Y ≤ y) :
    x * (X + Y) ≤ X * (x + y) := by
  have first : x * Y ≤ x * y := Int.mul_le_mul_of_nonneg_left yOrder hx
  have second : x * y ≤ X * y := Int.mul_le_mul_of_nonneg_right xOrder hy
  have bound : x * Y ≤ X * y := Int.le_trans first second
  simp only [Int.mul_add]
  have reorder : x * X = X * x := Int.mul_comm x X
  omega

/-- The lower-share corner is a feasible witness and dominates each feasible pair. -/
theorem lower_corner (a b c d k K x y : Int)
    (aNonnegative : 0 ≤ a) (cNonnegative : 0 ≤ c)
    (aOrder : a ≤ b) (cOrder : c ≤ d) (kPositive : 0 < k) (kOrder : k ≤ K)
    (intersectionLow : a + c ≤ K) (intersectionHigh : k ≤ b + d)
    (xa : a ≤ x) (yd : y ≤ d)
    (sumLow : k ≤ x+y) (sumHigh : x+y ≤ K) :
    let u := max a (k-d)
    let v := min d (K-u)
    a ≤ u ∧ u ≤ b ∧ c ≤ v ∧ v ≤ d ∧ k ≤ u+v ∧ u+v ≤ K ∧ 0 < u+v ∧
      u * (x+y) ≤ x * (u+v) := by
  dsimp
  have lo : a ≤ max a (k-d) := Int.le_max_left _ _
  have hi : max a (k-d) ≤ b := by omega
  have ylo : c ≤ min d (K-max a (k-d)) := by omega
  have yhi : min d (K-max a (k-d)) ≤ d := Int.min_le_left _ _
  have sumlo : k ≤ max a (k-d) + min d (K-max a (k-d)) := by omega
  have sumhi : max a (k-d) + min d (K-max a (k-d)) ≤ K := by omega
  have xorder : max a (k-d) ≤ x := by omega
  have yorder : y ≤ min d (K-max a (k-d)) := by omega
  refine ⟨lo, hi, ylo, yhi, sumlo, sumhi, (by omega), ?_⟩
  exact fraction_order _ _ _ _ (by omega) (by omega) xorder yorder

/-- The upper-share corner is a feasible witness and dominates each feasible pair. -/
theorem upper_corner (a b c d k K x y : Int)
    (aNonnegative : 0 ≤ a) (cNonnegative : 0 ≤ c)
    (aOrder : a ≤ b) (cOrder : c ≤ d) (kPositive : 0 < k) (kOrder : k ≤ K)
    (intersectionLow : a + c ≤ K) (intersectionHigh : k ≤ b + d)
    (xa : a ≤ x) (xb : x ≤ b) (yc : c ≤ y)
    (sumLow : k ≤ x+y) (sumHigh : x+y ≤ K) :
    let u := min b (K-c)
    let v := max c (k-u)
    a ≤ u ∧ u ≤ b ∧ c ≤ v ∧ v ≤ d ∧ k ≤ u+v ∧ u+v ≤ K ∧ 0 < u+v ∧
      x * (u+v) ≤ u * (x+y) := by
  dsimp
  have lo : a ≤ min b (K-c) := by omega
  have hi : min b (K-c) ≤ b := Int.min_le_left _ _
  have ylo : c ≤ max c (k-min b (K-c)) := Int.le_max_left _ _
  have yhi : max c (k-min b (K-c)) ≤ d := by omega
  have sumlo : k ≤ min b (K-c) + max c (k-min b (K-c)) := by omega
  have sumhi : min b (K-c) + max c (k-min b (K-c)) ≤ K := by omega
  have xorder : x ≤ min b (K-c) := by omega
  have yorder : max c (k-min b (K-c)) ≤ y := by omega
  refine ⟨lo, hi, ylo, yhi, sumlo, sumhi, (by omega), ?_⟩
  exact fraction_order _ _ _ _ (by omega) (by omega) xorder yorder

structure Claim where
  firstLower : Int
  firstUpper : Int
  secondLower : Int
  secondUpper : Int
  totalLower : Int
  totalUpper : Int
  lowFirst : Int
  lowSecond : Int
  highFirst : Int
  highSecond : Int
  deriving Lean.FromJson

def valid (r : Claim) : Prop :=
  0 ≤ r.firstLower ∧ 0 ≤ r.secondLower ∧
  r.firstLower ≤ r.firstUpper ∧ r.secondLower ≤ r.secondUpper ∧
  0 < r.totalLower ∧ r.totalLower ≤ r.totalUpper ∧
  r.firstLower + r.secondLower ≤ r.totalUpper ∧
  r.totalLower ≤ r.firstUpper + r.secondUpper ∧
  r.lowFirst = max r.firstLower (r.totalLower-r.secondUpper) ∧
  r.lowSecond = min r.secondUpper (r.totalUpper-r.lowFirst) ∧
  r.highFirst = min r.firstUpper (r.totalUpper-r.secondLower) ∧
  r.highSecond = max r.secondLower (r.totalLower-r.highFirst)

instance (r : Claim) : Decidable (valid r) := by
  unfold valid
  infer_instance

def check (r : Claim) : Bool := decide (valid r)

theorem check_sound (r : Claim) (accepted : check r = true) (x y : Int)
    (xa : r.firstLower ≤ x) (xb : x ≤ r.firstUpper)
    (yc : r.secondLower ≤ y) (yd : y ≤ r.secondUpper)
    (sumLow : r.totalLower ≤ x+y) (sumHigh : x+y ≤ r.totalUpper) :
    r.firstLower ≤ r.lowFirst ∧ r.lowFirst ≤ r.firstUpper ∧
    r.secondLower ≤ r.lowSecond ∧ r.lowSecond ≤ r.secondUpper ∧
    r.totalLower ≤ r.lowFirst+r.lowSecond ∧ r.lowFirst+r.lowSecond ≤ r.totalUpper ∧
    0 < r.lowFirst+r.lowSecond ∧
    r.lowFirst*(x+y) ≤ x*(r.lowFirst+r.lowSecond) ∧
    r.firstLower ≤ r.highFirst ∧ r.highFirst ≤ r.firstUpper ∧
    r.secondLower ≤ r.highSecond ∧ r.highSecond ≤ r.secondUpper ∧
    r.totalLower ≤ r.highFirst+r.highSecond ∧ r.highFirst+r.highSecond ≤ r.totalUpper ∧
    0 < r.highFirst+r.highSecond ∧
    x*(r.highFirst+r.highSecond) ≤ r.highFirst*(x+y) := by
  have h : valid r := of_decide_eq_true accepted
  rcases h with ⟨a, c, ab, cd, kp, kk, lower, upper, lf, ls, hf, hs⟩
  have low := lower_corner r.firstLower r.firstUpper r.secondLower r.secondUpper
    r.totalLower r.totalUpper x y a c ab cd kp kk lower upper xa yd sumLow sumHigh
  have high := upper_corner r.firstLower r.firstUpper r.secondLower r.secondUpper
    r.totalLower r.totalUpper x y a c ab cd kp kk lower upper xa xb yc sumLow sumHigh
  rw [lf] at ls
  rw [hf] at hs
  simp only [lf, ls, hf, hs]
  exact ⟨low.1, low.2.1, low.2.2.1, low.2.2.2.1, low.2.2.2.2.1,
    low.2.2.2.2.2.1, low.2.2.2.2.2.2.1, low.2.2.2.2.2.2.2,
    high.1, high.2.1, high.2.2.1, high.2.2.2.1, high.2.2.2.2.1,
    high.2.2.2.2.2.1, high.2.2.2.2.2.2.1, high.2.2.2.2.2.2.2⟩

end Pollenomics.AnchorShare
