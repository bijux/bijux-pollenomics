import Lean
namespace Pollenomics.SharedProductivity

structure Row where
  q : Nat
  r : Nat
  y : Nat
  d : Nat
  deriving Repr, DecidableEq, Lean.FromJson

structure Ratio where
  n : Nat
  d : Nat
  deriving Repr, DecidableEq, Lean.FromJson

def denominator (r : Row) (a b : Nat) : Nat := r.q*b+r.r*a

def below (r : Row) (e : Ratio) (a b : Nat) : Prop :=
  r.q*b*(r.d*e.d) ≤ (r.y*e.d+e.n*r.d)*denominator r a b

def above (r : Row) (e : Ratio) (a b : Nat) : Prop :=
  r.y*e.d*denominator r a b ≤ r.q*b*(r.d*e.d)+e.n*r.d*denominator r a b

instance (r : Row) (e : Ratio) (a b : Nat) : Decidable (below r e a b) :=
  inferInstanceAs (Decidable (r.q*b*(r.d*e.d) ≤ (r.y*e.d+e.n*r.d)*denominator r a b))

instance (r : Row) (e : Ratio) (a b : Nat) : Decidable (above r e a b) :=
  inferInstanceAs (Decidable (r.y*e.d*denominator r a b ≤ r.q*b*(r.d*e.d)+e.n*r.d*denominator r a b))

def ln (r : Row) (e : Ratio) : Nat := r.q*(r.d*e.d-(r.y*e.d+e.n*r.d))
def ld (r : Row) (e : Ratio) : Nat := r.r*(r.y*e.d+e.n*r.d)
def un (r : Row) (e : Ratio) : Nat := r.q*(r.d*e.d-(r.y*e.d-e.n*r.d))
def ud (r : Row) (e : Ratio) : Nat := r.r*(r.y*e.d-e.n*r.d)

theorem interval_cross (ln ld un ud a b : Nat)
    (hb : 0 < b) (lower : ln*b ≤ ld*a) (upper : ud*a ≤ un*b)
    (cross : un*ld < ln*ud) : False := by
  have h : (ln*ud)*b ≤ (un*ld)*b := calc
    _ = (ln*b)*ud := by ac_rfl
    _ ≤ (ld*a)*ud := Nat.mul_le_mul_right ud lower
    _ = (ud*a)*ld := by ac_rfl
    _ ≤ (un*b)*ld := Nat.mul_le_mul_right ld upper
    _ = (un*ld)*b := by ac_rfl
  have bound := Nat.le_of_mul_le_mul_right h hb
  omega

theorem lower_from_upper (q r a b pn pd : Nat)
    (h : (q*b)*pd ≤ pn*(q*b+r*a)) : (q*(pd-pn))*b ≤ (r*pn)*a := by
  simp only [Nat.mul_add, Nat.sub_mul, Nat.mul_sub_left_distrib] at *
  simp only [Nat.mul_left_comm, Nat.mul_comm] at *
  omega

theorem upper_from_lower (q r a b pn pd : Nat)
    (h : pn*(q*b+r*a) ≤ (q*b)*pd) : (r*pn)*a ≤ (q*(pd-pn))*b := by
  simp only [Nat.mul_add, Nat.sub_mul, Nat.mul_sub_left_distrib] at *
  simp only [Nat.mul_left_comm, Nat.mul_comm] at *
  omega

theorem lower_bound (r : Row) (e : Ratio) (a b : Nat) (h : below r e a b) :
    ln r e*b ≤ ld r e*a := by
  apply lower_from_upper r.q r.r a b (r.y*e.d+e.n*r.d) (r.d*e.d)
  exact h

theorem upper_bound (r : Row) (e : Ratio) (a b : Nat)
    (h : above r e a b) :
    ud r e*a ≤ un r e*b := by
  apply upper_from_lower r.q r.r a b (r.y*e.d-e.n*r.d) (r.d*e.d)
  dsimp [above, denominator] at h
  rw [Nat.sub_mul]
  omega

