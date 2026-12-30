import Lean

namespace Pollenomics.FiniteCovariance

/-- Finite integer sums over an explicit ordered axis. -/
def total (xs : List α) (f : α → Int) : Int :=
  (xs.map f).sum

theorem total_add (xs : List α) (f g : α → Int) :
    total xs (fun x => f x + g x) = total xs f + total xs g := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    change f x + g x + total xs (fun x => f x + g x) =
      (f x + total xs f) + (g x + total xs g)
    rw [ih]
    omega

theorem total_mul_left (xs : List α) (f : α → Int) (a : Int) :
    total xs (fun x => a * f x) = a * total xs f := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    change a * f x + total xs (fun x => a * f x) = a * (f x + total xs f)
    rw [ih, Int.mul_add]

theorem total_mul_right (xs : List α) (f : α → Int) (a : Int) :
    total xs (fun x => f x * a) = total xs f * a := by
  simp only [Int.mul_comm, total_mul_left]

theorem total_sub (xs : List α) (f g : α → Int) :
    total xs (fun x => f x - g x) = total xs f - total xs g := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    change f x - g x + total xs (fun x => f x - g x) =
      (f x + total xs f) - (g x + total xs g)
    rw [ih]
    omega

theorem total_constant_on (xs : List α) (f : α → Int) (value : Int)
    (h : ∀ x ∈ xs, f x = value) : total xs f = (xs.length : Int) * value := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    change f x + total xs f = ((xs.length + 1 : Nat) : Int) * value
    rw [h x (by simp), ih (by intro y hy; exact h y (by simp [hy]))]
    simp [Int.natCast_add, Int.add_mul, Int.add_comm]

theorem total_swap (xs : List α) (ys : List β) (f : α → β → Int) :
    total xs (fun x => total ys (f x)) = total ys (fun y => total xs (fun x => f x y)) := by
  induction xs with
  | nil =>
    change 0 = total ys (fun _ => 0)
    induction ys with
    | nil => rfl
    | cons y ys ih => change 0 = 0 + total ys (fun _ => 0); simp [← ih]
  | cons x xs ih =>
    simp only [total, List.map_cons, List.sum_cons]
    change total ys (f x) + total xs (fun a => total ys (f a)) =
      total ys (fun y => f x y + total xs (fun a => f a y))
    rw [ih, total_add]

def gram (draws : List α) (c : α → β → Int) (i j : β) : Int :=
  total draws (fun d => c d i * c d j)

theorem gram_symm (draws : List α) (c : α → β → Int) (i j : β) :
    gram draws c i j = gram draws c j i := by
  simp [gram, Int.mul_comm]

theorem total_squares_nonnegative (xs : List α) (f : α → Int) :
    0 ≤ total xs (fun x => f x * f x) := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    change 0 ≤ f x * f x + total xs (fun x => f x * f x)
    apply Int.add_nonneg
    · rcases Int.le_total 0 (f x) with h | h
      · exact Int.mul_nonneg h h
      · exact Int.mul_nonneg_of_nonpos_of_nonpos h h
    · exact ih

theorem gram_diagonal (draws : List α) (c : α → β → Int) (i : β) :
    0 ≤ gram draws c i i := by
  exact total_squares_nonnegative draws (fun d => c d i)

theorem gram_quadratic (draws : List α) (axes : List β)
    (c : α → β → Int) (w : β → Int) :
    total axes (fun i => total axes (fun j => w i * gram draws c i j * w j)) =
      total draws (fun d =>
        total axes (fun i => w i * c d i) * total axes (fun i => w i * c d i)) := by
  calc
    _ = total axes (fun i => total axes (fun j =>
        total draws (fun d => (w i * c d i) * (w j * c d j)))) := by
          congr 1; funext i
          congr 1; funext j
          unfold gram
          rw [Int.mul_assoc, ← total_mul_right, ← total_mul_left]
          congr 1; funext d
          simp only [Int.mul_comm, Int.mul_left_comm]
    _ = total axes (fun i => total draws (fun d => total axes (fun j =>
        (w i * c d i) * (w j * c d j)))) := by
          congr 1; funext i; exact total_swap axes draws _
    _ = total draws (fun d => total axes (fun i => total axes (fun j =>
        (w i * c d i) * (w j * c d j)))) := total_swap axes draws _
    _ = _ := by
          congr 1; funext d
          simp only [total_mul_left, total_mul_right]

theorem gram_psd (draws : List α) (axes : List β)
    (c : α → β → Int) (w : β → Int) :
    0 ≤ total axes (fun i => total axes (fun j => w i * gram draws c i j * w j)) := by
  rw [gram_quadratic]
  exact total_squares_nonnegative draws (fun d => total axes (fun i => w i * c d i))

