import Lean

namespace Pollenomics.SeadWindow

/-- Closed integer bounds represent supplied record support only. -/
def covers (interval : Int × Int) (tick : Int) : Prop :=
  interval.1 ≤ tick ∧ tick ≤ interval.2

def clip (interval : Int × Int) (lower upper : Int) : Option (Int × Int) :=
  if lower ≤ upper ∧ interval.1 ≤ upper ∧ lower ≤ interval.2 then
    some (max interval.1 lower, min interval.2 upper)
  else none

def clipAll (intervals : List (Int × Int)) (lower upper : Int) : List (Int × Int) :=
  intervals.filterMap (fun interval => clip interval lower upper)

def support (intervals : List (Int × Int)) (tick : Int) : Prop :=
  ∃ interval ∈ intervals, covers interval tick

theorem clip_exact (interval : Int × Int) (lower upper tick : Int) :
    (∃ result, clip interval lower upper = some result ∧ covers result tick) ↔
      covers interval tick ∧ lower ≤ tick ∧ tick ≤ upper := by
  rcases interval with ⟨lo, hi⟩
  by_cases h : lower ≤ upper ∧ lo ≤ upper ∧ lower ≤ hi
  · have selected : clip (lo, hi) lower upper = some (max lo lower, min hi upper) := by
      simp [clip, h]
    constructor
    · rintro ⟨result, equal, bounded⟩
      rw [selected] at equal
      cases equal
      simp only [covers, Int.max_le, Int.le_min] at bounded
      exact ⟨⟨bounded.1.1, bounded.2.1⟩, bounded.1.2, bounded.2.2⟩
    · rintro ⟨⟨lowerPhase, upperPhase⟩, lowerWindow, upperWindow⟩
      refine ⟨(max lo lower, min hi upper), selected, ?_⟩
      simp only [covers, Int.max_le, Int.le_min]
      exact ⟨⟨lowerPhase, lowerWindow⟩, upperPhase, upperWindow⟩
  · constructor
    · rintro ⟨result, equal, _⟩
      have absent : clip (lo, hi) lower upper = none := by simp [clip, h]
      rw [absent] at equal
      contradiction
    · rintro ⟨within, lowerBound, upperBound⟩
      unfold covers at within
      simp only at within
      have impossible : lower ≤ upper ∧ lo ≤ upper ∧ lower ≤ hi := by
        constructor
        · omega
        · constructor <;> omega
      exact False.elim (h impossible)

theorem clipAll_exact (intervals : List (Int × Int)) (lower upper tick : Int) :
    support (clipAll intervals lower upper) tick ↔
      support intervals tick ∧ lower ≤ tick ∧ tick ≤ upper := by
  simp only [support, clipAll, List.mem_filterMap]
  constructor
  · rintro ⟨result, ⟨interval, member, resultEq⟩, resultCovers⟩
    have exactResult := (clip_exact interval lower upper tick).mp ⟨result, resultEq, resultCovers⟩
    exact ⟨⟨interval, member, exactResult.1⟩, exactResult.2⟩
  · rintro ⟨⟨interval, member, intervalCovers⟩, lowerBound, upperBound⟩
    obtain ⟨result, resultEq, resultCovers⟩ :=
      (clip_exact interval lower upper tick).mpr ⟨intervalCovers, lowerBound, upperBound⟩
    exact ⟨result, ⟨interval, member, resultEq⟩, resultCovers⟩

/-- A receipt binds the supplied window and every reported clipped interval. -/
def check (intervals : List (Int × Int)) (lower upper : Int)
    (reported : List (Int × Int)) : Bool :=
  decide (lower ≤ upper) && intervals.all (fun interval => decide (interval.1 ≤ interval.2)) &&
    decide (reported = clipAll intervals lower upper)

theorem check_sound (intervals : List (Int × Int)) (lower upper : Int)
    (reported : List (Int × Int)) (accepted : check intervals lower upper reported = true) :
    lower ≤ upper ∧ (∀ interval ∈ intervals, interval.1 ≤ interval.2) ∧
      ∀ tick, support reported tick ↔
        support intervals tick ∧ lower ≤ tick ∧ tick ≤ upper := by
  simp only [check, Bool.and_eq_true, decide_eq_true_eq] at accepted
  refine ⟨accepted.1.1, ?_, ?_⟩
  · intro interval member
    have valid := (List.all_eq_true.mp accepted.1.2) interval member
    simpa only [decide_eq_true_eq] using valid
  · rw [accepted.2]
    exact clipAll_exact intervals lower upper


end Pollenomics.SeadWindow
