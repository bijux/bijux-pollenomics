import Lean

/- Finite nonnegative weighted simplex draws under one common integer scale. -/
namespace Pollenomics.PairwiseCovariance
/-- A finite draw with an integer weight and two scaled simplex coordinates. -/
structure Draw where
  weight : Int
  x : Int
  y : Int

def sumWeight (draws : List Draw) : Int := (draws.map fun p => p.weight).sum
def sumX (draws : List Draw) : Int := (draws.map fun p => p.weight * p.x).sum
def sumY (draws : List Draw) : Int := (draws.map fun p => p.weight * p.y).sum
def sumXY (draws : List Draw) : Int := (draws.map fun p => p.weight * p.x * p.y).sum

theorem square_nonnegative (x : Int) : 0 ≤ x*x := by
  by_cases h : 0 ≤ x
  · exact Int.mul_nonneg h h
  · exact Int.mul_nonneg_of_nonpos_of_nonpos (by omega) (by omega)

theorem simplex_gap_decomposition (a b x y d : Int) :
    (b*b*x+a*a*y)*d-(a+b)*(a+b)*x*y =
      (b*x-a*y)*(b*x-a*y)+(b*b*x+a*a*y)*(d-x-y) := by
  simp only [Int.mul_add, Int.add_mul, Int.mul_sub, Int.sub_mul]
  simp only [Int.mul_comm, Int.mul_left_comm]
  omega

theorem pointwise_simplex_bound (a b x y d : Int)
    (hx : 0 ≤ x) (hy : 0 ≤ y) (hxy : x+y ≤ d) :
    (a+b)*(a+b)*x*y ≤ (b*b*x+a*a*y)*d := by
  have square := square_nonnegative (b*x-a*y)
  have coefficients : 0 ≤ b*b*x+a*a*y := Int.add_nonneg
    (Int.mul_nonneg (square_nonnegative b) hx) (Int.mul_nonneg (square_nonnegative a) hy)
  have remainder := Int.mul_nonneg coefficients (show 0 ≤ d-x-y by omega)
  have eq := simplex_gap_decomposition a b x y d
  omega

theorem weighted_bound (rows : List Draw) (a b d : Int)
    (valid : ∀ r ∈ rows, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ d) :
    (a+b)*(a+b)*sumXY rows ≤ (b*b*sumX rows+a*a*sumY rows)*d := by
  induction rows with
  | nil => simp [sumX, sumY, sumXY]
  | cons r rs ih =>
    have rv := valid r (by simp)
    have sv : ∀ t ∈ rs, 0 ≤ t.weight ∧ 0 ≤ t.x ∧ 0 ≤ t.y ∧ t.x+t.y ≤ d := by
      intro t ht
      exact valid t (by simp [ht])
    have p := Int.mul_le_mul_of_nonneg_left (pointwise_simplex_bound a b r.x r.y d rv.2.1 rv.2.2.1 rv.2.2.2) rv.1
    have q := ih sv
    simp only [sumX, sumY, sumXY, List.map_cons, List.sum_cons] at q ⊢
    simp only [Int.mul_add, Int.add_mul, Int.mul_comm, Int.mul_left_comm, Int.mul_assoc] at p q ⊢
    omega

theorem joint_moment_nonnegative (rows : List Draw)
    (valid : ∀ r ∈ rows, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y) :
    0 ≤ sumXY rows := by
  induction rows with
  | nil => simp [sumXY]
  | cons r rs ih =>
    have rv := valid r (by simp)
    have sv : ∀ t ∈ rs, 0 ≤ t.weight ∧ 0 ≤ t.x ∧ 0 ≤ t.y := by
      intro t ht
      exact valid t (by simp [ht])
    have row := Int.mul_nonneg (Int.mul_nonneg rv.1 rv.2.1) rv.2.2
    have rest := ih sv
    simp only [sumXY, List.map_cons, List.sum_cons] at rest ⊢
    omega

theorem paired_envelope (rows : List Draw) (d : Int)
    (valid : ∀ r ∈ rows, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ d) :
    0 ≤ sumXY rows ∧
      (sumX rows+sumY rows)*(sumX rows+sumY rows)*sumXY rows ≤
        d*sumX rows*sumY rows*(sumX rows+sumY rows) := by
  constructor
  · exact joint_moment_nonnegative rows (by
      intro r hr
      have v := valid r hr
      exact ⟨v.1, v.2.1, v.2.2.1⟩)
  · have h := weighted_bound rows (sumX rows) (sumY rows) d valid
    simp only [Int.mul_add, Int.mul_comm, Int.mul_left_comm, Int.mul_assoc] at h ⊢
    omega

theorem component_sums_nonnegative (rows : List Draw)
    (valid : ∀ r ∈ rows, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y) :
    0 ≤ sumX rows ∧ 0 ≤ sumY rows := by
  induction rows with
  | nil => simp [sumX, sumY]
  | cons r rs ih =>
    have rv := valid r (by simp)
    have sv : ∀ t ∈ rs, 0 ≤ t.weight ∧ 0 ≤ t.x ∧ 0 ≤ t.y := by
      intro t ht
      exact valid t (by simp [ht])
    have xrow := Int.mul_nonneg rv.1 rv.2.1
    have yrow := Int.mul_nonneg rv.1 rv.2.2
    have rest := ih sv
    simp only [sumX, sumY, List.map_cons, List.sum_cons] at rest ⊢
    exact ⟨Int.add_nonneg xrow rest.1, Int.add_nonneg yrow rest.2⟩

