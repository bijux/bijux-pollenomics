import Std.Tactic

namespace Pollenomics.ClosedCover

/-- Exact scaled responses for complementary two-taxon anchor covers. -/
def responseA (d x y h : Int) : Int := h*x + (d-h)*y
def responseB (d x y g : Int) : Int := g*(d-x) + (d-g)*(d-y)
def numerator (d y h g : Int) : Int := h*(d-y) + g*y

theorem lower_identity (d x y h g : Int) :
    d * numerator d y h g - h * (responseA d x y h + responseB d x y g) =
      (g-h) * responseA d x y h := by
  simp only [numerator, responseA, responseB, Int.mul_add, Int.mul_sub, Int.sub_mul]
  simp only [Int.mul_comm, Int.mul_left_comm]
  omega

theorem upper_identity (d x y h g : Int) :
    g * (responseA d x y h + responseB d x y g) - d * numerator d y h g =
      (g-h) * responseB d x y g := by
  simp only [numerator, responseA, responseB, Int.mul_add, Int.mul_sub, Int.sub_mul]
  simp only [Int.mul_comm, Int.mul_left_comm]
  omega

theorem responseA_nonnegative (d x y h : Int)
    (x0 : 0 ≤ x) (y0 : 0 ≤ y) (h0 : 0 ≤ h) (hd : h ≤ d) :
    0 ≤ responseA d x y h := by
  unfold responseA
  exact Int.add_nonneg (Int.mul_nonneg h0 x0) (Int.mul_nonneg (by omega) y0)

theorem responseB_nonnegative (d x y g : Int)
    (xd : x ≤ d) (yd : y ≤ d) (g0 : 0 ≤ g) (gd : g ≤ d) :
    0 ≤ responseB d x y g := by
  unfold responseB
  exact Int.add_nonneg (Int.mul_nonneg g0 (by omega)) (Int.mul_nonneg (by omega) (by omega))

/-- The cover-dependent weight lies between the two anchor shares, stated
by exact cross products so no unchecked division or rounding is involved. -/
theorem weight_bounds (d x y h g : Int)
    (x0 : 0 ≤ x) (xd : x ≤ d) (y0 : 0 ≤ y) (yd : y ≤ d)
    (h0 : 0 ≤ h) (hg : h ≤ g) (gd : g ≤ d) :
    h * (responseA d x y h + responseB d x y g) ≤ d * numerator d y h g ∧
      d * numerator d y h g ≤ g * (responseA d x y h + responseB d x y g) := by
  have a := responseA_nonnegative d x y h x0 y0 h0 (by omega)
  have b := responseB_nonnegative d x y g xd yd (by omega) gd
  have left := Int.mul_nonneg (show 0 ≤ g-h by omega) a
  have right := Int.mul_nonneg (show 0 ≤ g-h by omega) b
  constructor
  · apply Int.sub_nonneg.mp
    rw [lower_identity]
    exact left
  · apply Int.sub_nonneg.mp
    rw [upper_identity]
    exact right

/-- The positive taxon shares make the closed-response denominator positive. -/
theorem response_total_positive (d x y h g : Int)
    (d0 : 0 < d) (x0 : 0 ≤ x) (xd : x ≤ d) (y0 : 0 ≤ y) (yd : y ≤ d)
    (h0 : 0 < h) (hd : h < d) (g0 : 0 < g) (gd : g < d) :
    0 < responseA d x y h + responseB d x y g := by
  have a := responseA_nonnegative d x y h x0 y0 (by omega) (by omega)
  have b := responseB_nonnegative d x y g xd yd (by omega) (by omega)
  by_cases hx : 0 < x
  · have part := Int.mul_pos h0 hx
    have rest := Int.mul_nonneg (show 0 ≤ d-h by omega) y0
    unfold responseA at a ⊢
    omega
  · have xzero : x = 0 := by omega
    have part := Int.mul_pos g0 (show 0 < d-x by omega)
    have rest := Int.mul_nonneg (show 0 ≤ d-g by omega) (show 0 ≤ d-y by omega)
    unfold responseB at b ⊢
    omega

/-- Cross-multiplied form of the cover-dependent geometric identity. -/
theorem cover_identity (d x y h g : Int) :
    d * responseA d x y h = y * (responseA d x y h + responseB d x y g) +
      numerator d y h g * (x-y) := by
  simp only [numerator, responseA, responseB, Int.mul_add, Int.mul_sub, Int.sub_mul]
  simp only [Int.mul_comm, Int.mul_left_comm]
  simp only [Int.mul_add, Int.mul_sub]
  simp only [Int.mul_left_comm]
  omega

