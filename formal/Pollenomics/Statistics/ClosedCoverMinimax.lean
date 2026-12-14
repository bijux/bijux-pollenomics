import Pollenomics.Statistics.ClosedCoverSharpness

namespace Pollenomics.ClosedCover

/-- The lower-family response ratio is the rational expression used by the error bound. -/
theorem lower_family_ratio (q p r n : Int) :
    numerator (q*n) 0 (p*n) (r*n) * (q*n+p-r) =
      (p*n) * (responseA (q*n) q 0 (p*n) + responseB (q*n) q 0 (r*n)) := by
  rw [near_lower_total, near_lower_numerator]
  ac_rfl

/-- The upper-family response ratio is the matching rational expression. -/
theorem upper_family_ratio (q p r n : Int) :
    numerator (q*n) (q*n-q) (p*n) (r*n) * (q*n+p-r) =
      (p+r*(n-1)) * (responseA (q*n) (q*n) (q*n-q) (p*n) +
        responseB (q*n) (q*n) (q*n-q) (r*n)) := by
  rw [near_upper_total, near_upper_numerator]
  ac_rfl

/-- A finite 1/n bound yields a strict bound for every positive rational
accuracy e/f by taking n = f + 1. -/
theorem finite_rate_tolerance (delta bound e f : Int)
    (delta0 : 0 ≤ delta) (bound0 : 0 < bound) (e0 : 0 < e)
    (rate : (f+1)*delta ≤ bound) : f*delta < e*bound := by
  have multiple := Int.mul_nonneg (show 0 ≤ e-1 by omega) (show 0 ≤ bound by omega)
  simp only [Int.sub_mul, Int.one_mul] at multiple
  simp only [Int.add_mul, Int.one_mul] at rate
  by_cases zero : delta = 0
  · simp only [zero, Int.mul_zero]
    exact Int.mul_pos e0 bound0
  · have positive : 0 < delta := by omega
    omega

/-- The lower family reaches any positive rational tolerance of h. -/
theorem lower_rational_tolerance (q p r e f : Int)
    (q0 : 0 < q) (p0 : 0 < p) (pq : p < q) (pr : p ≤ r) (rq : r < q)
    (e0 : 0 < e) (f0 : 0 < f) :
    f * (q*(p*(f+1))-p*(q*(f+1)+p-r)) < e*q*(q*(f+1)+p-r) := by
  have n1 : 1 ≤ f+1 := by omega
  have result := lower_error q p r (f+1) q0 p0 pq pr rq n1
  have product := Int.mul_pos q0 result.1
  have tolerance := finite_rate_tolerance _ _ e f result.2.1 product e0 result.2.2
  simpa only [Int.mul_assoc] using tolerance

/-- The upper family reaches any positive rational tolerance of g. -/
theorem upper_rational_tolerance (q p r e f : Int)
    (q0 : 0 < q) (p0 : 0 < p) (r0 : 0 < r) (pr : p ≤ r) (rq : r < q)
    (e0 : 0 < e) (f0 : 0 < f) :
    f * (r*(q*(f+1)+p-r)-q*(p+r*((f+1)-1))) < e*q*(q*(f+1)+p-r) := by
  have n1 : 1 ≤ f+1 := by omega
  have result := upper_error q p r (f+1) q0 p0 r0 pr rq n1
  have product := Int.mul_pos q0 result.1
  have tolerance := finite_rate_tolerance _ _ e f result.2.1 product e0 result.2.2
  simpa only [Int.mul_assoc] using tolerance

/-- A radius strictly below half the endpoint separation misses an endpoint. -/
theorem endpoint_radius_strict (h g c radius : Int)
    (too_small : 2*radius < g-h) : radius < c-h ∨ radius < g-c := by
  by_cases left : radius < c-h
  · exact Or.inl left
  · exact Or.inr (by omega)

/-- Any common-denominator radius below half the share gap fails on one
of two explicit distinct-cover families. -/
theorem strict_radius_has_witness (q p r c radius : Int)
    (q0 : 0 < q) (p0 : 0 < p) (pq : p < q) (pr : p ≤ r)
    (r0 : 0 < r) (rq : r < q) (small : 2*radius < r-p) :
    q*(p*(q+1)) < (c-radius)*(q*(q+1)+p-r) ∨
    (c+radius)*(q*(q+1)+p-r) < q*(p+r*((q+1)-1)) := by
  let D := q*(q+1)+p-r
  have positive : 0 < D := denominator_positive q p r (q+1) q0 p0 rq (by omega)
  have separated := endpoint_radius_strict p r c radius small
  rcases separated with left | right
  · left
    have tol := lower_rational_tolerance q p r 1 q q0 p0 pq pr rq (by omega) q0
    simp only [Int.one_mul] at tol
    change q*(q*(p*(q+1))-p*D) < q*D at tol
    have delta := Int.lt_of_mul_lt_mul_left tol (show 0 ≤ q by omega)
    have scaled := Int.mul_nonneg (show 0 ≤ c-p-radius-1 by omega) (show 0 ≤ D by omega)
    simp only [Int.sub_mul, Int.one_mul] at scaled
    change q*(p*(q+1)) < (c-radius)*D
    rw [Int.sub_mul]
    omega
  · right
    have tol := upper_rational_tolerance q p r 1 q q0 p0 r0 pr rq (by omega) q0
    simp only [Int.one_mul] at tol
    change q*(r*D-q*(p+r*((q+1)-1))) < q*D at tol
    have delta := Int.lt_of_mul_lt_mul_left tol (show 0 ≤ q by omega)
    have scaled := Int.mul_nonneg (show 0 ≤ r-c-radius-1 by omega) (show 0 ≤ D by omega)
    simp only [Int.sub_mul, Int.one_mul] at scaled
    change (c+radius)*D < q*(p+r*((q+1)-1))
    rw [Int.add_mul]
    omega

