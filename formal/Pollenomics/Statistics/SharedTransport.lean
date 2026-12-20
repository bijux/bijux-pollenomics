import Lean
namespace Pollenomics.TransportObstruction

theorem shared_ratio (p1x p1y p0x p0y k1x k1y k0x k0y ux uy : Nat) :
    (p1x*p0y*k1y*k0x)*(p1y*k1x*ux)*(p0x*k0y*uy) =
    (p1y*p0x*k1x*k0y)*(p1x*k1y*uy)*(p0y*k0x*ux) := by
  ac_rfl

theorem obstruction (n d p1x p1y p0x p0y lo1y lo0x hi1x hi0y : Nat)
    (r1 : lo1y ≤ p1y) (r2 : lo0x ≤ p0x)
    (r3 : p1x ≤ hi1x) (r4 : p0y ≤ hi0y)
    (ratio : n*p1y*p0x = d*p1x*p0y)
    (strict : d*hi1x*hi0y < n*lo1y*lo0x) : False := by
  have left : n*lo1y*lo0x ≤ n*p1y*p0x := by
    exact Nat.mul_le_mul (Nat.mul_le_mul_left n r1) r2
  have right : d*p1x*p0y ≤ d*hi1x*hi0y := by
    exact Nat.mul_le_mul (Nat.mul_le_mul_left d r3) r4
  omega


structure Certificate where
  n : Nat
  d : Nat
  scale : Nat
  epsilon : Nat
  t1x : Nat
  t1y : Nat
  t0x : Nat
  t0y : Nat
  deriving Lean.FromJson

def check (c : Certificate) : Bool :=
  decide (0 < c.n ∧ 0 < c.d ∧ 0 < c.scale ∧
    c.t1x ≤ c.scale ∧ c.t1y ≤ c.scale ∧ c.t0x ≤ c.scale ∧ c.t0y ≤ c.scale ∧
    c.epsilon < c.t1y ∧ c.epsilon < c.t0x ∧
    c.n < 2^1024 ∧ c.d < 2^1024 ∧ c.scale < 2^1024 ∧
    c.d*(c.t1x+c.epsilon)*(c.t0y+c.epsilon) <
      c.n*(c.t1y-c.epsilon)*(c.t0x-c.epsilon))

/-- A checked strict cross-ratio margin excludes every simultaneous fit. -/
theorem check_sound (c : Certificate) (checked : check c = true)
    (p1x p1y p0x p0y : Nat)
    (fit1x : p1x ≤ c.t1x+c.epsilon)
    (fit1y : c.t1y ≤ p1y+c.epsilon)
    (fit0x : c.t0x ≤ p0x+c.epsilon)
    (fit0y : p0y ≤ c.t0y+c.epsilon)
    (ratio : c.n*p1y*p0x = c.d*p1x*p0y) : False := by
  have facts := of_decide_eq_true checked
  apply obstruction c.n c.d p1x p1y p0x p0y
    (c.t1y-c.epsilon) (c.t0x-c.epsilon) (c.t1x+c.epsilon) (c.t0y+c.epsilon)
  · omega
  · omega
  · exact fit1x
  · exact fit0y
  · exact ratio
  · omega

end Pollenomics.TransportObstruction
