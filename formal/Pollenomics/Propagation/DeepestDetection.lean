import Lean
namespace Pollenomics.Deepest
inductive Cell where
  | unknown | zero | positive
  deriving DecidableEq, Repr

def admits : Cell → Bool → Prop
  | .unknown, _ => True
  | .zero, b => b = false
  | .positive, b => b = true

inductive Completion : List Cell → List Bool → Prop where
  | nil : Completion [] []
  | cons : admits c b → Completion cs bs → Completion (c :: cs) (b :: bs)

def first : List Bool → Option Nat
  | [] => none
  | true :: _ => some 0
  | false :: tail => (first tail).map Nat.succ

def possibilities : List Cell → List (Option Nat)
  | [] => [none]
  | .positive :: _ => [some 0]
  | .zero :: tail => (possibilities tail).map (Option.map Nat.succ)
  | .unknown :: tail => some 0 :: (possibilities tail).map (Option.map Nat.succ)

-- Every finite partial series admits at least one binary completion.
theorem inhabited (cells : List Cell) : ∃ values, Completion cells values := by
  induction cells with
  | nil => exact ⟨[], .nil⟩
  | cons c cs ih =>
    obtain ⟨vs, hv⟩ := ih
    cases c with
    | unknown => exact ⟨false :: vs, .cons (by trivial) hv⟩
    | zero => exact ⟨false :: vs, .cons rfl hv⟩
    | positive => exact ⟨true :: vs, .cons rfl hv⟩

theorem exact_possibilities (cells : List Cell) (position : Option Nat) :
    position ∈ possibilities cells ↔ ∃ values, Completion cells values ∧ first values = position := by
  induction cells generalizing position with
  | nil =>
    simp only [possibilities, List.mem_singleton]
    constructor
    · intro h
      subst position
      exact ⟨[], .nil, rfl⟩
    · rintro ⟨values, valid, result⟩
      cases valid
      simpa [first] using result.symm
  | cons c cs ih =>
    cases c with
    | positive =>
      simp only [possibilities, List.mem_singleton]
      constructor
      · intro h
        subst position
        obtain ⟨vs, hv⟩ := inhabited cs
        exact ⟨true :: vs, .cons rfl hv, rfl⟩
      · rintro ⟨values, valid, result⟩
        cases valid with
        | cons admissible rest =>
          simp only [admits] at admissible
          subst_vars
          simp [first]
    | zero =>
      simp only [possibilities, List.mem_map]
      constructor
      · rintro ⟨p, hp, eq⟩
        obtain ⟨vs, valid, result⟩ := (ih p).mp hp
        refine ⟨false :: vs, .cons rfl valid, ?_⟩
        simp only [first, result, eq]
      · rintro ⟨values, valid, result⟩
        cases valid with
        | cons admissible rest =>
          simp only [admits] at admissible
          subst_vars
          refine ⟨first _, (ih _).mpr ⟨_, rest, rfl⟩, ?_⟩
          simp [first]
    | unknown =>
      simp only [possibilities, List.mem_cons, List.mem_map]
      constructor
      · rintro (eq | ⟨p, hp, eq⟩)
        · subst position
          obtain ⟨vs, hv⟩ := inhabited cs
          exact ⟨true :: vs, .cons (by trivial) hv, rfl⟩
        · obtain ⟨vs, valid, result⟩ := (ih p).mp hp
          refine ⟨false :: vs, .cons (by trivial) valid, ?_⟩
          simp only [first, result, eq]
      · rintro ⟨values, valid, result⟩
        cases valid with
        | @cons _ b _ bs admissible rest =>
          cases b with
          | true => left; simpa [first] using result.symm
          | false =>
            right
            refine ⟨first bs, (ih _).mpr ⟨bs, rest, rfl⟩, ?_⟩
            simpa [first] using result


def decode (value : Nat) : Cell :=
  if value = 0 then .unknown else if value = 1 then .zero else .positive

def encoded (cells : List Cell) : List Nat :=
  (possibilities cells).map (fun position => position.getD cells.length)

/-- The sentinel equal to the list length represents no detection. -/
def check (values expected : List Nat) : Bool :=
  values.all (fun x => x ≤ 2) && encoded (values.map decode) == expected

theorem check_sound (values expected : List Nat) (accepted : check values expected = true) :
    values.all (fun x => x ≤ 2) = true ∧ encoded (values.map decode) = expected := by
  simp only [check, Bool.and_eq_true, beq_iff_eq] at accepted
  exact accepted


theorem first_some_lt (values : List Bool) (index : Nat)
    (h : first values = some index) : index < values.length := by
  induction values generalizing index with
  | nil => simp [first] at h
  | cons b tail ih =>
    cases b with
    | true => simp [first] at h; subst index; simp
    | false =>
      cases found : first tail with
      | none => simp [first, found] at h
      | some i =>
        simp [first, found] at h
        subst index
        have bound := ih i found
        simp only [List.length_cons]
        omega


theorem completion_length (cells : List Cell) (values : List Bool)
    (h : Completion cells values) : cells.length = values.length := by
  induction h with
  | nil => rfl
  | cons _ _ ih => simp [ih]

theorem possible_index_lt (cells : List Cell) (index : Nat)
    (h : some index ∈ possibilities cells) : index < cells.length := by
  obtain ⟨values, completion, found⟩ := (exact_possibilities cells (some index)).mp h
  have len := completion_length cells values completion
  rw [len]
  exact first_some_lt values index found



end Pollenomics.Deepest
