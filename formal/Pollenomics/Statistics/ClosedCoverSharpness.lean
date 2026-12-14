import Pollenomics.Statistics.ClosedCover

namespace Pollenomics.ClosedCover

/-- At the all-second-taxon corner the selected weight is the first share. -/
theorem lower_corner (d h g : Int) :
    d * numerator d 0 h g = h * (responseA d 0 0 h + responseB d 0 0 g) := by
  have identity := lower_identity d 0 0 h g
  apply Int.sub_eq_zero.mp
  simpa [responseA] using identity

/-- At the all-first-taxon corner the selected weight is the second share. -/
theorem upper_corner (d h g : Int) :
    d * numerator d d h g = g * (responseA d d d h + responseB d d d g) := by
  have identity := upper_identity d d d h g
  have result : g * (responseA d d d h + responseB d d d g) = d * numerator d d h g := by
    apply Int.sub_eq_zero.mp
    simpa [responseB] using identity
  exact result.symm

/-- A nonzero first-taxon cover makes the lower bound strict. -/
theorem strict_lower (d x y h g : Int)
    (x0 : 0 ≤ x) (y0 : 0 ≤ y) (h0 : 0 < h) (hd : h < d) (hg : h < g)
    (nonzero : 0 < x ∨ 0 < y) :
    h * (responseA d x y h + responseB d x y g) < d * numerator d y h g := by
  have apos : 0 < responseA d x y h := by
    rcases nonzero with hx | hy
    · have first := Int.mul_pos h0 hx
      have second := Int.mul_nonneg (show 0 ≤ d-h by omega) y0
      unfold responseA
      omega
    · have first := Int.mul_nonneg (show 0 ≤ h by omega) x0
      have second := Int.mul_pos (show 0 < d-h by omega) hy
      unfold responseA
      omega
  have product := Int.mul_pos (show 0 < g-h by omega) apos
  rw [← lower_identity] at product
  omega

/-- A nonzero second-taxon cover makes the upper bound strict. -/
theorem strict_upper (d x y h g : Int)
    (xd : x ≤ d) (yd : y ≤ d) (g0 : 0 < g) (gd : g < d) (hg : h < g)
    (nonzero : x < d ∨ y < d) :
    d * numerator d y h g < g * (responseA d x y h + responseB d x y g) := by
  have bpos : 0 < responseB d x y g := by
    rcases nonzero with hx | hy
    · have first := Int.mul_pos g0 (show 0 < d-x by omega)
      have second := Int.mul_nonneg (show 0 ≤ d-g by omega) (show 0 ≤ d-y by omega)
      unfold responseB
      omega
    · have first := Int.mul_nonneg (show 0 ≤ g by omega) (show 0 ≤ d-x by omega)
      have second := Int.mul_pos (show 0 < d-g by omega) (show 0 < d-y by omega)
      unfold responseB
      omega
  have product := Int.mul_pos (show 0 < g-h by omega) bpos
  rw [← upper_identity] at product
  omega

/-- Exact denominator for distinct covers 1/n and 0. -/
theorem near_lower_total (q p r n : Int) :
    responseA (q*n) q 0 (p*n) + responseB (q*n) q 0 (r*n) =
      q*n*(q*n+p-r) := by
  simp only [responseA, responseB, Int.mul_zero, Int.add_zero, Int.mul_add,
    Int.mul_sub, Int.sub_mul]
  simp only [Int.mul_comm, Int.mul_left_comm]
  omega

/-- The same nondegenerate family has an exact scaled weight numerator. -/
theorem near_lower_numerator (q p r n : Int) :
    numerator (q*n) 0 (p*n) (r*n) = p*q*n*n := by
  simp only [numerator, Int.mul_zero, Int.add_zero, Int.sub_zero]
  simp only [Int.mul_comm, Int.mul_left_comm]

