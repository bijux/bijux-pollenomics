import Lean

/-! Weighted finite product variance for a deliberately crossed response table. -/

namespace Pollenomics.CrossedVariance

def weighted (xs : List α) (w f : α → Int) : Int :=
  (xs.map fun x => w x * f x).sum

theorem weighted_congr (xs : List α) (w f g : α → Int)
    (h : ∀ x ∈ xs, f x = g x) : weighted xs w f = weighted xs w g := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    simp only [weighted, List.map_cons, List.sum_cons]
    rw [h x (by simp)]
    rw [show (xs.map fun y => w y * f y).sum = (xs.map fun y => w y * g y).sum from
      ih (fun y hy => h y (by simp [hy]))]

theorem weighted_add (xs : List α) (w f g : α → Int) :
    weighted xs w (fun x => f x + g x) = weighted xs w f + weighted xs w g := by
  induction xs with
  | nil => simp [weighted]
  | cons x xs ih =>
    simp only [weighted, List.map_cons, List.sum_cons, Int.mul_add]
    unfold weighted at ih
    simp only [Int.mul_add] at ih
    omega

theorem weighted_sub (xs : List α) (w f g : α → Int) :
    weighted xs w (fun x => f x - g x) = weighted xs w f - weighted xs w g := by
  induction xs with
  | nil => simp [weighted]
  | cons x xs ih =>
    simp only [weighted, List.map_cons, List.sum_cons, Int.mul_sub]
    unfold weighted at ih
    simp only [Int.mul_sub] at ih
    omega

theorem weighted_mul (xs : List α) (w f : α → Int) (c : Int) :
    weighted xs w (fun x => f x * c) = weighted xs w f * c := by
  induction xs with
  | nil => simp [weighted]
  | cons x xs ih =>
    simp only [weighted, List.map_cons, List.sum_cons, Int.add_mul, Int.mul_assoc]
    unfold weighted at ih
    rw [ih]

theorem weighted_left_mul (xs : List α) (w f : α → Int) (c : Int) :
    weighted xs w (fun x => c * f x) = c * weighted xs w f := by
  simp only [Int.mul_comm c, weighted_mul]

def mass (xs : List α) (w : α → Int) : Int :=
  weighted xs w (fun _ => 1)

theorem weighted_const (xs : List α) (w : α → Int) (c : Int) :
    weighted xs w (fun _ => c) = mass xs w * c := by
  simpa only [Int.one_mul] using weighted_mul xs w (fun _ => 1) c

theorem weighted_zero (xs : List α) (w : α → Int) :
    weighted xs w (fun _ => 0) = 0 := by
  rw [weighted_const, Int.mul_zero]

def productSum (xs : List α) (ys : List β) (a : α → Int) (b : β → Int)
    (f : α → β → Int) : Int :=
  weighted xs a (fun x => weighted ys b (f x))

theorem productSwap (xs : List α) (ys : List β) (a : α → Int) (b : β → Int)
    (f : α → β → Int) :
    productSum xs ys a b f = productSum ys xs b a (fun y x => f x y) := by
  induction xs with
  | nil => simp only [productSum, weighted, List.map_nil, List.sum_nil]
           exact (weighted_zero ys b).symm
  | cons x xs ih =>
    change a x * weighted ys b (f x) + productSum xs ys a b f =
      weighted ys b (fun y => a x * f x y + weighted xs a (fun z => f z y))
    rw [weighted_add, weighted_left_mul, ih]
    rfl

theorem productCongr (xs : List α) (ys : List β) (a : α → Int)
    (b : β → Int) (f g : α → β → Int) (h : ∀ x y, f x y = g x y) :
    productSum xs ys a b f = productSum xs ys a b g := by
  apply weighted_congr
  intro x _
  exact weighted_congr ys b (f x) (g x) (fun y _ => h x y)

theorem productCongrWithin (xs : List α) (ys : List β) (a : α → Int)
    (b : β → Int) (f g : α → β → Int)
    (h : ∀ x ∈ xs, ∀ y ∈ ys, f x y = g x y) :
    productSum xs ys a b f = productSum xs ys a b g := by
  apply weighted_congr
  intro x hx
  exact weighted_congr ys b (f x) (g x) (h x hx)

theorem productAdd (xs : List α) (ys : List β) (a : α → Int)
    (b : β → Int) (f g : α → β → Int) :
    productSum xs ys a b (fun x y => f x y + g x y) =
      productSum xs ys a b f + productSum xs ys a b g := by
  simp only [productSum, weighted_add]

theorem productLeftMul (xs : List α) (ys : List β) (a : α → Int)
    (b : β → Int) (f : α → β → Int) (c : Int) :
    productSum xs ys a b (fun x y => c * f x y) = c * productSum xs ys a b f := by
  simp only [productSum, weighted_left_mul]

