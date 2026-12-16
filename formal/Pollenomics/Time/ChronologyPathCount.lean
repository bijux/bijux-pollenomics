import Lean

namespace Pollenomics.ChronologyCount

def routes (next : Nat → List Nat) (final : Nat → Bool) : Nat → Nat → List (List Nat)
  | 0, node => if final node then [[node]] else []
  | depth + 1, node => (next node).flatMap fun child => (routes next final depth child).map (node :: ·)

def count (next : Nat → List Nat) (final : Nat → Bool) : Nat → Nat → Nat
  | 0, node => if final node then 1 else 0
  | depth + 1, node => ((next node).map (count next final depth)).sum

theorem count_routes (next : Nat → List Nat) (final : Nat → Bool) (depth node : Nat) :
    count next final depth node = (routes next final depth node).length := by
  induction depth generalizing node with
  | zero => simp [count, routes]; split <;> simp_all
  | succ depth ih =>
    simp only [count, routes, List.length_flatMap]
    apply congrArg List.sum
    apply List.map_congr_left
    intro child member
    simp [ih]

theorem table_counts_routes (next : Nat → List Nat) (final : Nat → Bool)
    (table : Nat → Nat → Nat) (size depth : Nat)
    (base : ∀ n, n < size → table 0 n = if final n then 1 else 0)
    (closed : ∀ n, n < size → ∀ child ∈ next n, child < size)
    (step : ∀ d, d < depth → ∀ n, n < size →
      table (d + 1) n = ((next n).map (table d)).sum)
    (node : Nat) (bounded : node < size) :
    table depth node = (routes next final depth node).length := by
  have correct : ∀ d, d ≤ depth → ∀ n, n < size → table d n = count next final d n := by
    intro d limit
    induction d with
    | zero => intro n bound; simpa [count] using base n bound
    | succ d ih =>
      intro n bound
      have lt : d < depth := Nat.lt_of_succ_le limit
      rw [step d lt n bound]
      simp only [count]
      apply congrArg List.sum
      apply List.map_congr_left
      intro child member
      exact ih (Nat.le_of_lt lt) child (closed n bound child member)
  rw [correct depth (Nat.le_refl depth) node bounded, count_routes]

structure Certificate where
  adjacency : List (List Nat)
  finals : List Nat
  starts : List Nat
  table : List (List Nat)
  depth : Nat
  total : Nat
  deriving Lean.FromJson, Repr

def value (c : Certificate) (d n : Nat) : Nat := (c.table[d]?.getD [])[n]?.getD 0

def next (c : Certificate) (n : Nat) : List Nat := c.adjacency[n]?.getD []

def check (c : Certificate) : Bool :=
  (List.range c.adjacency.length).all (fun n =>
    (next c n).all (fun child => decide (child < c.adjacency.length)) &&
    decide (value c 0 n = if c.finals.contains n then 1 else 0)) &&
  (List.range c.depth).all (fun d =>
    (List.range c.adjacency.length).all (fun n =>
      decide (value c (d + 1) n = ((next c n).map (value c d)).sum))) &&
  c.starts.all (fun n => decide (n < c.adjacency.length)) &&
  decide (((c.starts.map (value c c.depth)).sum) = c.total)

theorem check_sound (c : Certificate) (accepted : check c = true) :
    ((c.starts.map (fun n => (routes (next c) c.finals.contains c.depth n).length)).sum) = c.total := by
  simp only [check, Bool.and_eq_true] at accepted
  have validNode := List.all_eq_true.mp accepted.1.1.1
  have validStep := List.all_eq_true.mp accepted.1.1.2
  have validStart := List.all_eq_true.mp accepted.1.2
  have base : ∀ n, n < c.adjacency.length → value c 0 n = if c.finals.contains n then 1 else 0 := by
    intro n bound
    have h := validNode n (List.mem_range.mpr bound)
    simp only [Bool.and_eq_true, decide_eq_true_eq] at h
    exact h.2
  have closed : ∀ n, n < c.adjacency.length → ∀ child ∈ next c n, child < c.adjacency.length := by
    intro n bound child member
    have h := validNode n (List.mem_range.mpr bound)
    simp only [Bool.and_eq_true] at h
    have hchild := (List.all_eq_true.mp h.1) child member
    simpa using hchild
  have step : ∀ d, d < c.depth → ∀ n, n < c.adjacency.length →
      value c (d + 1) n = ((next c n).map (value c d)).sum := by
    intro d depth n bound
    have h := validStep d (List.mem_range.mpr depth)
    have hn := (List.all_eq_true.mp h) n (List.mem_range.mpr bound)
    simpa using hn
  have starts : ∀ n ∈ c.starts, n < c.adjacency.length := by
    intro n member
    have h := validStart n member
    simpa using h
  have same : c.starts.map (value c c.depth) =
      c.starts.map (fun n => (routes (next c) c.finals.contains c.depth n).length) := by
    apply List.map_congr_left
    intro n member
    exact table_counts_routes (next c) c.finals.contains (value c) c.adjacency.length c.depth base closed step n (starts n member)
  rw [← same]
  simpa using accepted.2

/-- Set-like graph identities and a complete table for the represented depth. -/
def setGraphWellFormed (c : Certificate) : Prop :=
  c.starts.Nodup ∧ c.finals.Nodup ∧
  (∀ n ∈ c.finals, n < c.adjacency.length) ∧
  (∀ row ∈ c.adjacency, row.Nodup) ∧
  c.table.length = c.depth + 1 ∧
  (∀ row ∈ c.table, row.length = c.adjacency.length)

instance (c : Certificate) : Decidable (setGraphWellFormed c) := by
  unfold setGraphWellFormed
  infer_instance

def setGraphCheck (c : Certificate) : Bool := decide (setGraphWellFormed c) && check c

/-- An accepted set-graph certificate counts the same represented paths. -/
theorem setGraphCheck_sound (c : Certificate) (accepted : setGraphCheck c = true) :
    setGraphWellFormed c ∧
      ((c.starts.map (fun n => (routes (next c) c.finals.contains c.depth n).length)).sum) = c.total := by
  simp only [setGraphCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact ⟨accepted.1, check_sound c accepted.2⟩

#print axioms Pollenomics.ChronologyCount.check_sound
#print axioms Pollenomics.ChronologyCount.count_routes
#print axioms Pollenomics.ChronologyCount.table_counts_routes
end Pollenomics.ChronologyCount
