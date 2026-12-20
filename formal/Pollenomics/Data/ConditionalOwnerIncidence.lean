import Lean

namespace Pollenomics.ConditionalOwnerIncidence

open List

theorem sum_maps_add (xs : List Nat) (f g : Nat → Nat) :
    (xs.map (fun x => f x + g x)).sum = (xs.map f).sum + (xs.map g).sum := by
  induction xs with
  | nil => simp
  | cons x xs ih => simp only [List.map_cons, List.sum_cons] at *; omega

theorem zero_if_absent (owners : List Nat) (x : Nat)
    (absent : ∀ y ∈ owners, x ≠ y) :
    (owners.map (fun y => if x = y then 1 else 0)).sum = 0 := by
  induction owners with
  | nil => simp
  | cons a as ih =>
    have xa : x ≠ a := absent a (by simp)
    have rest : ∀ y ∈ as, x ≠ y := by
      intro y hy
      exact absent y (by simp [hy])
    simp [xa, ih rest]

theorem one_in_roster (owners : List Nat) (x : Nat) (distinct : owners.Nodup)
    (member : x ∈ owners) :
    (owners.map (fun y => if x = y then 1 else 0)).sum = 1 := by
  induction owners with
  | nil => simp at member
  | cons a as ih =>
    simp only [List.nodup_cons] at distinct
    simp only [List.mem_cons] at member
    rcases member with eq | mem
    · subst a
      have absent : ∀ y ∈ as, x ≠ y := by
        intro y hy h
        subst y
        exact distinct.1 hy
      have zeros := zero_if_absent as x absent
      simp [zeros]
    · have ne : x ≠ a := by
        intro h
        subst a
        exact distinct.1 mem
      have htail := ih distinct.2 mem
      simp [ne, htail]

theorem zero_map (owners : List Nat) : (owners.map (fun _ => 0)).sum = 0 := by
  induction owners with
  | nil => simp
  | cons x xs ih => simp [ih]

theorem incidence_conservation (owners occurrences : List Nat)
    (distinct : owners.Nodup) (covered : ∀ x ∈ occurrences, x ∈ owners) :
    (owners.map (fun x => occurrences.count x)).sum = occurrences.length := by
  induction occurrences with
  | nil => simpa using zero_map owners
  | cons x xs ih =>
    have member : x ∈ owners := covered x (by simp)
    have rest : ∀ y ∈ xs, y ∈ owners := by
      intro y hy
      exact covered y (by simp [hy])
    have once := one_in_roster owners x distinct member
    simp only [List.count_cons]
    rw [sum_maps_add]
    have converted : (owners.map (fun y => if (x == y) = true then 1 else 0)).sum = 1 := by
      simpa using once
    simp only [List.length_cons]
    rw [ih rest, converted]

theorem column_capacity (columns : List (List Nat)) (k : Nat)
    (bounded : ∀ column ∈ columns, column.length ≤ k) :
    columns.flatten.length ≤ k * columns.length := by
  induction columns with
  | nil => simp
  | cons column rest ih =>
    have head := bounded column (by simp)
    have tail : ∀ c ∈ rest, c.length ≤ k := by
      intro c hc
      exact bounded c (by simp [hc])
    simp only [List.flatten_cons, List.length_append, List.length_cons, Nat.mul_add, Nat.mul_one]
    have h := ih tail
    omega

theorem owner_count_bound (columns : List (List Nat)) (owner : Nat)
    (unique : ∀ column ∈ columns, column.Nodup) :
    columns.flatten.count owner ≤ columns.length := by
  induction columns with
  | nil => simp
  | cons column rest ih =>
    have head := unique column (by simp)
    have tail : ∀ c ∈ rest, c.Nodup := by
      intro c hc
      exact unique c (by simp [hc])
    have h := ih tail
    have one : column.count owner ≤ 1 := List.nodup_iff_count.mp head owner
    simp only [List.flatten_cons, List.count_append, List.length_cons]
    omega

