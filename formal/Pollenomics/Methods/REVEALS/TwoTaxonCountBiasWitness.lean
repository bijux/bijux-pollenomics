import Pollenomics.Methods.REVEALS.TwoTaxonCountBias
/- A finite product of the positive outcome denominators and the plug-in
   denominator constructs an exact common scale. -/
namespace Pollenomics.TwoTaxonCountBiasWitness
open Pollenomics.TwoTaxonCountBias

def product (f : Nat → Int) : Nat → Int
  | 0 => f 0
  | n+1 => product f n * f (n+1)

def productExcept (f : Nat → Int) (k : Nat) : Nat → Int
  | 0 => if k=0 then 1 else f 0
  | n+1 => productExcept f k n * (if k=n+1 then 1 else f (n+1))

theorem except_above (f : Nat → Int) (k n : Nat) (h : n < k) :
    productExcept f k n = product f n := by
  induction n with
  | zero => simp [productExcept, product, show k ≠ 0 by omega]
  | succ n ih =>
    have hk : k ≠ n+1 := by omega
    simp [productExcept, product, hk, ih (by omega)]

theorem product_decompose (f : Nat → Int) (k n : Nat) (h : k ≤ n) :
    product f n = f k * productExcept f k n := by
  induction n with
  | zero =>
    have : k = 0 := by omega
    subst k
    simp [product, productExcept]
  | succ n ih =>
    by_cases heq : k = n+1
    · subst k
      simp only [product, productExcept]
      rw [except_above f (n+1) n (by omega)]
      simp [Int.mul_comm]
    · have hk : k ≤ n := by omega
      simp only [product, productExcept, if_neg heq]
      rw [ih hk]
      simp only [Int.mul_assoc]

theorem product_positive (f : Nat → Int) (n : Nat)
    (h : ∀ k, k ≤ n → 0 < f k) : 0 < product f n := by
  induction n with
  | zero => exact h 0 (by omega)
  | succ n ih =>
    have hp := ih (fun k hk => h k (by omega))
    exact Int.mul_pos hp (h (n+1) (by omega))


theorem finite_inverse_witness (n : Nat) (s t a b : Int)
    (hn : 0 < n) (hs : 0 ≤ s) (hst : s ≤ t) (ht : 0 < t)
    (ha : 0 < a) (hb : 0 < b) :
    ∃ (q up : Int) (u : Nat → Int),
      0 < q ∧
      (∀ k, k ≤ n → u k * (a*((n : Int)-(k : Int))+b*(k : Int)) = q*b*(k : Int)) ∧
      up*(a*(t-s)+b*s) = q*b*s := by
  let d : Nat → Int := fun k => a*((n : Int)-(k : Int))+b*(k : Int)
  let dp := a*(t-s)+b*s
  have hnint : 0 < (n : Int) := by omega
  have hd : ∀ k, k ≤ n → 0 < d k := by
    intro k hk
    have hk0 : 0 ≤ (k : Int) := by omega
    have hkn : (k : Int) ≤ (n : Int) := by omega
    exact count_denominator_positive a b (n : Int) (k : Int) ha hb hnint hk0 hkn
  have hdp : 0 < dp := count_denominator_positive a b t s ha hb ht hs hst
  let p := product d n
  have hp : 0 < p := product_positive d n hd
  let q := dp*p
  let up := b*s*p
  let u : Nat → Int := fun k => b*(k : Int)*dp*productExcept d k n
  refine ⟨q, up, u, Int.mul_pos hdp hp, ?_, ?_⟩
  · intro k hk
    have hdprod := product_decompose d k n hk
    dsimp [u, q, p]
    change b*(k : Int)*dp*productExcept d k n*d k = dp*product d n*b*(k : Int)
    rw [hdprod]
    simp only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm]
  · dsimp [up, q, p, dp]
    simp only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm]


theorem binomial_bias_nonnegative_exists (n : Nat) (s t a b : Int)
    (hn : 0 < n) (hs : 0 ≤ s) (hst : s ≤ t) (ht : 0 < t)
    (ha : 0 < a) (hb : 0 < b) (hab : b ≤ a) :
    ∃ (q up : Int) (u : Nat → Int),
      0 < q ∧
      (∀ k, k ≤ n → u k * (a*((n : Int)-(k : Int))+b*(k : Int)) = q*b*(k : Int)) ∧
      up*(a*(t-s)+b*s) = q*b*s ∧ up*t^n ≤ bernoulliSum n s t 0 u := by
  obtain ⟨q,up,u,hq,hyk,hyp⟩ := finite_inverse_witness n s t a b hn hs hst ht ha hb
  exact ⟨q,up,u,hq,hyk,hyp,binomial_bias_nonnegative n s t a b q up u hn hs hst ht ha hb hab hq hyk hyp⟩

theorem binomial_bias_nonpositive_exists (n : Nat) (s t a b : Int)
    (hn : 0 < n) (hs : 0 ≤ s) (hst : s ≤ t) (ht : 0 < t)
    (ha : 0 < a) (hb : 0 < b) (hab : a ≤ b) :
    ∃ (q up : Int) (u : Nat → Int),
      0 < q ∧
      (∀ k, k ≤ n → u k * (a*((n : Int)-(k : Int))+b*(k : Int)) = q*b*(k : Int)) ∧
      up*(a*(t-s)+b*s) = q*b*s ∧ bernoulliSum n s t 0 u ≤ up*t^n := by
  obtain ⟨q,up,u,hq,hyk,hyp⟩ := finite_inverse_witness n s t a b hn hs hst ht ha hb
  exact ⟨q,up,u,hq,hyk,hyp,binomial_bias_nonpositive n s t a b q up u hn hs hst ht ha hb hab hq hyk hyp⟩

end Pollenomics.TwoTaxonCountBiasWitness
