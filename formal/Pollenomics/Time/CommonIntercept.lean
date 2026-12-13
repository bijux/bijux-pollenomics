import Lean
namespace Pollenomics.CommonIntercept

structure Row where
  depth : Int
  lower : Int
  upper : Int
  deriving Lean.FromJson, BEq, DecidableEq

/-- Maximum of a nonempty finite integer roster. -/
theorem maximum_roster (head : Int) (tail : List Int) :
    ∃ value : Int, (value = head ∨ value ∈ tail) ∧ head ≤ value ∧
      ∀ item ∈ tail, item ≤ value := by
  induction tail generalizing head with
  | nil => exact ⟨head, Or.inl rfl, by omega, by simp⟩
  | cons next rest ih =>
    obtain ⟨value, source, nextLe, restLe⟩ := ih next
    by_cases h : head ≤ value
    · refine ⟨value, ?_, h, ?_⟩
      · rcases source with same | member
        · subst value; exact Or.inr (by simp)
        · exact Or.inr (by simp [member])
      · intro item present
        rcases List.mem_cons.mp present with same | member
        · subst item; exact nextLe
        · exact restLe item member
    · refine ⟨head, Or.inl rfl, by omega, ?_⟩
      intro item present
      rcases List.mem_cons.mp present with same | member
      · subst item; omega
      · have bound := restLe item member
        omega

def lowerIntercept (row : Row) (p q : Int) : Int := row.lower*q - p*row.depth

def upperIntercept (row : Row) (p q : Int) : Int := row.upper*q - p*row.depth

/-- All intercept constraints admit one common value exactly when every lower
bound is below every upper bound. The common value uses the same positive
integer scale as the supplied represented slope. -/
theorem common_intercept (rows : List Row) (p q : Int) (nonempty : rows ≠ []) :
    (∃ c : Int, ∀ row ∈ rows, lowerIntercept row p q ≤ c ∧ c ≤ upperIntercept row p q) ↔
    (∀ a ∈ rows, ∀ b ∈ rows, lowerIntercept a p q ≤ upperIntercept b p q) := by
  constructor
  · rintro ⟨c, fits⟩ a ha b hb
    exact Int.le_trans (fits a ha).1 (fits b hb).2
  · intro crosses
    cases rows with
    | nil => contradiction
    | cons first rest =>
      obtain ⟨c, source, firstLe, tailLe⟩ := maximum_roster (lowerIntercept first p q) (rest.map (fun row => lowerIntercept row p q))
      have chosen : ∃ row ∈ first :: rest, lowerIntercept row p q = c := by
        rcases source with same | member
        · refine ⟨first, by simp, ?_⟩; exact same.symm
        · obtain ⟨row, present, same⟩ := List.mem_map.mp member
          exact ⟨row, by simp [present], same⟩
      obtain ⟨chosen, present, same⟩ := chosen
      refine ⟨c, ?_⟩
      intro row member
      constructor
      · rcases List.mem_cons.mp member with eq | inRest
        · subst row; exact firstLe
        · exact tailLe _ (List.mem_map.mpr ⟨row, inRest, rfl⟩)
      · rw [← same]
        exact crosses chosen present row member
/-- The ordered pair inequalities are exactly the cross-intercept
inequalities for a finite roster with distinct depths and valid age bands. -/
theorem pairwise_cross (rows : List Row) (p q : Int)
    (qPositive : 0 < q)
    (valid : ∀ row ∈ rows, row.lower ≤ row.upper)
    (distinct : ∀ a ∈ rows, ∀ b ∈ rows, a.depth = b.depth → a = b) :
    (∀ a ∈ rows, ∀ b ∈ rows, a.depth < b.depth →
      (b.lower - a.upper)*q ≤ p*(b.depth-a.depth) ∧
      p*(b.depth-a.depth) ≤ (b.upper-a.lower)*q) ↔
    (∀ a ∈ rows, ∀ b ∈ rows, lowerIntercept a p q ≤ upperIntercept b p q) := by
  constructor
  · intro pairs a ha b hb
    by_cases before : a.depth < b.depth
    · have bound := (pairs a ha b hb before).2
      simp only [lowerIntercept, upperIntercept, Int.sub_mul, Int.mul_sub] at *
      omega
    · by_cases after : b.depth < a.depth
      · have bound := (pairs b hb a ha after).1
        simp only [lowerIntercept, upperIntercept, Int.sub_mul, Int.mul_sub] at *
        omega
      · have eq : a.depth = b.depth := by omega
        have same := distinct a ha b hb eq
        subst b
        have band := valid a ha
        have scaled := Int.mul_le_mul_of_nonneg_right band (Int.le_of_lt qPositive)
        simp only [lowerIntercept, upperIntercept]
        omega
  · intro crosses a ha b hb _
    have low := crosses b hb a ha
    have high := crosses a ha b hb
    simp only [lowerIntercept, upperIntercept, Int.sub_mul, Int.mul_sub] at *
    constructor <;> omega

/-- A finite roster has one intercept for a represented slope iff its
complete ordered-pair slope inequalities all hold. -/
theorem pairwise_common_intercept (rows : List Row) (p q : Int)
    (nonempty : rows ≠ []) (qPositive : 0 < q)
    (valid : ∀ row ∈ rows, row.lower ≤ row.upper)
    (distinct : ∀ a ∈ rows, ∀ b ∈ rows, a.depth = b.depth → a = b) :
    (∀ a ∈ rows, ∀ b ∈ rows, a.depth < b.depth →
      (b.lower - a.upper)*q ≤ p*(b.depth-a.depth) ∧
      p*(b.depth-a.depth) ≤ (b.upper-a.lower)*q) ↔
    (∃ c : Int, ∀ row ∈ rows, lowerIntercept row p q ≤ c ∧ c ≤ upperIntercept row p q) := by
  rw [pairwise_cross rows p q qPositive valid distinct]
  exact (common_intercept rows p q nonempty).symm

end Pollenomics.CommonIntercept
