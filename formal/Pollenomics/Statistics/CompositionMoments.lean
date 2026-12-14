import Lean
namespace Pollenomics.CompositionMoments
def horn (a b c d e : Int) : Int :=
  (a+b+c+d+e)*(a+b+c+d+e) - 4*(a*b+b*c+c*d+d*e+e*a)

theorem horn_rotation (a b c d e : Int) : horn a b c d e = horn b c d e a := by
  unfold horn
  have h : a+b+c+d+e = b+c+d+e+a := by omega
  rw [h]
  omega

theorem square_nonnegative (x : Int) : 0 ≤ x*x := by
  by_cases h : 0 ≤ x
  · exact Int.mul_nonneg h h
  · exact Int.mul_nonneg_of_nonpos_of_nonpos (by omega) (by omega)

theorem horn_minimum_identity (a b c d e : Int) :
    horn a b c d e =
      (a-b+c-d)*(a-b+c-d) + 4*((a-e)*(d-e)) +
      2*(e*((a-e)+(b-e)+(c-e)+(d-e))) + 5*(e*e) := by
  simp only [horn, Int.add_mul, Int.mul_add, Int.sub_mul, Int.mul_sub]
  simp only [Int.mul_comm b a, Int.mul_comm c a, Int.mul_comm d a,
    Int.mul_comm e a, Int.mul_comm c b, Int.mul_comm d b, Int.mul_comm e b,
    Int.mul_comm d c, Int.mul_comm e c, Int.mul_comm e d]
  omega

theorem horn_minimum_last_nonnegative (a b c d e : Int)
    (he : 0 ≤ e) (ha : e ≤ a) (hb : e ≤ b) (hc : e ≤ c) (hd : e ≤ d) :
    0 ≤ horn a b c d e := by
  rw [horn_minimum_identity]
  have hs := square_nonnegative (a-b+c-d)
  have had : 0 ≤ (a-e)*(d-e) := Int.mul_nonneg (by omega) (by omega)
  have heys : 0 ≤ e*((a-e)+(b-e)+(c-e)+(d-e)) := Int.mul_nonneg he (by omega)
  have hee := square_nonnegative e
  omega

/-- Universal nonnegative-integer copositivity of the five-cycle Horn form.
    Extension to rational/real vectors is not silently asserted by this theorem. -/
theorem horn_nonnegative (a b c d e : Int)
    (ha : 0 ≤ a) (hb : 0 ≤ b) (hc : 0 ≤ c) (hd : 0 ≤ d) (he : 0 ≤ e) :
    0 ≤ horn a b c d e := by
  by_cases h1 : a ≤ b
  · by_cases h2 : a ≤ c
    · by_cases h3 : a ≤ d
      · by_cases h4 : a ≤ e
        · rw [horn_rotation a b c d e]
          exact horn_minimum_last_nonnegative b c d e a ha (by omega) (by omega) (by omega) (by omega)
        · exact horn_minimum_last_nonnegative a b c d e he (by omega) (by omega) (by omega) (by omega)
      · by_cases h4 : d ≤ e
        · rw [horn_rotation a b c d e, horn_rotation b c d e a, horn_rotation c d e a b, horn_rotation d e a b c]
          exact horn_minimum_last_nonnegative e a b c d hd (by omega) (by omega) (by omega) (by omega)
        · exact horn_minimum_last_nonnegative a b c d e he (by omega) (by omega) (by omega) (by omega)
    · by_cases h3 : c ≤ d
      · by_cases h4 : c ≤ e
        · rw [horn_rotation a b c d e, horn_rotation b c d e a, horn_rotation c d e a b]
          exact horn_minimum_last_nonnegative d e a b c hc (by omega) (by omega) (by omega) (by omega)
        · exact horn_minimum_last_nonnegative a b c d e he (by omega) (by omega) (by omega) (by omega)
      · by_cases h4 : d ≤ e
        · rw [horn_rotation a b c d e, horn_rotation b c d e a, horn_rotation c d e a b, horn_rotation d e a b c]
          exact horn_minimum_last_nonnegative e a b c d hd (by omega) (by omega) (by omega) (by omega)
        · exact horn_minimum_last_nonnegative a b c d e he (by omega) (by omega) (by omega) (by omega)
  · by_cases h2 : b ≤ c
    · by_cases h3 : b ≤ d
      · by_cases h4 : b ≤ e
        · rw [horn_rotation a b c d e, horn_rotation b c d e a]
          exact horn_minimum_last_nonnegative c d e a b hb (by omega) (by omega) (by omega) (by omega)
        · exact horn_minimum_last_nonnegative a b c d e he (by omega) (by omega) (by omega) (by omega)
      · by_cases h4 : d ≤ e
        · rw [horn_rotation a b c d e, horn_rotation b c d e a, horn_rotation c d e a b, horn_rotation d e a b c]
          exact horn_minimum_last_nonnegative e a b c d hd (by omega) (by omega) (by omega) (by omega)
        · exact horn_minimum_last_nonnegative a b c d e he (by omega) (by omega) (by omega) (by omega)
    · by_cases h3 : c ≤ d
      · by_cases h4 : c ≤ e
        · rw [horn_rotation a b c d e, horn_rotation b c d e a, horn_rotation c d e a b]
          exact horn_minimum_last_nonnegative d e a b c hc (by omega) (by omega) (by omega) (by omega)
        · exact horn_minimum_last_nonnegative a b c d e he (by omega) (by omega) (by omega) (by omega)
      · by_cases h4 : d ≤ e
        · rw [horn_rotation a b c d e, horn_rotation b c d e a, horn_rotation c d e a b, horn_rotation d e a b c]
          exact horn_minimum_last_nonnegative e a b c d hd (by omega) (by omega) (by omega) (by omega)
        · exact horn_minimum_last_nonnegative a b c d e he (by omega) (by omega) (by omega) (by omega)

