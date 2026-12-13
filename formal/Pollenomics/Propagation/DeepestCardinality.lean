import Pollenomics.Propagation.DeepestDetection
namespace Pollenomics.Deepest

def unknownCount : List Cell → Nat
  | [] => 0
  | .unknown :: rest => unknownCount rest + 1
  | _ :: rest => unknownCount rest

inductive CountCompletion : List Cell → List Bool → Nat → Prop where
  | nil : CountCompletion [] [] 0
  | zero : CountCompletion cs bs k → CountCompletion (.zero :: cs) (false :: bs) k
  | positive : CountCompletion cs bs k → CountCompletion (.positive :: cs) (true :: bs) k
  | missingFalse : CountCompletion cs bs k → CountCompletion (.unknown :: cs) (false :: bs) k
  | missingTrue : CountCompletion cs bs k → CountCompletion (.unknown :: cs) (true :: bs) (k+1)

theorem count_le_unknown (cells : List Cell) (values : List Bool) (k : Nat)
    (completion : CountCompletion cells values k) : k ≤ unknownCount cells := by
  induction completion with
  | nil => simp [unknownCount]
  | zero _ ih => simpa [unknownCount] using ih
  | positive _ ih => simpa [unknownCount] using ih
  | missingFalse _ ih => simp only [unknownCount]; omega
  | missingTrue _ ih => simp only [unknownCount]; omega

theorem fill_exact (cells : List Cell) (k : Nat) (bound : k ≤ unknownCount cells) :
    ∃ values, CountCompletion cells values k := by
  induction cells generalizing k with
  | nil =>
    simp [unknownCount] at bound
    subst k
    exact ⟨[], .nil⟩
  | cons c cs ih =>
    cases c with
    | zero =>
      have h : k ≤ unknownCount cs := by simpa [unknownCount] using bound
      obtain ⟨vs, hv⟩ := ih k h
      exact ⟨false :: vs, .zero hv⟩
    | positive =>
      have h : k ≤ unknownCount cs := by simpa [unknownCount] using bound
      obtain ⟨vs, hv⟩ := ih k h
      exact ⟨true :: vs, .positive hv⟩
    | unknown =>
      cases k with
      | zero =>
        obtain ⟨vs, hv⟩ := ih 0 (by omega)
        exact ⟨false :: vs, .missingFalse hv⟩
      | succ k =>
        have h : k ≤ unknownCount cs := by simp only [unknownCount] at bound; omega
        obtain ⟨vs, hv⟩ := ih k h
        exact ⟨true :: vs, .missingTrue hv⟩


def countedPossibilities : List Cell → Nat → List (Option Nat)
  | [], 0 => [none]
  | [], _+1 => []
  | .zero :: tail, k => (countedPossibilities tail k).map (Option.map Nat.succ)
  | .positive :: tail, k => if k ≤ unknownCount tail then [some 0] else []
  | .unknown :: tail, k =>
      (if 0 < k ∧ k - 1 ≤ unknownCount tail then [some 0] else []) ++
      (countedPossibilities tail k).map (Option.map Nat.succ)