theorem bounded_owner_incidence (owners : List Nat) (columns : List (List Nat)) (k : Nat)
    (distinct : owners.Nodup)
    (covered : ∀ x ∈ columns.flatten, x ∈ owners)
    (unique : ∀ column ∈ columns, column.Nodup)
    (bounded : ∀ column ∈ columns, column.length ≤ k) :
    (owners.map (fun x => columns.flatten.count x)).sum ≤ k * columns.length ∧
      ∀ x ∈ owners, columns.flatten.count x ≤ columns.length := by
  constructor
  · rw [incidence_conservation owners columns.flatten distinct covered]
    exact column_capacity columns k bounded
  · intro x _
    exact owner_count_bound columns x unique

def ownerLower (rows : List (Nat × Nat)) : Nat := (rows.map fun r => max r.1 r.2).sum

def firstTotal (rows : List (Nat × Nat)) : Nat := (rows.map Prod.fst).sum

def secondTotal (rows : List (Nat × Nat)) : Nat := (rows.map Prod.snd).sum

def positiveImbalance (rows : List (Nat × Nat)) : Nat := (rows.map fun r => r.1 - r.2).sum

def negativeImbalance (rows : List (Nat × Nat)) : Nat := (rows.map fun r => r.2 - r.1).sum

theorem category_row_identity (a b : Nat) : max a b = b + (a-b) ∧ a + (b-a) = b + (a-b) := by
  rcases Nat.le_total a b with h | h
  · rw [Nat.max_eq_right h, Nat.sub_eq_zero_of_le h]
    constructor
    · simp
    · simpa [Nat.add_comm] using Nat.sub_add_cancel h
  · rw [Nat.max_eq_left h, Nat.sub_eq_zero_of_le h]
    constructor
    · simpa [Nat.add_comm] using (Nat.sub_add_cancel h).symm
    · simpa [Nat.add_comm] using (Nat.sub_add_cancel h).symm

theorem empty_sums : ownerLower [] = secondTotal [] + positiveImbalance [] ∧ firstTotal [] + negativeImbalance [] = secondTotal [] + positiveImbalance [] := by simp [ownerLower, firstTotal, secondTotal, positiveImbalance, negativeImbalance]

theorem imbalance_sums (rows : List (Nat × Nat)) :
    ownerLower rows = secondTotal rows + positiveImbalance rows ∧
    firstTotal rows + negativeImbalance rows = secondTotal rows + positiveImbalance rows := by
  induction rows with
  | nil => exact empty_sums
  | cons row rows ih =>
    simp only [ownerLower, firstTotal, secondTotal, positiveImbalance, negativeImbalance,
      List.map_cons, List.sum_cons] at ih ⊢
    have facts := category_row_identity row.1 row.2
    constructor
    · rw [facts.1, ih.1]
      ac_rfl
    · calc
        row.1 + (map Prod.fst rows).sum + ((row.2 - row.1) + (map (fun r => r.2 - r.1) rows).sum) =
            (row.1 + (row.2 - row.1)) + ((map Prod.fst rows).sum + (map (fun r => r.2 - r.1) rows).sum) := by ac_rfl
        _ = (row.2 + (row.1 - row.2)) + ((map Prod.snd rows).sum + (map (fun r => r.1 - r.2) rows).sum) := by rw [facts.2, ih.2]
        _ = row.2 + (map Prod.snd rows).sum + ((row.1 - row.2) + (map (fun r => r.1 - r.2) rows).sum) := by ac_rfl

theorem imbalance_algebra (a b p n : Nat) (h : a + n = b + p) :
    b + p = max a b + min p n := by
  rcases Nat.le_total p n with le | le
  · have ab : a ≤ b := by omega
    rw [Nat.max_eq_right ab, Nat.min_eq_left le]
  · have ba : b ≤ a := by omega
    rw [Nat.max_eq_left ba, Nat.min_eq_right le]
    omega

