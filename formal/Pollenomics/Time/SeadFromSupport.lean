import Lean

namespace Pollenomics.SeadFromSupport

/-- Under the stated inclusive AD premise, BP reverses the year order. -/
theorem ad_from_iff_bp_at_most (year threshold : Int) :
    year ≥ threshold ↔ 1950 - year ≤ 1950 - threshold := by
  constructor <;> intro h <;> omega

/-- A one-sided bound intersects a closed integer phase without adding support. -/
theorem phase_intersection (lo hi bound tick : Int) :
    (lo ≤ tick ∧ tick ≤ hi ∧ tick ≤ bound) ↔
      (lo ≤ tick ∧ tick ≤ min hi bound) := by
  rw [Int.le_min]

/-- The intersection is empty exactly when its lower endpoint exceeds the bound. -/
theorem phase_empty_iff (lo hi bound : Int) (valid : lo ≤ hi) :
    (¬ ∃ tick : Int, lo ≤ tick ∧ tick ≤ hi ∧ tick ≤ bound) ↔ bound < lo := by
  constructor
  · intro empty
    by_cases h : bound < lo
    · exact h
    · have hl : lo ≤ bound := by omega
      exact False.elim (empty ⟨lo, by omega, valid, hl⟩)
  · intro above ⟨tick, hlo, _, hbound⟩
    omega

/-- A supported endpoint is the only compatible tick exactly when the phase begins there. -/
theorem phase_singleton_iff (lo hi bound : Int) (supported : lo ≤ bound ∧ bound ≤ hi) :
    (∀ tick : Int, lo ≤ tick ∧ tick ≤ hi ∧ tick ≤ bound → tick = bound) ↔ lo = bound := by
  constructor
  · intro unique
    exact unique lo ⟨by omega, by omega, supported.1⟩
  · intro equal tick h
    omega

structure Phase where
  lo : Int
  hi : Int
  bound : Int
  compatible : Bool
  compatibleHi : Int
  boundSupported : Bool
  otherCompatible : Bool
  excluded : Bool
  deriving Lean.FromJson

def valid (p : Phase) : Bool :=
  decide (p.lo ≤ p.hi ∧
    p.compatible = decide (p.lo ≤ p.bound) ∧
    p.compatibleHi = (if p.lo ≤ p.bound then min p.hi p.bound else 0) ∧
    p.boundSupported = decide (p.lo ≤ p.bound ∧ p.bound ≤ p.hi) ∧
    p.otherCompatible = decide (p.lo < p.bound) ∧
    p.excluded = decide (p.hi > p.bound))


/-- Each accepted row carries the exact finite intersection and exclusion flags. -/
theorem valid_sound (p : Phase) (accepted : valid p = true) :
    p.lo ≤ p.hi ∧
    p.compatible = decide (p.lo ≤ p.bound) ∧
    p.compatibleHi = (if p.lo ≤ p.bound then min p.hi p.bound else 0) ∧
    p.boundSupported = decide (p.lo ≤ p.bound ∧ p.bound ≤ p.hi) ∧
    p.otherCompatible = decide (p.lo < p.bound) ∧
    p.excluded = decide (p.hi > p.bound) := of_decide_eq_true accepted

end Pollenomics.SeadFromSupport
