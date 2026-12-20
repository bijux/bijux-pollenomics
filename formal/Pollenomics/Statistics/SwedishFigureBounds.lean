import Lean

namespace Pollenomics.SwedishFigureBounds

def ai (x : Int) : Int := if x < 0 then -x else x

theorem skane_picea (p r o s : Int) (_hs : 0 ≤ s)
  (hp1 : 5*s ≤ 2*p) (hp2 : 2*p ≤ 7*s)
  (hr1 : 13*s ≤ 2*r) (_hr2 : 2*r ≤ 15*s)
  (ho1 : 25*s ≤ 2*o) (_ho2 : 2*o ≤ 27*s) :
  31*s ≤ ai (p-o)-ai (r-o)-p+r+2*o := by
  simp only [ai]
  split <;> split <;> omega

theorem skane_pinus (p r o s : Int) (_hs : 0 ≤ s)
  (_hp1 : 25*s ≤ 2*p) (_hp2 : 2*p ≤ 27*s)
  (hr1 : 5*s ≤ 2*r) (_hr2 : 2*r ≤ 7*s)
  (ho1 : 5*s ≤ 2*o) (_ho2 : 2*o ≤ 7*s) :
  5*s ≤ ai (p-o)-ai (r-o)-p+r+2*o := by
  simp only [ai]
  split <;> split <;> omega

theorem skane_betula (p r o s : Int) (hs : 0 ≤ s)
  (hp1 : 31*s ≤ 2*p) (_hp2 : 2*p ≤ 33*s)
  (hr1 : 3*s ≤ 2*r) (hr2 : 2*r ≤ 5*s)
  (ho1 : 5*s ≤ 2*o) (_ho2 : 2*o ≤ 7*s) :
  3*s ≤ ai (p-o)-ai (r-o)-p+r+2*o := by
  simp only [ai]
  split <;> split <;> omega

theorem skane_poaceae (p r o s : Int) (_hs : 0 ≤ s)
  (_hp1 : 29*s ≤ 2*p) (hp2 : 2*p ≤ 31*s)
  (hr1 : 47*s ≤ 2*r) (hr2 : 2*r ≤ 49*s)
  (ho1 : 37*s ≤ 2*o) (ho2 : 2*o ≤ 39*s) :
  43*s ≤ ai (p-o)-ai (r-o)-p+r+2*o := by
  simp only [ai]
  split <;> split <;> omega

theorem skane_cerealia (p r o s : Int) (_hs : 0 ≤ s)
  (_hp1 : 7*s ≤ 2*p) (hp2 : 2*p ≤ 9*s)
  (hr1 : 63*s ≤ 2*r) (_hr2 : 2*r ≤ 65*s)
  (ho1 : 81*s ≤ 2*o) (_ho2 : 2*o ≤ 83*s) :
  135*s ≤ ai (p-o)-ai (r-o)-p+r+2*o := by
  simp only [ai]
  split <;> split <;> omega

theorem smaland_picea (p r o s : Int) (_hs : 0 ≤ s)
  (hp1 : 31*s ≤ 2*p) (hp2 : 2*p ≤ 33*s)
  (hr1 : 107*s ≤ 2*r) (_hr2 : 2*r ≤ 109*s)
  (ho1 : 87*s ≤ 2*o) (_ho2 : 2*o ≤ 89*s) :
  114*s ≤ ai (p-o)-ai (r-o)+r+o := by
  simp only [ai]
  split <;> split <;> omega

theorem smaland_pinus (p r o s : Int) (_hs : 0 ≤ s)
  (hp1 : 83*s ≤ 2*p) (hp2 : 2*p ≤ 85*s)
  (hr1 : 25*s ≤ 2*r) (hr2 : 2*r ≤ 27*s)
  (ho1 : 37*s ≤ 2*o) (ho2 : 2*o ≤ 39*s) :
  47*s ≤ ai (p-o)-ai (r-o)+r+o := by
  simp only [ai]
  split <;> split <;> omega

