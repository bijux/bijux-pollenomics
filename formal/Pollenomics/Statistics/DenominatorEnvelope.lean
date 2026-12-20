import Lean

namespace Pollenomics.DenominatorEnvelope

/-- A represented pair of oriented first and second denominators. -/
structure Point where
  first : Nat
  second : Nat
  deriving Lean.FromJson, DecidableEq

def add (x y : Point) : Point := ⟨x.first + y.first, x.second + y.second⟩

def advance (states : List Point) (addition : Point) : List Point :=
  states ++ states.map (fun x => add x addition)

/-- Each input point has the same first denominator and no smaller second bound. -/
def Dominates (states upper : List Point) : Prop :=
  ∀ x ∈ states, ∃ y ∈ upper, x.first = y.first ∧ x.second ≤ y.second

/-- Dominance survives both excluding and including one shared label. -/
theorem advance_dominates (states upper : List Point) (addition : Point)
    (h : Dominates states upper) :
    Dominates (advance states addition) (advance upper addition) := by
  intro x hx
  rcases List.mem_append.mp hx with m | m
  · obtain ⟨y, hy, he, hl⟩ := h x m
    exact ⟨y, List.mem_append_left _ hy, he, hl⟩
  · obtain ⟨q, hq, rfl⟩ := List.mem_map.mp m
    obtain ⟨y, hy, he, hl⟩ := h q hq
    exact ⟨add y addition, List.mem_append_right _ (List.mem_map.mpr ⟨y, hy, rfl⟩),
      by simp only [add, he], Nat.add_le_add_right hl _⟩

/-- Exact cleared threshold for an oriented increase. -/
def Rise (oldCount newCount thresholdNum thresholdDen : Nat) (p : Point) : Prop :=
  thresholdDen * oldCount * p.second + thresholdNum * p.first * p.second ≤
    thresholdDen * newCount * p.first

instance (oldCount newCount thresholdNum thresholdDen : Nat) (p : Point) :
    Decidable (Rise oldCount newCount thresholdNum thresholdDen p) := by
  unfold Rise
  infer_instance

/-- An upper second bound passing the threshold certifies every dominated point. -/
theorem transfer (states upper : List Point) (oldCount newCount thresholdNum thresholdDen : Nat)
    (dom : Dominates states upper)
    (ok : ∀ y ∈ upper, Rise oldCount newCount thresholdNum thresholdDen y) :
    ∀ x ∈ states, Rise oldCount newCount thresholdNum thresholdDen x := by
  intro x hx
  obtain ⟨y, hy, he, hl⟩ := dom x hx
  unfold Rise
  rw [he]
  exact Nat.le_trans (Nat.add_le_add (Nat.mul_le_mul_left _ hl)
    (Nat.mul_le_mul_left _ hl)) (ok y hy)

abbrev Envelope := Array (Option Nat)

/-- A point lies below the indexed upper bound at its first coordinate. -/
def Covered (envelope : Envelope) (p : Point) : Prop :=
  ∃ b, envelope[p.first]? = some (some b) ∧ p.second ≤ b

def admits (envelope : Envelope) (index bound : Nat) : Bool :=
  match envelope[index]? with
  | some (some value) => decide (bound ≤ value)
  | _ => false

theorem admits_sound (envelope : Envelope) (index bound : Nat)
    (accepted : admits envelope index bound = true) :
    ∃ value, envelope[index]? = some (some value) ∧ bound ≤ value := by
  unfold admits at accepted
  cases h : envelope[index]? with
  | none => simp [h] at accepted
  | some option =>
    cases option with
    | none => simp [h] at accepted
    | some value =>
      refine ⟨value, rfl, ?_⟩
      simpa [h] using accepted

def stepCheck (previous next : Envelope) (addition : Point) : Bool :=
  (List.range previous.size).all fun index =>
    match previous[index]? with
    | some (some value) =>
      admits next index value &&
        admits next (index + addition.first) (value + addition.second)
    | _ => true

/-- The checked next envelope covers both successors of every covered point. -/
theorem stepCheck_sound (previous next : Envelope) (addition p : Point)
    (accepted : stepCheck previous next addition = true)
    (covered : Covered previous p) : Covered next p ∧ Covered next (add p addition) := by
  obtain ⟨value, previousAt, bound⟩ := covered
  have within : p.first < previous.size := by
    have existsIndex := Array.getElem?_eq_some_iff.mp previousAt
    obtain ⟨valid, _⟩ := existsIndex
    exact valid
  have entry := (List.all_eq_true.mp accepted) p.first (List.mem_range.mpr within)
  simp [previousAt, Bool.and_eq_true] at entry
  obtain ⟨stay, stayAt, stayBound⟩ := admits_sound next p.first value entry.1
  obtain ⟨moved, movedAt, movedBound⟩ := admits_sound next (p.first + addition.first)
    (value + addition.second) entry.2
  constructor
  · exact ⟨stay, stayAt, Nat.le_trans bound stayBound⟩
  · exact ⟨moved, movedAt, Nat.le_trans (Nat.add_le_add_right bound _) movedBound⟩