theorem owner_forgetting_exact (rows : List (Nat × Nat)) :
    ownerLower rows = max (firstTotal rows) (secondTotal rows) +
      min (positiveImbalance rows) (negativeImbalance rows) := by
  have h := imbalance_sums rows
  rw [h.1]
  exact imbalance_algebra _ _ _ _ h.2

theorem min_zero_constructive (p n : Nat) : min p n = 0 ↔ p = 0 ∨ n = 0 := by
  rcases Nat.le_total p n with le | le
  · rw [Nat.min_eq_left le]
    constructor
    · intro hp; exact Or.inl hp
    · intro h; cases h with
      | inl hp => exact hp
      | inr hn => exact Nat.eq_zero_of_le_zero (hn ▸ le)
  · rw [Nat.min_eq_right le]
    constructor
    · intro hn; exact Or.inr hn
    · intro h; cases h with
      | inl hp => exact Nat.eq_zero_of_le_zero (hp ▸ le)
      | inr hn => exact hn

theorem plus_zero_iff (x y : Nat) : x + y = x ↔ y = 0 := by
  constructor
  · intro h
    have h' : x + y = x + 0 := h.trans (Nat.add_zero x).symm
    exact Nat.add_left_cancel h'
  · intro h
    rw [h, Nat.add_zero]

theorem owner_forgetting_equality_sound (rows : List (Nat × Nat)) :
    ownerLower rows = max (firstTotal rows) (secondTotal rows) ↔
      positiveImbalance rows = 0 ∨ negativeImbalance rows = 0 := by
  rw [owner_forgetting_exact, plus_zero_iff]
  exact min_zero_constructive _ _

theorem coarsening_exact (groups : List (List (Nat × Nat))) :
    (groups.map ownerLower).sum =
      (groups.map (fun rows => max (firstTotal rows) (secondTotal rows))).sum +
      (groups.map (fun rows => min (positiveImbalance rows) (negativeImbalance rows))).sum := by
  induction groups with
  | nil => rfl
  | cons group rest ih =>
    simp only [List.map_cons, List.sum_cons]
    rw [owner_forgetting_exact group, ih]
    ac_rfl


structure Row where
  owner : Nat
  first : Option Nat
  second : Option Nat
  firstMembers : List Nat
  secondMembers : List Nat
  deriving Lean.FromJson

structure Group where
  owners : List Nat
  firstTotal : Nat
  secondTotal : Nat
  ownerLower : Nat
  pooledLower : Nat
  loss : Nat
  deriving Lean.FromJson

structure Request where
  rows : List Row
  columns : List (List Nat)
  maxOwners : Nat
  groups : List Group
  deriving Lean.FromJson

def lower (r : Row) : Nat := max (r.first.getD 0) (r.second.getD 0)

def rowValid (r : Row) (columns : List (List Nat)) : Bool :=
  decide (0 < r.owner ∧ r.firstMembers.Nodup ∧ r.secondMembers.Nodup ∧
    (∀ x ∈ r.firstMembers, x < columns.length) ∧
    (∀ x ∈ r.secondMembers, x < columns.length) ∧
    (∀ count ∈ r.first, r.firstMembers.length = count) ∧
    (∀ count ∈ r.second, r.secondMembers.length = count) ∧
    lower r ≤ columns.flatten.count r.owner) &&
  (List.range columns.length).all (fun i =>
    decide (r.owner ∈ (columns[i]?.getD []) ↔
      i ∈ r.firstMembers ∨ i ∈ r.secondMembers))

def groupPairs (rows : List Row) (group : Group) : List (Nat × Nat) :=
  (rows.filter fun row => group.owners.contains row.owner).map
    (fun row => (row.first.getD 0, row.second.getD 0))