theorem smaland_betula (p r o s : Int) (_hs : 0 ≤ s)
  (hp1 : 47*s ≤ 2*p) (_hp2 : 2*p ≤ 49*s)
  (hr1 : 7*s ≤ 2*r) (hr2 : 2*r ≤ 9*s)
  (ho1 : 11*s ≤ 2*o) (ho2 : 2*o ≤ 13*s) :
  24*s ≤ ai (p-o)-ai (r-o)+r+o := by
  simp only [ai]
  split <;> split <;> omega

theorem smaland_poaceae (p r o s : Int) (_hs : 0 ≤ s)
  (_hp1 : 9*s ≤ 2*p) (hp2 : 2*p ≤ 11*s)
  (hr1 : 21*s ≤ 2*r) (hr2 : 2*r ≤ 23*s)
  (ho1 : 35*s ≤ 2*o) (ho2 : 2*o ≤ 37*s) :
  33*s ≤ ai (p-o)-ai (r-o)+r+o := by
  simp only [ai]
  split <;> split <;> omega

theorem ai_triangle (x y : Int) : ai (x+y) ≤ ai x + ai y := by
  simp only [ai]
  split <;> split <;> split <;> omega

theorem ai_difference_upper (x y : Int) (hx : 0 ≤ x) (hy : 0 ≤ y) : ai (x-y) ≤ x+y := by
  simp only [ai]
  split <;> omega

theorem ai_nonnegative (x : Int) : 0 ≤ ai x := by
  simp only [ai]
  split <;> omega

theorem ai_sum_le (xs : List Int) : ai xs.sum ≤ (xs.map ai).sum := by
  induction xs with
  | nil => simp [ai]
  | cons x xs ih =>
    simp only [List.sum_cons, List.map_cons]
    have ht := ai_triangle x xs.sum
    omega

structure Triple where
  p : Int
  r : Int
  o : Int

def gain (x : Triple) : Int := ai (x.p-x.o)-ai (x.r-x.o)

theorem omitted_bound (xs : List Triple)
    (h : ∀ x ∈ xs, 0 ≤ x.r ∧ 0 ≤ x.o) :
    ai ((xs.map Triple.p).sum-(xs.map Triple.o).sum)
      - (xs.map Triple.r).sum - (xs.map Triple.o).sum ≤ (xs.map gain).sum := by
  induction xs with
  | nil => simp [ai]
  | cons x xs ih =>
    have hx := h x (by simp)
    have hs : ∀ y ∈ xs, 0 ≤ y.r ∧ 0 ≤ y.o := by
      intro y hy
      exact h y (by simp [hy])
    have hi := ih hs
    have ht := ai_triangle (x.p-x.o) ((xs.map Triple.p).sum-(xs.map Triple.o).sum)
    have hu := ai_difference_upper x.r x.o hx.1 hx.2
    simp only [List.map_cons, List.sum_cons] at *
    simp only [gain]
    have heq : x.p + (List.map Triple.p xs).sum - (x.o + (List.map Triple.o xs).sum) =
      (x.p-x.o)+((List.map Triple.p xs).sum-(List.map Triple.o xs).sum) := by omega
    rw [heq]
    omega