theorem zero_mean_joint (rows : List Draw) (d : Int)
    (valid : ∀ r ∈ rows, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ d)
    (zero : sumX rows+sumY rows = 0) :
    sumX rows = 0 ∧ sumY rows = 0 ∧ sumXY rows = 0 := by
  have sums := component_sums_nonnegative rows (by
    intro r hr
    have v := valid r hr
    exact ⟨v.1, v.2.1, v.2.2.1⟩)
  have moments := paired_envelope rows d valid
  have bound := weighted_bound rows 0 1 d valid
  have xzero : sumX rows = 0 := by omega
  have yzero : sumY rows = 0 := by omega
  rw [xzero] at bound
  simp at bound
  exact ⟨xzero, yzero, by omega⟩

/-- For positive coordinate scale and total weight, dividing this numerator
by their squared product yields the covariance of the normalized components.
The positive sum premise permits cancellation; zero means are handled separately. -/
theorem covariance_envelope (rows : List Draw) (d : Int)
    (valid : ∀ r ∈ rows, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ d)
    (hs : 0 < sumX rows+sumY rows) (hw : 0 ≤ sumWeight rows) :
    -(sumX rows*sumY rows) ≤ sumWeight rows*sumXY rows-sumX rows*sumY rows ∧
    (sumX rows+sumY rows)*(sumWeight rows*sumXY rows-sumX rows*sumY rows) ≤
      sumX rows*sumY rows*(sumWeight rows*d-(sumX rows+sumY rows)) := by
  have h := paired_envelope rows d valid
  have cancel : (sumX rows+sumY rows)*sumXY rows ≤ d*sumX rows*sumY rows := by
    apply Int.le_of_mul_le_mul_left (a := sumX rows+sumY rows) _ hs
    simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using h.2
  have weighted := Int.mul_le_mul_of_nonneg_left cancel hw
  have lower := Int.mul_nonneg hw h.1
  constructor
  · omega
  · simp only [Int.mul_add, Int.mul_sub, Int.mul_comm, Int.mul_left_comm, Int.mul_assoc] at weighted ⊢
    omega

/-- Endpoint laws have total weight d and coordinate scale a+b. -/
def lowerLaw (a b d : Int) : List Draw :=
  [⟨a, a+b, 0⟩, ⟨b, 0, a+b⟩, ⟨d-a-b, 0, 0⟩]

def upperLaw (a b d : Int) : List Draw :=
  [⟨a+b, a, b⟩, ⟨d-a-b, 0, 0⟩]

theorem lower_moments (a b d : Int) :
    sumWeight (lowerLaw a b d) = d ∧ sumX (lowerLaw a b d) = a*(a+b) ∧
    sumY (lowerLaw a b d) = b*(a+b) ∧ sumXY (lowerLaw a b d) = 0 := by
  simp [sumWeight, sumX, sumY, sumXY, lowerLaw]
  omega

theorem upper_moments (a b d : Int) :
    sumWeight (upperLaw a b d) = d ∧ sumX (upperLaw a b d) = a*(a+b) ∧
    sumY (upperLaw a b d) = b*(a+b) ∧
    sumXY (upperLaw a b d) = a*b*(a+b) := by
  simp only [sumWeight, sumX, sumY, sumXY, upperLaw, List.map_cons, List.map_nil, List.sum_cons, List.sum_nil,
    Int.mul_zero, Int.add_zero]
  simp only [Int.mul_comm, Int.mul_left_comm]
  simp
  omega

theorem lower_admissible (a b d : Int) (ha : 0 ≤ a) (hb : 0 ≤ b) (h : a+b ≤ d) :
    ∀ r ∈ lowerLaw a b d, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ a+b := by
  intro r hr
  simp only [lowerLaw, List.mem_cons, List.not_mem_nil, or_false] at hr
  rcases hr with rfl | rfl | rfl <;> dsimp only <;> (repeat' constructor) <;> omega

theorem upper_admissible (a b d : Int) (ha : 0 ≤ a) (hb : 0 ≤ b) (h : a+b ≤ d) :
    ∀ r ∈ upperLaw a b d, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ a+b := by
  intro r hr
  simp only [upperLaw, List.mem_cons, List.not_mem_nil, or_false] at hr
  rcases hr with rfl | rfl <;> dsimp only <;> (repeat' constructor) <;> omega

/-- Both constructed laws attain the corresponding covariance numerator bound. -/
theorem endpoints_attain (a b d : Int) :
    sumWeight (lowerLaw a b d)*sumXY (lowerLaw a b d) -
      sumX (lowerLaw a b d)*sumY (lowerLaw a b d) =
      -(sumX (lowerLaw a b d)*sumY (lowerLaw a b d)) ∧
    (sumX (upperLaw a b d)+sumY (upperLaw a b d)) *
      (sumWeight (upperLaw a b d)*sumXY (upperLaw a b d)-
        sumX (upperLaw a b d)*sumY (upperLaw a b d)) =
      sumX (upperLaw a b d)*sumY (upperLaw a b d)*
        (sumWeight (upperLaw a b d)*(a+b) -
          (sumX (upperLaw a b d)+sumY (upperLaw a b d))) := by
  rcases lower_moments a b d with ⟨lw, lx, ly, lxy⟩
  rcases upper_moments a b d with ⟨uw, ux, uy, uxy⟩
  rw [lw, lx, ly, lxy, uw, ux, uy, uxy]
  simp only [Int.mul_zero, Int.zero_sub, Int.mul_add, Int.mul_sub,
    Int.mul_comm, Int.mul_left_comm]
  simp
end Pollenomics.PairwiseCovariance
