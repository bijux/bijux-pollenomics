import Pollenomics.Time.DepthOrder

namespace Pollenomics

/-- Vertices of the proposed pairwise disjoint inversions, in pair order. -/
def crossOrderVertices (pairs : List (Int × Int)) : List Int :=
  pairs.flatMap (fun pair => [pair.1, pair.2])

/-- Select an omitted endpoint when the two endpoints cannot both be retained. -/
def crossOrderOmission (kept : List Int) (pair : Int × Int) : Int :=
  if pair.1 ∈ kept then pair.2 else pair.1

theorem crossOrderOmissions_sublist (kept : List Int) (pairs : List (Int × Int)) :
    List.Sublist (pairs.map (crossOrderOmission kept)) (crossOrderVertices pairs) := by
  induction pairs with
  | nil => simp [crossOrderVertices]
  | cons pair rest ih =>
    cases pair with
    | mk a b =>
      by_cases member : a ∈ kept
      · simp only [List.map_cons, crossOrderOmission, member, ↓reduceIte,
          crossOrderVertices, List.flatMap_cons]
        exact List.Sublist.cons a (List.Sublist.cons₂ b ih)
      · simp only [List.map_cons, crossOrderOmission, member, ↓reduceIte,
          crossOrderVertices, List.flatMap_cons]
        exact List.Sublist.cons₂ a (List.Sublist.cons b ih)

/-- Disjoint incompatible pairs each require a distinct omission. -/
theorem crossOrder_exclusion_bound (roster kept : List Int) (pairs : List (Int × Int))
    (keptDistinct : kept.Nodup)
    (keptOwned : ∀ x, x ∈ kept → x ∈ roster)
    (verticesDistinct : (crossOrderVertices pairs).Nodup)
    (pairOwned : ∀ pair, pair ∈ pairs → pair.1 ∈ roster ∧ pair.2 ∈ roster)
    (incompatible : ∀ pair, pair ∈ pairs → ¬ (pair.1 ∈ kept ∧ pair.2 ∈ kept)) :
    kept.length + pairs.length ≤ roster.length := by
  have chosenDistinct : (pairs.map (crossOrderOmission kept)).Nodup :=
    (crossOrderOmissions_sublist kept pairs).nodup verticesDistinct
  have chosenProperty : ∀ x, x ∈ pairs.map (crossOrderOmission kept) →
      x ∉ kept ∧ x ∈ roster := by
    intro x member
    obtain ⟨pair, inPairs, equal⟩ := List.mem_map.mp member
    subst x
    have owned := pairOwned pair inPairs
    have conflict := incompatible pair inPairs
    by_cases first : pair.1 ∈ kept
    · simp only [crossOrderOmission, first, ↓reduceIte]
      exact ⟨fun second => conflict ⟨first, second⟩, owned.2⟩
    · rw [crossOrderOmission, if_neg first]
      exact ⟨first, owned.1⟩
  have distinct : (kept ++ pairs.map (crossOrderOmission kept)).Nodup := by
    apply List.nodup_append.mpr
    refine ⟨keptDistinct, chosenDistinct, ?_⟩
    intro a ha b hb equal
    have omitted := (chosenProperty b hb).1
    subst b
    exact omitted ha
  have included : ∀ x, x ∈ kept ++ pairs.map (crossOrderOmission kept) → x ∈ roster := by
    intro x member
    rcases List.mem_append.mp member with retained | omitted
    · exact keptOwned x retained
    · exact (chosenProperty x omitted).2
  have bound := distinct_subset_length (kept ++ pairs.map (crossOrderOmission kept))
    roster distinct included
  simpa only [List.length_append, List.length_map] using bound

/-- Retained samples agree whenever their first ordering is strict. -/
def CrossOrderAgreement (first second : Int → Int) (kept : List Int) : Prop :=
  ∀ a, a ∈ kept → ∀ b, b ∈ kept → first a < first b → second a < second b

instance (first second : Int → Int) (kept : List Int) :
    Decidable (CrossOrderAgreement first second kept) := by
  unfold CrossOrderAgreement
  infer_instance

/-- Either orientation of a strict reversal contradicts common ordering. -/
def CrossOrderReversal (first second : Int → Int) (pair : Int × Int) : Prop :=
  (first pair.1 < first pair.2 ∧ second pair.2 < second pair.1) ∨
  (first pair.2 < first pair.1 ∧ second pair.1 < second pair.2)

theorem crossOrder_reversal_excludes (first second : Int → Int) (kept : List Int)
    (pair : Int × Int) (agreement : CrossOrderAgreement first second kept)
    (reversal : CrossOrderReversal first second pair) :
    ¬ (pair.1 ∈ kept ∧ pair.2 ∈ kept) := by
  intro both
  rcases reversal with forward | backward
  · have ordered := agreement pair.1 both.1 pair.2 both.2 forward.1
    omega
  · have ordered := agreement pair.2 both.2 pair.1 both.1 backward.1
    omega

