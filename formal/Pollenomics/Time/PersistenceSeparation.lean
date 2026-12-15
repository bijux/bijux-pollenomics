import Lean

namespace Pollenomics.PersistenceSeparation

structure Row where
  targetSite : String
  olderSite : String
  targetBin : Int
  olderBin : Int
  trainingSites : List String
  deriving Lean.FromJson

def check (row : Row) : Bool :=
  decide (row.targetSite = row.olderSite ∧
    row.olderBin = row.targetBin + 1 ∧ row.targetSite ∉ row.trainingSites)

theorem accepted_separation (row : Row) (accepted : check row = true) :
    row.targetSite = row.olderSite ∧ row.targetBin < row.olderBin ∧
      row.targetSite ∉ row.trainingSites := by
  have h : row.targetSite = row.olderSite ∧
      row.olderBin = row.targetBin + 1 ∧ row.targetSite ∉ row.trainingSites :=
    of_decide_eq_true accepted
  refine ⟨h.1, ?_, h.2.2⟩
  omega

end Pollenomics.PersistenceSeparation