/-- Distinct anchor covers uniquely determine the weight numerator. -/
theorem weight_unique (d x y h g weight : Int) (distinct : x ≠ y)
    (equivalent : d * responseA d x y h =
      y * (responseA d x y h + responseB d x y g) + weight * (x-y)) :
    weight = numerator d y h g := by
  have nonzero : x-y ≠ 0 := by omega
  have equality := equivalent.symm.trans (cover_identity d x y h g)
  have product := Int.add_left_cancel equality
  exact Int.eq_of_mul_eq_mul_right nonzero product

/-- Bounds also hold when the two taxon-specific anchor shares are reversed. -/
theorem weight_bounds_reversed (d x y h g : Int)
    (x0 : 0 ≤ x) (xd : x ≤ d) (y0 : 0 ≤ y) (yd : y ≤ d)
    (g0 : 0 ≤ g) (gh : g ≤ h) (hd : h ≤ d) :
    g * (responseA d x y h + responseB d x y g) ≤ d * numerator d y h g ∧
      d * numerator d y h g ≤ h * (responseA d x y h + responseB d x y g) := by
  have a := responseA_nonnegative d x y h x0 y0 (by omega) hd
  have b := responseB_nonnegative d x y g xd yd g0 (by omega)
  have left := Int.mul_nonneg (show 0 ≤ h-g by omega) b
  have right := Int.mul_nonneg (show 0 ≤ h-g by omega) a
  have li := congrArg (fun value : Int => -value) (lower_identity d x y h g)
  have ui := congrArg (fun value : Int => -value) (upper_identity d x y h g)
  simp only [Int.neg_sub] at li ui
  rw [← Int.neg_mul, Int.neg_sub] at li ui
  constructor
  · apply Int.sub_nonneg.mp
    rw [ui]
    exact left
  · apply Int.sub_nonneg.mp
    rw [li]
    exact right

/-- Accepted exact inputs supply all positivity and range premises. -/
def check (d x y h g : Int) : Bool :=
  decide (0 < d ∧ 0 ≤ x ∧ x ≤ d ∧ 0 ≤ y ∧ y ≤ d ∧
    0 < h ∧ h < d ∧ 0 < g ∧ g < d)

theorem check_sound (d x y h g : Int) (accepted : check d x y h g = true) :
    0 < responseA d x y h + responseB d x y g ∧
    d * responseA d x y h = y * (responseA d x y h + responseB d x y g) +
      numerator d y h g * (x-y) ∧
    (if h ≤ g then
      h * (responseA d x y h + responseB d x y g) ≤ d * numerator d y h g ∧
      d * numerator d y h g ≤ g * (responseA d x y h + responseB d x y g)
     else
      g * (responseA d x y h + responseB d x y g) ≤ d * numerator d y h g ∧
      d * numerator d y h g ≤ h * (responseA d x y h + responseB d x y g)) := by
  simp only [check, decide_eq_true_eq] at accepted
  rcases accepted with ⟨d0, x0, xd, y0, yd, h0, hd, g0, gd⟩
  refine ⟨response_total_positive d x y h g d0 x0 xd y0 yd h0 hd g0 gd,
    cover_identity d x y h g, ?_⟩
  split
  · rename_i hg
    exact weight_bounds d x y h g x0 xd y0 yd (by omega) hg (by omega)
  · rename_i hg
    exact weight_bounds_reversed d x y h g x0 xd y0 yd (by omega) (by omega) (by omega)

/-- The executable accepts the returned fractions only when their exact
cross products agree with the responses and the denominators are positive. -/
def check_candidate (d x y h g cn cd wn wd : Int) : Bool :=
  check d x y h g && decide (0 < cd ∧ 0 < wd ∧
    cn * (responseA d x y h + responseB d x y g) = cd * responseA d x y h ∧
    wn * (responseA d x y h + responseB d x y g) = wd * numerator d y h g)

theorem check_candidate_sound (d x y h g cn cd wn wd : Int)
    (accepted : check_candidate d x y h g cn cd wn wd = true) :
    check d x y h g = true ∧ 0 < cd ∧ 0 < wd ∧
    cn * (responseA d x y h + responseB d x y g) = cd * responseA d x y h ∧
    wn * (responseA d x y h + responseB d x y g) = wd * numerator d y h g := by
  simpa only [check_candidate, Bool.and_eq_true, decide_eq_true_eq] using accepted