theorem total_zero_of (xs : List α) (f : α → Int)
    (h : ∀ x ∈ xs, f x = 0) : total xs f = 0 := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    change f x + total xs f = 0
    rw [h x (by simp), ih (by intro y hy; exact h y (by simp [hy]))]
    rfl

theorem gram_rows_zero (draws : List α) (axes : List β)
    (c : α → β → Int) (i : β)
    (closed : ∀ d ∈ draws, total axes (c d) = 0) :
    total axes (fun j => gram draws c i j) = 0 := by
  simp only [gram]
  rw [total_swap]
  apply total_zero_of
  intro d hd
  rw [total_mul_left, closed d hd, Int.mul_zero]

theorem gram_columns_zero (draws : List α) (axes : List β)
    (c : α → β → Int) (j : β)
    (closed : ∀ d ∈ draws, total axes (c d) = 0) :
    total axes (fun i => gram draws c i j) = 0 := by
  have h : (fun i => gram draws c i j) = (fun i => gram draws c j i) := by
    funext i; exact gram_symm draws c i j
  rw [h]
  exact gram_rows_zero draws axes c j closed

def centered (draws : List α) (raw : α → β → Int) (d : α) (i : β) : Int :=
  (draws.length : Int) * raw d i - total draws (fun e => raw e i)

/-- Every centered taxon column sums to zero over the retained draw rows. -/
theorem centered_draw_total (draws : List α) (raw : α → β → Int) (i : β) :
    total draws (fun d => centered draws raw d i) = 0 := by
  have h : total draws (fun _ => total draws (fun d => raw d i)) =
      (draws.length : Int) * total draws (fun d => raw d i) :=
    total_constant_on draws _ _ (by intro _ _; rfl)
  simp only [centered, total_sub, total_mul_left, h, Int.sub_self]

theorem centered_closure (draws : List α) (axes : List β)
    (raw : α → β → Int) (scale : Int)
    (closed : ∀ d ∈ draws, total axes (raw d) = scale)
    (d : α) (hd : d ∈ draws) : total axes (centered draws raw d) = 0 := by
  unfold centered
  rw [total_sub, total_mul_left, closed d hd, total_swap]
  rw [total_constant_on draws (fun e => total axes (raw e)) scale closed]
  omega

/-- The centered Gram numerator equals the exact cross-product numerator times n. -/
theorem centered_gram_cross (draws : List α) (raw : α → β → Int) (i j : β) :
    gram draws (centered draws raw) i j =
      (draws.length : Int) *
        ((draws.length : Int) * total draws (fun d => raw d i * raw d j) -
          total draws (fun d => raw d i) * total draws (fun d => raw d j)) := by
  unfold gram centered
  simp only [Int.sub_mul, Int.mul_sub, total_sub, total_mul_left, total_mul_right]
  have product_sum :
      total draws (fun d => (draws.length : Int) * raw d i *
        ((draws.length : Int) * raw d j)) =
      ((draws.length : Int) * (draws.length : Int)) *
        total draws (fun d => raw d i * raw d j) := by
    calc
      _ = total draws (fun d => ((draws.length : Int) * (draws.length : Int)) *
          (raw d i * raw d j)) := by
            congr 1; funext d; simp only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm]
      _ = _ := total_mul_left draws _ _
  have constant_sum :
      total draws (fun _ => total draws (fun e => raw e j)) =
        (draws.length : Int) * total draws (fun e => raw e j) := by
    exact total_constant_on draws _ _ (by intros; rfl)
  rw [product_sum, constant_sum]
  simp only [Int.mul_assoc, Int.mul_left_comm]
  omega

/-- Independently rescaling two columns rescales their cross numerator. -/
theorem cross_numerator_scale (draws : List α) (left right : α → Int) (a b : Int) :
    (draws.length : Int) * total draws (fun d => (a * left d) * (b * right d)) -
      total draws (fun d => a * left d) * total draws (fun d => b * right d) =
    (a * b) * ((draws.length : Int) * total draws (fun d => left d * right d) -
      total draws left * total draws right) := by
  have product_sum : total draws (fun d => (a * left d) * (b * right d)) =
      (a * b) * total draws (fun d => left d * right d) := by
    calc
      _ = total draws (fun d => (a * b) * (left d * right d)) := by
        congr 1; funext d; simp only [Int.mul_comm, Int.mul_left_comm]
      _ = _ := total_mul_left draws _ _
  rw [product_sum, total_mul_left, total_mul_left]
  simp only [Int.mul_sub, Int.mul_assoc, Int.mul_left_comm]

/-- A retained row is represented by common-scale integer taxon components. -/
def finiteCovarianceNumerator (draws : List (List Int)) (i j : Nat) : Int :=
  let raw := fun row index => row.getD index 0
  gram draws (centered draws raw) i j