/-- Exact denominator for distinct covers 1 and 1 - 1/n. -/
theorem near_upper_total (q p r n : Int) :
    responseA (q*n) (q*n) (q*n-q) (p*n) +
      responseB (q*n) (q*n) (q*n-q) (r*n) = q*n*(q*n+p-r) := by
  simp only [responseA, responseB, Int.mul_add, Int.mul_sub, Int.sub_mul]
  simp only [Int.mul_comm, Int.mul_left_comm]
  omega

theorem near_upper_numerator (q p r n : Int) :
    numerator (q*n) (q*n-q) (p*n) (r*n) = q*n*(p+r*(n-1)) := by
  simp only [numerator, Int.mul_add, Int.mul_sub, Int.mul_one]
  simp only [Int.mul_comm, Int.mul_left_comm]
  omega

/-- A finite nondegenerate cover at distance 1/n from the corner has
weight error at most 1/n, represented by exact cross products. -/
theorem near_lower_bound (q p r n : Int)
    (q0 : 0 < q) (p0 : 0 < p) (pq : p < q) (rq : r < q)
    (n1 : 1 ≤ n) : n*p*(r-p) ≤ q*(q*n+p-r) := by
  have growth := Int.mul_nonneg (show 0 ≤ n-1 by omega) (show 0 ≤ q-p by omega)
  simp only [Int.sub_mul, Int.one_mul] at growth
  have inner : 0 ≤ (q-p)*n+p-r := by
    rw [Int.mul_comm]
    omega
  have first := Int.mul_nonneg (show 0 ≤ q by omega) inner
  have second := Int.mul_nonneg (Int.mul_nonneg (show 0 ≤ n by omega) (show 0 ≤ p by omega))
    (show 0 ≤ q-(r-p) by omega)
  have identity : q*(q*n+p-r) - n*p*(r-p) =
      q*((q-p)*n+p-r) + n*p*(q-(r-p)) := by
    simp only [Int.mul_add, Int.mul_sub, Int.sub_mul]
    simp only [Int.mul_comm, Int.mul_left_comm]
    omega
  have positive := Int.add_nonneg first second
  rw [← identity] at positive
  omega

/-- The complementary nondegenerate covers approach the upper share at
an explicit rate, without assuming an endpoint is attained at distinct covers. -/
theorem near_upper_bound (q p r n : Int)
    (q0 : 0 < q) (p0 : 0 < p) (r0 : 0 < r) (rq : r < q) (n1 : 1 ≤ n) :
    n*(q-r)*(r-p) ≤ q*(q*n+p-r) := by
  have bound := near_lower_bound q (q-r) (q-p) n q0 (by omega) (by omega) (by omega) n1
  have difference : (q-p)-(q-r) = r-p := by omega
  have denominator : q*n+(q-r)-(q-p) = q*n+p-r := by omega
  rw [difference, denominator] at bound
  exact bound

theorem lower_gap (q p r n : Int) :
    q*(p*n) - p*(q*n+p-r) = p*(r-p) := by
  simp only [Int.mul_add, Int.mul_sub, Int.mul_left_comm]
  omega

theorem upper_gap (q p r n : Int) :
    r*(q*n+p-r) - q*(p+r*(n-1)) = (r-p)*(q-r) := by
  simp only [Int.mul_add, Int.mul_sub, Int.mul_comm, Int.mul_left_comm, Int.mul_one]
  omega

theorem denominator_positive (q p r n : Int)
    (q0 : 0 < q) (p0 : 0 < p) (rq : r < q) (n1 : 1 ≤ n) : 0 < q*n+p-r := by
  have growth := Int.mul_nonneg (show 0 ≤ n-1 by omega) (show 0 ≤ q by omega)
  simp only [Int.sub_mul, Int.one_mul] at growth
  rw [Int.mul_comm n q] at growth
  omega