theorem skane_full (s : Int) (hs : 0 ≤ s) (x0 x1 x2 x3 x4 : Triple) (rest : List Triple)
    (hrest : ∀ x ∈ rest, 0 ≤ x.r ∧ 0 ≤ x.o)
    (hp : (([x0, x1, x2, x3, x4] ++ rest).map Triple.p).sum = 100*s)
    (hr : (([x0, x1, x2, x3, x4] ++ rest).map Triple.r).sum = 100*s)
    (ho : (([x0, x1, x2, x3, x4] ++ rest).map Triple.o).sum = 100*s)
    (h0plo : 5*s ≤ 2*x0.p) (h0phi : 2*x0.p ≤ 7*s)
    (h0rlo : 13*s ≤ 2*x0.r) (h0rhi : 2*x0.r ≤ 15*s)
    (h0olo : 25*s ≤ 2*x0.o) (h0ohi : 2*x0.o ≤ 27*s)
    (h1plo : 25*s ≤ 2*x1.p) (h1phi : 2*x1.p ≤ 27*s)
    (h1rlo : 5*s ≤ 2*x1.r) (h1rhi : 2*x1.r ≤ 7*s)
    (h1olo : 5*s ≤ 2*x1.o) (h1ohi : 2*x1.o ≤ 7*s)
    (h2plo : 31*s ≤ 2*x2.p) (h2phi : 2*x2.p ≤ 33*s)
    (h2rlo : 3*s ≤ 2*x2.r) (h2rhi : 2*x2.r ≤ 5*s)
    (h2olo : 5*s ≤ 2*x2.o) (h2ohi : 2*x2.o ≤ 7*s)
    (h3plo : 29*s ≤ 2*x3.p) (h3phi : 2*x3.p ≤ 31*s)
    (h3rlo : 47*s ≤ 2*x3.r) (h3rhi : 2*x3.r ≤ 49*s)
    (h3olo : 37*s ≤ 2*x3.o) (h3ohi : 2*x3.o ≤ 39*s)
    (h4plo : 7*s ≤ 2*x4.p) (h4phi : 2*x4.p ≤ 9*s)
    (h4rlo : 63*s ≤ 2*x4.r) (h4rhi : 2*x4.r ≤ 65*s)
    (h4olo : 81*s ≤ 2*x4.o) (h4ohi : 2*x4.o ≤ 83*s)
    : 17*s ≤ (([x0, x1, x2, x3, x4] ++ rest).map gain).sum := by
  have ht := omitted_bound rest hrest
  have hrow0 := skane_picea x0.p x0.r x0.o s hs h0plo h0phi h0rlo h0rhi h0olo h0ohi
  have hrow1 := skane_pinus x1.p x1.r x1.o s hs h1plo h1phi h1rlo h1rhi h1olo h1ohi
  have hrow2 := skane_betula x2.p x2.r x2.o s hs h2plo h2phi h2rlo h2rhi h2olo h2ohi
  have hrow3 := skane_poaceae x3.p x3.r x3.o s hs h3plo h3phi h3rlo h3rhi h3olo h3ohi
  have hrow4 := skane_cerealia x4.p x4.r x4.o s hs h4plo h4phi h4rlo h4rhi h4olo h4ohi
  have ha := ai_nonnegative ((rest.map Triple.p).sum-(rest.map Triple.o).sum)
  have hb : (rest.map Triple.p).sum - (rest.map Triple.o).sum ≤ ai ((rest.map Triple.p).sum-(rest.map Triple.o).sum) := by simp only [ai]; split <;> omega
  simp only [List.cons_append, List.nil_append, List.map_cons, List.sum_cons, gain] at *
  omega

