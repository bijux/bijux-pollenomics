import Pollenomics.Time.PlaybackPartition

open Pollenomics.PlaybackPartition

example : check 0 200 [{younger := 100, older := 200}, {younger := 0, older := 100}] = true := by decide
example : check 0 200 [{younger := 0, older := 100}] = false := by decide
example : check 0 200 [{younger := 100, older := 200}] = false := by decide
example : check 0 200 [{younger := 150, older := 200}, {younger := 0, older := 100}] = false := by decide
example : check 4 4 [{younger := 4, older := 4}] = true := by decide
#print axioms Pollenomics.PlaybackPartition.request_sound