/-- The selected lower-family weight is above h and within 1/n of it. -/
theorem lower_error (q p r n : Int)
    (q0 : 0 < q) (p0 : 0 < p) (pq : p < q) (pr : p ≤ r) (rq : r < q)
    (n1 : 1 ≤ n) :
    0 < q*n+p-r ∧
    0 ≤ q*(p*n)-p*(q*n+p-r) ∧
    n*(q*(p*n)-p*(q*n+p-r)) ≤ q*(q*n+p-r) := by
  refine ⟨denominator_positive q p r n q0 p0 rq n1, ?_, ?_⟩
  · rw [lower_gap]
    exact Int.mul_nonneg (by omega) (by omega)
  · rw [lower_gap, ← Int.mul_assoc]
    exact near_lower_bound q p r n q0 p0 pq rq n1

/-- The complementary family is below g and within 1/n of it. -/
theorem upper_error (q p r n : Int)
    (q0 : 0 < q) (p0 : 0 < p) (r0 : 0 < r) (pr : p ≤ r) (rq : r < q)
    (n1 : 1 ≤ n) :
    0 < q*n+p-r ∧
    0 ≤ r*(q*n+p-r)-q*(p+r*(n-1)) ∧
    n*(r*(q*n+p-r)-q*(p+r*(n-1))) ≤ q*(q*n+p-r) := by
  refine ⟨denominator_positive q p r n q0 p0 rq n1, ?_, ?_⟩
  · rw [upper_gap]
    exact Int.mul_nonneg (by omega) (by omega)
  · rw [upper_gap, Int.mul_comm (r-p) (q-r), ← Int.mul_assoc]
    exact near_upper_bound q p r n q0 p0 r0 rq n1

/-- No constant can be within radius r of both ordered endpoint weights
unless the radius is at least half their separation. -/
theorem radius_lower_bound (h g c r : Int) (left_low : -r ≤ h-c) (right_high : g-c ≤ r) :
    g-h ≤ 2*r := by
  omega

/-- The doubled midpoint has half-separation radius for every enclosed weight. -/
theorem midpoint_radius (h g w : Int) (lower : h ≤ w) (upper : w ≤ g) :
    -(g-h) ≤ 2*w-(h+g) ∧ 2*w-(h+g) ≤ g-h := by
  constructor <;> omega

/-- Both rational families satisfy the same executable premises at every n > 1. -/
theorem near_families_checked (q p r n : Int)
    (q0 : 0 < q) (p0 : 0 < p) (pq : p < q)
    (r0 : 0 < r) (rq : r < q) (n1 : 1 < n) :
    check (q*n) q 0 (p*n) (r*n) = true ∧
    check (q*n) (q*n) (q*n-q) (p*n) (r*n) = true := by
  have n0 : 0 < n := by omega
  have d0 := Int.mul_pos q0 n0
  have h0 := Int.mul_pos p0 n0
  have g0 := Int.mul_pos r0 n0
  have hd := Int.mul_lt_mul_of_pos_right pq n0
  have gd := Int.mul_lt_mul_of_pos_right rq n0
  have dgtq := Int.mul_lt_mul_of_pos_left n1 q0
  simp only [check, decide_eq_true_eq]
  constructor <;> (repeat' constructor) <;> omega


/-- Every checked weight lies within the midpoint's half-separation radius. -/
theorem checked_midpoint_radius (d x y h g : Int)
    (accepted : check d x y h g = true) (ordered : h ≤ g) :
    -(g * (responseA d x y h + responseB d x y g) -
      h * (responseA d x y h + responseB d x y g)) ≤
        2 * (d * numerator d y h g) -
          (h * (responseA d x y h + responseB d x y g) +
            g * (responseA d x y h + responseB d x y g)) ∧
    2 * (d * numerator d y h g) -
      (h * (responseA d x y h + responseB d x y g) +
        g * (responseA d x y h + responseB d x y g)) ≤
          g * (responseA d x y h + responseB d x y g) -
            h * (responseA d x y h + responseB d x y g) := by
  have bounds := (check_sound d x y h g accepted).2.2
  rw [if_pos ordered] at bounds
  exact midpoint_radius _ _ _ bounds.1 bounds.2

end Pollenomics.ClosedCover
