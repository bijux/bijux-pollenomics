import Lean

/- Fixed positive responses give an inverse share whose tangent remainder has
   the sign of their difference. Integer common denominators represent all
   fractions exactly. The Bernoulli sum is unnormalized by t^n. -/
namespace Pollenomics.TwoTaxonCountBias

set_option maxRecDepth 4096
set_option maxHeartbeats 2000000

-- Values are inverse shares scaled by common positive Q.
theorem pointwise_remainder (a b n t k s q uk up : Int)
    (hyk : uk * (a*(n-k)+b*k) = q*b*k)
    (hyp : up * (a*(t-s)+b*s) = q*b*s) :
    ((uk-up)*n*(a*(t-s)+b*s)*(a*(t-s)+b*s)
      - q*a*b*t*(k*t-s*n)) * (a*(n-k)+b*k) =
    q*a*b*(a-b)*(k*t-s*n)*(k*t-s*n) := by
  have h1 := congrArg (fun z : Int => z*n*(a*(t-s)+b*s)*(a*(t-s)+b*s)) hyk
  have h2 := congrArg (fun z : Int => z*n*(a*(t-s)+b*s)*(a*(n-k)+b*k)) hyp
  simp only [Int.mul_add, Int.mul_sub, Int.mul_comm, Int.mul_left_comm] at h1 h2 ⊢
  omega


theorem square_nonnegative (x : Int) : 0 ≤ x*x := by
  by_cases h : 0 ≤ x
  · exact Int.mul_nonneg h h
  · have hx : 0 ≤ -x := by omega
    have hh := Int.mul_nonneg hx hx
    simpa only [Int.neg_mul_neg] using hh

theorem pointwise_convex (a b n t k s q uk up : Int)
    (ha : 0 < a) (hb : 0 < b) (hab : b ≤ a) (hq : 0 < q)
    (hd : 0 < a*(n-k)+b*k)
    (hyk : uk * (a*(n-k)+b*k) = q*b*k)
    (hyp : up * (a*(t-s)+b*s) = q*b*s) :
    0 ≤ (uk-up)*n*(a*(t-s)+b*s)*(a*(t-s)+b*s) - q*a*b*t*(k*t-s*n) := by
  have hprod := Int.mul_nonneg
    (Int.mul_nonneg (Int.mul_nonneg (Int.le_of_lt hq) (Int.le_of_lt ha)) (Int.le_of_lt hb))
    (Int.mul_nonneg (by omega : 0 ≤ a-b) (square_nonnegative (k*t-s*n)))
  have heq : q*a*b*(a-b)*(k*t-s*n)*(k*t-s*n) = q*a*b*((a-b)*((k*t-s*n)*(k*t-s*n))) := by
    simp only [Int.mul_assoc]
  have h := pointwise_remainder a b n t k s q uk up hyk hyp
  rw [heq] at h
  apply Int.nonneg_of_mul_nonneg_left _ hd
  rw [h]
  exact hprod

def bernoulliSum : Nat → Int → Int → Nat → (Nat → Int) → Int
  | 0, _, _, k, f => f k
  | n+1, s, t, k, f => (t-s)*bernoulliSum n s t k f + s*bernoulliSum n s t (k+1) f

theorem bernoulli_sum_sub (n : Nat) (s t : Int) (k : Nat) (f g : Nat → Int) :
    bernoulliSum n s t k (fun x => f x - g x) = bernoulliSum n s t k f - bernoulliSum n s t k g := by
  induction n generalizing k with
  | zero => rfl
  | succ n ih =>
    simp only [bernoulliSum, ih, Int.mul_sub]
    omega

theorem bernoulli_sum_scale (n : Nat) (s t : Int) (k : Nat) (c : Int) (f : Nat → Int) :
    bernoulliSum n s t k (fun x => c*f x) = c*bernoulliSum n s t k f := by
  induction n generalizing k with
  | zero => rfl
  | succ n ih =>
    simp only [bernoulliSum, ih, Int.mul_add, Int.mul_left_comm]

theorem bernoulli_sum_const (n : Nat) (s t : Int) (k : Nat) (c : Int) :
    bernoulliSum n s t k (fun _ => c) = c*t^n := by
  induction n generalizing k with
  | zero => simp [bernoulliSum]
  | succ n ih =>
    simp only [bernoulliSum, ih, Int.pow_succ, Int.sub_mul]
    simp only [Int.mul_comm, Int.mul_left_comm]
    omega