structure WeightedVector where
  weight : Int
  a : Int
  b : Int
  c : Int
  d : Int
  e : Int

def moment (draws : List WeightedVector) (x y : WeightedVector → Int) : Int :=
  (draws.map fun row => row.weight * x row * y row).sum

def weightedHorn (draws : List WeightedVector) : Int :=
  (draws.map fun row => row.weight * horn row.a row.b row.c row.d row.e).sum

theorem weightedHorn_nonnegative (draws : List WeightedVector)
    (valid : ∀ row ∈ draws, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e) : 0 ≤ weightedHorn draws := by
  induction draws with
  | nil => simp [weightedHorn]
  | cons row rest ih =>
    have current := valid row (by simp)
    have restValid : ∀ item ∈ rest, 0 ≤ item.weight ∧ 0 ≤ item.a ∧ 0 ≤ item.b ∧
        0 ≤ item.c ∧ 0 ≤ item.d ∧ 0 ≤ item.e := by
      intro item mem
      exact valid item (by simp [mem])
    change 0 ≤ row.weight * horn row.a row.b row.c row.d row.e + weightedHorn rest
    exact Int.add_nonneg (Int.mul_nonneg current.1 (horn_nonnegative _ _ _ _ _
      current.2.1 current.2.2.1 current.2.2.2.1 current.2.2.2.2.1 current.2.2.2.2.2)) (ih restValid)

theorem weightedHorn_row (row : WeightedVector) :
    row.weight * horn row.a row.b row.c row.d row.e = (row.weight * row.a * row.a) +
      (row.weight * row.b * row.b) + (row.weight * row.c * row.c) + (row.weight * row.d * row.d) +
      (row.weight * row.e * row.e) + 2 * ((row.weight * row.a * row.c) + (row.weight * row.a * row.d) +
      (row.weight * row.b * row.d) + (row.weight * row.b * row.e) +
      (row.weight * row.c * row.e)) - 2 * ((row.weight * row.a * row.b) + (row.weight * row.b * row.c) +
      (row.weight * row.c * row.d) + (row.weight * row.d * row.e) + (row.weight * row.e * row.a)) := by
  simp only [horn, Int.mul_add, Int.add_mul, Int.mul_sub, Int.mul_assoc, Int.mul_left_comm, Int.mul_comm]
  simp only [← Int.mul_assoc, Int.mul_comm _ (2 : Int), Int.mul_comm _ (4 : Int)]
  simp only [Int.mul_assoc]
  omega

theorem weightedHorn_moments (draws : List WeightedVector) :
    weightedHorn draws = moment draws WeightedVector.a WeightedVector.a +
      moment draws WeightedVector.b WeightedVector.b + moment draws WeightedVector.c WeightedVector.c +
      moment draws WeightedVector.d WeightedVector.d + moment draws WeightedVector.e WeightedVector.e +
      2 * (moment draws WeightedVector.a WeightedVector.c + moment draws WeightedVector.a WeightedVector.d +
      moment draws WeightedVector.b WeightedVector.d + moment draws WeightedVector.b WeightedVector.e +
      moment draws WeightedVector.c WeightedVector.e) - 2 * (moment draws WeightedVector.a WeightedVector.b +
      moment draws WeightedVector.b WeightedVector.c + moment draws WeightedVector.c WeightedVector.d +
      moment draws WeightedVector.d WeightedVector.e + moment draws WeightedVector.e WeightedVector.a) := by
  induction draws with
  | nil => simp [weightedHorn, moment]
  | cons row rest ih =>
    simp only [weightedHorn, moment, List.map_cons, List.sum_cons] at ih ⊢
    have rowEq := weightedHorn_row row
    omega

