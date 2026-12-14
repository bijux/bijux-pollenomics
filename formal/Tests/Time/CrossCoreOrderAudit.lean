import Pollenomics.Time.CrossCoreOrder

open Pollenomics

example (rows : List CrossOrderRow) (kept : List Int) (pairs : List (Int × Int))
    (accepted : crossOrderCheck rows kept pairs = true) :
    CrossOrderCertificate rows kept pairs ∧
      ∀ candidate : List Int, candidate.Nodup →
        (∀ x, x ∈ candidate → x ∈ rows.map CrossOrderRow.sample) →
        CrossOrderAgreement (crossOrderFirst rows) (crossOrderSecond rows) candidate →
        candidate.length ≤ kept.length :=
  crossOrderCheck_sound rows kept pairs accepted

example : crossOrderCheck [⟨1, 0, 1, 1⟩, ⟨2, 0, 2, 3⟩, ⟨3, 1, 3, 2⟩]
    [1, 2] [(2, 3)] = true := by decide

example : crossOrderCheck [⟨1, 0, 1, 1⟩, ⟨2, 0, 2, 3⟩, ⟨3, 1, 3, 2⟩]
    [1, 2] [(2, 3), (2, 3)] = false := by decide

example : crossOrderCheck [] [] [] = false := by decide

example : crossOrderCheck [⟨1, 0, 1, 1⟩] [1] [] = false := by decide

#print axioms Pollenomics.crossOrderCheck_sound
