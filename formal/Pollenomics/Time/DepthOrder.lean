import Lean
namespace Pollenomics

theorem tick_erase_perm (a : Int) : ∀ (xs : List Int), a ∈ xs → xs.Perm (a :: xs.erase a)
  | [], member => by cases member
  | b :: tail, member => by
      by_cases equal : b = a
      · subst b
        simpa only [List.erase_cons_head] using (List.Perm.refl (a :: tail))
      · have tailMember : a ∈ tail := by
          rcases List.mem_cons.mp member with head | rest
          · exact False.elim (equal head.symm)
          · exact rest
        have unequal : ¬ (b == a) := by simpa using equal
        have moved : (b :: tail).Perm (a :: b :: tail.erase a) :=
          ((tick_erase_perm a tail tailMember).cons b).trans (List.Perm.swap ..)
        simpa only [List.erase_cons_tail unequal] using moved

theorem distinct_subset_length (xs ys : List Int) (distinct : xs.Nodup)
    (included : ∀ x, x ∈ xs → x ∈ ys) : xs.length ≤ ys.length := by
  induction xs generalizing ys with
  | nil => simp
  | cons x rest ih =>
    have parts := List.nodup_cons.mp distinct
    have member : x ∈ ys := included x (by simp)
    have perm := tick_erase_perm x ys member
    have sub : ∀ y, y ∈ rest → y ∈ ys.erase x := by
      intro y hy
      have neq : y ≠ x := by
        intro eq
        subst y
        exact parts.1 hy
      have ym : y ∈ x :: ys.erase x := perm.mem_iff.mp (included y (by simp [hy]))
      rcases List.mem_cons.mp ym with eq | tail
      · exact False.elim (neq eq)
      · exact tail
    have bound := ih (ys.erase x) parts.2 sub
    have lengthEq := perm.length_eq
    simp only [List.length_cons] at lengthEq ⊢
    rw [lengthEq]
    exact Nat.succ_le_succ bound
end Pollenomics

namespace Pollenomics
structure ChronBand where
  lower : Int
  upper : Int
  deriving DecidableEq, Repr, Lean.FromJson

def ChronHit (band : ChronBand) (tick : Int) : Prop := band.lower ≤ tick ∧ tick ≤ band.upper

def ChronSeparate (a b : ChronBand) : Prop := a.upper < b.lower

inductive ChronHits : List ChronBand → List Int → Prop where
  | nil : ChronHits [] []
  | cons {band bands tick ticks} : ChronHit band tick → ChronHits bands ticks →
      ChronHits (band :: bands) (tick :: ticks)

theorem chron_hits_length : ∀ {bands ticks}, ChronHits bands ticks → bands.length = ticks.length
  | _, _, .nil => rfl
  | _, _, .cons _ rest => by simp [chron_hits_length rest]

theorem chron_hits_member : ∀ {bands ticks}, ChronHits bands ticks → ∀ t, t ∈ ticks → ∃ b, b ∈ bands ∧ ChronHit b t
  | _, _, .nil, _, member => by cases member
  | _, _, .cons hit rest, t, member => by
      rcases List.mem_cons.mp member with first | later
      · subst t
        exact ⟨_, by simp, hit⟩
      · obtain ⟨b, inBands, matched⟩ := chron_hits_member rest t later
        exact ⟨b, by simp [inBands], matched⟩

theorem chron_hits_distinct : ∀ {bands ticks}, ChronHits bands ticks → bands.Pairwise ChronSeparate → ticks.Nodup
  | _, _, .nil, _ => by simp
  | _, _, .cons hit rest, separated => by
      have parts := List.pairwise_cons.mp separated
      apply List.nodup_cons.mpr
      constructor
      · intro member
        obtain ⟨b, inBands, matched⟩ := chron_hits_member rest _ member
        have sep := parts.1 b inBands
        unfold ChronHit at hit matched
        unfold ChronSeparate at sep
        omega
      · exact chron_hits_distinct rest parts.2

end Pollenomics

namespace Pollenomics