theorem smaland_full (s : Int) (hs : 0 ≤ s) (x0 x1 x2 x3 : Triple) (rest : List Triple)
    (hrest : ∀ x ∈ rest, 0 ≤ x.r ∧ 0 ≤ x.o)
    (_hp : (([x0, x1, x2, x3] ++ rest).map Triple.p).sum = 100*s)
    (hr : (([x0, x1, x2, x3] ++ rest).map Triple.r).sum = 100*s)
    (ho : (([x0, x1, x2, x3] ++ rest).map Triple.o).sum = 100*s)
    (h0plo : 31*s ≤ 2*x0.p) (h0phi : 2*x0.p ≤ 33*s)
    (h0rlo : 107*s ≤ 2*x0.r) (h0rhi : 2*x0.r ≤ 109*s)
    (h0olo : 87*s ≤ 2*x0.o) (h0ohi : 2*x0.o ≤ 89*s)
    (h1plo : 83*s ≤ 2*x1.p) (h1phi : 2*x1.p ≤ 85*s)
    (h1rlo : 25*s ≤ 2*x1.r) (h1rhi : 2*x1.r ≤ 27*s)
    (h1olo : 37*s ≤ 2*x1.o) (h1ohi : 2*x1.o ≤ 39*s)
    (h2plo : 47*s ≤ 2*x2.p) (h2phi : 2*x2.p ≤ 49*s)
    (h2rlo : 7*s ≤ 2*x2.r) (h2rhi : 2*x2.r ≤ 9*s)
    (h2olo : 11*s ≤ 2*x2.o) (h2ohi : 2*x2.o ≤ 13*s)
    (h3plo : 9*s ≤ 2*x3.p) (h3phi : 2*x3.p ≤ 11*s)
    (h3rlo : 21*s ≤ 2*x3.r) (h3rhi : 2*x3.r ≤ 23*s)
    (h3olo : 35*s ≤ 2*x3.o) (h3ohi : 2*x3.o ≤ 37*s)
    : 18*s ≤ (([x0, x1, x2, x3] ++ rest).map gain).sum := by
  have ht := omitted_bound rest hrest
  have hrow0 := smaland_picea x0.p x0.r x0.o s hs h0plo h0phi h0rlo h0rhi h0olo h0ohi
  have hrow1 := smaland_pinus x1.p x1.r x1.o s hs h1plo h1phi h1rlo h1rhi h1olo h1ohi
  have hrow2 := smaland_betula x2.p x2.r x2.o s hs h2plo h2phi h2rlo h2rhi h2olo h2ohi
  have hrow3 := smaland_poaceae x3.p x3.r x3.o s hs h3plo h3phi h3rlo h3rhi h3olo h3ohi
  have ha := ai_nonnegative ((rest.map Triple.p).sum-(rest.map Triple.o).sum)
  simp only [List.cons_append, List.nil_append, List.map_cons, List.sum_cons, gain] at *
  omega

theorem row_perturbation (p r o p0 r0 o0 s : Int)
    (hp : 2*ai (p-p0) ≤ s) (hr : 2*ai (r-r0) ≤ s) (ho : 2*ai (o-o0) ≤ s) :
    ai (p0-o0)-ai (r0-o0)-2*s ≤ ai (p-o)-ai (r-o) := by
  simp only [ai] at *
  split at hp <;> split at hr <;> split at ho <;>
  split <;> split <;> split <;> split <;> omega

theorem weighted_floor (_s m : Int) (w0 w1 w2 w3 w4 w5 w6 w7 w8 : Int)
    (_hm : 0 ≤ m) (h0 : m ≤ w0) (h1 : m ≤ w1) (h2 : m ≤ w2)
    (h3 : w3 ≤ 31*m) (h4 : m ≤ w4) (h5 : m ≤ w5) (h6 : m ≤ w6)
    (h7 : m ≤ w7) (h8 : m ≤ w8) :
    2*m ≤ 2*w0+8*w1+10*w2-3*w3+26*w4+16*w5+15*w6+14*w7+4*w8 := by omega

theorem weighted_contribution (w d c s : Int) (hw : 0 ≤ w) (h : c*s ≤ d) :
    (c*s)*w ≤ d*w := by
  exact Int.mul_le_mul_of_nonneg_right h hw

