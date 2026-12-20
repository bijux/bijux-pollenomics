import Std
namespace Pollenomics.BinaryGrouping

def isum : Nat → (Nat → Int) → Int
  | 0, _ => 0
  | n+1, f => f n + isum n f

def nsum : Nat → (Nat → Nat) → Nat
  | 0, _ => 0
  | n+1, f => f n + nsum n f

theorem isum_add (n : Nat) (f g : Nat → Int) :
    isum n (fun i => f i + g i) = isum n f + isum n g := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [isum, ih]; omega

theorem isum_mul_left (n : Nat) (a : Int) (f : Nat → Int) :
    isum n (fun i => a * f i) = a * isum n f := by
  induction n with
  | zero => simp [isum]
  | succ n ih => simp only [isum, ih, Int.mul_add]

theorem isum_mul_right (n : Nat) (a : Int) (f : Nat → Int) :
    isum n (fun i => f i * a) = isum n f * a := by
  induction n with
  | zero => simp [isum]
  | succ n ih => simp only [isum, ih, Int.add_mul]

theorem isum_zero (n : Nat) : isum n (fun _ => 0) = 0 := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [isum, ih, Int.add_zero]

theorem nsum_mul (n t : Nat) (f : Nat → Nat) :
    nsum n (fun i => t*f i) = t*nsum n f := by
  induction n with
  | zero => simp [nsum]
  | succ n ih => simp only [nsum, ih, Nat.mul_add]

theorem isum_comm (n m : Nat) (f : Nat → Nat → Int) :
    isum n (fun i => isum m (fun j => f i j)) =
    isum m (fun j => isum n (fun i => f i j)) := by
  induction n with
  | zero => simpa only [isum] using (isum_zero m).symm
  | succ n ih =>
    simp only [isum]
    rw [ih, ← isum_add]

theorem sum_abs_bound (n : Nat) (f : Nat → Int) (bound : Nat → Nat)
    (h : ∀ i, i < n → (f i).natAbs ≤ bound i) :
    (isum n f).natAbs ≤ nsum n bound := by
  induction n with
  | zero => simp [isum, nsum]
  | succ n ih =>
    simp only [isum, nsum]
    have head := h n (by omega)
    have rest := ih (by intro i hi; exact h i (by omega))
    exact Nat.le_trans (Int.natAbs_add_le (f n) (isum n f)) (Nat.add_le_add head rest)

theorem sum_mul_bound (n t : Nat) (a b : Nat → Int)
    (h : ∀ i, i < n → (a i).natAbs ≤ t) :
    (isum n (fun i => a i * b i)).natAbs ≤ t * nsum n (fun i => (b i).natAbs) := by
  have hb : (isum n (fun i => a i*b i)).natAbs ≤
      nsum n (fun i => t*(b i).natAbs) := by
    apply sum_abs_bound
    intro i hi
    rw [Int.natAbs_mul]
    exact Nat.mul_le_mul_right _ (h i hi)
  rw [nsum_mul] at hb
  omega
theorem isum_congr (n : Nat) (f g : Nat → Int)
    (h : ∀ i, i < n → f i = g i) : isum n f = isum n g := by
  induction n with
  | zero => rfl
  | succ n ih =>
    simp only [isum]
    rw [h n (by omega), ih (by intro i hi; exact h i (by omega))]

theorem isum_indicator (n i : Nat) (a : Int) (f : Nat → Int)
    (hi : i < n) : isum n (fun j => if j = i then a * f j else 0) = a * f i := by
  induction n with
  | zero => omega
  | succ n ih =>
    simp only [isum]
    by_cases h : n = i
    · subst i
      have z : isum n (fun j => if j = n then a * f j else 0) = 0 := by
        rw [isum_congr n _ (fun _ => 0) (by intro j hj; simp [show j ≠ n by omega])]
        exact isum_zero n
      simp [z]
    · simp only [h, ↓reduceIte, Int.zero_add]
      exact ih (by omega)

theorem weighted_assoc (n : Nat) (a : Nat → Nat → Int)
    (b d : Nat → Int) :
    isum n (fun k => b k * isum n (fun j => a k j * d j)) =
      isum n (fun j => (isum n (fun k => b k * a k j)) * d j) := by
  calc
    _ = isum n (fun k => isum n (fun j => b k * (a k j * d j))) := by
      apply isum_congr
      intro k _
      exact (isum_mul_left n (b k) (fun j => a k j * d j)).symm
    _ = isum n (fun j => isum n (fun k => b k * (a k j * d j))) := isum_comm n n _
    _ = _ := by
      apply isum_congr
      intro j _
      rw [← isum_mul_right]
      apply isum_congr
      intro k _
      ac_rfl
def coefficientResidual (n i : Nat) (a : Nat → Nat → Int)
    (b : Nat → Int) (scale : Int) (j : Nat) : Int :=
  isum n (fun k => b k * a k j) - (if j = i then scale else 0)

