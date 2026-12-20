import Pollenomics.Time.FiniteMoment
namespace Pollenomics.ConditionalMoment
open Pollenomics.FiniteMoment

def adverse : List Int → Int
  | [] => 0
  | x :: xs => (if x ≤ 0 then 1 else 0) + adverse xs

theorem centered_sum (xs : List Int) (m : Int) :
    (xs.map (fun x => m - x)).sum = m * xs.length - xs.sum := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.map_cons, List.sum_cons, List.length_cons, Int.natCast_add,
      Int.natCast_one, Int.mul_add, Int.mul_one, ih]
    omega

theorem adverse_identity (xs : List Int) (m : Int) :
    tail m (xs.map (fun x => m - x)) = adverse xs := by
  induction xs with
  | nil => simp [tail, adverse]
  | cons x xs ih =>
    simp only [List.map_cons, tail, adverse, ih]
    by_cases hx : x ≤ 0
    · have hmx : m ≤ m - x := by omega
      simp [hx, hmx]
    · have hmx : ¬ m ≤ m - x := by omega
      simp [hx, hmx]

theorem shifted_adverse_five_percent (xs : List Int) (m v : Int)
    (hm : 0 < m) (hv : 0 ≤ v) (hn : 0 < (xs.length : Int))
    (mean : xs.sum = m * xs.length)
    (variance : squares (xs.map (fun x => m - x)) ≤ v * xs.length)
    (screen : 19 * v ≤ m*m) : 20 * adverse xs ≤ xs.length := by
  have centered_sum_zero : (xs.map (fun x => m - x)).sum = 0 := by
    rw [centered_sum, mean, Int.sub_self]
  have h := centered (xs.map (fun x => m - x)) m v hm hv centered_sum_zero (by simpa using variance)
  rw [List.length_map, adverse_identity] at h
  have factor_pos : 0 < m*m + v := by
    have mm := Int.mul_pos hm hm
    omega
  have margin : 20*v ≤ m*m+v := by omega
  have p := Int.mul_le_mul_of_nonneg_left h (by decide : (0 : Int) ≤ 20)
  have q := Int.mul_le_mul_of_nonneg_right margin (Int.le_of_lt hn)
  have bound : (20 * adverse xs) * (m*m+v) ≤ (xs.length : Int) * (m*m+v) := by
    calc
      (20 * adverse xs) * (m*m+v) = 20 * (adverse xs * (m*m+v)) := by ac_rfl
      _ ≤ 20 * (v * xs.length) := p
      _ = (20*v) * xs.length := by ac_rfl
      _ ≤ (m*m+v) * xs.length := q
      _ = (xs.length : Int) * (m*m+v) := by ac_rfl
  apply Int.le_of_not_gt
  intro hlt
  have neg := Int.mul_lt_mul_of_pos_right hlt factor_pos
  omega


/-- Integer multiplicities represent rational weights by explicit repetition. -/
def expand (atoms : List (Int × Nat)) : List Int :=
  atoms.flatMap (fun atom => List.replicate atom.2 atom.1)

/-- The shifted bound applies to the actual repeated weighted atom roster. -/
theorem weighted_adverse_five_percent (atoms : List (Int × Nat)) (m v : Int)
    (hm : 0 < m) (hv : 0 ≤ v) (hn : 0 < ((expand atoms).length : Int))
    (mean : (expand atoms).sum = m * (expand atoms).length)
    (variance : squares ((expand atoms).map (fun x => m - x)) ≤ v * (expand atoms).length)
    (screen : 19 * v ≤ m*m) :
    20 * adverse (expand atoms) ≤ (expand atoms).length :=
  shifted_adverse_five_percent (expand atoms) m v hm hv hn mean variance screen

/-- A nonnegative remaining count component cannot lower the fixed floor. -/
theorem fixed_floor_persists (floor baseline remaining : Int)
    (h : baseline < 4 * floor) (hr : 0 ≤ remaining) :
    baseline < 4 * (floor + remaining) := by omega

/-- Decisions use common squared units, with strict floor and inclusive tail rules. -/
def screenCheck (mean variance floor baseline : Int) (tailFlag floorFlag : Bool) : Bool :=
  decide (0 ≤ mean ∧ 0 ≤ variance ∧ 0 ≤ floor ∧ 0 ≤ baseline ∧
    tailFlag = decide (0 < mean ∧ 19 * variance ≤ mean * mean) ∧
    floorFlag = decide (baseline < 4 * floor))