theorem scaled_weighted_floor (s m w0 w1 w2 w3 w4 w5 w6 w7 w8 : Int)
    (hs : 0 ≤ s) (hm : 0 ≤ m) (h0 : m ≤ w0) (h1 : m ≤ w1) (h2 : m ≤ w2)
    (h3 : w3 ≤ 31*m) (h4 : m ≤ w4) (h5 : m ≤ w5) (h6 : m ≤ w6)
    (h7 : m ≤ w7) (h8 : m ≤ w8) :
    2*(m*s) ≤ 2*(w0*s)+8*(w1*s)+10*(w2*s)-3*(w3*s)+26*(w4*s)+16*(w5*s)+15*(w6*s)+14*(w7*s)+4*(w8*s) := by
  apply weighted_floor s (m*s) (w0*s) (w1*s) (w2*s) (w3*s) (w4*s) (w5*s) (w6*s) (w7*s) (w8*s)
  · exact Int.mul_nonneg hm hs
  · exact Int.mul_le_mul_of_nonneg_right h0 hs
  · exact Int.mul_le_mul_of_nonneg_right h1 hs
  · exact Int.mul_le_mul_of_nonneg_right h2 hs
  · simpa [Int.mul_assoc] using Int.mul_le_mul_of_nonneg_right h3 hs
  · exact Int.mul_le_mul_of_nonneg_right h4 hs
  · exact Int.mul_le_mul_of_nonneg_right h5 hs
  · exact Int.mul_le_mul_of_nonneg_right h6 hs
  · exact Int.mul_le_mul_of_nonneg_right h7 hs
  · exact Int.mul_le_mul_of_nonneg_right h8 hs

/-- Printed labels, not reconstructed source observations. -/
structure PrintedRow where
  region : String
  taxon : String
  pollen : Int
  reveals : Int
  observed : Int
  margin : Int
  deriving DecidableEq, Lean.FromJson

def expectedRows : List PrintedRow := [
  ⟨"Skåne", "Picea", 3, 7, 13, 2⟩,
  ⟨"Skåne", "Pinus", 13, 3, 3, 8⟩,
  ⟨"Skåne", "Betula", 16, 2, 3, 10⟩,
  ⟨"Skåne", "Poaceae", 15, 24, 19, -3⟩,
  ⟨"Skåne", "Cerealia-t", 4, 32, 41, 26⟩,
  ⟨"Småland", "Picea", 16, 54, 44, 16⟩,
  ⟨"Småland", "Pinus", 42, 13, 19, 15⟩,
  ⟨"Småland", "Betula", 24, 4, 6, 14⟩,
  ⟨"Småland", "Poaceae", 5, 11, 18, 4⟩]

def sourceCheck (rows : List PrintedRow) : Bool := decide (rows = expectedRows)

/-- The checked labels agree with the constants in the nine row theorems. -/
theorem source_check_sound (rows : List PrintedRow) (h : sourceCheck rows = true) :
    rows = expectedRows := of_decide_eq_true h

def weightCheck (m : Nat) (weights : List Nat) : Bool :=
  match weights with
  | [w0, w1, w2, w3, w4, w5, w6, w7, w8] =>
    decide (0 < m ∧ m ≤ w0 ∧ m ≤ w1 ∧ m ≤ w2 ∧ m ≤ w3 ∧ m ≤ w4 ∧
      m ≤ w5 ∧ m ≤ w6 ∧ m ≤ w7 ∧ m ≤ w8 ∧ w0 ≤ 31*m ∧ w1 ≤ 31*m ∧
      w2 ≤ 31*m ∧ w3 ≤ 31*m ∧ w4 ≤ 31*m ∧ w5 ≤ 31*m ∧ w6 ≤ 31*m ∧
      w7 ≤ 31*m ∧ w8 ≤ 31*m)
  | _ => false

/-- Checked positive integer-scaled weights have the sufficient signed floor. -/
theorem weight_check_floor (m w0 w1 w2 w3 w4 w5 w6 w7 w8 : Nat)
    (h : weightCheck m [w0,w1,w2,w3,w4,w5,w6,w7,w8] = true) :
    2*m + 3*w3 ≤ 2*w0 + 8*w1 + 10*w2 + 26*w4 + 16*w5 + 15*w6 + 14*w7 + 4*w8 := by
  simp only [weightCheck, decide_eq_true_eq] at h
  omega

