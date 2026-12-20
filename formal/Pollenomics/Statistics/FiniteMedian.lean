import Lean

namespace Pollenomics.FiniteMedian

/-- Absolute distance on a common integer scale. -/
def dist (a b : Int) : Int := if a ≤ b then b - a else a - b

/-- Equal-mass observations may repeat to represent integer weights. -/
def loss (x : Int) : List Int → Int
  | [] => 0
  | a :: xs => dist x a + loss x xs

/-- Count at or below the candidate minus count strictly above it. -/
def slope (m : Int) : List Int → Int
  | [] => 0
  | a :: xs => (if a ≤ m then 1 else -1) + slope m xs

theorem point_right (m q a : Int) (h : m ≤ q) :
    (q-m) * (if a ≤ m then 1 else -1) ≤ dist q a - dist m a := by
  unfold dist
  split <;> split <;> split <;> simp_all <;> omega

theorem lower_right (xs : List Int) (m q : Int) (h : m ≤ q) :
    (q-m) * slope m xs ≤ loss q xs - loss m xs := by
  induction xs with
  | nil => simp [slope, loss]
  | cons a xs ih =>
    have p := point_right m q a h
    simp only [slope, loss, Int.mul_add] at *
    omega

theorem right_minimum (xs : List Int) (m q : Int)
    (h : m ≤ q) (med : 0 ≤ slope m xs) : loss m xs ≤ loss q xs := by
  have hp : 0 ≤ (q-m)*slope m xs := Int.mul_nonneg (by omega) med
  have hl := lower_right xs m q h
  omega

/-- Count at or above the candidate minus count strictly below it. -/
def leftSlope (m : Int) : List Int → Int
  | [] => 0
  | a :: xs => (if m ≤ a then 1 else -1) + leftSlope m xs

theorem point_left (m q a : Int) :
    (m-q) * (if m ≤ a then 1 else -1) ≤ dist q a - dist m a := by
  unfold dist
  split <;> split <;> (try split) <;> simp_all <;> omega

theorem lower_left (xs : List Int) (m q : Int) :
    (m-q) * leftSlope m xs ≤ loss q xs - loss m xs := by
  induction xs with
  | nil => simp [leftSlope, loss]
  | cons a xs ih =>
    have p := point_left m q a
    simp only [leftSlope, loss, Int.mul_add] at *
    omega

/-- Both median inequalities imply the least total absolute error. -/
theorem finite_median_minimizes (xs : List Int) (m q : Int)
    (rightMedian : 0 ≤ slope m xs) (leftMedian : 0 ≤ leftSlope m xs) :
    loss m xs ≤ loss q xs := by
  by_cases h : m ≤ q
  · exact right_minimum xs m q h rightMedian
  · have hq : q ≤ m := by omega
    have hp : 0 ≤ (m-q)*leftSlope m xs := Int.mul_nonneg (by omega) leftMedian
    have hl := lower_left xs m q
    omega
end Pollenomics.FiniteMedian