structure Law (α β : Type) where
  rows : List α
  columns : List β
  rowWeight : α → Int
  columnWeight : β → Int
  response : α → β → Int

namespace Law

variable {α β : Type} (q : Law α β)

def rowMass : Int := mass q.rows q.rowWeight
def columnMass : Int := mass q.columns q.columnWeight
def rowTotal (x : α) : Int := weighted q.columns q.columnWeight (q.response x)
def columnTotal (y : β) : Int := weighted q.rows q.rowWeight (fun x => q.response x y)
def total : Int := productSum q.rows q.columns q.rowWeight q.columnWeight q.response
def rowEffect (x : α) : Int := q.rowMass * q.rowTotal x - q.total
def columnEffect (y : β) : Int := q.columnMass * q.columnTotal y - q.total
def centered (x : α) (y : β) : Int := (q.rowMass * q.columnMass) * q.response x y - q.total
def interaction (x : α) (y : β) : Int :=
  q.centered x y - q.rowEffect x - q.columnEffect y
def average (f : α → β → Int) : Int := productSum q.rows q.columns q.rowWeight q.columnWeight f

theorem weightedRowTotal : weighted q.rows q.rowWeight q.rowTotal = q.total := rfl

theorem weightedColumnTotal : weighted q.columns q.columnWeight q.columnTotal = q.total :=
  (productSwap q.rows q.columns q.rowWeight q.columnWeight q.response).symm

theorem rowEffectCentered : weighted q.rows q.rowWeight q.rowEffect = 0 := by
  unfold rowEffect
  rw [weighted_sub, weighted_left_mul, weightedRowTotal, weighted_const]
  change q.rowMass * q.total - q.rowMass * q.total = 0
  exact Int.sub_self _

theorem columnEffectCentered : weighted q.columns q.columnWeight q.columnEffect = 0 := by
  unfold columnEffect
  rw [weighted_sub, weighted_left_mul, weightedColumnTotal, weighted_const]
  change q.columnMass * q.total - q.columnMass * q.total = 0
  exact Int.sub_self _

theorem rowInteractionCentered (x : α) :
    weighted q.columns q.columnWeight (q.interaction x) = 0 := by
  change weighted q.columns q.columnWeight (fun y => q.interaction x y) = 0
  simp only [interaction, centered, weighted_sub, weighted_left_mul, weighted_const,
    q.columnEffectCentered]
  change (q.rowMass * q.columnMass) * q.rowTotal x - q.columnMass * q.total -
      q.columnMass * q.rowEffect x - 0 = 0
  simp only [rowEffect, Int.mul_sub, Int.sub_zero]
  rw [Int.mul_comm q.rowMass q.columnMass, Int.mul_assoc]
  omega

theorem columnInteractionCentered (y : β) :
    weighted q.rows q.rowWeight (fun x => q.interaction x y) = 0 := by
  simp only [interaction, centered, weighted_sub, weighted_left_mul, weighted_const,
    q.rowEffectCentered]
  change (q.rowMass * q.columnMass) * q.columnTotal y - q.rowMass * q.total -
      0 - q.rowMass * q.columnEffect y = 0
  simp only [columnEffect, Int.mul_sub, Int.sub_zero, Int.mul_assoc]
  omega

theorem rowColumnOrthogonal : q.average (fun x y => q.rowEffect x * q.columnEffect y) = 0 := by
  unfold average productSum
  have h (x : α) : weighted q.columns q.columnWeight
      (fun y => q.rowEffect x * q.columnEffect y) = 0 := by
    rw [weighted_left_mul, columnEffectCentered, Int.mul_zero]
  rw [weighted_congr q.rows q.rowWeight _ _ (fun x _ => h x), weighted_zero]

theorem rowInteractionOrthogonal : q.average (fun x y => q.rowEffect x * q.interaction x y) = 0 := by
  unfold average productSum
  have h (x : α) : weighted q.columns q.columnWeight
      (fun y => q.rowEffect x * q.interaction x y) = 0 := by
    rw [weighted_left_mul, rowInteractionCentered, Int.mul_zero]
  rw [weighted_congr q.rows q.rowWeight _ _ (fun x _ => h x), weighted_zero]

theorem columnInteractionOrthogonal :
    q.average (fun x y => q.columnEffect y * q.interaction x y) = 0 := by
  unfold average
  rw [productSwap]
  unfold productSum
  have h (y : β) : weighted q.rows q.rowWeight
      (fun x => q.columnEffect y * q.interaction x y) = 0 := by
    rw [weighted_left_mul, columnInteractionCentered, Int.mul_zero]
  rw [weighted_congr q.columns q.columnWeight _ _ (fun y _ => h y), weighted_zero]

