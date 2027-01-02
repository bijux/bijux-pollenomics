import Std

/-! Composition invariance under an explicitly invertible change of clock. -/
namespace Pollenomics.ChronologyWarp

theorem depth_reading_invariant {Depth Time NewTime Cover : Type}
    (trajectory : Time → Cover) (chronology : Depth → Time)
    (clock : Time → NewTime) (inverse : NewTime → Time)
    (leftInverse : ∀ time, inverse (clock time) = time) (depth : Depth) :
    trajectory (inverse (clock (chronology depth))) = trajectory (chronology depth) := by
  rw [leftInverse]

end Pollenomics.ChronologyWarp