theorem bernoulli_sum_nonneg (n : Nat) (s t : Int) (k : Nat) (f : Nat → Int)
    (hs : 0 ≤ s) (hst : s ≤ t)
    (hf : ∀ j, k ≤ j → j ≤ k+n → 0 ≤ f j) : 0 ≤ bernoulliSum n s t k f := by
  induction n generalizing k with
  | zero => exact hf k (by omega) (by omega)
  | succ n ih =>
    have h0 := ih k (fun j hj hj' => hf j (by omega) (by omega))
    have h1 := ih (k+1) (fun j hj hj' => hf j (by omega) (by omega))
    exact Int.add_nonneg (Int.mul_nonneg (by omega) h0) (Int.mul_nonneg hs h1)


theorem bernoulli_sum_count (n : Nat) (s t : Int) (k : Nat) :
    t*bernoulliSum n s t k (fun j => (j : Int)) = ((k : Int)*t+(n : Int)*s)*t^n := by
  induction n generalizing k with
  | zero => simp [bernoulliSum, Int.mul_comm]
  | succ n ih =>
    have h0 := congrArg (fun z : Int => (t-s)*z) (ih k)
    have h1 := congrArg (fun z : Int => s*z) (ih (k+1))
    simp only [bernoulliSum, Int.natCast_add, Int.pow_succ]
    simp only [Int.natCast_add] at h0 h1
    simp only [Int.mul_add, Int.mul_sub, Int.sub_mul] at h0 h1 ⊢
    simp only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] at h0 h1 ⊢
    simp only [Int.mul_add] at h0 h1 ⊢
    simp only [Int.mul_left_comm] at h0 h1 ⊢
    omega

theorem count_denominator_positive (a b n k : Int)
    (ha : 0 < a) (hb : 0 < b) (hn : 0 < n) (hk0 : 0 ≤ k) (hkn : k ≤ n) :
    0 < a*(n-k)+b*k := by
  have h0 : 0 ≤ a*(n-k) := Int.mul_nonneg (by omega) (by omega)
  have h1 : 0 ≤ b*k := Int.mul_nonneg (by omega) hk0
  by_cases hk : k = 0
  · subst k
    simpa using Int.mul_pos ha hn
  · have hkp : 0 < k := by omega
    have h := Int.mul_pos hb hkp
    omega

-- A common denominator Q represents the inverse at every possible outcome,
-- and up represents the inverse at p = s/t on the same scale.
theorem binomial_bias_nonnegative (n : Nat) (s t a b q up : Int) (u : Nat → Int)
    (hn : 0 < n) (hs : 0 ≤ s) (hst : s ≤ t) (ht : 0 < t)
    (ha : 0 < a) (hb : 0 < b) (hab : b ≤ a) (hq : 0 < q)
    (hyk : ∀ k, k ≤ n → u k * (a*((n : Int)-(k : Int))+b*(k : Int)) = q*b*(k : Int))
    (hyp : up*(a*(t-s)+b*s) = q*b*s) :
    up*t^n ≤ bernoulliSum n s t 0 u := by
  let d := a*(t-s)+b*s
  let c := (n : Int)*d*d
  let v := q*a*b*t
  have hnint : 0 < (n : Int) := by omega
  have hd : 0 < d := count_denominator_positive a b t s ha hb ht hs hst
  have hc : 0 < c := Int.mul_pos (Int.mul_pos hnint hd) hd
  have tangent : ∀ k, 0 ≤ k → k ≤ 0+n →
      0 ≤ c*(u k-up)-v*((k : Int)*t-s*(n : Int)) := by
    intro k _ hk
    have hki : 0 ≤ (k : Int) := by omega
    have hkn : (k : Int) ≤ (n : Int) := by omega
    have hden := count_denominator_positive a b (n : Int) (k : Int) ha hb hnint hki hkn
    have h := pointwise_convex a b (n : Int) t (k : Int) s q (u k) up ha hb hab hq hden (hyk k (by omega)) hyp
    dsimp [c, d, v]
    simp only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] at h ⊢
    exact h
  have h := bernoulli_sum_nonneg n s t 0 (fun k => c*(u k-up)-v*((k : Int)*t-s*(n : Int))) hs hst tangent
  have heq : (fun k : Nat => c*(u k-up)-v*((k : Int)*t-s*(n : Int))) =
      (fun k : Nat => c*(u k-up)-v*(t*(k : Int)-s*(n : Int))) := by
    funext k
    rw [Int.mul_comm (k : Int) t]
  rw [heq, bernoulli_sum_sub, bernoulli_sum_scale, bernoulli_sum_sub,
    bernoulli_sum_const, bernoulli_sum_scale, bernoulli_sum_sub,
    bernoulli_sum_scale, bernoulli_sum_const] at h
  have hm : t*bernoulliSum n s t 0 (fun j => (j : Int)) = (n : Int)*s*t^n := by
    simpa using bernoulli_sum_count n s t 0
  rw [hm] at h
  have hzero : (n : Int)*s*t^n-s*(n : Int)*t^n = 0 := by
    simp only [Int.mul_comm, Int.mul_left_comm, Int.sub_self]
  rw [hzero] at h
  simp only [Int.mul_zero, Int.sub_zero] at h
  have hr := Int.nonneg_of_mul_nonneg_right h hc
  omega

