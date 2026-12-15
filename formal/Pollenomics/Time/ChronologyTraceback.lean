import Pollenomics.Time.ChronologyScorePotential

namespace Pollenomics.ChronologyScore

theorem predecessor_attains (initial : Nat → Prop) (edge : Nat → Nat → Prop)
    (weight best : Nat → Int) (rank : Nat → Nat)
    (base : ∀ n, rank n = 0 → initial n ∧ best n = weight n)
    (predecessor : ∀ n, 0 < rank n → ∃ p, edge p n ∧ rank p < rank n ∧ best n = best p + weight n)
    (node : Nat) : ∃ nodes, Path initial edge node nodes ∧ cost weight nodes = best node := by
  have byRank : ∀ k, ∀ n, rank n = k → ∃ nodes, Path initial edge n nodes ∧ cost weight nodes = best n := by
    intro k
    induction k using Nat.strongRecOn with
    | ind k ih =>
      intro n hn
      by_cases zero : k = 0
      · have baseN := base n (by omega)
        refine ⟨[n], .start n baseN.1, ?_⟩
        simpa [cost] using baseN.2.symm
      · have positive : 0 < rank n := by omega
        obtain ⟨p, joined, smaller, recurrence⟩ := predecessor n positive
        obtain ⟨priorNodes, path, value⟩ := ih (rank p) (by omega) p rfl
        refine ⟨priorNodes ++ [n], .extend n path joined, ?_⟩
        rw [cost_append, value, recurrence]
  exact byRank (rank node) node rfl

theorem recurrence_exact (initial : Nat → Prop) (edge : Nat → Nat → Prop)
    (weight best : Nat → Int) (rank : Nat → Nat)
    (base : ∀ n, rank n = 0 → initial n ∧ best n = weight n)
    (predecessor : ∀ n, 0 < rank n → ∃ p, edge p n ∧ rank p < rank n ∧ best n = best p + weight n)
    (startBound : ∀ n, initial n → best n ≤ weight n)
    (stepBound : ∀ n m, edge n m → best m ≤ best n + weight m)
    (node : Nat) :
    (∃ nodes, Path initial edge node nodes ∧ cost weight nodes = best node) ∧
      (∀ nodes, Path initial edge node nodes → best node ≤ cost weight nodes) := by
  exact ⟨predecessor_attains initial edge weight best rank base predecessor node,
    fun nodes path => lower_potential initial edge weight best startBound stepBound node nodes path⟩

#print axioms Pollenomics.ChronologyScore.predecessor_attains
#print axioms Pollenomics.ChronologyScore.recurrence_exact
end Pollenomics.ChronologyScore

namespace Pollenomics.ChronologyScore

theorem finite_predecessor_attains (domain initial : Nat → Prop) (edge : Nat → Nat → Prop)
    (weight best : Nat → Int) (rank : Nat → Nat)
    (base : ∀ n, domain n → rank n = 0 → initial n ∧ best n = weight n)
    (predecessor : ∀ n, domain n → 0 < rank n →
      ∃ p, domain p ∧ edge p n ∧ rank p < rank n ∧ best n = best p + weight n)
    (node : Nat) (admitted : domain node) :
    ∃ nodes, Path initial edge node nodes ∧ cost weight nodes = best node := by
  have byRank : ∀ k, ∀ n, domain n → rank n = k → ∃ nodes, Path initial edge n nodes ∧ cost weight nodes = best n := by
    intro k
    induction k using Nat.strongRecOn with
    | ind k ih =>
      intro n hn hr
      by_cases zero : k = 0
      · have baseN := base n hn (by omega)
        refine ⟨[n], .start n baseN.1, ?_⟩
        simpa [cost] using baseN.2.symm
      · have positive : 0 < rank n := by omega
        obtain ⟨p, hp, joined, smaller, recurrence⟩ := predecessor n hn positive
        obtain ⟨priorNodes, path, value⟩ := ih (rank p) (by omega) p hp rfl
        refine ⟨priorNodes ++ [n], .extend n path joined, ?_⟩
        rw [cost_append, value, recurrence]
  exact byRank (rank node) node admitted rfl

#print axioms Pollenomics.ChronologyScore.finite_predecessor_attains
end Pollenomics.ChronologyScore