/-- A checked lower mean magnitude bounds the same finite-law adverse tail. -/
theorem checked_tail (atoms : List (Int × Nat)) (m v floor baseline actualMean : Int)
    (floorFlag : Bool) (hn : 0 < ((expand atoms).length : Int))
    (mean : (expand atoms).sum = actualMean * (expand atoms).length)
    (variance : squares ((expand atoms).map (fun x => actualMean - x)) ≤ v * (expand atoms).length)
    (lowerMean : m ≤ actualMean)
    (checked : screenCheck m v floor baseline true floorFlag = true) :
    20 * adverse (expand atoms) ≤ (expand atoms).length := by
  unfold screenCheck at checked
  have constraints := of_decide_eq_true checked
  have flag : true = decide (0 < m ∧ 19 * v ≤ m*m) := constraints.2.2.2.2.1
  have screening := of_decide_eq_true flag.symm
  have actualPositive : 0 < actualMean := by omega
  have left := Int.mul_le_mul_of_nonneg_right lowerMean (Int.le_of_lt screening.1)
  have right := Int.mul_le_mul_of_nonneg_left lowerMean (Int.le_of_lt actualPositive)
  have squareOrder : m*m ≤ actualMean*actualMean := by
    omega
  exact weighted_adverse_five_percent atoms actualMean v actualPositive constraints.2.1 hn mean variance
    (by omega)

/-- Refine the source scale to any positive common denominator before binding atoms. -/
theorem checked_refined_tail (atoms : List (Int × Nat))
    (m v floor baseline actualMean factor : Int) (floorFlag : Bool)
    (factorPositive : 0 < factor) (hn : 0 < ((expand atoms).length : Int))
    (mean : (expand atoms).sum = actualMean * (expand atoms).length)
    (variance : squares ((expand atoms).map (fun x => actualMean - x)) ≤
      (v * (factor*factor)) * (expand atoms).length)
    (lowerMean : m * factor ≤ actualMean)
    (checked : screenCheck m v floor baseline true floorFlag = true) :
    20 * adverse (expand atoms) ≤ (expand atoms).length := by
  unfold screenCheck at checked
  have constraints := of_decide_eq_true checked
  have flag : true = decide (0 < m ∧ 19 * v ≤ m*m) := constraints.2.2.2.2.1
  have screening := of_decide_eq_true flag.symm
  have scaledPositive : 0 < m*factor := Int.mul_pos screening.1 factorPositive
  have actualPositive : 0 < actualMean := by omega
  have factorSquare : 0 < factor*factor := Int.mul_pos factorPositive factorPositive
  have scaledScreen := Int.mul_le_mul_of_nonneg_right screening.2 (Int.le_of_lt factorSquare)
  have left := Int.mul_le_mul_of_nonneg_right lowerMean (Int.le_of_lt scaledPositive)
  have right := Int.mul_le_mul_of_nonneg_left lowerMean (Int.le_of_lt actualPositive)
  have squareOrder : (m*factor)*(m*factor) ≤ actualMean*actualMean := by omega
  have factorRearrange : (19*v)*(factor*factor) = 19*(v*(factor*factor)) := by ac_rfl
  have meanRearrange : (m*m)*(factor*factor) = (m*factor)*(m*factor) := by ac_rfl
  rw [factorRearrange, meanRearrange] at scaledScreen
  have varianceNonnegative : 0 ≤ v*(factor*factor) :=
    Int.mul_nonneg constraints.2.1 (Int.le_of_lt factorSquare)
  exact weighted_adverse_five_percent atoms actualMean (v*(factor*factor))
    actualPositive varianceNonnegative hn mean variance (by omega)

/-- A checked conservative floor remains strict for every larger actual floor. -/
theorem checked_floor (m v floor baseline actualFloor actualBaseline remaining : Int)
    (tailFlag : Bool) (hr : 0 ≤ remaining)
    (floorLower : floor ≤ actualFloor) (baselineUpper : actualBaseline ≤ baseline)
    (checked : screenCheck m v floor baseline tailFlag true = true) :
    actualBaseline < 4 * (actualFloor + remaining) := by
  unfold screenCheck at checked
  have constraints := of_decide_eq_true checked
  have flag : true = decide (baseline < 4 * floor) := constraints.2.2.2.2.2
  have strict := fixed_floor_persists floor baseline remaining (of_decide_eq_true flag.symm) hr
  omega

end Pollenomics.ConditionalMoment