/-- Accepted rational output fractions satisfy the geometric identity. -/
theorem checked_candidate_identity (d x y h g cn cd wn wd : Int)
    (accepted : check_candidate d x y h g cn cd wn wd = true) :
    d*cn*wd = y*cd*wd + wn*cd*(x-y) := by
  have candidate := check_candidate_sound d x y h g cn cd wn wd accepted
  have positive := (check_sound d x y h g candidate.1).1
  have ca := candidate.2.2.2.1
  have wa := candidate.2.2.2.2
  apply Int.eq_of_mul_eq_mul_right (show responseA d x y h + responseB d x y g ≠ 0 by omega)
  calc
    (d*cn*wd) * (responseA d x y h + responseB d x y g) =
      (d*wd) * (cn * (responseA d x y h + responseB d x y g)) := by ac_rfl
    _ = (d*wd) * (cd * responseA d x y h) := by rw [ca]
    _ = (cd*wd) * (d * responseA d x y h) := by ac_rfl
    _ = (cd*wd) * (y * (responseA d x y h + responseB d x y g) +
        numerator d y h g * (x-y)) := by rw [cover_identity]
    _ = (y*cd*wd) * (responseA d x y h + responseB d x y g) +
        (cd*(x-y)) * (wd * numerator d y h g) := by
          rw [Int.mul_add]
          congr 1 <;> ac_rfl
    _ = (y*cd*wd) * (responseA d x y h + responseB d x y g) +
        (cd*(x-y)) * (wn * (responseA d x y h + responseB d x y g)) := by rw [wa]
    _ = (y*cd*wd + wn*cd*(x-y)) * (responseA d x y h + responseB d x y g) := by
          rw [Int.add_mul]
          congr 1 <;> ac_rfl

/-- An accepted rational weight lies between ordered anchor shares. -/
theorem checked_candidate_weight_bounds (d x y h g cn cd wn wd : Int)
    (accepted : check_candidate d x y h g cn cd wn wd = true) (ordered : h ≤ g) :
    h*wd ≤ d*wn ∧ d*wn ≤ g*wd := by
  have candidate := check_candidate_sound d x y h g cn cd wn wd accepted
  have positive := (check_sound d x y h g candidate.1).1
  have bounds := (check_sound d x y h g candidate.1).2.2
  rw [if_pos ordered] at bounds
  have wa := candidate.2.2.2.2
  have wd0 : 0 ≤ wd := by omega
  constructor
  · apply Int.le_of_mul_le_mul_right (a := responseA d x y h + responseB d x y g) (h := positive)
    calc
      (h*wd) * (responseA d x y h + responseB d x y g) =
          wd * (h * (responseA d x y h + responseB d x y g)) := by ac_rfl
      _ ≤ wd * (d * numerator d y h g) := Int.mul_le_mul_of_nonneg_left bounds.1 wd0
      _ = d * (wd * numerator d y h g) := by ac_rfl
      _ = d * (wn * (responseA d x y h + responseB d x y g)) := by rw [wa]
      _ = (d*wn) * (responseA d x y h + responseB d x y g) := by ac_rfl
  · apply Int.le_of_mul_le_mul_right (a := responseA d x y h + responseB d x y g) (h := positive)
    calc
      (d*wn) * (responseA d x y h + responseB d x y g) =
          d * (wn * (responseA d x y h + responseB d x y g)) := by ac_rfl
      _ = d * (wd * numerator d y h g) := by rw [wa]
      _ = wd * (d * numerator d y h g) := by ac_rfl
      _ ≤ wd * (g * (responseA d x y h + responseB d x y g)) :=
        Int.mul_le_mul_of_nonneg_left bounds.2 wd0
      _ = (g*wd) * (responseA d x y h + responseB d x y g) := by ac_rfl

/-- Every rational weight satisfying the cross-multiplied identity agrees with
the selected weight. A nonzero denominator is a premise of its interpretation. -/
theorem rational_weight_unique (d x y h g num den : Int) (distinct : x ≠ y)
    (equivalent : d * responseA d x y h * den =
      y * (responseA d x y h + responseB d x y g) * den +
        num * (responseA d x y h + responseB d x y g) * (x-y)) :
    num * (responseA d x y h + responseB d x y g) = numerator d y h g * den := by
  have original := congrArg (fun value : Int => value * den) (cover_identity d x y h g)
  simp only [Int.add_mul] at original
  have equality := equivalent.symm.trans original
  have cancel := Int.add_left_cancel equality
  have reordered : (num * (responseA d x y h + responseB d x y g)) * (x-y) =
      (numerator d y h g * den) * (x-y) := by
    simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using cancel
  exact Int.eq_of_mul_eq_mul_right (by omega) reordered

end Pollenomics.ClosedCover