/-- No nonnegative finite weighted vectors realize the five-cycle moment table. -/
theorem five_taxon_no_finite_witness (draws : List WeightedVector) (scale : Int)
    (positive : 0 < scale)
    (valid : ∀ row ∈ draws, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e)
    (aa : moment draws WeightedVector.a WeightedVector.a = 5 * scale)
    (bb : moment draws WeightedVector.b WeightedVector.b = 5 * scale)
    (cc : moment draws WeightedVector.c WeightedVector.c = 5 * scale)
    (dd : moment draws WeightedVector.d WeightedVector.d = 5 * scale)
    (ee : moment draws WeightedVector.e WeightedVector.e = 5 * scale)
    (ac : moment draws WeightedVector.a WeightedVector.c = 0) (ad : moment draws WeightedVector.a WeightedVector.d = 0)
    (bd : moment draws WeightedVector.b WeightedVector.d = 0) (be : moment draws WeightedVector.b WeightedVector.e = 0)
    (ce : moment draws WeightedVector.c WeightedVector.e = 0)
    (ab : moment draws WeightedVector.a WeightedVector.b = 3 * scale)
    (bc : moment draws WeightedVector.b WeightedVector.c = 3 * scale)
    (cd : moment draws WeightedVector.c WeightedVector.d = 3 * scale)
    (de : moment draws WeightedVector.d WeightedVector.e = 3 * scale)
    (ea : moment draws WeightedVector.e WeightedVector.a = 3 * scale) : False := by
  have lower := weightedHorn_nonnegative draws valid
  have equation := weightedHorn_moments draws
  omega

/-- Scaled covariance quadratic has an exact positive square decomposition. -/
theorem covariance_square_identity (a b c d e : Int) :
    126 * (14 * (a*a+b*b+c*c+d*d+e*e) +
      8 * (a*b+b*c+c*d+d*e+e*a) -
      22 * (a*c+a*d+b*d+b*e+c*e)) =
      9*(14*a+4*b-11*c-11*d+4*e)*(14*a+4*b-11*c-11*d+4*e) +
      5*(18*b+10*c-11*d-17*e)*(18*b+10*c-11*d-17*e) +
      7*(5*c-d-4*e)*(5*c-d-4*e) + 63*(d-e)*(d-e) := by
  simp only [Int.add_mul, Int.mul_add, Int.sub_mul, Int.mul_sub, Int.mul_assoc]
  simp only [Int.mul_left_comm a (4 : Int), Int.mul_left_comm a (11 : Int), Int.mul_left_comm a (14 : Int),
      Int.mul_left_comm b (4 : Int), Int.mul_left_comm b (10 : Int), Int.mul_left_comm b (11 : Int),
      Int.mul_left_comm b (14 : Int), Int.mul_left_comm b (17 : Int), Int.mul_left_comm b (18 : Int),
      Int.mul_left_comm c (4 : Int), Int.mul_left_comm c (5 : Int), Int.mul_left_comm c (10 : Int),
      Int.mul_left_comm c (11 : Int), Int.mul_left_comm c (14 : Int), Int.mul_left_comm c (17 : Int),
      Int.mul_left_comm c (18 : Int), Int.mul_left_comm d (4 : Int), Int.mul_left_comm d (5 : Int),
      Int.mul_left_comm d (10 : Int), Int.mul_left_comm d (11 : Int), Int.mul_left_comm d (14 : Int),
      Int.mul_left_comm d (17 : Int), Int.mul_left_comm d (18 : Int), Int.mul_left_comm e (4 : Int),
      Int.mul_left_comm e (5 : Int), Int.mul_left_comm e (10 : Int), Int.mul_left_comm e (11 : Int),
      Int.mul_left_comm e (14 : Int), Int.mul_left_comm e (17 : Int), Int.mul_left_comm e (18 : Int)]
  simp only [Int.mul_comm b a, Int.mul_comm c a, Int.mul_comm d a, Int.mul_comm e a, Int.mul_comm c b,
      Int.mul_comm d b, Int.mul_comm e b, Int.mul_comm d c, Int.mul_comm e c, Int.mul_comm e d]
  omega