theorem counted_exact (cells : List Cell) (k : Nat) (position : Option Nat) :
    position ∈ countedPossibilities cells k ↔
      ∃ values, CountCompletion cells values k ∧ first values = position := by
  induction cells generalizing k position with
  | nil =>
    cases k with
    | zero =>
      simp only [countedPossibilities, List.mem_singleton]
      constructor
      · intro h; subst position; exact ⟨[], .nil, rfl⟩
      · rintro ⟨values, valid, result⟩; cases valid; simpa [first] using result.symm
    | succ k =>
      simp only [countedPossibilities, List.not_mem_nil, false_iff]
      rintro ⟨values, valid, _⟩
      cases valid
  | cons c cs ih =>
    cases c with
    | zero =>
      simp only [countedPossibilities, List.mem_map]
      constructor
      · rintro ⟨p, hp, eq⟩
        obtain ⟨vs, valid, result⟩ := (ih k p).mp hp
        refine ⟨false :: vs, .zero valid, ?_⟩
        simp only [first, result, eq]
      · rintro ⟨values, valid, result⟩
        cases valid with
        | zero rest =>
          refine ⟨first _, (ih _ _).mpr ⟨_, rest, rfl⟩, ?_⟩
          simpa [first] using result
    | positive =>
      simp only [countedPossibilities]
      split
      · rename_i bounded
        simp only [List.mem_singleton]
        constructor
        · intro h; subst position
          obtain ⟨vs, hv⟩ := fill_exact cs k bounded
          exact ⟨true :: vs, .positive hv, rfl⟩
        · rintro ⟨values, valid, result⟩
          cases valid with
          | positive rest => simpa [first] using result.symm
      · rename_i unbounded
        simp only [List.not_mem_nil, false_iff]
        rintro ⟨values, valid, _⟩
        cases valid with
        | positive rest =>
          have h := count_le_unknown _ _ _ rest
          exact unbounded h
    | unknown =>
      simp only [countedPossibilities, List.mem_append, List.mem_map]
      constructor
      · rintro (head | ⟨p, hp, eq⟩)
        · split at head
          · rename_i bound
            simp only [List.mem_singleton] at head
            subst position
            have pos : 0 < k := bound.1
            have use : k - 1 ≤ unknownCount cs := bound.2
            obtain ⟨vs, hv⟩ := fill_exact cs (k-1) use
            have equation : k - 1 + 1 = k := by omega
            rw [← equation]
            exact ⟨true :: vs, .missingTrue hv, rfl⟩
          · simp at head
        · obtain ⟨vs, valid, result⟩ := (ih k p).mp hp
          refine ⟨false :: vs, .missingFalse valid, ?_⟩
          simp only [first, result, eq]
      · rintro ⟨values, valid, result⟩
        cases valid with
        | missingFalse rest =>
          right
          refine ⟨first _, (ih _ _).mpr ⟨_, rest, rfl⟩, ?_⟩
          simpa [first] using result
        | @missingTrue _ _ n rest =>
          left
          have count := count_le_unknown _ _ _ rest
          have bound : 0 < n+1 ∧ n+1-1 ≤ unknownCount cs := by
            constructor
            · exact Nat.zero_lt_succ n
            · simpa using count
          rw [if_pos bound]
          simp only [List.mem_singleton]
          simpa [first] using result.symm


def boundedPossibilities (cells : List Cell) (minimum maximum : Nat) : List (Option Nat) :=
  ((List.range (maximum+1)).filter (fun k => minimum ≤ k)).flatMap (countedPossibilities cells)

theorem bounded_exact (cells : List Cell) (minimum maximum : Nat) (position : Option Nat) :
    position ∈ boundedPossibilities cells minimum maximum ↔
      ∃ k values, minimum ≤ k ∧ k ≤ maximum ∧ CountCompletion cells values k ∧ first values = position := by
  simp only [boundedPossibilities, List.mem_flatMap, List.mem_filter, List.mem_range, decide_eq_true_eq]
  constructor
  · rintro ⟨k, ⟨less, lower⟩, member⟩
    obtain ⟨values, completion, result⟩ := (counted_exact cells k position).mp member
    exact ⟨k, values, lower, by omega, completion, result⟩
  · rintro ⟨k, values, lower, upper, completion, result⟩
    exact ⟨k, ⟨by omega, lower⟩, (counted_exact cells k position).mpr ⟨values, completion, result⟩⟩



def boundedEncoded (cells : List Cell) (minimum maximum : Nat) : List Nat :=
  (boundedPossibilities cells minimum maximum).map (fun position => position.getD cells.length)