theorem separated_coordinate (n i : Nat) (a : Nat → Nat → Int)
    (b d : Nat → Int) (scale : Int) (tol : Nat) (hi : i < n)
    (hd : ∀ j, j < n → (d j).natAbs ≤ 1)
    (hres : ∀ k, k < n → (isum n (fun j => a k j * d j)).natAbs ≤ tol)
    (margin : tol * nsum n (fun k => (b k).natAbs) +
      nsum n (fun j => (coefficientResidual n i a b scale j).natAbs) < scale.natAbs) :
    d i = 0 := by
  let e := coefficientResidual n i a b scale
  let weighted := isum n (fun k => b k * isum n (fun j => a k j * d j))
  let error := isum n (fun j => d j * e j)
  have hweight : weighted.natAbs ≤ tol * nsum n (fun k => (b k).natAbs) := by
    have h := sum_mul_bound n tol (fun k => isum n (fun j => a k j * d j)) b hres
    have eq : weighted = isum n (fun k => (isum n (fun j => a k j * d j)) * b k) := by
      apply isum_congr
      intro k _
      exact Int.mul_comm _ _
    rw [eq]
    exact h
  have herror : error.natAbs ≤ nsum n (fun j => (e j).natAbs) := by
    have h := sum_mul_bound n 1 d e hd
    simpa using h
  have identity : weighted = scale * d i + error := by
    dsimp only [weighted, error, e, coefficientResidual]
    rw [weighted_assoc]
    have heq : isum n (fun j => (isum n (fun k => b k * a k j)) * d j) =
        isum n (fun j => (if j = i then scale * d j else 0) +
          d j * (isum n (fun k => b k * a k j) - (if j = i then scale else 0))) := by
      apply isum_congr
      intro j _
      split <;> simp_all [Int.mul_sub, Int.mul_comm] <;> omega
    rw [heq, isum_add, isum_indicator n i scale d hi]
  by_cases hz : d i = 0
  · exact hz
  · have hn : 1 ≤ (d i).natAbs := by
      have : (d i).natAbs ≠ 0 := by simpa using hz
      omega
    have hlower : scale.natAbs ≤ (scale * d i).natAbs := by
      rw [Int.natAbs_mul]
      exact Nat.le_mul_of_pos_right _ hn
    have htri := Int.natAbs_add_le weighted (-error)
    have hdif : scale * d i = weighted + (-error) := by omega
    rw [← hdif, Int.natAbs_neg] at htri
    dsimp only [e] at herror
    omega
theorem isum_sub (n : Nat) (f g : Nat → Int) :
    isum n (fun i => f i - g i) = isum n f - isum n g := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [isum, ih]; omega

theorem unique_binary_grouping (n : Nat) (a b : Nat → Nat → Int)
    (scale : Int) (tolerance : Nat) (target x y : Nat → Int)
    (hx : ∀ j, j < n → x j = 0 ∨ x j = 1)
    (hy : ∀ j, j < n → y j = 0 ∨ y j = 1)
    (hfitx : ∀ k, k < n → (isum n (fun j => a k j * x j) - target k).natAbs ≤ tolerance)
    (hfity : ∀ k, k < n → (isum n (fun j => a k j * y j) - target k).natAbs ≤ tolerance)
    (hmargin : ∀ i, i < n →
      2*tolerance * nsum n (fun k => (b i k).natAbs) +
      nsum n (fun j => (coefficientResidual n i a (b i) scale j).natAbs) < scale.natAbs) :
    ∀ i, i < n → x i = y i := by
  intro i hi
  let d := fun j => x j - y j
  have hd : ∀ j, j < n → (d j).natAbs ≤ 1 := by
    intro j hj
    rcases hx j hj with x0 | x1
    · rcases hy j hj with y0 | y1
      · simp [d, x0, y0]
      · simp [d, x0, y1]
    · rcases hy j hj with y0 | y1
      · simp [d, x1, y0]
      · simp [d, x1, y1]
  have hres : ∀ k, k < n → (isum n (fun j => a k j * d j)).natAbs ≤ 2*tolerance := by
    intro k hk
    have eq : isum n (fun j => a k j * d j) =
        (isum n (fun j => a k j * x j) - target k) +
          -(isum n (fun j => a k j * y j) - target k) := by
      have q : isum n (fun j => a k j * d j) = isum n (fun j => a k j * x j - a k j * y j) := by
        apply isum_congr
        intro j _
        simp only [d, Int.mul_sub]
      rw [q, isum_sub]
      omega
    rw [eq]
    have h := Int.natAbs_add_le (isum n (fun j => a k j * x j) - target k)
      (-(isum n (fun j => a k j * y j) - target k))
    rw [Int.natAbs_neg] at h
    have h1 := hfitx k hk
    have h2 := hfity k hk
    omega
  have equality := separated_coordinate n i a (b i) d scale (2*tolerance) hi hd hres (hmargin i hi)
  dsimp only [d] at equality
  omega
end Pollenomics.BinaryGrouping
