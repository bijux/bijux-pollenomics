import Lean

namespace Pollenomics.HydeSharedFrontier

def paths : Nat → List (List Nat)
  | 0 => [[]]
  | n + 1 => (paths n).flatMap fun path => [0, 1, 2].map (fun scenario => scenario :: path)

theorem paths_complete (n : Nat) (path : List Nat) :
    path ∈ paths n ↔ path.length = n ∧ ∀ scenario ∈ path, scenario ∈ [0, 1, 2] := by
  induction n generalizing path with
  | zero =>
    cases path with
    | nil =>
      simp only [paths, List.mem_singleton, List.length_nil, true_and]
      constructor
      · intro _ scenario member
        cases member
      · intro _
        trivial
    | cons head tail => simp only [paths, List.mem_singleton, List.cons_ne_nil, List.length_cons, Nat.succ_ne_zero, false_and]
  | succ n ih =>
    cases path with
    | nil =>
      simp only [paths, List.mem_flatMap, List.mem_map, List.cons_ne_nil, and_false,
        exists_false, List.length_nil, Nat.zero_ne_add_one, false_and]
    | cons head tail =>
      simp only [paths, List.mem_flatMap, List.mem_map, List.cons.injEq,
        List.length_cons, Nat.succ.injEq, List.forall_mem_cons]
      constructor
      · rintro ⟨candidate, hc, scenario, hs, heq, teq⟩
        subst candidate
        subst scenario
        exact ⟨(ih tail).mp hc |>.1, hs, (ih tail).mp hc |>.2⟩
      · rintro ⟨hlen, hh, ht⟩
        exact ⟨tail, (ih tail).mpr ⟨hlen, ht⟩, head, hh, rfl, rfl⟩

def switches : List Nat → Nat
  | a :: b :: tail => (if a = b then 0 else 1) + switches (b :: tail)
  | _ => 0

def falls : List (List Nat) → List Nat → Nat
  | left :: right :: rest, a :: b :: tail =>
      (if (left[a]?.getD 0) > (right[b]?.getD 0) then 1 else 0) +
        falls (right :: rest) (b :: tail)
  | _, _ => 0

def scores (tables : List (List (List Nat))) (budget : Nat) : List (List Nat) :=
  (((paths 7).filter (fun path => decide (switches path ≤ budget))).map
    (fun path => tables.map (fun table => falls table path)))

theorem scores_membership (tables : List (List (List Nat))) (budget : Nat)
    (score : List Nat) : score ∈ scores tables budget ↔
      ∃ path : List Nat, path.length = 7 ∧
        (∀ scenario ∈ path, scenario ∈ [0, 1, 2]) ∧ switches path ≤ budget ∧
        tables.map (fun table => falls table path) = score := by
  simp only [scores, List.mem_map, List.mem_filter, decide_eq_true_eq,
    paths_complete]
  constructor
  · rintro ⟨path, ⟨⟨hlen, valid⟩, budgetOk⟩, equal⟩
    exact ⟨path, hlen, valid, budgetOk, equal⟩
  · rintro ⟨path, hlen, valid, budgetOk, equal⟩
    exact ⟨path, ⟨⟨hlen, valid⟩, budgetOk⟩, equal⟩

def dominates (a b : List Nat) : Bool :=
  decide (a ≠ b) && (a.zip b).all (fun (x, y) => decide (y ≤ x))

def frontier (tables : List (List (List Nat))) (budget : Nat) : List (List Nat) :=
  let values := scores tables budget
  values.filter (fun score => !(values.any (fun other => dominates other score)))

def witnessCheck (tables : List (List (List Nat))) (budget : Nat)
    (pair : List Nat × List Nat) : Bool :=
  decide (pair.1.length = 4 ∧ pair.2.length = 7 ∧ switches pair.2 ≤ budget) &&
    pair.2.all (fun scenario => decide (scenario < 3)) &&
    decide (tables.map (fun table => falls table pair.2) = pair.1)

def check (tables : List (List (List Nat))) (budget : Nat)
    (claimed witnesses : List (List Nat)) : Bool :=
  decide (tables.length = 4 ∧ budget ≤ 6 ∧ claimed.Nodup ∧ claimed.length = witnesses.length) &&
    tables.all (fun table => decide (table.length = 7) && table.all (fun row => decide (row.length = 3))) &&
    (claimed.zip witnesses).all (witnessCheck tables budget) &&
    let actual := frontier tables budget
    claimed.all actual.contains && actual.all claimed.contains


theorem frontier_membership (tables : List (List (List Nat))) (budget : Nat) (score : List Nat) :
    score ∈ frontier tables budget ↔
      score ∈ scores tables budget ∧
      ∀ other ∈ scores tables budget, dominates other score = false := by
  simp [frontier, List.mem_filter, List.any_eq_false]

theorem checked_frontier (tables : List (List (List Nat))) (budget : Nat)
    (claimed witnesses : List (List Nat)) (accepted : check tables budget claimed witnesses = true)
    (score : List Nat) :
    score ∈ claimed ↔ score ∈ scores tables budget ∧
      ∀ other ∈ scores tables budget, dominates other score = false := by
  simp only [check, Bool.and_eq_true, List.all_eq_true, List.contains_iff_mem] at accepted
  rw [← frontier_membership]
  constructor
  · intro h
    exact accepted.2.1 score h
  · intro h
    exact accepted.2.2 score h

theorem checked_frontier_exact (tables : List (List (List Nat))) (budget : Nat)
    (claimed witnesses : List (List Nat)) (accepted : check tables budget claimed witnesses = true)
    (score : List Nat) :
    score ∈ claimed ↔
      (∃ path : List Nat, path.length = 7 ∧
        (∀ scenario ∈ path, scenario ∈ [0, 1, 2]) ∧ switches path ≤ budget ∧
        tables.map (fun table => falls table path) = score) ∧
      ∀ other, (∃ path : List Nat, path.length = 7 ∧
        (∀ scenario ∈ path, scenario ∈ [0, 1, 2]) ∧ switches path ≤ budget ∧
        tables.map (fun table => falls table path) = other) → dominates other score = false := by
  rw [checked_frontier tables budget claimed witnesses accepted]
  simp only [scores_membership]

theorem checked_witness (tables : List (List (List Nat))) (budget : Nat)
    (claimed witnesses : List (List Nat)) (accepted : check tables budget claimed witnesses = true)
    (score path : List Nat) (member : (score, path) ∈ claimed.zip witnesses) :
    score.length = 4 ∧ path.length = 7 ∧ switches path ≤ budget ∧
    (∀ scenario ∈ path, scenario < 3) ∧
    tables.map (fun table => falls table path) = score := by
  simp only [check, Bool.and_eq_true, List.all_eq_true] at accepted
  have checked := accepted.1.2 (score, path) member
  simp only [witnessCheck, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at checked
  exact ⟨checked.1.1.1, checked.1.1.2.1, checked.1.1.2.2, checked.1.2, checked.2⟩

end Pollenomics.HydeSharedFrontier