theorem pointwise_concave (a b n t k s q uk up : Int)
    (ha : 0 < a) (hb : 0 < b) (hab : a ≤ b) (hq : 0 < q)
    (hd : 0 < a*(n-k)+b*k)
    (hyk : uk * (a*(n-k)+b*k) = q*b*k)
    (hyp : up * (a*(t-s)+b*s) = q*b*s) :
    0 ≤ -((uk-up)*n*(a*(t-s)+b*s)*(a*(t-s)+b*s) - q*a*b*t*(k*t-s*n)) := by
  have hprod := Int.mul_nonneg
    (Int.mul_nonneg (Int.mul_nonneg (Int.le_of_lt hq) (Int.le_of_lt ha)) (Int.le_of_lt hb))
    (Int.mul_nonneg (by omega : 0 ≤ b-a) (square_nonnegative (k*t-s*n)))
  have h := pointwise_remainder a b n t k s q uk up hyk hyp
  have heq : -(((uk-up)*n*(a*(t-s)+b*s)*(a*(t-s)+b*s) - q*a*b*t*(k*t-s*n)) * (a*(n-k)+b*k)) =
      q*a*b*((b-a)*((k*t-s*n)*(k*t-s*n))) := by
    rw [h]
    simp only [Int.mul_sub, Int.neg_sub, Int.mul_comm, Int.mul_left_comm]
    omega
  apply Int.nonneg_of_mul_nonneg_left _ hd
  rw [Int.neg_mul, heq]
  exact hprod

theorem bernoulli_sum_neg (n : Nat) (s t : Int) (k : Nat) (f : Nat → Int) :
    bernoulliSum n s t k (fun x => -f x) = -bernoulliSum n s t k f := by
  have heq : (fun x : Nat => -f x) = (fun x : Nat => 0-f x) := by funext x; omega
  rw [heq, bernoulli_sum_sub, bernoulli_sum_const]
  simp

theorem binomial_bias_nonpositive (n : Nat) (s t a b q up : Int) (u : Nat → Int)
    (hn : 0 < n) (hs : 0 ≤ s) (hst : s ≤ t) (ht : 0 < t)
    (ha : 0 < a) (hb : 0 < b) (hab : a ≤ b) (hq : 0 < q)
    (hyk : ∀ k, k ≤ n → u k * (a*((n : Int)-(k : Int))+b*(k : Int)) = q*b*(k : Int))
    (hyp : up*(a*(t-s)+b*s) = q*b*s) :
    bernoulliSum n s t 0 u ≤ up*t^n := by
  let d := a*(t-s)+b*s
  let c := (n : Int)*d*d
  let v := q*a*b*t
  have hnint : 0 < (n : Int) := by omega
  have hd : 0 < d := count_denominator_positive a b t s ha hb ht hs hst
  have hc : 0 < c := Int.mul_pos (Int.mul_pos hnint hd) hd
  have tangent : ∀ k, 0 ≤ k → k ≤ 0+n →
      0 ≤ -(c*(u k-up)-v*((k : Int)*t-s*(n : Int))) := by
    intro k _ hk
    have hki : 0 ≤ (k : Int) := by omega
    have hkn : (k : Int) ≤ (n : Int) := by omega
    have hden := count_denominator_positive a b (n : Int) (k : Int) ha hb hnint hki hkn
    have h := pointwise_concave a b (n : Int) t (k : Int) s q (u k) up ha hb hab hq hden (hyk k (by omega)) hyp
    dsimp [c, d, v]
    simp only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] at h ⊢
    exact h
  have h := bernoulli_sum_nonneg n s t 0 (fun k => -(c*(u k-up)-v*((k : Int)*t-s*(n : Int)))) hs hst tangent
  have heq : (fun k : Nat => -(c*(u k-up)-v*((k : Int)*t-s*(n : Int)))) =
      (fun k : Nat => -(c*(u k-up)-v*(t*(k : Int)-s*(n : Int)))) := by
    funext k
    rw [Int.mul_comm (k : Int) t]
  rw [heq, bernoulli_sum_neg, bernoulli_sum_sub, bernoulli_sum_scale,
    bernoulli_sum_sub, bernoulli_sum_const, bernoulli_sum_scale,
    bernoulli_sum_sub, bernoulli_sum_scale, bernoulli_sum_const] at h
  have hm : t*bernoulliSum n s t 0 (fun j => (j : Int)) = (n : Int)*s*t^n := by
    simpa using bernoulli_sum_count n s t 0
  rw [hm] at h
  have hzero : (n : Int)*s*t^n-s*(n : Int)*t^n = 0 := by
    simp only [Int.mul_comm, Int.mul_left_comm, Int.sub_self]
  rw [hzero] at h
  simp only [Int.mul_zero, Int.sub_zero] at h
  have hh : 0 ≤ c*(up*t^n - bernoulliSum n s t 0 u) := by
    simp only [Int.mul_sub] at h ⊢
    omega
  have hr := Int.nonneg_of_mul_nonneg_right hh hc
  omega

end Pollenomics.TwoTaxonCountBias
