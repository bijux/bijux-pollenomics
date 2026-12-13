import Std
namespace Pollenomics.FiniteMoment

/-- Integer centred residuals in common units. Repetition models rational atom mass. -/
def tail (d : Int) : List Int → Int
  | [] => 0
  | x :: xs => (if d ≤ x then 1 else 0) + tail d xs

def squares : List Int → Int
  | [] => 0
  | x :: xs => x*x + squares xs

private theorem sq (x : Int) : 0 ≤ x*x := by
  rcases Int.le_total 0 x with hx|hx
  · exact Int.mul_nonneg hx hx
  · exact Int.mul_nonneg_of_nonpos_of_nonpos hx hx

private theorem expansion (x d v : Int) :
    (d*x+v)*(d*x+v)=d*d*(x*x)+(d*v+d*v)*x+v*v := by
  rw [Int.add_mul, Int.mul_add, Int.mul_add, Int.add_mul]
  have f : d*x*(d*x)=d*d*(x*x) := by ac_rfl
  have g : d*x*v=d*v*x := by ac_rfl
  have h : v*(d*x)=d*v*x := by ac_rfl
  rw [f,g,h]
  omega

theorem finite_tail (xs : List Int) (d v : Int) (hd : 0 < d) (hv : 0 ≤ v) :
    tail d xs * ((d*d+v)*(d*d+v)) ≤
      d*d*squares xs + (d*v+d*v)*xs.sum + v*v*xs.length := by
  induction xs with
  | nil => simp [tail,squares]
  | cons x xs ih =>
    have h : (if d ≤ x then 1 else 0) * ((d*d+v)*(d*d+v)) ≤
        d*d*(x*x)+(d*v+d*v)*x+v*v := by
      rw [← expansion]
      split
      · rename_i dx
        rw [Int.one_mul]
        have h1 := Int.mul_nonneg (Int.le_of_lt hd) (Int.le_of_lt hd)
        have h2 := Int.mul_le_mul_of_nonneg_left dx (Int.le_of_lt hd)
        have t : d*d+v ≤ d*x+v := by omega
        exact Int.le_trans (Int.mul_le_mul_of_nonneg_right t (by omega)) (Int.mul_le_mul_of_nonneg_left t (by omega))
      · rw [Int.zero_mul]
        exact sq _
    simp only [tail,squares,List.sum_cons,List.length_cons,Int.natCast_add,Int.natCast_one,
      Int.add_mul,Int.mul_add,Int.mul_one] at ih h ⊢
    omega

theorem centered (xs : List Int) (d v : Int) (hd : 0 < d) (hv : 0 ≤ v)
    (h : xs.sum = 0) (hs : squares xs ≤ v*xs.length) :
    tail d xs * (d*d+v) ≤ v*xs.length := by
  have hp := Int.mul_pos hd hd
  have hpv : 0 < d*d+v := by omega
  have h0 := finite_tail xs d v hd hv
  rw [h,Int.mul_zero,Int.add_zero] at h0
  have h1 := Int.mul_le_mul_of_nonneg_left hs (Int.le_of_lt hp)
  have hx : (v*xs.length)*(d*d+v)=d*d*(v*xs.length)+v*v*xs.length := by
    rw [Int.mul_add,Int.mul_comm _ (d*d)]
    have z : v*xs.length*v=v*v*xs.length := by ac_rfl
    rw [z]
  rw [← Int.mul_assoc] at h0
  apply Int.le_of_not_gt
  intro hbad
  have h2 := Int.mul_lt_mul_of_pos_right hbad hpv
  rw [hx] at h2
  omega

/-- The repeated-atom tail is below 95% when the squared gap exceeds
nineteen times the variance bound. This is conditional on the centered finite
model, not a claim about the provider's source values. -/
theorem finite_below_95 (xs : List Int) (d v : Int) (hd : 0 < d) (hv : 0 ≤ v)
    (hn : 0 < (xs.length : Int)) (hm : xs.sum = 0)
    (hs : squares xs ≤ v * xs.length) (gap : v < 19 * (d*d)) :
    20 * tail d xs < 19 * xs.length := by
  have hq := centered xs d v hd hv hm hs
  have hp : 0 < d*d+v := by
    have h := Int.mul_pos hd hd
    omega
  have margin : 20*v < 19*(d*d+v) := by
    simp only [Int.mul_add]
    omega
  have h1 := Int.mul_le_mul_of_nonneg_left hq (by decide : (0 : Int) ≤ 20)
  have h2 := Int.mul_lt_mul_of_pos_right margin hn
  have h3 : (20 * tail d xs) * (d*d+v) < (19 * (xs.length : Int)) * (d*d+v) := by
    calc
      (20 * tail d xs) * (d*d+v) = 20 * (tail d xs * (d*d+v)) := by ac_rfl
      _ ≤ 20 * (v * xs.length) := h1
      _ = (20*v) * xs.length := by ac_rfl
      _ < (19*(d*d+v)) * xs.length := h2
      _ = (19 * (xs.length : Int)) * (d*d+v) := by ac_rfl
  exact Int.lt_of_mul_lt_mul_right h3 (Int.le_of_lt hp)

/-- Check the exact ratio and 95% decision; inputs share a squared unit. -/
def screenCheck (gapSq variance numerator denominator : Int) (flag : Bool) : Bool :=
  decide (0 ≤ gapSq ∧ 0 ≤ variance ∧ 0 ≤ numerator ∧ 0 < denominator ∧
    (if gapSq = 0 then numerator = denominator else
      numerator * (variance + gapSq) = variance * denominator) ∧
    flag = decide (variance < 19 * gapSq) ∧
    flag = decide (20 * numerator < 19 * denominator))

/-- The checked flag implies a strict finite-tail bound whenever the
represented gap and variance are the moments of the same centered atom law. -/
theorem checked_finite_below_95 (xs : List Int) (d v n den : Int)
    (hd : 0 < d) (hv : 0 ≤ v) (hn : 0 < (xs.length : Int))
    (hm : xs.sum = 0) (hs : squares xs ≤ v * xs.length)
    (checked : screenCheck (d*d) v n den true = true) :
    20 * tail d xs < 19 * xs.length := by
  unfold screenCheck at checked
  have constraints := of_decide_eq_true checked
  have flag : true = decide (v < 19*(d*d)) := constraints.2.2.2.2.2.1
  have gap : v < 19*(d*d) := of_decide_eq_true flag.symm
  exact finite_below_95 xs d v hd hv hn hm hs gap

end Pollenomics.FiniteMoment