theorem pointwise (x : α) (y : β) :
    q.centered x y = q.rowEffect x + q.columnEffect y + q.interaction x y := by
  unfold interaction
  omega

def square (x : Int) : Int := x * x

theorem squareThree (x y z : Int) :
    square (x + y + z) = square x + square y + square z + 2 * (x * y) +
      2 * (x * z) + 2 * (y * z) := by
  simp only [square, Int.add_mul, Int.mul_add, Int.mul_comm y x, Int.mul_comm z x,
    Int.mul_comm z y]
  omega

/-- Multiply by the common positive normalization to recover the usual variance.
The three exact components use the same product weights and the same response. -/
theorem varianceDecomposition :
    q.average (fun x y => square (q.centered x y)) =
      q.average (fun x _ => square (q.rowEffect x)) +
      q.average (fun _ y => square (q.columnEffect y)) +
      q.average (fun x y => square (q.interaction x y)) := by
  change productSum q.rows q.columns q.rowWeight q.columnWeight _ = _
  rw [productCongr q.rows q.columns q.rowWeight q.columnWeight
    (fun x y => square (q.centered x y))
    (fun x y => square (q.rowEffect x) + square (q.columnEffect y) +
      square (q.interaction x y) + 2 * (q.rowEffect x * q.columnEffect y) +
      2 * (q.rowEffect x * q.interaction x y) +
      2 * (q.columnEffect y * q.interaction x y))
    (fun x y => by dsimp only; rw [q.pointwise x y, squareThree])]
  simp only [productAdd, productLeftMul]
  change _ + _ + _ + 2 * q.average (fun x y => q.rowEffect x * q.columnEffect y) +
    2 * q.average (fun x y => q.rowEffect x * q.interaction x y) +
    2 * q.average (fun x y => q.columnEffect y * q.interaction x y) = _
  simp only [q.rowColumnOrthogonal, q.rowInteractionOrthogonal,
    q.columnInteractionOrthogonal, Int.mul_zero, Int.add_zero]
  rfl

/-- Variation within the row factor separates into the column effect and interaction. -/
theorem withinRowDecomposition :
    q.average (fun x y => square (q.centered x y - q.rowEffect x)) =
      q.average (fun _ y => square (q.columnEffect y)) +
      q.average (fun x y => square (q.interaction x y)) := by
  have expand (u v : Int) :
      square (u + v) = square u + square v + 2 * (u * v) := by
    simpa [square] using squareThree 0 u v
  change productSum q.rows q.columns q.rowWeight q.columnWeight _ = _
  rw [productCongr q.rows q.columns q.rowWeight q.columnWeight
    (fun x y => square (q.centered x y - q.rowEffect x))
    (fun x y => square (q.columnEffect y) + square (q.interaction x y) +
      2 * (q.columnEffect y * q.interaction x y))]
  · simp only [productAdd, productLeftMul]
    change _ + _ + 2 * q.average (fun x y => q.columnEffect y * q.interaction x y) = _
    simp only [q.columnInteractionOrthogonal, Int.mul_zero, Int.add_zero]
    rfl
  · intro x y
    have removeRow : q.centered x y - q.rowEffect x = q.columnEffect y + q.interaction x y := by
      rw [q.pointwise x y]
      omega
    rw [removeRow, expand]

end Law

/-- Exact sums under the common centered scale, before dividing by the product mass. -/
structure Moments where
  total : Int
  row : Int
  column : Int
  interaction : Int
  deriving DecidableEq, Lean.FromJson

structure Request where
  siteWeights : Array Nat
  drawWeights : Array Nat
  response : Array (Array Nat)
  denominator : Nat
  moments : Moments
  deriving Lean.FromJson

namespace Request

