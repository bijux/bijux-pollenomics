import Pollenomics.Methods.REVEALS.ThreeTaxonNormalization
namespace Pollenomics

theorem share_compare (a b c x y z : Nat)
    (h1 : a*y ≤ x*b) (h2 : a*z ≤ x*c) :
    a*(x+y+z) ≤ x*(a+b+c) := by
  simp only [Nat.mul_add]
  have h : a*x = x*a := Nat.mul_comm a x
  omega

theorem ppeBox_first_bounds (a b c p0 p1 p2 d0 d1 d2 lo0 lo1 lo2 hi0 hi1 hi2 : Nat)
    (h0 : lo0*d0 ≤ p0 ∧ p0 ≤ hi0*d0) (h1 : lo1*d1 ≤ p1 ∧ p1 ≤ hi1*d1)
    (h2 : lo2*d2 ≤ p2 ∧ p2 ≤ hi2*d2) :
    let point := a*d0*p1*p2 + b*d1*p0*p2 + c*d2*p0*p1
    let low := a*lo1*lo2 + b*hi0*lo2 + c*hi0*lo1
    let high := a*hi1*hi2 + b*lo0*hi2 + c*lo0*hi1
    a*lo1*lo2 * point ≤ a*d0*p1*p2 * low ∧
      a*d0*p1*p2 * high ≤ a*hi1*hi2 * point := by
  dsimp
  constructor
  · apply share_compare
    · have h := Nat.mul_le_mul h1.1 h0.2
      have h' := Nat.mul_le_mul_left (a*b*lo2*p2) h
      calc
        a*lo1*lo2 * (b*d1*p0*p2) = (a*b*lo2*p2)*((lo1*d1)*p0) := by ac_rfl
        _ ≤ (a*b*lo2*p2)*(p1*(hi0*d0)) := h'
        _ = a*d0*p1*p2 * (b*hi0*lo2) := by ac_rfl
    · have h := Nat.mul_le_mul h2.1 h0.2
      have h' := Nat.mul_le_mul_left (a*c*lo1*p1) h
      calc
        a*lo1*lo2 * (c*d2*p0*p1) = (a*c*lo1*p1)*((lo2*d2)*p0) := by ac_rfl
        _ ≤ (a*c*lo1*p1)*(p2*(hi0*d0)) := h'
        _ = a*d0*p1*p2 * (c*hi0*lo1) := by ac_rfl
  · apply share_compare
    · have h := Nat.mul_le_mul h1.2 h0.1
      have h' := Nat.mul_le_mul_left (a*b*hi2*p2) h
      calc
        a*d0*p1*p2 * (b*lo0*hi2) = (a*b*hi2*p2)*(p1*(lo0*d0)) := by ac_rfl
        _ ≤ (a*b*hi2*p2)*((hi1*d1)*p0) := h'
        _ = a*hi1*hi2 * (b*d1*p0*p2) := by ac_rfl
    · have h := Nat.mul_le_mul h2.2 h0.1
      have h' := Nat.mul_le_mul_left (a*c*hi1*p1) h
      calc
        a*d0*p1*p2 * (c*lo0*hi1) = (a*c*hi1*p1)*(p2*(lo0*d0)) := by ac_rfl
        _ ≤ (a*c*hi1*p1)*((hi2*d2)*p0) := h'
        _ = a*hi1*hi2 * (c*d2*p0*p1) := by ac_rfl

/-- A fraction bound inherited from a checked lower-corner share. -/
theorem lower_share_bound (n d lowValue lowTotal pointValue pointTotal : Nat)
    (positive : 0 < lowTotal)
    (equality : n * lowTotal = 100 * lowValue * d)
    (ordered : lowValue * pointTotal ≤ pointValue * lowTotal) :
    n * pointTotal ≤ 100 * pointValue * d := by
  apply Nat.le_of_mul_le_mul_right (c := lowTotal) ?_ positive
  have h := Nat.mul_le_mul_right (100*d) ordered
  calc
    (n*pointTotal)*lowTotal = (n*lowTotal)*pointTotal := by ac_rfl
    _ = (100*lowValue*d)*pointTotal := by rw [equality]
    _ = (lowValue*pointTotal)*(100*d) := by ac_rfl
    _ ≤ (pointValue*lowTotal)*(100*d) := h
    _ = (100*pointValue*d)*lowTotal := by ac_rfl

