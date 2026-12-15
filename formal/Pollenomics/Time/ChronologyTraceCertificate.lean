import Pollenomics.Time.ChronologyScoreCertificate
import Pollenomics.Time.ChronologyTraceback

namespace Pollenomics.ChronologyScore
structure TraceCertificate where
  graph : Certificate
  ranks : List Nat
  lowerParents : List Nat
  upperParents : List Nat
  deriving Lean.FromJson, Repr

def rankAt (t : TraceCertificate) (n : Nat) : Nat := t.ranks[n]?.getD 0
def parentAt (parents : List Nat) (n : Nat) : Nat := parents[n]?.getD 0

def nodeCheck (t : TraceCertificate) (n : Nat) : Bool :=
  let c := t.graph
  let lo := parentAt t.lowerParents n
  let hi := parentAt t.upperParents n
  decide (if rankAt t n = 0 then
    n ∈ c.starts ∧ valueAt c.lower n = valueAt c.weights n ∧ valueAt c.upper n = valueAt c.weights n
  else
    lo < c.weights.length ∧ (lo,n) ∈ c.edges ∧ rankAt t lo < rankAt t n ∧
    valueAt c.lower n = valueAt c.lower lo + valueAt c.weights n ∧
    hi < c.weights.length ∧ (hi,n) ∈ c.edges ∧ rankAt t hi < rankAt t n ∧
    valueAt c.upper n = valueAt c.upper hi + valueAt c.weights n)

def traceCheck (t : TraceCertificate) : Bool :=
  boundsCheck t.graph &&
  decide (t.ranks.length = t.graph.weights.length ∧
    t.lowerParents.length = t.graph.weights.length ∧ t.upperParents.length = t.graph.weights.length) &&
  (List.range t.graph.weights.length).all (nodeCheck t)

theorem lower_attains (t : TraceCertificate) (accepted : traceCheck t = true)
    (n : Nat) (bounded : n < t.graph.weights.length) :
    ∃ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes ∧
      cost (valueAt t.graph.weights) nodes = valueAt t.graph.lower n := by
  simp only [traceCheck, Bool.and_eq_true] at accepted
  have nodes := List.all_eq_true.mp accepted.2
  apply finite_predecessor_attains (fun n => n < t.graph.weights.length)
    (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges)
    (valueAt t.graph.weights) (valueAt t.graph.lower) (rankAt t)
  · intro node inRange zero
    have h := nodes node (List.mem_range.mpr inRange)
    simp only [nodeCheck, decide_eq_true_eq] at h
    simp only [zero, ↓reduceIte] at h
    exact ⟨h.1, h.2.1⟩
  · intro node inRange positive
    have h := nodes node (List.mem_range.mpr inRange)
    simp only [nodeCheck, decide_eq_true_eq] at h
    have nonzero : rankAt t node ≠ 0 := by omega
    simp only [nonzero, ↓reduceIte] at h
    exact ⟨parentAt t.lowerParents node, h.1, h.2.1, h.2.2.1, h.2.2.2.1⟩
  · exact bounded

theorem upper_attains (t : TraceCertificate) (accepted : traceCheck t = true)
    (n : Nat) (bounded : n < t.graph.weights.length) :
    ∃ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes ∧
      cost (valueAt t.graph.weights) nodes = valueAt t.graph.upper n := by
  simp only [traceCheck, Bool.and_eq_true] at accepted
  have nodes := List.all_eq_true.mp accepted.2
  apply finite_predecessor_attains (fun n => n < t.graph.weights.length)
    (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges)
    (valueAt t.graph.weights) (valueAt t.graph.upper) (rankAt t)
  · intro node inRange zero
    have h := nodes node (List.mem_range.mpr inRange)
    simp only [nodeCheck, decide_eq_true_eq] at h
    simp only [zero, ↓reduceIte] at h
    exact ⟨h.1, h.2.2⟩
  · intro node inRange positive
    have h := nodes node (List.mem_range.mpr inRange)
    simp only [nodeCheck, decide_eq_true_eq] at h
    have nonzero : rankAt t node ≠ 0 := by omega
    simp only [nonzero, ↓reduceIte] at h
    exact ⟨parentAt t.upperParents node, h.2.2.2.2.1, h.2.2.2.2.2.1,
      h.2.2.2.2.2.2.1, h.2.2.2.2.2.2.2⟩
  · exact bounded

theorem lower_exact (t : TraceCertificate) (accepted : traceCheck t = true)
    (n : Nat) (bounded : n < t.graph.weights.length) :
    (∃ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes ∧
      cost (valueAt t.graph.weights) nodes = valueAt t.graph.lower n) ∧
    (∀ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes →
      valueAt t.graph.lower n ≤ cost (valueAt t.graph.weights) nodes) := by
  have bounds : boundsCheck t.graph = true := by
    have checked := accepted
    simp only [traceCheck, Bool.and_eq_true] at checked
    exact checked.1.1
  simp only [boundsCheck, Bool.and_eq_true] at bounds
  have start : ∀ node, node ∈ t.graph.starts → valueAt t.graph.lower node ≤ valueAt t.graph.weights node := by
    intro node member
    have h := (List.all_eq_true.mp bounds.1.1.2) node member
    simp only [decide_eq_true_eq] at h
    exact h.2.1
  have step : ∀ a b, (a,b) ∈ t.graph.edges → valueAt t.graph.lower b ≤ valueAt t.graph.lower a + valueAt t.graph.weights b := by
    intro a b member
    have h := (List.all_eq_true.mp bounds.1.2) (a,b) member
    simp only [decide_eq_true_eq] at h
    exact h.2.2.1
  exact ⟨lower_attains t accepted n bounded,
    fun nodes path => lower_potential _ _ _ _ start step n nodes path⟩

theorem upper_exact (t : TraceCertificate) (accepted : traceCheck t = true)
    (n : Nat) (bounded : n < t.graph.weights.length) :
    (∃ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes ∧
      cost (valueAt t.graph.weights) nodes = valueAt t.graph.upper n) ∧
    (∀ nodes, Path (· ∈ t.graph.starts) (fun a b => (a,b) ∈ t.graph.edges) n nodes →
      cost (valueAt t.graph.weights) nodes ≤ valueAt t.graph.upper n) := by
  have bounds : boundsCheck t.graph = true := by
    have checked := accepted
    simp only [traceCheck, Bool.and_eq_true] at checked
    exact checked.1.1
  simp only [boundsCheck, Bool.and_eq_true] at bounds
  have start : ∀ node, node ∈ t.graph.starts → valueAt t.graph.weights node ≤ valueAt t.graph.upper node := by
    intro node member
    have h := (List.all_eq_true.mp bounds.1.1.2) node member
    simp only [decide_eq_true_eq] at h
    exact h.2.2
  have step : ∀ a b, (a,b) ∈ t.graph.edges → valueAt t.graph.upper a + valueAt t.graph.weights b ≤ valueAt t.graph.upper b := by
    intro a b member
    have h := (List.all_eq_true.mp bounds.1.2) (a,b) member
    simp only [decide_eq_true_eq] at h
    exact h.2.2.2
  exact ⟨upper_attains t accepted n bounded,
    fun nodes path => upper_potential _ _ _ _ start step n nodes path⟩

#print axioms Pollenomics.ChronologyScore.lower_exact
#print axioms Pollenomics.ChronologyScore.upper_exact
#print axioms Pollenomics.ChronologyScore.upper_attains
#print axioms Pollenomics.ChronologyScore.lower_attains
end Pollenomics.ChronologyScore
