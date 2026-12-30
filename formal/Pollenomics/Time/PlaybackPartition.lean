import Lean

namespace Pollenomics.PlaybackPartition

/-- Exact integer coordinates on a declared positive common scale. -/
structure Frame where
  younger : Int
  older : Int
  deriving Lean.FromJson, DecidableEq

/-- A closed, oldest-to-present chain with both external endpoints fixed. -/
def Chain (younger older : Int) : List Frame → Prop
  | [] => younger = older
  | frame :: rest =>
    frame.older = older ∧ frame.younger ≤ frame.older ∧
      Chain younger frame.younger rest

/-- A finite certificate requires at least one frame. -/
def Valid (younger older : Int) (frames : List Frame) : Prop :=
  frames ≠ [] ∧ Chain younger older frames

def chainDecidable (younger older : Int) : (frames : List Frame) → Decidable (Chain younger older frames)
  | [] => inferInstanceAs (Decidable (younger = older))
  | frame :: rest =>
    letI : Decidable (Chain younger frame.younger rest) := chainDecidable younger frame.younger rest
    inferInstanceAs (Decidable (frame.older = older ∧ frame.younger ≤ frame.older ∧ Chain younger frame.younger rest))

instance (younger older : Int) (frames : List Frame) : Decidable (Chain younger older frames) :=
  chainDecidable younger older frames

instance (younger older : Int) (frames : List Frame) : Decidable (Valid younger older frames) := by
  unfold Valid
  infer_instance

def check (younger older : Int) (frames : List Frame) : Bool :=
  decide (Valid younger older frames)

theorem check_sound (younger older : Int) (frames : List Frame)
    (accepted : check younger older frames = true) : Valid younger older frames := by
  exact of_decide_eq_true accepted

/-- A valid finite chain covers every integer point on its declared scale. -/
theorem chain_covers (frames : List Frame) (younger older point : Int)
    (valid : Chain younger older frames) (nonempty : frames ≠ [])
    (inside : younger ≤ point ∧ point ≤ older) :
    ∃ frame ∈ frames, frame.younger ≤ point ∧ point ≤ frame.older := by
  induction frames generalizing older with
  | nil => contradiction
  | cons frame rest ih =>
    simp only [Chain] at valid
    by_cases located : frame.younger ≤ point
    · exact ⟨frame, by simp, located, by omega⟩
    · cases rest with
      | nil =>
        simp only [Chain] at valid
        have impossible : False := by omega
        exact impossible.elim
      | cons next tail =>
        have member := ih frame.younger valid.2.2 (by simp)
          ⟨inside.1, Int.le_of_lt (Int.lt_of_not_ge located)⟩
        rcases member with ⟨found, present, bound⟩
        exact ⟨found, by simp [present], bound⟩

theorem check_covers (younger older point : Int) (frames : List Frame)
    (accepted : check younger older frames = true)
    (inside : younger ≤ point ∧ point ≤ older) :
    ∃ frame ∈ frames, frame.younger ≤ point ∧ point ≤ frame.older := by
  have valid := check_sound younger older frames accepted
  exact chain_covers frames younger older point valid.2 valid.1 inside

structure Request where
  scale : Nat
  younger : Int
  older : Int
  frames : List Frame
  deriving Lean.FromJson

def requestCheck (request : Request) : Bool :=
  decide (0 < request.scale) && check request.younger request.older request.frames

theorem request_sound (request : Request) (point : Int)
    (accepted : requestCheck request = true)
    (inside : request.younger ≤ point ∧ point ≤ request.older) :
    0 < request.scale ∧
      ∃ frame ∈ request.frames, frame.younger ≤ point ∧ point ≤ frame.older := by
  simp only [requestCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact ⟨accepted.1, check_covers request.younger request.older point request.frames accepted.2 inside⟩

end Pollenomics.PlaybackPartition