/-- Both counterexample families meet the executable premises and at least
one exceeds every proposed radius below the midpoint radius. -/
theorem strict_radius_has_checked_witness (q p r c radius : Int)
    (q0 : 0 < q) (p0 : 0 < p) (pq : p < q) (pr : p ≤ r)
    (r0 : 0 < r) (rq : r < q) (small : 2*radius < r-p) :
    check (q*(q+1)) q 0 (p*(q+1)) (r*(q+1)) = true ∧
    check (q*(q+1)) (q*(q+1)) (q*(q+1)-q) (p*(q+1)) (r*(q+1)) = true ∧
    (q*(p*(q+1)) < (c-radius)*(q*(q+1)+p-r) ∨
     (c+radius)*(q*(q+1)+p-r) < q*(p+r*((q+1)-1))) := by
  have checked := near_families_checked q p r (q+1) q0 p0 pq r0 rq (by omega)
  exact ⟨checked.1, checked.2, strict_radius_has_witness q p r c radius q0 p0 pq pr r0 rq small⟩

/-- Both explicit families include output fractions accepted by the executable. -/
theorem candidate_families_checked (q p r n : Int)
    (q0 : 0 < q) (p0 : 0 < p) (pq : p < q)
    (r0 : 0 < r) (rq : r < q) (n1 : 1 < n) :
    check_candidate (q*n) q 0 (p*n) (r*n)
      p (q*n+p-r) (p*n) (q*n+p-r) = true ∧
    check_candidate (q*n) (q*n) (q*n-q) (p*n) (r*n)
      (q*(n-1)+p) (q*n+p-r) (p+r*(n-1)) (q*n+p-r) = true := by
  have inputs := near_families_checked q p r n q0 p0 pq r0 rq n1
  have positive := denominator_positive q p r n q0 p0 rq (by omega)
  have lowerA : responseA (q*n) q 0 (p*n) = p*n*q := by simp [responseA]
  have upperA : responseA (q*n) (q*n) (q*n-q) (p*n) = q*n*(q*(n-1)+p) := by
    simp only [responseA, Int.mul_add, Int.mul_sub, Int.sub_mul, Int.mul_one]
    simp only [Int.mul_comm, Int.mul_left_comm]
    omega
  simp only [check_candidate, Bool.and_eq_true, decide_eq_true_eq]
  constructor
  · refine ⟨inputs.1, positive, positive, ?_, ?_⟩
    · rw [near_lower_total, lowerA]
      ac_rfl
    · simpa only [Int.mul_comm] using (lower_family_ratio q p r n).symm
  · refine ⟨inputs.2, positive, positive, ?_, ?_⟩
    · rw [near_upper_total, upperA]
      ac_rfl
    · simpa only [Int.mul_comm] using (upper_family_ratio q p r n).symm

/-- The sub-midpoint counterexample includes fractions checked by the executable. -/
theorem strict_radius_has_executable_witness (q p r c radius : Int)
    (q0 : 0 < q) (p0 : 0 < p) (pq : p < q) (pr : p ≤ r)
    (r0 : 0 < r) (rq : r < q) (small : 2*radius < r-p) :
    check_candidate (q*(q+1)) q 0 (p*(q+1)) (r*(q+1))
      p (q*(q+1)+p-r) (p*(q+1)) (q*(q+1)+p-r) = true ∧
    check_candidate (q*(q+1)) (q*(q+1)) (q*(q+1)-q) (p*(q+1)) (r*(q+1))
      (q*((q+1)-1)+p) (q*(q+1)+p-r) (p+r*((q+1)-1)) (q*(q+1)+p-r) = true ∧
    (q*(p*(q+1)) < (c-radius)*(q*(q+1)+p-r) ∨
     (c+radius)*(q*(q+1)+p-r) < q*(p+r*((q+1)-1))) := by
  have checked := candidate_families_checked q p r (q+1) q0 p0 pq r0 rq (by omega)
  exact ⟨checked.1, checked.2, strict_radius_has_witness q p r c radius q0 p0 pq pr r0 rq small⟩

end Pollenomics.ClosedCover