def finalCheck (envelope : Envelope) (oldCount newCount thresholdNum thresholdDen : Nat) : Bool :=
  (List.range envelope.size).all fun index =>
    match envelope[index]? with
    | some (some value) => decide (Rise oldCount newCount thresholdNum thresholdDen ⟨index, value⟩)
    | _ => true

/-- Passing an upper envelope proves the threshold for every covered point. -/
theorem finalCheck_sound (envelope : Envelope) (p : Point)
    (oldCount newCount thresholdNum thresholdDen : Nat)
    (accepted : finalCheck envelope oldCount newCount thresholdNum thresholdDen = true)
    (covered : Covered envelope p) : Rise oldCount newCount thresholdNum thresholdDen p := by
  obtain ⟨value, atIndex, bound⟩ := covered
  have within : p.first < envelope.size := by
    obtain ⟨valid, _⟩ := Array.getElem?_eq_some_iff.mp atIndex
    exact valid
  have entry := (List.all_eq_true.mp accepted) p.first (List.mem_range.mpr within)
  simp [atIndex] at entry
  unfold Rise
  exact Nat.le_trans (Nat.add_le_add (Nat.mul_le_mul_left _ bound)
    (Nat.mul_le_mul_left _ bound)) entry

/-- Mathematical subset expansion; it is used in proofs, not computed by the checker. -/
def reachable (states : List Point) : List Point → List Point
  | [] => states
  | label :: rest => reachable (advance states label) rest

def chainCheck (current : Envelope) (oldCount newCount thresholdNum thresholdDen : Nat) :
    List Point → List Envelope → Bool
  | [], [] => finalCheck current oldCount newCount thresholdNum thresholdDen
  | label :: labels, next :: rest =>
      stepCheck current next label && chainCheck next oldCount newCount thresholdNum thresholdDen labels rest
  | _, _ => false

/-- Validated envelopes cover every shared-label subset, including repeated
contributions at distinct labels, without enumerating the exponential family. -/
theorem chainCheck_sound (additions : List Point) (current : Envelope) (states : List Point)
    (stages : List Envelope) (oldCount newCount thresholdNum thresholdDen : Nat)
    (covered : ∀ p ∈ states, Covered current p)
    (accepted : chainCheck current oldCount newCount thresholdNum thresholdDen additions stages = true) :
    ∀ p ∈ reachable states additions, Rise oldCount newCount thresholdNum thresholdDen p := by
  induction additions generalizing current states stages with
  | nil =>
    cases stages with
    | nil =>
      intro p member
      exact finalCheck_sound current p oldCount newCount thresholdNum thresholdDen accepted (covered p member)
    | cons _ _ => simp [chainCheck] at accepted
  | cons addition rest inductionHyp =>
    cases stages with
    | nil => simp [chainCheck] at accepted
    | cons next following =>
      simp only [chainCheck, Bool.and_eq_true] at accepted
      have nextCovered : ∀ p ∈ advance states addition, Covered next p := by
        intro p member
        rcases List.mem_append.mp member with original | changed
        · exact (stepCheck_sound current next addition p accepted.1 (covered p original)).1
        · obtain ⟨source, sourceMember, rfl⟩ := List.mem_map.mp changed
          exact (stepCheck_sound current next addition source accepted.1 (covered source sourceMember)).2
      exact inductionHyp next (advance states addition) following nextCovered accepted.2

structure PassRequest where
  start : Point
  additions : List Point
  envelopes : List Envelope
  oldCount : Nat
  newCount : Nat
  thresholdNum : Nat
  thresholdDen : Nat
  deriving Lean.FromJson

def passCheck (r : PassRequest) : Bool :=
  decide (0 < r.start.first ∧ 0 < r.start.second ∧
    r.oldCount ≤ r.start.first ∧ r.newCount ≤ r.start.second ∧
    0 < r.thresholdNum ∧ 0 < r.thresholdDen ∧ r.additions.length ≤ 256) &&
  r.envelopes.all (fun e => decide (e.size ≤ 100000)) &&
  match r.envelopes with
  | [] => false
  | first :: stages => admits first r.start.first r.start.second &&
      chainCheck first r.oldCount r.newCount r.thresholdNum r.thresholdDen r.additions stages