theorem excludes (left right : Row) (e : Ratio) (a b : Nat)
    (hb : 0 < b)
    (hleft : below left e a b) (hright : above right e a b)
    (cross : un right e*ld left e < ln left e*ud right e) : False := by
  exact interval_cross (ln left e) (ld left e) (un right e) (ud right e) a b hb
    (lower_bound left e a b hleft) (upper_bound right e a b hright) cross



theorem endpoint_zero (r : Row) (e : Ratio) (a b : Nat)
    (ha : 0 < a) (hq : r.q = 0) (hr : 0 < r.r)
    (strict : e.n*r.d < r.y*e.d) (h : above r e a b) : False := by
  have hd : 0 < r.r*a := Nat.mul_pos hr ha
  have hless := Nat.mul_lt_mul_of_pos_right strict hd
  simp only [above, denominator, hq, Nat.zero_mul, Nat.zero_add] at h
  omega

theorem endpoint_one (r : Row) (e : Ratio) (a b : Nat)
    (hb : 0 < b) (hr : r.r = 0) (hq : 0 < r.q)
    (strict : r.y*e.d+e.n*r.d < r.d*e.d) (h : below r e a b) : False := by
  have hd : 0 < r.q*b := Nat.mul_pos hq hb
  have hless := Nat.mul_lt_mul_of_pos_right strict hd
  simp only [below, denominator, hr, Nat.zero_mul, Nat.add_zero] at h
  have hh : (r.d*e.d)*(r.q*b) ≤ (r.y*e.d+e.n*r.d)*(r.q*b) := by
    simpa only [Nat.mul_comm] using h
  omega


theorem open_zero (r : Row) (e : Ratio) (a b : Nat)
    (hb : 0 < b) (hq : 0 < r.q) (hd : 0 < r.d) (he : 0 < e.d)
    (hy : r.y = 0) (hz : e.n = 0) (h : below r e a b) : False := by
  have positive : 0 < r.q*b*(r.d*e.d) := Nat.mul_pos (Nat.mul_pos hq hb) (Nat.mul_pos hd he)
  simp only [below, hy, hz, Nat.zero_mul, Nat.zero_add] at h
  omega

theorem open_one (r : Row) (e : Ratio) (a b : Nat)
    (ha : 0 < a) (hr : 0 < r.r) (hd : 0 < r.d) (he : 0 < e.d)
    (hy : r.y = r.d) (hz : e.n = 0) (h : above r e a b) : False := by
  have increase : r.q*b < r.q*b+r.r*a := by
    have positive := Nat.mul_pos hr ha
    omega
  have coeff : 0 < r.d*e.d := Nat.mul_pos hd he
  have hlt := Nat.mul_lt_mul_of_pos_left increase coeff
  simp only [above, hy, hz, Nat.zero_mul, Nat.add_zero, denominator] at h
  simp only [Nat.mul_add, Nat.mul_left_comm, Nat.mul_comm] at *
  omega


structure Certificate where
  rows : List Row
  mode : Nat
  left : Row
  right : Row
  low : Ratio
  high : Ratio
  witness : Ratio
  deriving Lean.FromJson

def fit (r : Row) (e : Ratio) (a b : Nat) : Bool :=
  decide (below r e a b ∧ above r e a b)

def rowValid (r : Row) : Bool :=
  decide (0 < r.d ∧ r.y ≤ r.d ∧ 0 < r.q+r.r ∧
    r.q < 2^512 ∧ r.r < 2^512 ∧ r.y < 2^512 ∧ r.d < 2^512)

