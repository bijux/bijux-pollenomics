import Lean

namespace Pollenomics.PollenCategoricalDetection

theorem avoidance_product_bound (total first second : Nat)
    (admitted : first + second ≤ total) :
    total * (total - first - second) ≤ (total - first) * (total - second) := by
  let rest := total - first - second
  have htotal : total = first + second + rest := by dsimp [rest]; omega
  have hfirst : total - first = second + rest := by dsimp [rest]; omega
  have hsecond : total - second = first + rest := by dsimp [rest]; omega
  change total * rest ≤ (total - first) * (total - second)
  rw [hfirst, hsecond, htotal]
  simp only [Nat.add_mul, Nat.mul_add]
  have hcomm : second * first = first * second := Nat.mul_comm _ _
  have hcomm2 : rest * first = first * rest := Nat.mul_comm _ _
  have hcomm3 : rest * second = second * rest := Nat.mul_comm _ _
  omega

theorem avoidance_covariance_nonpositive (total first second draws : Nat)
    (admitted : first + second ≤ total) :
    total ^ draws * (total - first - second) ^ draws ≤
      (total - first) ^ draws * (total - second) ^ draws := by
  have h := Nat.pow_le_pow_left (avoidance_product_bound total first second admitted) draws
  simpa only [Nat.mul_pow] using h


def sampleSpace (total draws : Nat) : Int := (total : Int) ^ draws

def noFirst (total first draws : Nat) : Int := ((total - first : Nat) : Int) ^ draws

def noSecond (total second draws : Nat) : Int := ((total - second : Nat) : Int) ^ draws

def neither (total first second draws : Nat) : Int := ((total - first - second : Nat) : Int) ^ draws

def joint (total first second draws : Nat) : Int :=
  sampleSpace total draws - noFirst total first draws - noSecond total second draws + neither total first second draws

def covarianceNumerator (total first second draws : Nat) : Int :=
  sampleSpace total draws * neither total first second draws - noFirst total first draws * noSecond total second draws

def anyJoint (total first second draws samples : Nat) : Int :=
  let space := sampleSpace total draws
  space ^ samples - (space - joint total first second draws) ^ samples

def pooledOnly (total first second draws samples : Nat) : Int :=
  let space := sampleSpace total draws
  (space - joint total first second draws) ^ samples -
    noFirst total first draws ^ samples - noSecond total second draws ^ samples +
    neither total first second draws ^ samples

structure Claim where
  total : Nat
  first : Nat
  second : Nat
  draws : Nat
  samples : Nat
  jointNumerator : Int
  covariance : Int
  anyJointNumerator : Int
  pooledOnlyNumerator : Int
  denominator : Int
  deriving Lean.FromJson

def resourceSupported (claim : Claim) : Bool :=
  decide (claim.total ≤ 1000 ∧ claim.draws ≤ 600 ∧ claim.samples ≤ 128 ∧
    claim.draws * claim.samples ≤ 1200)

def check (claim : Claim) : Bool :=
  let space := sampleSpace claim.total claim.draws
  let denominator := space ^ claim.samples
  decide (0 < claim.total ∧ claim.first + claim.second ≤ claim.total ∧
    claim.jointNumerator = joint claim.total claim.first claim.second claim.draws ∧
    claim.covariance = covarianceNumerator claim.total claim.first claim.second claim.draws ∧
    claim.anyJointNumerator = anyJoint claim.total claim.first claim.second claim.draws claim.samples ∧
    claim.pooledOnlyNumerator = pooledOnly claim.total claim.first claim.second claim.draws claim.samples ∧
    claim.denominator = denominator ∧
    0 ≤ claim.jointNumerator ∧ claim.jointNumerator ≤ space ∧
    0 ≤ claim.anyJointNumerator ∧ claim.anyJointNumerator ≤ denominator ∧
    0 ≤ claim.pooledOnlyNumerator ∧ claim.pooledOnlyNumerator ≤ denominator)

theorem covariance_nonpositive (total first second draws : Nat)
    (admitted : first + second ≤ total) : covarianceNumerator total first second draws ≤ 0 := by
  have h := avoidance_covariance_nonpositive total first second draws admitted
  have hi : ((total ^ draws * (total - first - second) ^ draws : Nat) : Int) ≤
      (((total - first) ^ draws * (total - second) ^ draws : Nat) : Int) := Int.ofNat_le.mpr h
  simp only [Int.natCast_mul, Int.natCast_pow] at hi
  unfold covarianceNumerator sampleSpace neither noFirst noSecond
  omega

theorem checked_covariance (claim : Claim) (accepted : check claim = true) :
    0 < claim.total ∧ claim.first + claim.second ≤ claim.total ∧ claim.covariance ≤ 0 := by
  have h := of_decide_eq_true accepted
  exact ⟨h.1, h.2.1, by rw [h.2.2.2.1]; exact covariance_nonpositive _ _ _ _ h.2.1⟩


theorem checked_formula (claim : Claim) (accepted : check claim = true) :
    claim.jointNumerator = joint claim.total claim.first claim.second claim.draws ∧
    claim.covariance = covarianceNumerator claim.total claim.first claim.second claim.draws ∧
    claim.anyJointNumerator = anyJoint claim.total claim.first claim.second claim.draws claim.samples ∧
    claim.pooledOnlyNumerator = pooledOnly claim.total claim.first claim.second claim.draws claim.samples ∧
    claim.denominator = sampleSpace claim.total claim.draws ^ claim.samples ∧
    0 ≤ claim.jointNumerator ∧ claim.jointNumerator ≤ sampleSpace claim.total claim.draws ∧
    0 ≤ claim.anyJointNumerator ∧ claim.anyJointNumerator ≤ claim.denominator ∧
    0 ≤ claim.pooledOnlyNumerator ∧ claim.pooledOnlyNumerator ≤ claim.denominator := by
  have h := of_decide_eq_true accepted
  have den := h.2.2.2.2.2.2.1
  have bounds := h.2.2.2.2.2.2.2
  rw [← den] at bounds
  exact ⟨h.2.2.1, h.2.2.2.1, h.2.2.2.2.1, h.2.2.2.2.2.1, den, bounds⟩

end Pollenomics.PollenCategoricalDetection
