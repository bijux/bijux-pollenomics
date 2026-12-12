import Pollenomics.Data.KrageholmPanel

open Pollenomics.KrageholmPanel

def controls : List Owner := [
  ⟨1, 2700, some 506, some 36, some 3973⟩,
  ⟨2, 3200, some 408, some 68, some 3955⟩,
  ⟨3, 3700, some 204, some 81, some 2976⟩,
  ⟨4, 4200, some 135, some 35, some 2097⟩,
  ⟨5, 4700, some 160, some 65, some 2654⟩,
  ⟨6, 5200, some 225, some 87, some 2732⟩,
  ⟨7, 6200, some 1, none, some 2⟩]

def claims : List Window := [
  ⟨2700, 3200, [1], 506, 36, 3973⟩,
  ⟨3200, 3700, [2], 408, 68, 3955⟩,
  ⟨3700, 4200, [3], 204, 81, 2976⟩,
  ⟨4200, 4700, [4], 135, 35, 2097⟩,
  ⟨4700, 5200, [5], 160, 65, 2654⟩,
  ⟨5200, 5700, [6], 225, 87, 2732⟩]

example : check controls claims 1 = true := by decide
example : check controls claims 0 = false := by decide
example : check (controls ++ [⟨1, 8000, some 0, some 0, some 0⟩]) claims 2 = false := by decide
example : check (controls.set 2 ⟨3, 4200, some 204, some 81, some 2976⟩) claims 1 = false := by decide
example : check (controls.set 2 ⟨3, 3700, some 204, none, some 2976⟩) claims 1 = false := by decide

#print axioms Pollenomics.KrageholmPanel.sound