def law (r : Request) : Law Nat Nat :=
  ⟨List.range r.siteWeights.size, List.range r.drawWeights.size,
    fun i => Int.ofNat (r.siteWeights[i]?.getD 0),
    fun j => Int.ofNat (r.drawWeights[j]?.getD 0),
    fun i j => Int.ofNat (((r.response[i]?.getD #[])[j]?).getD 0)⟩

def admitted (r : Request) : Bool :=
  !r.siteWeights.isEmpty && r.siteWeights.size ≤ 512 &&
    !r.drawWeights.isEmpty && r.drawWeights.size ≤ 1024 &&
    0 < r.denominator && r.siteWeights.all (0 < ·) && r.drawWeights.all (0 < ·) &&
    r.response.size == r.siteWeights.size &&
    r.response.all (fun row => row.size == r.drawWeights.size &&
      row.all (· ≤ r.denominator))

private def cache (n : Nat) (f : Nat → Int) : Array Int :=
  ((List.range n).map f).toArray

private theorem cacheRead (n : Nat) (f : Nat → Int) (i : Nat) (hi : i < n) :
    (cache n f)[i]?.getD 0 = f i := by
  simp only [cache, List.getElem?_toArray, List.getElem?_map,
    List.getElem?_range hi, Option.map_some, Option.getD_some]

def mathematical (r : Request) : Moments :=
  let law := r.law
  ⟨law.average (fun i j => Law.square (law.centered i j)),
    law.average (fun i _ => Law.square (law.rowEffect i)),
    law.average (fun _ j => Law.square (law.columnEffect j)),
    law.average (fun i j => Law.square (law.interaction i j))⟩

def computed (r : Request) : Moments := Id.run do
  let law := r.law
  let rowMass := law.rowMass
  let columnMass := law.columnMass
  let mass := rowMass * columnMass
  let total := law.total
  let rowEffects := cache r.siteWeights.size fun i => rowMass * law.rowTotal i - total
  let columnEffects := cache r.drawWeights.size fun j => columnMass * law.columnTotal j - total
  let rowEffect := fun i => rowEffects[i]?.getD 0
  let columnEffect := fun j => columnEffects[j]?.getD 0
  let centered := fun i j => mass * law.response i j - total
  return ⟨law.average (fun i j => Law.square (centered i j)),
    columnMass * weighted law.rows law.rowWeight (fun i => Law.square (rowEffect i)),
    rowMass * weighted law.columns law.columnWeight (fun j => Law.square (columnEffect j)),
    law.average (fun i j => Law.square (centered i j - rowEffect i - columnEffect j))⟩

theorem computed_correct (r : Request) : r.computed = r.mathematical := by
  let q := r.law
  let row := fun i : Nat => (cache r.siteWeights.size q.rowEffect)[i]?.getD 0
  let col := fun i : Nat => (cache r.drawWeights.size q.columnEffect)[i]?.getD 0
  have hr (i : Nat) (hi : i ∈ q.rows) : row i = q.rowEffect i :=
    cacheRead _ _ _ (List.mem_range.mp hi)
  have hc (j : Nat) (hj : j ∈ q.columns) : col j = q.columnEffect j :=
    cacheRead _ _ _ (List.mem_range.mp hj)
  have heRow : q.columnMass * weighted q.rows q.rowWeight (fun i => Law.square (row i)) =
      q.average (fun i _ => Law.square (q.rowEffect i)) := by
    rw [weighted_congr q.rows q.rowWeight _ (fun i => Law.square (q.rowEffect i))
      (fun i hi => by rw [hr i hi])]
    simp only [Law.average, productSum, weighted_const, ← weighted_left_mul]
    rfl
  have heColumn : q.rowMass * weighted q.columns q.columnWeight (fun j => Law.square (col j)) =
      q.average (fun _ j => Law.square (q.columnEffect j)) := by
    rw [weighted_congr q.columns q.columnWeight _ (fun j => Law.square (q.columnEffect j))
      (fun j hj => by rw [hc j hj]), Law.average, productSwap]
    simp only [productSum, weighted_const, ← weighted_left_mul]
    rfl
  have heInteraction : q.average (fun i j => Law.square (q.centered i j - row i - col j)) =
      q.average (fun i j => Law.square (q.interaction i j)) := by
    apply productCongrWithin
    intro i hi j hj
    dsimp only
    rw [hr i hi, hc j hj]
    rfl
  change Moments.mk _ (q.columnMass * weighted q.rows q.rowWeight (fun i => Law.square (row i)))
      (q.rowMass * weighted q.columns q.columnWeight (fun j => Law.square (col j)))
      (q.average (fun i j => Law.square (q.centered i j - row i - col j))) = _
  rw [heRow, heColumn, heInteraction]
  rfl

def check (r : Request) : Bool :=
  r.admitted && decide (r.computed = r.moments) &&
    decide (r.moments.total = r.moments.row + r.moments.column + r.moments.interaction)

theorem check_sound (r : Request) (accepted : r.check = true) :
    r.admitted = true ∧ r.computed = r.moments ∧
      r.moments.total = r.moments.row + r.moments.column + r.moments.interaction := by
  simpa only [check, Bool.and_eq_true, decide_eq_true_eq, and_assoc] using accepted

theorem accepted_mathematics (r : Request) (accepted : r.check = true) :
    r.mathematical = r.moments ∧
      r.moments.total = r.moments.row + r.moments.column + r.moments.interaction ∧
      r.law.average (fun i j => Law.square (r.law.centered i j - r.law.rowEffect i)) =
        r.moments.column + r.moments.interaction := by
  have correspondence := r.computed_correct.symm.trans (check_sound r accepted).2.1
  refine ⟨correspondence, ?_, ?_⟩
  · rw [← correspondence]
    exact r.law.varianceDecomposition
  · rw [← correspondence]
    exact r.law.withinRowDecomposition

end Request

end Pollenomics.CrossedVariance