theorem chron_hits_choose (bands : List ChronBand) (ticks : List Int)
    (hitting : ∀ b, b ∈ bands → ∃ t, t ∈ ticks ∧ ChronHit b t) :
    ∃ selected, ChronHits bands selected ∧ ∀ t, t ∈ selected → t ∈ ticks := by
  induction bands with
  | nil => exact ⟨[], .nil, by simp⟩
  | cons band rest ih =>
    obtain ⟨tick, member, hit⟩ := hitting band (by simp)
    have restHitting : ∀ b, b ∈ rest → ∃ t, t ∈ ticks ∧ ChronHit b t := by
      intro b hb
      exact hitting b (by simp [hb])
    obtain ⟨selected, selectedHits, included⟩ := ih restHitting
    refine ⟨tick :: selected, .cons hit selectedHits, ?_⟩
    intro t h
    rcases List.mem_cons.mp h with eq | later
    · subst t
      exact member
    · exact included t later

/-- Any separated chain hit by a finite tick set has at most that many bands. -/
theorem separated_chain_hitting_bound (bands : List ChronBand) (ticks : List Int)
    (separated : bands.Pairwise ChronSeparate)
    (hitting : ∀ b, b ∈ bands → ∃ t, t ∈ ticks ∧ ChronHit b t) :
    bands.length ≤ ticks.length := by
  obtain ⟨selected, hits, included⟩ := chron_hits_choose bands ticks hitting
  have lengthEq := chron_hits_length hits
  rw [lengthEq]
  exact distinct_subset_length selected ticks (chron_hits_distinct hits separated) included

end Pollenomics

namespace Pollenomics

def selectedBands (bands : List ChronBand) (indices : List Nat) : List ChronBand :=
  indices.map (fun i => (bands[i]?).getD ⟨0, 0⟩)

def ChronOrderCertificate (bands : List ChronBand) (indices : List Nat) (ticks : List Int) : Prop :=
  indices.length = ticks.length ∧
  (∀ i ∈ indices, i < bands.length) ∧
  indices.Pairwise (fun i j => i < j ∧ ChronSeparate ((bands[i]?).getD ⟨0,0⟩) ((bands[j]?).getD ⟨0,0⟩)) ∧
  (∀ b ∈ bands, ∃ t ∈ ticks, ChronHit b t)

instance (bands : List ChronBand) (indices : List Nat) (ticks : List Int) :
    Decidable (ChronOrderCertificate bands indices ticks) := by
  unfold ChronOrderCertificate ChronSeparate ChronHit
  infer_instance

def chronOrderCheck (bands : List ChronBand) (indices : List Nat) (ticks : List Int) : Bool :=
  decide (ChronOrderCertificate bands indices ticks)

/-- A checked chain is separated and no other separated source chain is longer. -/
theorem chronOrderCheck_sound (bands : List ChronBand) (indices : List Nat) (ticks : List Int)
    (accepted : chronOrderCheck bands indices ticks = true) :
    ChronOrderCertificate bands indices ticks ∧
    (selectedBands bands indices).Pairwise ChronSeparate ∧
    (∀ b, b ∈ selectedBands bands indices → b ∈ bands) ∧
    (∀ chain : List ChronBand, chain.Pairwise ChronSeparate →
      (∀ b, b ∈ chain → b ∈ bands) → chain.length ≤ indices.length) := by
  have cert : ChronOrderCertificate bands indices ticks := of_decide_eq_true accepted
  constructor
  · exact cert
  rcases cert with ⟨equal, inRange, ordered, hitting⟩
  constructor
  · apply List.pairwise_map.mpr
    exact ordered.imp (fun h => h.2)
  constructor
  · intro b member
    obtain ⟨i, imem, eq⟩ := List.mem_map.mp member
    have bound := inRange i imem
    rw [List.getElem?_eq_getElem bound] at eq
    simp only [Option.getD_some] at eq
    rw [← eq]
    exact List.getElem_mem bound
  · intro chain separated included
    have chainHitting : ∀ b, b ∈ chain → ∃ t, t ∈ ticks ∧ ChronHit b t := by
      intro b member
      exact hitting b (included b member)
    have bound := separated_chain_hitting_bound chain ticks separated chainHitting
    rw [equal]
    exact bound


/-- Strict band separation is equivalent to strict order for every age choice. -/
theorem chron_separation_iff_all_choices (a b : ChronBand)
    (aValid : a.lower ≤ a.upper) (bValid : b.lower ≤ b.upper) :
    ChronSeparate a b ↔
      (∀ x y : Int, ChronHit a x → ChronHit b y → x < y) := by
  constructor
  · intro separated x y hx hy
    unfold ChronSeparate at separated
    unfold ChronHit at hx hy
    omega
  · intro ordered
    exact ordered a.upper b.lower ⟨aValid, Int.le_refl _⟩ ⟨Int.le_refl _, bValid⟩

end Pollenomics
