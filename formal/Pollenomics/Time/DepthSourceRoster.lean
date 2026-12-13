import Pollenomics.Time.CommonIntercept
import Pollenomics.Time.RationalDepthBridge
namespace Pollenomics.DepthSourceRoster
open Pollenomics.CommonIntercept Pollenomics.RationalBounds

def pairOf (a b : Row) (scale : Int) : SlopePair :=
  let depth := b.depth - a.depth
  let lower := b.lower - a.upper
  let upper := b.upper - a.lower
  { depth := depth, lowerNumerator := lower, upperNumerator := upper,
    lowerScaled := lower * scale / depth, upperScaled := upper * scale / depth }

def pairList (rows : List Row) (scale : Int) : List SlopePair :=
  rows.flatMap fun a => (rows.filter (fun b => decide (a.depth < b.depth))).map (fun b => pairOf a b scale)

theorem pairList_complete (rows : List Row) (scale : Int) (a b : Row)
    (ha : a ∈ rows) (hb : b ∈ rows) (before : a.depth < b.depth) :
    pairOf a b scale ∈ pairList rows scale := by
  simp only [pairList, List.mem_flatMap, List.mem_map, List.mem_filter, decide_eq_true_eq]
  exact ⟨a, ha, b, ⟨hb, before⟩, rfl⟩

theorem pairList_sound (rows : List Row) (scale : Int) (pair : SlopePair)
    (member : pair ∈ pairList rows scale) :
    ∃ a ∈ rows, ∃ b ∈ rows, a.depth < b.depth ∧ pairOf a b scale = pair := by
  simp only [pairList, List.mem_flatMap, List.mem_map, List.mem_filter, decide_eq_true_eq] at member
  obtain ⟨a, ha, b, ⟨hb, before⟩, eq⟩ := member
  exact ⟨a, ha, b, hb, before, eq⟩

/-- When the checker builds all pairs itself, its slope decision quantifies
over the full supplied row roster, not an externally selected subset. -/
theorem roster_slope (rows : List Row) (scale maximum minimum : Int) (compatible : Bool)
    (accepted : sourceCheck (pairList rows scale) scale maximum minimum compatible = true) :
    compatible = true ↔ ∃ p q : Int, 0 ≤ p ∧ 0 < q ∧
      ∀ a ∈ rows, ∀ b ∈ rows, a.depth < b.depth →
        (b.lower - a.upper)*q ≤ p*(b.depth-a.depth) ∧
        p*(b.depth-a.depth) ≤ (b.upper-a.lower)*q := by
  rw [sourceCheck_sound _ _ _ _ _ accepted]
  constructor
  · rintro ⟨p,q,hp,hq,all⟩
    refine ⟨p,q,hp,hq,?_⟩
    intro a ha b hb before
    have h := all (pairOf a b scale) (pairList_complete rows scale a b ha hb before)
    simpa only [pairOf] using h
  · rintro ⟨p,q,hp,hq,all⟩
    refine ⟨p,q,hp,hq,?_⟩
    intro pair member
    obtain ⟨a,ha,b,hb,before,eq⟩ := pairList_sound rows scale pair member
    rw [← eq]
    simpa only [pairOf] using all a ha b hb before
def rosterValid (rows : List Row) : Prop :=
  rows ≠ [] ∧ rows.Nodup ∧ (∀ row ∈ rows, row.lower ≤ row.upper) ∧
    (∀ a ∈ rows, ∀ b ∈ rows, a.depth = b.depth → a = b)

instance (rows : List Row) : Decidable (rosterValid rows) := by
  unfold rosterValid
  infer_instance

def rosterCheck (rows : List Row) (scale maximum minimum : Int) (compatible : Bool) : Bool :=
  decide (rosterValid rows) && sourceCheck (pairList rows scale) scale maximum minimum compatible

/-- The checked complete supplied roster admits a common intercept for some
nonnegative rational slope exactly when the extrema certificate says so. -/
theorem roster_intercept (rows : List Row) (scale maximum minimum : Int) (compatible : Bool)
    (accepted : rosterCheck rows scale maximum minimum compatible = true) :
    compatible = true ↔ ∃ p q c : Int, 0 ≤ p ∧ 0 < q ∧
      ∀ row ∈ rows, lowerIntercept row p q ≤ c ∧ c ≤ upperIntercept row p q := by
  simp only [rosterCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have v := accepted.1
  rw [roster_slope rows scale maximum minimum compatible accepted.2]
  constructor
  · rintro ⟨p,q,hp,hq,bounds⟩
    obtain ⟨c, fit⟩ := (pairwise_common_intercept rows p q v.1 hq v.2.2.1 v.2.2.2).mp bounds
    exact ⟨p,q,c,hp,hq,fit⟩
  · rintro ⟨p,q,c,hp,hq,fit⟩
    refine ⟨p,q,hp,hq,?_⟩
    exact (pairwise_common_intercept rows p q v.1 hq v.2.2.1 v.2.2.2).mpr ⟨c,fit⟩
structure RawRow where
  depthNumerator : Int
  depthDenominator : Int
  depthScaled : Int
  lower : Int
  upper : Int
  deriving Lean.FromJson

def rawValid (row : RawRow) (depthScale : Int) : Prop :=
  0 < row.depthDenominator ∧ row.depthScaled * row.depthDenominator = row.depthNumerator * depthScale

instance (row : RawRow) (depthScale : Int) : Decidable (rawValid row depthScale) := by
  unfold rawValid
  infer_instance

def representedRow (row : RawRow) (depthScale : Int) : Row :=
  { depth := row.depthScaled, lower := row.lower * depthScale, upper := row.upper * depthScale }

def rawCheck (rows : List RawRow) (depthScale scale maximum minimum : Int) (compatible : Bool) : Bool :=
  decide (0 < depthScale ∧ ∀ row ∈ rows, rawValid row depthScale) &&
    rosterCheck (rows.map (fun row => representedRow row depthScale)) scale maximum minimum compatible

/-- Exact decoded depth scaling, complete generated pair roster and a common
rational intercept are connected for the actual supplied source rows. -/
theorem raw_intercept (rows : List RawRow) (depthScale scale maximum minimum : Int) (compatible : Bool)
    (accepted : rawCheck rows depthScale scale maximum minimum compatible = true) :
    (0 < depthScale ∧ (∀ row ∈ rows, rawValid row depthScale)) ∧
      (compatible = true ↔ ∃ p q c : Int, 0 ≤ p ∧ 0 < q ∧
        ∀ row ∈ rows,
          (row.lower * depthScale)*q - p*row.depthScaled ≤ c ∧
          c ≤ (row.upper * depthScale)*q - p*row.depthScaled) := by
  simp only [rawCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  refine ⟨accepted.1, ?_⟩
  have proof := roster_intercept (rows.map (fun row => representedRow row depthScale)) scale maximum minimum compatible accepted.2
  rw [proof]
  constructor
  · rintro ⟨p,q,c,hp,hq,fit⟩
    refine ⟨p,q,c,hp,hq,?_⟩
    intro row member
    have h := fit (representedRow row depthScale) (List.mem_map.mpr ⟨row, member, rfl⟩)
    simpa only [lowerIntercept, upperIntercept, representedRow] using h
  · rintro ⟨p,q,c,hp,hq,fit⟩
    refine ⟨p,q,c,hp,hq,?_⟩
    intro row member
    obtain ⟨source, present, rfl⟩ := List.mem_map.mp member
    simpa only [lowerIntercept, upperIntercept, representedRow] using fit source present
end Pollenomics.DepthSourceRoster