def groupsValid (rows : List Row) (groups : List Group) : Bool :=
  let owners := groups.flatMap Group.owners
  let complete := (rows.filter fun row => row.first.isSome && row.second.isSome).map Row.owner
  decide (owners.Nodup ∧ (∀ owner ∈ owners, owner ∈ complete) ∧
    (∀ owner ∈ complete, owner ∈ owners)) &&
  groups.all (fun group =>
    let pairs := groupPairs rows group
    decide (group.owners ≠ [] ∧ group.firstTotal = firstTotal pairs ∧
      group.secondTotal = secondTotal pairs ∧ group.ownerLower = ownerLower pairs ∧
      group.pooledLower = max (firstTotal pairs) (secondTotal pairs) ∧
      group.loss = min (positiveImbalance pairs) (negativeImbalance pairs)))

def coreValid (r : Request) : Bool :=
  let owners := r.rows.map Row.owner
  decide (0 < r.maxOwners ∧ owners.Nodup ∧ r.rows.length ≤ 64 ∧ r.columns.length ≤ 256) &&
  r.columns.all (fun column =>
    decide (column ≠ [] ∧ column.Nodup ∧ column.length ≤ r.maxOwners ∧
      ∀ x ∈ column, x ∈ owners)) &&
  r.rows.all (fun row => rowValid row r.columns)

def valid (r : Request) : Bool :=
  coreValid r && groupsValid r.rows r.groups

theorem valid_sound (r : Request) (accepted : valid r = true) :
    0 < r.maxOwners ∧ (r.rows.map Row.owner).Nodup ∧
    r.rows.length ≤ 64 ∧ r.columns.length ≤ 256 ∧
    (∀ column ∈ r.columns, column ≠ [] ∧ column.Nodup ∧
      column.length ≤ r.maxOwners ∧ ∀ x ∈ column, x ∈ r.rows.map Row.owner) ∧
    (∀ row ∈ r.rows, rowValid row r.columns = true) := by
  simp only [valid, Bool.and_eq_true] at accepted
  have core := accepted.1
  unfold coreValid at core
  simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at core
  exact ⟨core.1.1.1, core.1.1.2.1, core.1.1.2.2.1, core.1.1.2.2.2, core.1.2, core.2⟩

theorem group_loss_sound (r : Request) (group : Group) (accepted : valid r = true)
    (member : group ∈ r.groups) :
    group.ownerLower = group.pooledLower + group.loss := by
  simp only [valid, Bool.and_eq_true] at accepted
  have hg := accepted.2
  unfold groupsValid at hg
  simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at hg
  have facts := hg.2 group member
  rw [facts.2.2.2.1, facts.2.2.2.2.1, facts.2.2.2.2.2]
  exact owner_forgetting_exact (groupPairs r.rows group)

theorem valid_groups_sound (r : Request) (accepted : valid r = true) :
    let owners := r.groups.flatMap Group.owners
    let complete := (r.rows.filter fun row => row.first.isSome && row.second.isSome).map Row.owner
    owners.Nodup ∧ (∀ owner ∈ owners, owner ∈ complete) ∧
      (∀ owner ∈ complete, owner ∈ owners) ∧
      ∀ group ∈ r.groups,
        group.owners ≠ [] ∧ group.firstTotal = firstTotal (groupPairs r.rows group) ∧
        group.secondTotal = secondTotal (groupPairs r.rows group) ∧
        group.ownerLower = ownerLower (groupPairs r.rows group) ∧
        group.pooledLower = max (firstTotal (groupPairs r.rows group)) (secondTotal (groupPairs r.rows group)) ∧
        group.loss = min (positiveImbalance (groupPairs r.rows group))
          (negativeImbalance (groupPairs r.rows group)) := by
  simp only [valid, Bool.and_eq_true] at accepted
  have hg := accepted.2
  unfold groupsValid at hg
  simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at hg
  exact ⟨hg.1.1, hg.1.2.1, hg.1.2.2, hg.2⟩