def check (c : Certificate) : Bool :=
  decide (0 < c.rows.length ∧ c.rows.length ≤ 128 ∧ c.left ∈ c.rows ∧
    c.right ∈ c.rows ∧ c.low.d > 0 ∧ c.high.d > 0 ∧
    c.low.n ≤ c.low.d ∧ c.high.n ≤ c.high.d ∧
    c.low.n*c.high.d < c.high.n*c.low.d ∧
    c.witness.n > 0 ∧ c.witness.d > 0 ∧
    c.low.n < 2^512 ∧ c.low.d < 2^512 ∧ c.high.n < 2^512 ∧
    c.high.d < 2^512 ∧ c.witness.n < 2^512 ∧ c.witness.d < 2^512 ∧
    ((c.mode = 0 ∧ un c.right c.low*ld c.left c.low < ln c.left c.low*ud c.right c.low) ∨
     (c.mode = 1 ∧ c.left.q = 0 ∧ 0 < c.left.r ∧ c.low.n*c.left.d < c.left.y*c.low.d) ∨
     (c.mode = 2 ∧ c.left.r = 0 ∧ 0 < c.left.q ∧ c.left.y*c.low.d+c.low.n*c.left.d < c.left.d*c.low.d) ∨
     (c.mode = 3 ∧ c.left.y = 0 ∧ c.low.n = 0 ∧ 0 < c.left.q ∧ 0 < c.left.d) ∨
     (c.mode = 4 ∧ c.left.y = c.left.d ∧ c.low.n = 0 ∧ 0 < c.left.r ∧ 0 < c.left.d))) &&
    c.rows.all rowValid && c.rows.all (fun r => fit r c.high c.witness.n c.witness.d)

/-- A checked upper witness fits each row; a checked lower crossing excludes all rational multipliers. -/
theorem check_sound (c : Certificate) (checked : check c = true) :
    (∀ r ∈ c.rows, below r c.high c.witness.n c.witness.d ∧
      above r c.high c.witness.n c.witness.d) ∧
    (∀ a b, 0 < a → 0 < b → (∀ r ∈ c.rows, below r c.low a b ∧ above r c.low a b) → False) := by
  have p := Bool.and_eq_true_iff.mp checked
  have q := Bool.and_eq_true_iff.mp p.1
  have facts := of_decide_eq_true q.1
  obtain ⟨_, _, hleft, hright, hlowD, _, _, _, _, _, _, _, _, _, _, _, _, choice⟩ := facts
  constructor
  · intro r member
    exact of_decide_eq_true ((List.all_eq_true.mp p.2) r member)
  · intro a b positiveA positiveB all
    rcases choice with cross | zero | one | openZero | openOne
    · exact excludes c.left c.right c.low a b positiveB
        (all c.left hleft).1 (all c.right hright).2 cross.2
    · exact endpoint_zero c.left c.low a b positiveA zero.2.1 zero.2.2.1 zero.2.2.2
        (all c.left hleft).2
    · exact endpoint_one c.left c.low a b positiveB one.2.1 one.2.2.1 one.2.2.2
        (all c.left hleft).1
    · exact open_zero c.left c.low a b positiveB openZero.2.2.2.1 openZero.2.2.2.2
        hlowD openZero.2.1 openZero.2.2.1 (all c.left hleft).1
    · exact open_one c.left c.low a b positiveA openOne.2.2.2.1 openOne.2.2.2.2
        hlowD openOne.2.1 openOne.2.2.1 (all c.left hleft).2

/-- Every checked upper witness has a strictly positive normalization denominator. -/
theorem checked_upper_denominator (c : Certificate) (checked : check c = true)
    (r : Row) (member : r ∈ c.rows) : 0 < denominator r c.witness.n c.witness.d := by
  have p := Bool.and_eq_true_iff.mp checked
  have q := Bool.and_eq_true_iff.mp p.1
  have facts := of_decide_eq_true q.1
  have valid := of_decide_eq_true ((List.all_eq_true.mp q.2) r member)
  have positiveA : 0 < c.witness.n := by omega
  have positiveB : 0 < c.witness.d := by omega
  have rowPositive : 0 < r.q+r.r := by omega
  by_cases hq : r.q = 0
  · have positiveR : 0 < r.r := by omega
    have positive := Nat.mul_pos positiveR positiveA
    simp only [denominator, hq, Nat.zero_mul, Nat.zero_add]
    exact positive
  · have positiveQ : 0 < r.q := by omega
    have positive := Nat.mul_pos positiveQ positiveB
    simp only [denominator]
    omega

end Pollenomics.SharedProductivity