/-- A fraction bound inherited from a checked upper-corner share. -/
theorem upper_share_bound (n d highValue highTotal pointValue pointTotal : Nat)
    (positive : 0 < highTotal)
    (equality : n * highTotal = 100 * highValue * d)
    (ordered : pointValue * highTotal ≤ highValue * pointTotal) :
    100 * pointValue * d ≤ n * pointTotal := by
  apply Nat.le_of_mul_le_mul_right (c := highTotal) ?_ positive
  have h := Nat.mul_le_mul_right (100*d) ordered
  calc
    (100*pointValue*d)*highTotal = (pointValue*highTotal)*(100*d) := by ac_rfl
    _ ≤ (highValue*pointTotal)*(100*d) := h
    _ = (100*highValue*d)*pointTotal := by ac_rfl
    _ = (n*highTotal)*pointTotal := by rw [equality]
    _ = (n*pointTotal)*highTotal := by ac_rfl


structure BoxSource where
  count : Nat
  dep_num : Nat
  dep_den : Nat
  deriving Lean.FromJson

structure PPEBoxRequest where
  a : Nat
  b : Nat
  c : Nat
  scale : Nat
  lo0 : Nat
  lo1 : Nat
  lo2 : Nat
  hi0 : Nat
  hi1 : Nat
  hi2 : Nat
  lower_0 : ExactShare
  lower_1 : ExactShare
  lower_2 : ExactShare
  upper_0 : ExactShare
  upper_1 : ExactShare
  upper_2 : ExactShare
  left : BoxSource
  middle : BoxSource
  right : BoxSource
  minimum : ExactShare
  maximum : ExactShare
  deriving Lean.FromJson

def CoefficientRelation (a b : Nat) (left right : BoxSource) : Prop :=
  0 < left.dep_num ∧ 0 < left.dep_den ∧
  0 < right.dep_num ∧ 0 < right.dep_den ∧
  a * right.count * right.dep_den * left.dep_num =
    b * left.count * left.dep_den * right.dep_num

instance (a b : Nat) (left right : BoxSource) :
    Decidable (CoefficientRelation a b left right) := by
  unfold CoefficientRelation
  infer_instance

def EndpointRelation (value : ExactShare) (scaled scale : Nat) : Prop :=
  0 < value.den ∧ value.num * scale = scaled * value.den

instance (value : ExactShare) (scaled scale : Nat) :
    Decidable (EndpointRelation value scaled scale) := by
  unfold EndpointRelation
  infer_instance

def PPEBoxRelation (r : PPEBoxRequest) : Prop :=
  0 < r.scale ∧ 0 < r.a ∧ 0 < r.left.count ∧
  0 < r.lo0 ∧ 0 < r.lo1 ∧ 0 < r.lo2 ∧
  r.lo0 ≤ r.hi0 ∧ r.lo1 ≤ r.hi1 ∧ r.lo2 ≤ r.hi2 ∧
  EndpointRelation r.lower_0 r.lo0 r.scale ∧
  EndpointRelation r.lower_1 r.lo1 r.scale ∧
  EndpointRelation r.lower_2 r.lo2 r.scale ∧
  EndpointRelation r.upper_0 r.hi0 r.scale ∧
  EndpointRelation r.upper_1 r.hi1 r.scale ∧
  EndpointRelation r.upper_2 r.hi2 r.scale ∧
  CoefficientRelation r.a r.b r.left r.middle ∧
  CoefficientRelation r.a r.c r.left r.right ∧
  ShareRelation r.minimum (r.a*r.lo1*r.lo2)
    (r.a*r.lo1*r.lo2 + r.b*r.hi0*r.lo2 + r.c*r.hi0*r.lo1) ∧
  ShareRelation r.maximum (r.a*r.hi1*r.hi2)
    (r.a*r.hi1*r.hi2 + r.b*r.lo0*r.hi2 + r.c*r.lo0*r.hi1)

instance (r : PPEBoxRequest) : Decidable (PPEBoxRelation r) := by
  unfold PPEBoxRelation
  infer_instance

def ppeBoxCheck (r : PPEBoxRequest) : Bool := decide (PPEBoxRelation r)

