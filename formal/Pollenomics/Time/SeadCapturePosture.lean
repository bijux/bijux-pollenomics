import Lean

namespace Pollenomics.SeadCapturePosture

/-- Numeric site spans and captured row families establish capture, not dating validity. -/
def captured (numeric dating relative entityAge geochronology dendro : Nat) : Bool :=
  decide (0 < numeric + dating + relative + entityAge + geochronology + dendro)

theorem captured_of_positive_family (numeric dating relative entityAge geochronology dendro : Nat)
    (h : 0 < numeric ∨ 0 < dating ∨ 0 < relative ∨ 0 < entityAge ∨
      0 < geochronology ∨ 0 < dendro) :
    captured numeric dating relative entityAge geochronology dendro = true := by
  simp only [captured, decide_eq_true_eq]
  rcases h with hn | ha | hr | he | hg | hd
  · exact Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_left hn dating) relative) entityAge) geochronology) dendro
  · exact Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_right numeric ha) relative) entityAge) geochronology) dendro
  · exact Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_right (numeric + dating) hr) entityAge) geochronology) dendro
  · exact Nat.add_pos_left (Nat.add_pos_left (Nat.add_pos_right (numeric + dating + relative) he) geochronology) dendro
  · exact Nat.add_pos_left (Nat.add_pos_right (numeric + dating + relative + entityAge) hg) dendro
  · exact Nat.add_pos_right (numeric + dating + relative + entityAge + geochronology) hd

end Pollenomics.SeadCapturePosture