/-- A common chain meeting the disjoint-reversal bound has maximal size. -/
theorem crossOrder_optimal (first second : Int → Int) (roster kept : List Int)
    (pairs : List (Int × Int))
    (keptAgreement : CrossOrderAgreement first second kept)
    (verticesDistinct : (crossOrderVertices pairs).Nodup)
    (pairOwned : ∀ pair, pair ∈ pairs → pair.1 ∈ roster ∧ pair.2 ∈ roster)
    (pairReversed : ∀ pair, pair ∈ pairs → CrossOrderReversal first second pair)
    (attains : kept.length + pairs.length = roster.length) :
    CrossOrderAgreement first second kept ∧
      ∀ candidate : List Int, candidate.Nodup →
        (∀ x, x ∈ candidate → x ∈ roster) →
        CrossOrderAgreement first second candidate → candidate.length ≤ kept.length := by
  constructor
  · exact keptAgreement
  · intro candidate distinct owned agreement
    have incompatible : ∀ pair, pair ∈ pairs → ¬ (pair.1 ∈ candidate ∧ pair.2 ∈ candidate) := by
      intro pair member
      exact crossOrder_reversal_excludes first second candidate pair agreement (pairReversed pair member)
    have bound := crossOrder_exclusion_bound roster candidate pairs distinct owned verticesDistinct pairOwned incompatible
    omega

/-- Source labels and ages supplied to the finite cross-core comparison. -/
structure CrossOrderRow where
  sample : Int
  core : Nat
  first : Int
  second : Int
  deriving DecidableEq, Repr, Lean.FromJson

def crossOrderRow (rows : List CrossOrderRow) (sample : Int) : CrossOrderRow :=
  ((rows.find? (fun row => row.sample == sample))).getD ⟨0, 0, 0, 0⟩

def crossOrderFirst (rows : List CrossOrderRow) (sample : Int) : Int :=
  (crossOrderRow rows sample).first

def crossOrderSecond (rows : List CrossOrderRow) (sample : Int) : Int :=
  (crossOrderRow rows sample).second

def CrossOrderCertificate (rows : List CrossOrderRow) (kept : List Int)
    (pairs : List (Int × Int)) : Prop :=
  let roster := rows.map CrossOrderRow.sample
  roster.Nodup ∧
  (rows.map CrossOrderRow.first).Nodup ∧
  (rows.map CrossOrderRow.second).Nodup ∧
  (∀ row ∈ rows, 0 < row.sample ∧ (row.core = 0 ∨ row.core = 1)) ∧
  kept.Nodup ∧
  (∀ sample ∈ kept, sample ∈ roster) ∧
  kept.Pairwise (fun a b => crossOrderFirst rows a < crossOrderFirst rows b ∧
    crossOrderSecond rows a < crossOrderSecond rows b) ∧
  CrossOrderAgreement (crossOrderFirst rows) (crossOrderSecond rows) kept ∧
  (crossOrderVertices pairs).Nodup ∧
  (∀ pair ∈ pairs, pair.1 ∈ roster ∧ pair.2 ∈ roster ∧
    (crossOrderRow rows pair.1).core ≠ (crossOrderRow rows pair.2).core ∧
    CrossOrderReversal (crossOrderFirst rows) (crossOrderSecond rows) pair) ∧
  kept.length + pairs.length = roster.length ∧
  (∃ row ∈ rows, row.core = 0) ∧
  (∃ row ∈ rows, row.core = 1)

instance (rows : List CrossOrderRow) (kept : List Int) (pairs : List (Int × Int)) :
    Decidable (CrossOrderCertificate rows kept pairs) := by
  unfold CrossOrderCertificate CrossOrderReversal
  infer_instance

def crossOrderCheck (rows : List CrossOrderRow) (kept : List Int)
    (pairs : List (Int × Int)) : Bool :=
  decide (CrossOrderCertificate rows kept pairs)

/-- An accepted witness gives a largest retained set for the supplied point ages. -/
theorem crossOrderCheck_sound (rows : List CrossOrderRow) (kept : List Int)
    (pairs : List (Int × Int)) (accepted : crossOrderCheck rows kept pairs = true) :
    CrossOrderCertificate rows kept pairs ∧
      ∀ candidate : List Int, candidate.Nodup →
        (∀ x, x ∈ candidate → x ∈ rows.map CrossOrderRow.sample) →
        CrossOrderAgreement (crossOrderFirst rows) (crossOrderSecond rows) candidate →
        candidate.length ≤ kept.length := by
  have certificate : CrossOrderCertificate rows kept pairs := of_decide_eq_true accepted
  have agreement := certificate.2.2.2.2.2.2.2.1
  have distinct := certificate.2.2.2.2.2.2.2.2.1
  have pairEvidence := certificate.2.2.2.2.2.2.2.2.2.1
  have attained := certificate.2.2.2.2.2.2.2.2.2.2.1
  have owned : ∀ pair, pair ∈ pairs →
      pair.1 ∈ rows.map CrossOrderRow.sample ∧ pair.2 ∈ rows.map CrossOrderRow.sample := by
    intro pair member
    exact ⟨(pairEvidence pair member).1, (pairEvidence pair member).2.1⟩
  have reversed : ∀ pair, pair ∈ pairs →
      CrossOrderReversal (crossOrderFirst rows) (crossOrderSecond rows) pair := by
    intro pair member
    exact (pairEvidence pair member).2.2.2
  have optimal := crossOrder_optimal (crossOrderFirst rows) (crossOrderSecond rows)
    (rows.map CrossOrderRow.sample) kept pairs agreement distinct owned reversed attained
  exact ⟨certificate, optimal.2⟩

end Pollenomics
