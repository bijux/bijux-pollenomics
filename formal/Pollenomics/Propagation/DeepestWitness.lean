import Pollenomics.Propagation.DeepestDetection

namespace Pollenomics.Deepest

def completionCheck : List Cell → List Bool → Bool
  | [], [] => true
  | .unknown :: cs, _ :: bs => completionCheck cs bs
  | .zero :: cs, b :: bs => !b && completionCheck cs bs
  | .positive :: cs, b :: bs => b && completionCheck cs bs
  | _, _ => false

theorem completionCheck_sound (cells : List Cell) (values : List Bool)
    (accepted : completionCheck cells values = true) : Completion cells values := by
  induction cells generalizing values with
  | nil =>
    cases values with
    | nil => exact .nil
    | cons b bs => simp [completionCheck] at accepted
  | cons cell cs ih =>
    cases values with
    | nil => simp [completionCheck] at accepted
    | cons b bs =>
      cases cell with
      | unknown => exact .cons (by trivial) (ih bs (by simpa [completionCheck] using accepted))
      | zero =>
        cases b with
        | false => exact .cons rfl (ih bs (by simpa [completionCheck] using accepted))
        | true => simp [completionCheck] at accepted
      | positive =>
        cases b with
        | false => simp [completionCheck] at accepted
        | true => exact .cons rfl (ih bs (by simpa [completionCheck] using accepted))

def witnessCheck (cells : List Cell) (values : List Bool) (position : Option Nat) : Bool :=
  completionCheck cells values && first values == position

theorem witnessCheck_sound (cells : List Cell) (values : List Bool) (position : Option Nat)
    (accepted : witnessCheck cells values position = true) :
    Completion cells values ∧ first values = position := by
  simp only [witnessCheck, Bool.and_eq_true, beq_iff_eq] at accepted
  exact ⟨completionCheck_sound cells values accepted.1, accepted.2⟩

def witnessBatchCheck (cells : List Cell) : List Nat → List (List Bool) → Bool
  | [], [] => true
  | index :: indices, values :: rest =>
      witnessCheck cells values (if index = cells.length then none else some index) &&
        witnessBatchCheck cells indices rest
  | _, _ => false

theorem witnessBatchCheck_sound (cells : List Cell) (indices : List Nat)
    (witnesses : List (List Bool)) (index : Nat)
    (accepted : witnessBatchCheck cells indices witnesses = true)
    (member : index ∈ indices) :
    ∃ values ∈ witnesses, Completion cells values ∧
      first values = (if index = cells.length then none else some index) := by
  induction indices generalizing witnesses with
  | nil => simp at member
  | cons head tail ih =>
    cases witnesses with
    | nil => simp [witnessBatchCheck] at accepted
    | cons values rest =>
      simp only [witnessBatchCheck, Bool.and_eq_true] at accepted
      simp only [List.mem_cons] at member
      cases member with
      | inl eq =>
        subst index
        exact ⟨values, by simp, witnessCheck_sound cells values _ accepted.1⟩
      | inr mem =>
        obtain ⟨v, hv, completion, found⟩ := ih rest accepted.2 mem
        exact ⟨v, by simp [hv], completion, found⟩

end Pollenomics.Deepest