/-- A passing certificate establishes the threshold for every subset of the
represented optional labels, including an empty or complete selection. -/
theorem passCheck_sound (r : PassRequest) (accepted : passCheck r = true) :
    ∀ p ∈ reachable [r.start] r.additions,
      Rise r.oldCount r.newCount r.thresholdNum r.thresholdDen p := by
  unfold passCheck at accepted
  simp only [Bool.and_eq_true, decide_eq_true_eq] at accepted
  cases h : r.envelopes with
  | nil => simp [h] at accepted
  | cons first stages =>
    simp [h, Bool.and_eq_true] at accepted
    obtain ⟨upper, atStart, bound⟩ := admits_sound first r.start.first r.start.second accepted.2.1
    have init : ∀ p ∈ [r.start], Covered first p := by
      intro p hp
      simp only [List.mem_singleton] at hp
      subst p
      exact ⟨upper, atStart, bound⟩
    exact chainCheck_sound r.additions first [r.start] stages r.oldCount r.newCount
      r.thresholdNum r.thresholdDen init accepted.2.2

theorem advance_mono (s t : List Point) (addition : Point)
    (included : ∀ p ∈ s, p ∈ t) :
    ∀ p ∈ advance s addition, p ∈ advance t addition := by
  intro p member
  rcases List.mem_append.mp member with old | changed
  · exact List.mem_append_left _ (included p old)
  · obtain ⟨q, hq, rfl⟩ := List.mem_map.mp changed
    exact List.mem_append_right _ (List.mem_map.mpr ⟨q, included q hq, rfl⟩)

theorem reachable_mono (additions : List Point) (s t : List Point)
    (included : ∀ p ∈ s, p ∈ t) :
    ∀ p ∈ reachable s additions, p ∈ reachable t additions := by
  induction additions generalizing s t with
  | nil => exact included
  | cons addition rest inductionHyp =>
    exact inductionHyp (advance s addition) (advance t addition) (advance_mono s t addition included)

/-- One Boolean per label chooses one common subset. -/
def applyMask (start : Point) : List Point → List Bool → Option Point
  | [], [] => some start
  | label :: labels, bit :: bits => applyMask (if bit then add start label else start) labels bits
  | _, _ => none

theorem mask_reachable (additions : List Point) (start result : Point) (mask : List Bool)
    (chosen : applyMask start additions mask = some result) :
    result ∈ reachable [start] additions := by
  induction additions generalizing start mask with
  | nil =>
    cases mask with
    | nil => simpa [applyMask, reachable] using chosen.symm
    | cons _ _ => simp [applyMask] at chosen
  | cons label labels inductionHyp =>
    cases mask with
    | nil => simp [applyMask] at chosen
    | cons bit bits =>
      cases bit with
      | false =>
        have member := inductionHyp start bits chosen
        apply reachable_mono labels [start] (advance [start] label) ?_ result member
        intro q hq
        simp only [List.mem_singleton] at hq
        subst q
        exact List.mem_append_left _ (by simp)
      | true =>
        have member := inductionHyp (add start label) bits chosen
        apply reachable_mono labels [add start label] (advance [start] label) ?_ result member
        intro q hq
        simp only [List.mem_singleton] at hq
        subst q
        exact List.mem_append_right _ (List.mem_map.mpr ⟨start, by simp, rfl⟩)

structure FailRequest where
  start : Point
  additions : List Point
  mask : List Bool
  result : Point
  oldCount : Nat
  newCount : Nat
  thresholdNum : Nat
  thresholdDen : Nat
  deriving Lean.FromJson

def failCheck (r : FailRequest) : Bool :=
  decide (0 < r.start.first ∧ 0 < r.start.second ∧
    r.oldCount ≤ r.start.first ∧ r.newCount ≤ r.start.second ∧
    0 < r.thresholdNum ∧ 0 < r.thresholdDen ∧ r.additions.length ≤ 256 ∧
    applyMask r.start r.additions r.mask = some r.result ∧
    ¬ Rise r.oldCount r.newCount r.thresholdNum r.thresholdDen r.result)

/-- A failing certificate names one actually attainable common-label subset. -/
theorem failCheck_sound (r : FailRequest) (accepted : failCheck r = true) :
    r.result ∈ reachable [r.start] r.additions ∧
      ¬ Rise r.oldCount r.newCount r.thresholdNum r.thresholdDen r.result := by
  unfold failCheck at accepted
  have valid := of_decide_eq_true accepted
  exact ⟨mask_reachable r.additions r.start r.result r.mask valid.2.2.2.2.2.2.2.1,
    valid.2.2.2.2.2.2.2.2⟩

end Pollenomics.DenominatorEnvelope