theorem sum_rows_le (rows : List Row) (f g : Row → Nat)
    (bound : ∀ row ∈ rows, f row ≤ g row) :
    (rows.map f).sum ≤ (rows.map g).sum := by
  induction rows with
  | nil => simp
  | cons row rest ih =>
    have head := bound row (by simp)
    have tail : ∀ r ∈ rest, f r ≤ g r := by
      intro r hr
      exact bound r (by simp [hr])
    simp only [List.map_cons, List.sum_cons]
    exact Nat.add_le_add head (ih tail)

theorem row_lower_valid (row : Row) (columns : List (List Nat))
    (accepted : rowValid row columns = true) :
    lower row ≤ columns.flatten.count row.owner := by
  unfold rowValid at accepted
  simp only [Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact accepted.1.2.2.2.2.2.2.2

theorem certified_incidence_bound (r : Request) (accepted : valid r = true) :
    (r.rows.map lower).sum ≤ r.maxOwners * r.columns.length ∧
    ∀ row ∈ r.rows, lower row ≤ r.columns.length := by
  have v := valid_sound r accepted
  have covered : ∀ x ∈ r.columns.flatten, x ∈ r.rows.map Row.owner := by
    intro x hx
    obtain ⟨column, hc, member⟩ := List.mem_flatten.mp hx
    exact (v.2.2.2.2.1 column hc).2.2.2 x member
  have unique : ∀ c ∈ r.columns, c.Nodup := by
    intro c hc
    exact (v.2.2.2.2.1 c hc).2.1
  have cap : ∀ c ∈ r.columns, c.length ≤ r.maxOwners := by
    intro c hc
    exact (v.2.2.2.2.1 c hc).2.2.1
  have theoremBound := bounded_owner_incidence (r.rows.map Row.owner) r.columns
    r.maxOwners v.2.1 covered unique cap
  have each : ∀ row ∈ r.rows, lower row ≤ r.columns.flatten.count row.owner := by
    intro row member
    exact row_lower_valid row r.columns (v.2.2.2.2.2 row member)
  constructor
  · have h := sum_rows_le r.rows lower (fun row => r.columns.flatten.count row.owner) each
    have equivalent : (r.rows.map (fun row => r.columns.flatten.count row.owner)).sum =
        ((r.rows.map Row.owner).map (fun x => r.columns.flatten.count x)).sum := by
      simp [List.map_map, Function.comp_def]
    rw [equivalent] at h
    exact Nat.le_trans h theoremBound.1
  · intro row member
    exact Nat.le_trans (each row member)
      (theoremBound.2 row.owner (List.mem_map.mpr ⟨row, member, rfl⟩))


theorem row_representation (row : Row) (columns : List (List Nat))
    (accepted : rowValid row columns = true) :
    0 < row.owner ∧ row.firstMembers.Nodup ∧ row.secondMembers.Nodup ∧
    (∀ x ∈ row.firstMembers, x < columns.length) ∧
    (∀ x ∈ row.secondMembers, x < columns.length) ∧
    (∀ count ∈ row.first, row.firstMembers.length = count) ∧
    (∀ count ∈ row.second, row.secondMembers.length = count) ∧
    lower row ≤ columns.flatten.count row.owner ∧
    (∀ i ∈ List.range columns.length,
      row.owner ∈ (columns[i]?.getD []) ↔ i ∈ row.firstMembers ∨ i ∈ row.secondMembers) := by
  unfold rowValid at accepted
  simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at accepted
  exact ⟨accepted.1.1, accepted.1.2.1, accepted.1.2.2.1, accepted.1.2.2.2.1,
    accepted.1.2.2.2.2.1, accepted.1.2.2.2.2.2.1, accepted.1.2.2.2.2.2.2.1,
    accepted.1.2.2.2.2.2.2.2, accepted.2⟩

end Pollenomics.ConditionalOwnerIncidence