/-- The centered five-taxon covariance numerator is PSD on integer directions. -/
theorem covariance_nonnegative (a b c d e : Int) :
    0 ≤ 14 * (a*a+b*b+c*c+d*d+e*e) +
      8 * (a*b+b*c+c*d+d*e+e*a) -
      22 * (a*c+a*d+b*d+b*e+c*e) := by
  have h1 := square_nonnegative (14*a+4*b-11*c-11*d+4*e)
  have h2 := square_nonnegative (18*b+10*c-11*d-17*e)
  have h3 := square_nonnegative (5*c-d-4*e)
  have h4 := square_nonnegative (d-e)
  have equation := covariance_square_identity a b c d e
  have p1 := Int.mul_nonneg (show (0 : Int) ≤ 9 by decide) h1
  have p2 := Int.mul_nonneg (show (0 : Int) ≤ 5 by decide) h2
  have p3 := Int.mul_nonneg (show (0 : Int) ≤ 7 by decide) h3
  have p4 := Int.mul_nonneg (show (0 : Int) ≤ 63 by decide) h4
  simp only [Int.mul_assoc] at equation
  omega

/-- The synthetic second-moment and centered covariance numerators. -/
def secondMomentNumerator : List (List Int) :=
  [[5,3,0,0,3],[3,5,3,0,0],[0,3,5,3,0],[0,0,3,5,3],[3,0,0,3,5]]

def covarianceNumerator : List (List Int) :=
  [[14,4,-11,-11,4],[4,14,4,-11,-11],[-11,4,14,4,-11],
   [-11,-11,4,14,4],[4,-11,-11,4,14]]

def hornMatrix : List (List Int) :=
  [[1,-1,1,1,-1],[-1,1,-1,1,1],[1,-1,1,-1,1],
   [1,1,-1,1,-1],[-1,1,1,-1,1]]

def matrixPairing (left right : List (List Int)) : Int :=
  ((left.zip right).map fun rows =>
    ((rows.1.zip rows.2).map fun pair => pair.1 * pair.2).sum).sum

/-- Exact closure, centering, and separation for the declared matrices. -/
theorem five_taxon_matrix_identities :
    secondMomentNumerator.map List.sum = [11,11,11,11,11] ∧
    covarianceNumerator.map List.sum = [0,0,0,0,0] ∧
    covarianceNumerator = secondMomentNumerator.map (fun row => row.map (fun x => 5*x-11)) ∧
    matrixPairing secondMomentNumerator hornMatrix = -5 := by decide

def quadratic (matrix : List (List Int)) (vector : List Int) : Int :=
  ((matrix.zip vector).map fun row => row.2 *
    ((row.1.zip vector).map fun pair => pair.1 * pair.2).sum).sum

/-- The decomposed polynomial is the quadratic of the declared covariance. -/
theorem covariance_quadratic (a b c d e : Int) :
    quadratic covarianceNumerator [a,b,c,d,e] =
      14 * (a*a+b*b+c*c+d*d+e*e) +
      8 * (a*b+b*c+c*d+d*e+e*a) -
      22 * (a*c+a*d+b*d+b*e+c*e) := by
  simp [quadratic, covarianceNumerator, Int.mul_add]
  simp only [Int.mul_left_comm a (4 : Int), Int.mul_left_comm a (-11 : Int), Int.mul_left_comm a (14 : Int),
      Int.mul_left_comm b (4 : Int), Int.mul_left_comm b (-11 : Int), Int.mul_left_comm b (14 : Int),
      Int.mul_left_comm c (4 : Int), Int.mul_left_comm c (-11 : Int), Int.mul_left_comm c (14 : Int),
      Int.mul_left_comm d (4 : Int), Int.mul_left_comm d (-11 : Int), Int.mul_left_comm d (14 : Int),
      Int.mul_left_comm e (4 : Int), Int.mul_left_comm e (-11 : Int), Int.mul_left_comm e (14 : Int)]
  simp only [Int.mul_comm b a, Int.mul_comm c a, Int.mul_comm d a, Int.mul_comm e a, Int.mul_comm c b,
      Int.mul_comm d b, Int.mul_comm e b, Int.mul_comm d c, Int.mul_comm e c, Int.mul_comm e d]
  omega

/-- The centered synthetic covariance is nonnegative in each integer direction. -/
theorem covariance_matrix_nonnegative (a b c d e : Int) :
    0 ≤ quadratic covarianceNumerator [a,b,c,d,e] := by
  rw [covariance_quadratic]
  exact covariance_nonnegative a b c d e

end Pollenomics.CompositionMoments
