import Pollenomics.Statistics.StandardErrorTriangle

open Pollenomics

example : triangleEnvelopeCheck 10 4 3 1 true = true := by decide
example : triangleEnvelopeCheck 10 4 3 0 false = true := by decide
example : triangleEnvelopeCheck 10 4 3 0 true = false := by decide
example : triangleEnvelopeCheck 0 0 0 0 true = true := by decide
example : triangleEnvelopeCheck (-1) 0 0 1 true = false := by decide
example : triangleEnvelopeCheck 3 2 1 (-1) false = false := by decide

#print axioms Pollenomics.triangle_envelope_iff
#print axioms Pollenomics.triangleEnvelopeCheck_disposition
#print axioms Pollenomics.triangleEnvelopeCheck_sound