/-- Checked endpoints bound every positive rational point in the stated box. -/
theorem ppeBoxCheck_sound (r : PPEBoxRequest) (accepted : ppeBoxCheck r = true)
    (p0 p1 p2 d0 d1 d2 : Nat) (hd0 : 0 < d0) (hd1 : 0 < d1) (hd2 : 0 < d2)
    (h0 : r.lo0*d0 ≤ p0 ∧ p0 ≤ r.hi0*d0)
    (h1 : r.lo1*d1 ≤ p1 ∧ p1 ≤ r.hi1*d1)
    (h2 : r.lo2*d2 ≤ p2 ∧ p2 ≤ r.hi2*d2) :
    let pointValue := r.a*d0*p1*p2
    let pointTotal := pointValue + r.b*d1*p0*p2 + r.c*d2*p0*p1
    0 < r.scale ∧ 0 < r.minimum.den ∧ 0 < r.maximum.den ∧
    EndpointRelation r.lower_0 r.lo0 r.scale ∧
    EndpointRelation r.lower_1 r.lo1 r.scale ∧
    EndpointRelation r.lower_2 r.lo2 r.scale ∧
    EndpointRelation r.upper_0 r.hi0 r.scale ∧
    EndpointRelation r.upper_1 r.hi1 r.scale ∧
    EndpointRelation r.upper_2 r.hi2 r.scale ∧
    CoefficientRelation r.a r.b r.left r.middle ∧
    CoefficientRelation r.a r.c r.left r.right ∧
    r.minimum.num * (r.a*r.lo1*r.lo2 + r.b*r.hi0*r.lo2 + r.c*r.hi0*r.lo1) =
      100 * (r.a*r.lo1*r.lo2) * r.minimum.den ∧
    r.maximum.num * (r.a*r.hi1*r.hi2 + r.b*r.lo0*r.hi2 + r.c*r.lo0*r.hi1) =
      100 * (r.a*r.hi1*r.hi2) * r.maximum.den ∧ 0 < pointTotal ∧
    r.minimum.num * pointTotal ≤ 100 * pointValue * r.minimum.den ∧
    100 * pointValue * r.maximum.den ≤ r.maximum.num * pointTotal := by
  have relation : PPEBoxRelation r := of_decide_eq_true accepted
  rcases relation with ⟨scale, apos, _count, _lo0pos, lo1pos, lo2pos,
    _hilo0, hilo1, hilo2, ep0, ep1, ep2, ep3, ep4, ep5,
    coef1, coef2, hmin, hmax⟩
  rcases hmin with ⟨mind, hmin⟩
  rcases hmax with ⟨maxd, hmax⟩
  have hi1pos : 0 < r.hi1 := Nat.lt_of_lt_of_le lo1pos hilo1
  have hi2pos : 0 < r.hi2 := Nat.lt_of_lt_of_le lo2pos hilo2
  have p1pos : 0 < p1 := Nat.lt_of_lt_of_le (Nat.mul_pos lo1pos hd1) h1.1
  have p2pos : 0 < p2 := Nat.lt_of_lt_of_le (Nat.mul_pos lo2pos hd2) h2.1
  have lowpos : 0 < r.a*r.lo1*r.lo2 + r.b*r.hi0*r.lo2 + r.c*r.hi0*r.lo1 := by
    have h := Nat.mul_pos (Nat.mul_pos apos lo1pos) lo2pos
    omega
  have highpos : 0 < r.a*r.hi1*r.hi2 + r.b*r.lo0*r.hi2 + r.c*r.lo0*r.hi1 := by
    have h := Nat.mul_pos (Nat.mul_pos apos hi1pos) hi2pos
    omega
  have pointpos : 0 < r.a*d0*p1*p2 + r.b*d1*p0*p2 + r.c*d2*p0*p1 := by
    have h := Nat.mul_pos (Nat.mul_pos (Nat.mul_pos apos hd0) p1pos) p2pos
    omega
  have bounds := ppeBox_first_bounds r.a r.b r.c p0 p1 p2 d0 d1 d2
    r.lo0 r.lo1 r.lo2 r.hi0 r.hi1 r.hi2 h0 h1 h2
  exact ⟨scale, mind, maxd, ep0, ep1, ep2, ep3, ep4, ep5,
    coef1, coef2, hmin, hmax, pointpos,
    lower_share_bound _ _ _ _ _ _ lowpos hmin bounds.1,
    upper_share_bound _ _ _ _ _ _ highpos hmax bounds.2⟩

end Pollenomics