/-- The checked row margins and common positive weights imply the scaled sum floor. -/
theorem weighted_gain_bound (s m : Int) (hs : 0 ≤ s) (hm : 0 ≤ m)
    (w0 w1 w2 w3 w4 w5 w6 w7 w8 : Int) (d0 d1 d2 d3 d4 d5 d6 d7 d8 : Int)
    (hw0 : m ≤ w0) (hd0 : (2)*s ≤ d0)
    (hw1 : m ≤ w1) (hd1 : (8)*s ≤ d1)
    (hw2 : m ≤ w2) (hd2 : (10)*s ≤ d2)
    (hw3 : m ≤ w3) (hd3 : (-3)*s ≤ d3)
    (hw4 : m ≤ w4) (hd4 : (26)*s ≤ d4)
    (hw5 : m ≤ w5) (hd5 : (16)*s ≤ d5)
    (hw6 : m ≤ w6) (hd6 : (15)*s ≤ d6)
    (hw7 : m ≤ w7) (hd7 : (14)*s ≤ d7)
    (hw8 : m ≤ w8) (hd8 : (4)*s ≤ d8)
    (hmax : w3 ≤ 31*m) :
    2*m*s ≤ d0*w0 + d1*w1 + d2*w2 + d3*w3 + d4*w4 + d5*w5 + d6*w6 + d7*w7 + d8*w8 := by
  have base := weighted_floor s m w0 w1 w2 w3 w4 w5 w6 w7 w8 hm hw0 hw1 hw2 hmax hw4 hw5 hw6 hw7 hw8
  have scaled := Int.mul_le_mul_of_nonneg_right base hs
  have bound0 := Int.mul_le_mul_of_nonneg_right hd0 (show 0 ≤ w0 by omega)
  have bound1 := Int.mul_le_mul_of_nonneg_right hd1 (show 0 ≤ w1 by omega)
  have bound2 := Int.mul_le_mul_of_nonneg_right hd2 (show 0 ≤ w2 by omega)
  have bound3 := Int.mul_le_mul_of_nonneg_right hd3 (show 0 ≤ w3 by omega)
  have bound4 := Int.mul_le_mul_of_nonneg_right hd4 (show 0 ≤ w4 by omega)
  have bound5 := Int.mul_le_mul_of_nonneg_right hd5 (show 0 ≤ w5 by omega)
  have bound6 := Int.mul_le_mul_of_nonneg_right hd6 (show 0 ≤ w6 by omega)
  have bound7 := Int.mul_le_mul_of_nonneg_right hd7 (show 0 ≤ w7 by omega)
  have bound8 := Int.mul_le_mul_of_nonneg_right hd8 (show 0 ≤ w8 by omega)
  simp only [Int.add_mul, Int.sub_mul, Int.mul_assoc] at scaled
  have comm0 : s*w0 = w0*s := Int.mul_comm s w0
  have comm1 : s*w1 = w1*s := Int.mul_comm s w1
  have comm2 : s*w2 = w2*s := Int.mul_comm s w2
  have comm3 : s*w3 = w3*s := Int.mul_comm s w3
  have comm4 : s*w4 = w4*s := Int.mul_comm s w4
  have comm5 : s*w5 = w5*s := Int.mul_comm s w5
  have comm6 : s*w6 = w6*s := Int.mul_comm s w6
  have comm7 : s*w7 = w7*s := Int.mul_comm s w7
  have comm8 : s*w8 = w8*s := Int.mul_comm s w8
  simp only [Int.mul_assoc] at bound0 bound1 bound2 bound3 bound4 bound5 bound6 bound7 bound8
  rw [comm0] at bound0
  rw [comm1] at bound1
  rw [comm2] at bound2
  rw [comm3] at bound3
  rw [comm4] at bound4
  rw [comm5] at bound5
  rw [comm6] at bound6
  rw [comm7] at bound7
  rw [comm8] at bound8
  simp only [Int.mul_assoc]
  omega

end Pollenomics.SwedishFigureBounds