/-- Centered Gram entries are symmetric. -/
theorem finiteCovariance_symm (draws : List (List Int)) (i j : Nat) :
    finiteCovarianceNumerator draws i j = finiteCovarianceNumerator draws j i := by
  exact gram_symm draws (centered draws (fun row index => row.getD index 0)) i j

/-- Centered Gram diagonal entries are nonnegative. -/
theorem finiteCovariance_diagonal (draws : List (List Int)) (i : Nat) :
    0 ≤ finiteCovarianceNumerator draws i i := by
  exact gram_diagonal draws (centered draws (fun row index => row.getD index 0)) i

/-- Centered Gram construction is PSD for every integer taxon weight vector. -/
theorem finiteCovariance_psd (draws : List (List Int)) (axes : List Nat)
    (w : Nat → Int) :
    0 ≤ total axes (fun i => total axes (fun j =>
      w i * finiteCovarianceNumerator draws i j * w j)) := by
  exact gram_psd draws axes (centered draws (fun row index => row.getD index 0)) w

/-- The centered axis total records deviations from the population's mean total. -/
theorem centered_axis_residual (draws : List α) (axes : List β)
    (raw : α → β → Int) (d : α) :
    total axes (centered draws raw d) =
      (draws.length : Int) * total axes (raw d) -
        total draws (fun e => total axes (raw e)) := by
  unfold centered
  rw [total_sub, total_mul_left, total_swap]

/-- A covariance numerator row sum is determined by centered closure residuals. -/
theorem finiteCovariance_row_residual (draws : List (List Int)) (axes : List Nat)
    (i : Nat) :
    total axes (fun j => finiteCovarianceNumerator draws i j) =
      total draws (fun row =>
        centered draws (fun r k => r.getD k 0) row i *
          ((draws.length : Int) * total axes (fun k => row.getD k 0) -
            total draws (fun r => total axes (fun k => r.getD k 0)))) := by
  unfold finiteCovarianceNumerator gram
  rw [total_swap]
  congr 1
  funext row
  rw [total_mul_left, centered_axis_residual]

/-- Exact per-row closure implies each covariance numerator row sums to zero. -/
theorem finiteCovariance_rows_zero (draws : List (List Int)) (axes : List Nat)
    (scale : Int)
    (closed : ∀ d ∈ draws, total axes (fun i => d.getD i 0) = scale) (i : Nat) :
    total axes (fun j => finiteCovarianceNumerator draws i j) = 0 := by
  apply gram_rows_zero
  intro d hd
  exact centered_closure draws axes (fun row index => row.getD index 0) scale closed d hd

/-- Exact per-row closure also makes every covariance column sum zero. -/
theorem finiteCovariance_columns_zero (draws : List (List Int)) (axes : List Nat)
    (scale : Int)
    (closed : ∀ d ∈ draws, total axes (fun i => d.getD i 0) = scale) (j : Nat) :
    total axes (fun i => finiteCovarianceNumerator draws i j) = 0 := by
  apply gram_columns_zero
  intro d hd
  exact centered_closure draws axes (fun row index => row.getD index 0) scale closed d hd

/-- Check one supplied full numerator matrix and its declared normalization. -/
def finiteCovarianceCheck (draws : List (List Int)) (width scale : Nat)
    (sample : Bool) (matrix : List (List Int)) (denominator : Int) : Bool :=
  let n : Int := draws.length
  let axes := List.range width
  let divisor := if sample then n - 1 else n
  decide ((if sample then 2 ≤ n else 1 ≤ n) ∧ 0 < width ∧ 0 < scale ∧
    draws.all (fun row => row.length == width) = true ∧
    matrix = axes.map (fun i => axes.map (finiteCovarianceNumerator draws i)) ∧
    0 < denominator ∧ denominator = n * n * divisor * Int.ofNat scale * Int.ofNat scale)

/-- Acceptance retains the exact matrix, denominator and population premises. -/
theorem finiteCovarianceCheck_sound (draws : List (List Int)) (width scale : Nat)
    (sample : Bool) (matrix : List (List Int)) (denominator : Int)
    (accepted : finiteCovarianceCheck draws width scale sample matrix denominator = true) :
    (if sample then 2 ≤ (draws.length : Int) else 1 ≤ (draws.length : Int)) ∧
    0 < width ∧ 0 < scale ∧ draws.all (fun row => row.length == width) = true ∧
    matrix = (List.range width).map (fun i =>
      (List.range width).map (finiteCovarianceNumerator draws i)) ∧
    0 < denominator ∧ denominator = (draws.length : Int) * (draws.length : Int) *
      (if sample then (draws.length : Int) - 1 else (draws.length : Int)) *
      Int.ofNat scale * Int.ofNat scale := by
  unfold finiteCovarianceCheck at accepted
  exact of_decide_eq_true accepted

end Pollenomics.FiniteCovariance
