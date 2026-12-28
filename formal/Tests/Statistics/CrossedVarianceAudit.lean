import Pollenomics.Statistics.CrossedVariance

open Pollenomics.CrossedVariance

example {α β : Type} (q : Law α β) :
    q.average (fun x y => q.rowEffect x * q.columnEffect y) = 0 ∧
      q.average (fun x y => q.rowEffect x * q.interaction x y) = 0 ∧
      q.average (fun x y => q.columnEffect y * q.interaction x y) = 0 :=
  ⟨q.rowColumnOrthogonal, q.rowInteractionOrthogonal, q.columnInteractionOrthogonal⟩

example {α β : Type} (q : Law α β) :
    q.average (fun x y => Law.square (q.centered x y - q.rowEffect x)) =
      q.average (fun _ y => Law.square (q.columnEffect y)) +
      q.average (fun x y => Law.square (q.interaction x y)) :=
  q.withinRowDecomposition

def pairedCross : Request :=
  ⟨#[1, 1], #[1, 1], #[#[0, 1], #[1, 1]], 1, ⟨12, 4, 4, 4⟩⟩

example : pairedCross.check = true := by native_decide

def drawOnly : Request := ⟨#[1, 1], #[1, 1], #[#[0, 1], #[0, 1]], 1, ⟨16, 0, 16, 0⟩⟩

example : drawOnly.check = true := by native_decide

example : ({drawOnly with response := #[#[1, 0], #[0, 1]]} : Request).check = false := by native_decide

example : ({drawOnly with response := #[#[1, 0], #[0, 1]], moments := ⟨16, 0, 0, 16⟩} :
    Request).check = true := by native_decide

def oneOwner : Request := ⟨#[1], #[1, 2], #[#[0, 1]], 1, ⟨6, 0, 6, 0⟩⟩

example : oneOwner.check = true := by native_decide

example : ({oneOwner with drawWeights := #[1, 1, 1], response := #[#[0, 1, 1]]} :
    Request).check = true := by native_decide

example : ({oneOwner with response := #[#[0]]} : Request).check = false := by native_decide

#print axioms Pollenomics.CrossedVariance.Request.accepted_mathematics
