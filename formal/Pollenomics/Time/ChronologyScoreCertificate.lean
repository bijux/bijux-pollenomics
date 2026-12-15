import Pollenomics.Time.ChronologyScorePotential

namespace Pollenomics.ChronologyScore

structure Certificate where
  weights : List Int
  lower : List Int
  upper : List Int
  starts : List Nat
  finals : List Nat
  edges : List (Nat × Nat)
  minimum : Int
  maximum : Int
  deriving Lean.FromJson, Repr

def valueAt (values : List Int) (index : Nat) : Int := values[index]?.getD 0

def boundsCheck (c : Certificate) : Bool :=
  decide (c.lower.length = c.weights.length ∧ c.upper.length = c.weights.length) &&
    c.starts.all (fun n => decide (n < c.weights.length ∧
      valueAt c.lower n ≤ valueAt c.weights n ∧ valueAt c.weights n ≤ valueAt c.upper n)) &&
    c.edges.all (fun e => decide (e.1 < c.weights.length ∧ e.2 < c.weights.length ∧
      valueAt c.lower e.2 ≤ valueAt c.lower e.1 + valueAt c.weights e.2 ∧
      valueAt c.upper e.1 + valueAt c.weights e.2 ≤ valueAt c.upper e.2)) &&
    c.finals.all (fun n => decide (n < c.weights.length ∧
      c.minimum ≤ valueAt c.lower n ∧ valueAt c.upper n ≤ c.maximum))

theorem checked_bounds (c : Certificate) (accepted : boundsCheck c = true)
    (last : Nat) (nodes : List Nat)
    (path : Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) last nodes)
    (terminal : last ∈ c.finals) :
    c.minimum ≤ cost (valueAt c.weights) nodes ∧ cost (valueAt c.weights) nodes ≤ c.maximum := by
  simp only [boundsCheck, Bool.and_eq_true] at accepted
  have startLower : ∀ n, n ∈ c.starts → valueAt c.lower n ≤ valueAt c.weights n := by
    intro n member
    have h := (List.all_eq_true.mp accepted.1.1.2) n member
    simp only [decide_eq_true_eq] at h
    exact h.2.1
  have startUpper : ∀ n, n ∈ c.starts → valueAt c.weights n ≤ valueAt c.upper n := by
    intro n member
    have h := (List.all_eq_true.mp accepted.1.1.2) n member
    simp only [decide_eq_true_eq] at h
    exact h.2.2
  have edgeLower : ∀ a b, (a,b) ∈ c.edges → valueAt c.lower b ≤ valueAt c.lower a + valueAt c.weights b := by
    intro a b member
    have h := (List.all_eq_true.mp accepted.1.2) (a,b) member
    simp only [decide_eq_true_eq] at h
    exact h.2.2.1
  have edgeUpper : ∀ a b, (a,b) ∈ c.edges → valueAt c.upper a + valueAt c.weights b ≤ valueAt c.upper b := by
    intro a b member
    have h := (List.all_eq_true.mp accepted.1.2) (a,b) member
    simp only [decide_eq_true_eq] at h
    exact h.2.2.2
  have finalLower : ∀ n, n ∈ c.finals → c.minimum ≤ valueAt c.lower n := by
    intro n member
    have h := (List.all_eq_true.mp accepted.2) n member
    simp only [decide_eq_true_eq] at h
    exact h.2.1
  have finalUpper : ∀ n, n ∈ c.finals → valueAt c.upper n ≤ c.maximum := by
    intro n member
    have h := (List.all_eq_true.mp accepted.2) n member
    simp only [decide_eq_true_eq] at h
    exact h.2.2
  exact ⟨global_lower _ _ _ _ _ _ startLower edgeLower finalLower last nodes path terminal,
    global_upper _ _ _ _ _ _ startUpper edgeUpper finalUpper last nodes path terminal⟩

def walkCheck (c : Certificate) : Nat → List Nat → Bool
  | n, [] => c.finals.contains n
  | n, next :: rest => c.edges.contains (n, next) && walkCheck c next rest

def pathCheck (c : Certificate) : List Nat → Bool
  | [] => false
  | first :: rest => c.starts.contains first && walkCheck c first rest

theorem walkCheck_sound (c : Certificate) (tail : List Nat) (last : Nat) (nodes : List Nat)
    (prior : Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) last nodes)
    (accepted : walkCheck c last tail = true) :
    ∃ endpoint, Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) endpoint (nodes ++ tail) ∧
      endpoint ∈ c.finals := by
  induction tail generalizing last nodes with
  | nil =>
    simp only [walkCheck, List.contains_iff_mem] at accepted
    exact ⟨last, by simpa using prior, accepted⟩
  | cons next rest ih =>
    simp only [walkCheck, Bool.and_eq_true, List.contains_iff_mem] at accepted
    have extended : Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) next (nodes ++ [next]) :=
      .extend next prior accepted.1
    obtain ⟨endpoint, path, final⟩ := ih next (nodes ++ [next]) extended accepted.2
    exact ⟨endpoint, by simpa [List.append_assoc] using path, final⟩

theorem pathCheck_sound (c : Certificate) (nodes : List Nat) (accepted : pathCheck c nodes = true) :
    ∃ endpoint, Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) endpoint nodes ∧ endpoint ∈ c.finals := by
  cases nodes with
  | nil => simp [pathCheck] at accepted
  | cons first rest =>
    simp only [pathCheck, Bool.and_eq_true, List.contains_iff_mem] at accepted
    have prior : Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) first [first] := .start first accepted.1
    obtain ⟨endpoint, path, final⟩ := walkCheck_sound c rest first [first] prior accepted.2
    exact ⟨endpoint, by simpa using path, final⟩

def certificateCheck (c : Certificate) (lowerPath upperPath : List Nat) : Bool :=
  boundsCheck c && pathCheck c lowerPath && pathCheck c upperPath &&
    decide (cost (valueAt c.weights) lowerPath = c.minimum) &&
    decide (cost (valueAt c.weights) upperPath = c.maximum)

theorem certificateCheck_sound (c : Certificate) (lowerPath upperPath : List Nat)
    (accepted : certificateCheck c lowerPath upperPath = true) :
    (∀ last nodes, Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) last nodes →
      last ∈ c.finals → c.minimum ≤ cost (valueAt c.weights) nodes ∧
        cost (valueAt c.weights) nodes ≤ c.maximum) ∧
    (∃ last, Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) last lowerPath ∧
      last ∈ c.finals ∧ cost (valueAt c.weights) lowerPath = c.minimum) ∧
    (∃ last, Path (· ∈ c.starts) (fun a b => (a,b) ∈ c.edges) last upperPath ∧
      last ∈ c.finals ∧ cost (valueAt c.weights) upperPath = c.maximum) := by
  simp only [certificateCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  obtain ⟨lo, loPath, loFinal⟩ := pathCheck_sound c lowerPath accepted.1.1.1.2
  obtain ⟨hi, hiPath, hiFinal⟩ := pathCheck_sound c upperPath accepted.1.1.2
  exact ⟨fun last nodes path final => checked_bounds c accepted.1.1.1.1 last nodes path final,
    ⟨lo, loPath, loFinal, accepted.1.2⟩,
    ⟨hi, hiPath, hiFinal, accepted.2⟩⟩

#print axioms Pollenomics.ChronologyScore.walkCheck_sound
#print axioms Pollenomics.ChronologyScore.pathCheck_sound
#print axioms Pollenomics.ChronologyScore.certificateCheck_sound
#print axioms Pollenomics.ChronologyScore.checked_bounds
end Pollenomics.ChronologyScore