/-- Check exactly the represented candidate set, including the no-detection sentinel. -/
def boundedCertificate (values expected : List Nat) (minimum maximum : Nat) : Prop :=
  (∀ value ∈ values, value ≤ 2) ∧ minimum ≤ maximum ∧
  maximum ≤ unknownCount (values.map decode) ∧ expected.Nodup ∧
  (∀ value ∈ expected, value ∈ boundedEncoded (values.map decode) minimum maximum) ∧
  (∀ value ∈ boundedEncoded (values.map decode) minimum maximum, value ∈ expected)

instance (values expected : List Nat) (minimum maximum : Nat) :
    Decidable (boundedCertificate values expected minimum maximum) := by
  unfold boundedCertificate
  infer_instance

def boundedCheck (values expected : List Nat) (minimum maximum : Nat) : Bool :=
  decide (boundedCertificate values expected minimum maximum)

/-- The checked list has exactly the represented conditional candidate set. -/
theorem boundedCheck_sound (values expected : List Nat) (minimum maximum : Nat)
    (accepted : boundedCheck values expected minimum maximum = true) :
    boundedCertificate values expected minimum maximum := of_decide_eq_true accepted


/-- Counted completions are also ordinary completions of the source cells. -/
theorem counted_completion (cells : List Cell) (values : List Bool) (k : Nat)
    (h : CountCompletion cells values k) : Completion cells values := by
  induction h with
  | nil => exact .nil
  | zero _ ih => exact .cons rfl ih
  | positive _ ih => exact .cons rfl ih
  | missingFalse _ ih => exact .cons (by trivial) ih
  | missingTrue _ ih => exact .cons (by trivial) ih

/-- A real detected index never equals the no-detection sentinel. -/
theorem bounded_index_lt (cells : List Cell) (minimum maximum index : Nat)
    (h : some index ∈ boundedPossibilities cells minimum maximum) : index < cells.length := by
  obtain ⟨k, values, _, _, completion, found⟩ := (bounded_exact cells minimum maximum (some index)).mp h
  have ordinary := counted_completion cells values k completion
  have len := completion_length cells values ordinary
  rw [len]
  exact first_some_lt values index found


/-- Every checked candidate has a completion satisfying the declared count bounds. -/
theorem checked_candidate_attainable (values expected : List Nat) (minimum maximum n : Nat)
    (accepted : boundedCheck values expected minimum maximum = true) (member : n ∈ expected) :
    ∃ position k completion,
      position.getD values.length = n ∧ minimum ≤ k ∧ k ≤ maximum ∧
      CountCompletion (values.map decode) completion k ∧ first completion = position := by
  have valid := boundedCheck_sound values expected minimum maximum accepted
  have encodedMember := valid.2.2.2.2.1 n member
  unfold boundedEncoded at encodedMember
  obtain ⟨position, present, encoded⟩ := List.mem_map.mp encodedMember
  obtain ⟨k, completion, lower, upper, witness, result⟩ :=
    (bounded_exact (values.map decode) minimum maximum position).mp present
  refine ⟨position, k, completion, ?_, lower, upper, witness, result⟩
  simpa only [List.length_map] using encoded

/-- Every completion within the declared bounds has its result in the checked set. -/
theorem checked_completion_reported (values expected : List Nat) (minimum maximum k : Nat)
    (completion : List Bool) (accepted : boundedCheck values expected minimum maximum = true)
    (lower : minimum ≤ k) (upper : k ≤ maximum)
    (witness : CountCompletion (values.map decode) completion k) :
    (first completion).getD values.length ∈ expected := by
  have valid := boundedCheck_sound values expected minimum maximum accepted
  have present := (bounded_exact (values.map decode) minimum maximum (first completion)).mpr
    ⟨k, completion, lower, upper, witness, rfl⟩
  have encodedMember : (first completion).getD (values.map decode).length ∈
      boundedEncoded (values.map decode) minimum maximum := by
    unfold boundedEncoded
    exact List.mem_map.mpr ⟨first completion, present, rfl⟩
  have final := valid.2.2.2.2.2 _ encodedMember
  simpa only [List.length_map] using final

end Pollenomics.Deepest
