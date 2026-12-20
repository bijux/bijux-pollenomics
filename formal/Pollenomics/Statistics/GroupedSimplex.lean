import Lean
namespace Pollenomics.GroupedSimplex

def numerator (lo hi k d : Nat) : Nat := (d-k)*lo + k*hi

theorem bounds (lo hi k d : Nat) (h : lo ≤ hi) (hk : k ≤ d) :
    d*lo ≤ numerator lo hi k d ∧ numerator lo hi k d ≤ d*hi := by
  unfold numerator
  have h1 := Nat.mul_le_mul_left k h
  have h2 := Nat.mul_le_mul_left (d-k) h
  have e1 : (d-k)*lo + k*lo = d*lo := by rw [← Nat.add_mul, Nat.sub_add_cancel hk]
  have e2 : (d-k)*hi + k*hi = d*hi := by rw [← Nat.add_mul, Nat.sub_add_cancel hk]
  constructor
  · rw [← e1]
    exact Nat.add_le_add (Nat.le_refl _) h1
  · rw [← e2]
    exact Nat.add_le_add h2 (Nat.le_refl _)

theorem interior (lo hi k d : Nat) (h : lo < hi) (hk : 0 < k) (hd : k < d) :
    d*lo < numerator lo hi k d ∧ numerator lo hi k d < d*hi := by
  unfold numerator
  have h1 := Nat.mul_lt_mul_of_pos_left h hk
  have h2 := Nat.mul_lt_mul_of_pos_left h (Nat.sub_pos_of_lt hd)
  have hle : k ≤ d := by omega
  have e1 : (d-k)*lo + k*lo = d*lo := by rw [← Nat.add_mul, Nat.sub_add_cancel hle]
  have e2 : (d-k)*hi + k*hi = d*hi := by rw [← Nat.add_mul, Nat.sub_add_cancel hle]
  constructor
  · rw [← e1]
    exact Nat.add_lt_add_left h1 _
  · rw [← e2]
    exact Nat.add_lt_add_right h2 _

structure Bounds where
  key : Nat
  lo : Nat
  hi : Nat
  lowerClosed : Bool
  upperClosed : Bool
  deriving DecidableEq, Lean.FromJson

def sumLo : List Bounds → Nat
  | [] => 0
  | x :: xs => x.lo + sumLo xs

def sumHi : List Bounds → Nat
  | [] => 0
  | x :: xs => x.hi + sumHi xs

def sumNumerators (k d : Nat) : List Bounds → Nat
  | [] => 0
  | x :: xs => numerator x.lo x.hi k d + sumNumerators k d xs

theorem sum_numerators (xs : List Bounds) (k d : Nat) :
    sumNumerators k d xs = (d-k)*sumLo xs + k*sumHi xs := by
  induction xs with
  | nil => simp [sumNumerators, sumLo, sumHi]
  | cons x xs ih =>
    simp only [sumNumerators, sumLo, sumHi, numerator, Nat.mul_add] at *
    omega

theorem total_identity (l k d : Nat) (hk : k ≤ d) :
    (d-k)*l + k*(l+d) = d*(l+k) := by
  have e : (d-k)*l + k*l = d*l := by rw [← Nat.add_mul, Nat.sub_add_cancel hk]
  rw [Nat.mul_add, Nat.mul_add]
  rw [Nat.mul_comm k d]
  omega

theorem interpolates_sum (xs : List Bounds) (target : Nat)
    (hlo : sumLo xs ≤ target) (hhi : target ≤ sumHi xs) :
    sumNumerators (target - sumLo xs) (sumHi xs - sumLo xs) xs =
      (sumHi xs - sumLo xs) * target := by
  have k_le_d : target - sumLo xs ≤ sumHi xs - sumLo xs := Nat.sub_le_sub_right hhi _
  have target_eq : sumLo xs + (target - sumLo xs) = target := Nat.add_sub_of_le hlo
  have hi_eq : sumLo xs + (sumHi xs - sumLo xs) = sumHi xs := Nat.add_sub_of_le (Nat.le_trans hlo hhi)
  calc
    sumNumerators (target - sumLo xs) (sumHi xs - sumLo xs) xs =
        ((sumHi xs - sumLo xs) - (target - sumLo xs)) * sumLo xs +
          (target - sumLo xs) * sumHi xs := sum_numerators _ _ _
    _ = ((sumHi xs - sumLo xs) - (target - sumLo xs)) * sumLo xs +
          (target - sumLo xs) * (sumLo xs + (sumHi xs - sumLo xs)) := by rw [hi_eq]
    _ = (sumHi xs - sumLo xs) * (sumLo xs + (target - sumLo xs)) := total_identity _ _ _ k_le_d
    _ = (sumHi xs - sumLo xs) * target := by rw [target_eq]

/-- A strictly interior group target constructs a shared rational denominator.
    Each nondegenerate component lies strictly between its endpoints. -/
theorem interior_constructive (xs : List Bounds) (target : Nat)
    (hlo : sumLo xs < target) (hhi : target < sumHi xs) :
    let k := target - sumLo xs
    let d := sumHi xs - sumLo xs
    0 < d ∧ sumNumerators k d xs = d*target ∧
      ∀ x ∈ xs, x.lo ≤ x.hi →
        (d*x.lo ≤ numerator x.lo x.hi k d ∧ numerator x.lo x.hi k d ≤ d*x.hi) ∧
        (x.lo < x.hi → d*x.lo < numerator x.lo x.hi k d ∧ numerator x.lo x.hi k d < d*x.hi) := by
  dsimp only
  have hk : 0 < target - sumLo xs := Nat.sub_pos_of_lt hlo
  have hd : target - sumLo xs < sumHi xs - sumLo xs := by omega
  have dpos : 0 < sumHi xs - sumLo xs := by omega
  refine ⟨dpos, interpolates_sum xs target (by omega) (by omega), ?_⟩
  intro x _ hx
  exact ⟨bounds x.lo x.hi _ _ hx (by omega), fun h => interior x.lo x.hi _ _ h hk hd⟩

structure Cell where
  key : Nat
  lo : Nat
  hi : Nat
  value : Nat
  lowerClosed : Bool
  upperClosed : Bool
  deriving DecidableEq, Lean.FromJson

def validCell (d : Nat) (c : Cell) : Prop :=
  d*c.lo ≤ c.value ∧ c.value ≤ d*c.hi ∧
  (c.value = d*c.lo → c.lowerClosed = true) ∧
  (c.value = d*c.hi → c.upperClosed = true)

def cellLo : List Cell → Nat
  | [] => 0
  | c :: cs => c.lo + cellLo cs

def cellHi : List Cell → Nat
  | [] => 0
  | c :: cs => c.hi + cellHi cs

def cellSum : List Cell → Nat
  | [] => 0
  | c :: cs => c.value + cellSum cs

theorem sum_bounds (xs : List Cell) (d : Nat) (hv : ∀ c ∈ xs, validCell d c) :
    d * cellLo xs ≤ cellSum xs ∧ cellSum xs ≤ d * cellHi xs := by
  induction xs with
  | nil => simp [cellLo, cellHi, cellSum]
  | cons c cs ih =>
    have current := hv c List.mem_cons_self
    have rest : ∀ x ∈ cs, validCell d x := fun x hx => hv x (List.mem_cons_of_mem c hx)
    have tail := ih rest
    simp only [cellLo, cellHi, cellSum, Nat.mul_add]
    unfold validCell at current
    exact ⟨Nat.add_le_add current.1 tail.1, Nat.add_le_add current.2.1 tail.2⟩

theorem lower_endpoint_necessity (xs : List Cell) (d : Nat)
    (hv : ∀ c ∈ xs, validCell d c) (heq : cellSum xs = d * cellLo xs) :
    ∀ c ∈ xs, c.lowerClosed = true := by
  induction xs with
  | nil => simp
  | cons c cs ih =>
    have current := hv c List.mem_cons_self
    have rest : ∀ x ∈ cs, validCell d x := fun x hx => hv x (List.mem_cons_of_mem c hx)
    have tail := (sum_bounds cs d rest).1
    unfold validCell at current
    simp only [cellLo, cellSum, Nat.mul_add] at heq
    have ceq : c.value = d*c.lo := by omega
    have teq : cellSum cs = d * cellLo cs := by omega
    intro row member
    simp only [List.mem_cons] at member
    cases member with
    | inl equal => cases equal; exact current.2.2.1 ceq
    | inr member_tail => exact ih rest teq row member_tail

theorem upper_endpoint_necessity (xs : List Cell) (d : Nat)
    (hv : ∀ c ∈ xs, validCell d c) (heq : cellSum xs = d * cellHi xs) :
    ∀ c ∈ xs, c.upperClosed = true := by
  induction xs with
  | nil => simp
  | cons c cs ih =>
    have current := hv c List.mem_cons_self
    have rest : ∀ x ∈ cs, validCell d x := fun x hx => hv x (List.mem_cons_of_mem c hx)
    have tail := (sum_bounds cs d rest).2
    unfold validCell at current
    simp only [cellHi, cellSum, Nat.mul_add] at heq
    have ceq : c.value = d*c.hi := by omega
    have teq : cellSum cs = d * cellHi cs := by omega
    intro row member
    simp only [List.mem_cons] at member
    cases member with
    | inl equal => cases equal; exact current.2.2.2 ceq
    | inr member_tail => exact ih rest teq row member_tail

def wellFormed (b : Bounds) : Prop :=
  b.lo ≤ b.hi ∧ (b.lo = b.hi → b.lowerClosed = true ∧ b.upperClosed = true)

def interpolatedCell (b : Bounds) (k d : Nat) : Cell :=
  ⟨b.key, b.lo, b.hi, numerator b.lo b.hi k d, b.lowerClosed, b.upperClosed⟩

def cellBounds (c : Cell) : Bounds :=
  ⟨c.key, c.lo, c.hi, c.lowerClosed, c.upperClosed⟩

theorem interpolated_bounds (xs : List Bounds) (k d : Nat) :
    (xs.map (fun b => interpolatedCell b k d)).map cellBounds = xs := by
  induction xs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.map_cons, ih]
    cases b
    rfl

theorem interior_cell_valid (b : Bounds) (k d : Nat)
    (wf : wellFormed b) (hk : 0 < k) (hd : k < d) :
    validCell d (interpolatedCell b k d) := by
  unfold wellFormed at wf
  have bnd := bounds b.lo b.hi k d wf.1 (by omega)
  unfold validCell interpolatedCell
  simp only
  refine ⟨bnd.1, bnd.2, ?_, ?_⟩
  · intro eq
    by_cases same : b.lo = b.hi
    · exact (wf.2 same).1
    · have strict := (interior b.lo b.hi k d (by omega) hk hd).1
      omega
  · intro eq
    by_cases same : b.lo = b.hi
    · exact (wf.2 same).2
    · have strict := (interior b.lo b.hi k d (by omega) hk hd).2
      omega

theorem sum_interpolated_cells (xs : List Bounds) (k d : Nat) :
    cellSum (xs.map (fun b => interpolatedCell b k d)) = sumNumerators k d xs := by
  induction xs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.map_cons, cellSum, sumNumerators, ih]
    rfl

/-- Construct every rational component for a strictly interior total. -/
theorem construct_interior (xs : List Bounds) (target : Nat)
    (wf : ∀ b ∈ xs, wellFormed b)
    (hlo : sumLo xs < target) (hhi : target < sumHi xs) :
    let k := target - sumLo xs
    let d := sumHi xs - sumLo xs
    let cells := xs.map (fun b => interpolatedCell b k d)
    0 < d ∧ cells.map cellBounds = xs ∧ cellSum cells = d*target ∧
      ∀ c ∈ cells, validCell d c := by
  dsimp only
  have hk : 0 < target - sumLo xs := Nat.sub_pos_of_lt hlo
  have hd : target - sumLo xs < sumHi xs - sumLo xs := by omega
  refine ⟨by omega, interpolated_bounds xs _ _, ?_, ?_⟩
  · rw [sum_interpolated_cells]
    exact interpolates_sum xs target (by omega) (by omega)
  · intro c hc
    simp only [List.mem_map] at hc
    obtain ⟨b, hb, rfl⟩ := hc
    exact interior_cell_valid b _ _ (wf b hb) hk hd

def lowerCell (b : Bounds) : Cell :=
  ⟨b.key, b.lo, b.hi, b.lo, b.lowerClosed, b.upperClosed⟩

def upperCell (b : Bounds) : Cell :=
  ⟨b.key, b.lo, b.hi, b.hi, b.lowerClosed, b.upperClosed⟩

theorem lower_bounds (xs : List Bounds) : (xs.map lowerCell).map cellBounds = xs := by
  induction xs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.map_cons, ih]
    cases b
    rfl

theorem upper_bounds (xs : List Bounds) : (xs.map upperCell).map cellBounds = xs := by
  induction xs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.map_cons, ih]
    cases b
    rfl

theorem lower_cell_valid (b : Bounds) (wf : wellFormed b)
    (closed : b.lowerClosed = true) : validCell 1 (lowerCell b) := by
  unfold wellFormed at wf
  unfold validCell lowerCell
  simp only [Nat.one_mul]
  refine ⟨Nat.le_refl _, wf.1, fun _ => closed, ?_⟩
  intro same
  exact (wf.2 same).2

theorem upper_cell_valid (b : Bounds) (wf : wellFormed b)
    (closed : b.upperClosed = true) : validCell 1 (upperCell b) := by
  unfold wellFormed at wf
  unfold validCell upperCell
  simp only [Nat.one_mul]
  refine ⟨wf.1, Nat.le_refl _, ?_, fun _ => closed⟩
  intro same
  exact (wf.2 same.symm).1

theorem sum_lower_cells (xs : List Bounds) :
    cellSum (xs.map lowerCell) = sumLo xs := by
  induction xs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.map_cons, cellSum, sumLo, ih]
    rfl

theorem sum_upper_cells (xs : List Bounds) :
    cellSum (xs.map upperCell) = sumHi xs := by
  induction xs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.map_cons, cellSum, sumHi, ih]
    rfl

/-- A feasible total has a constructive rational allocation, including endpoints. -/
theorem construct_group (xs : List Bounds) (target : Nat)
    (wf : ∀ b ∈ xs, wellFormed b)
    (lower : sumLo xs ≤ target) (upper : target ≤ sumHi xs)
    (lowerClosed : target = sumLo xs → ∀ b ∈ xs, b.lowerClosed = true)
    (upperClosed : target = sumHi xs → ∀ b ∈ xs, b.upperClosed = true) :
    ∃ d : Nat, 0 < d ∧ ∃ cells : List Cell,
      cells.map cellBounds = xs ∧ cellSum cells = d*target ∧
        ∀ c ∈ cells, validCell d c := by
  by_cases low : target = sumLo xs
  · refine ⟨1, by omega, xs.map lowerCell, ?_, ?_, ?_⟩
    · exact lower_bounds xs
    · simp only [Nat.one_mul, sum_lower_cells, low]
    · intro c hc
      simp only [List.mem_map] at hc
      obtain ⟨b, hb, rfl⟩ := hc
      exact lower_cell_valid b (wf b hb) (lowerClosed low b hb)
  · by_cases high : target = sumHi xs
    · refine ⟨1, by omega, xs.map upperCell, upper_bounds xs, ?_, ?_⟩
      · simp only [Nat.one_mul, sum_upper_cells, high]
      · intro c hc
        simp only [List.mem_map] at hc
        obtain ⟨b, hb, rfl⟩ := hc
        exact upper_cell_valid b (wf b hb) (upperClosed high b hb)
    · have inside := construct_interior xs target wf (by omega) (by omega)
      exact ⟨sumHi xs - sumLo xs, inside.1, _, inside.2⟩

theorem cell_bounds_lower_sum (xs : List Cell) : sumLo (xs.map cellBounds) = cellLo xs := by
  induction xs with
  | nil => rfl
  | cons c cs ih => simp only [List.map_cons, sumLo, cellLo, ih, cellBounds]

theorem cell_bounds_upper_sum (xs : List Cell) : sumHi (xs.map cellBounds) = cellHi xs := by
  induction xs with
  | nil => rfl
  | cons c cs ih => simp only [List.map_cons, sumHi, cellHi, ih, cellBounds]

def feasible (xs : List Bounds) (target : Nat) : Prop :=
  sumLo xs ≤ target ∧ target ≤ sumHi xs ∧
  (target = sumLo xs → ∀ b ∈ xs, b.lowerClosed = true) ∧
  (target = sumHi xs → ∀ b ∈ xs, b.upperClosed = true)

/-- An interval sum is attainable exactly when its bounds and endpoint flags admit it. -/
theorem feasible_iff_witness (xs : List Bounds) (target : Nat)
    (wf : ∀ b ∈ xs, wellFormed b) :
    feasible xs target ↔ ∃ d : Nat, 0 < d ∧ ∃ cells : List Cell,
      cells.map cellBounds = xs ∧ cellSum cells = d*target ∧
        ∀ c ∈ cells, validCell d c := by
  constructor
  · intro h
    exact construct_group xs target wf h.1 h.2.1 h.2.2.1 h.2.2.2
  · rintro ⟨d, hd, cells, shape, total, valid⟩
    have lo_id : cellLo cells = sumLo xs := by
      rw [← shape, cell_bounds_lower_sum]
    have hi_id : cellHi cells = sumHi xs := by
      rw [← shape, cell_bounds_upper_sum]
    have bounds := sum_bounds cells d valid
    have lower : sumLo xs ≤ target := by
      apply Nat.le_of_mul_le_mul_left _ hd
      simpa only [lo_id, total] using bounds.1
    have upper : target ≤ sumHi xs := by
      apply Nat.le_of_mul_le_mul_left _ hd
      simpa only [hi_id, total] using bounds.2
    refine ⟨lower, upper, ?_, ?_⟩
    · intro equal b hb
      have total_eq : cellSum cells = d * cellLo cells := by rw [total, lo_id, equal]
      have closed := lower_endpoint_necessity cells d valid total_eq
      have inmap : b ∈ cells.map cellBounds := by rw [shape]; exact hb
      obtain ⟨c, hc, ceq⟩ := List.mem_map.mp inmap
      have flag := closed c hc
      cases ceq
      exact flag
    · intro equal b hb
      have total_eq : cellSum cells = d * cellHi cells := by rw [total, hi_id, equal]
      have closed := upper_endpoint_necessity cells d valid total_eq
      have inmap : b ∈ cells.map cellBounds := by rw [shape]; exact hb
      obtain ⟨c, hc, ceq⟩ := List.mem_map.mp inmap
      have flag := closed c hc
      cases ceq
      exact flag

structure DeclaredGroup where
  groupKey : Nat
  bounds : List Bounds
  target : Nat
  deriving Lean.FromJson

structure GroupWitness where
  denominator : Nat
  cells : List Cell
  deriving Lean.FromJson

def realizes (g : DeclaredGroup) (w : GroupWitness) : Prop :=
  0 < w.denominator ∧ w.cells.map cellBounds = g.bounds ∧
  cellSum w.cells = w.denominator * g.target ∧
  ∀ c ∈ w.cells, validCell w.denominator c

inductive Matching : List DeclaredGroup → List GroupWitness → Prop where
  | nil : Matching [] []
  | cons {g w gs ws} : realizes g w → Matching gs ws → Matching (g :: gs) (w :: ws)

def groupAdmitted (g : DeclaredGroup) : Prop :=
  (∀ b ∈ g.bounds, wellFormed b) ∧ feasible g.bounds g.target

theorem construct_groups (gs : List DeclaredGroup)
    (h : ∀ g ∈ gs, groupAdmitted g) : ∃ ws, Matching gs ws := by
  induction gs with
  | nil => exact ⟨[], Matching.nil⟩
  | cons g gs ih =>
    have hg := h g List.mem_cons_self
    have rest : ∀ x ∈ gs, groupAdmitted x := fun x hx => h x (List.mem_cons_of_mem g hx)
    obtain ⟨d, hd, cells, shape, total, valid⟩ :=
      (feasible_iff_witness g.bounds g.target hg.1).mp hg.2
    obtain ⟨ws, matchingTail⟩ := ih rest
    exact ⟨⟨d, cells⟩ :: ws, Matching.cons ⟨hd, shape, total, valid⟩ matchingTail⟩

def combinedDen : List GroupWitness → Nat
  | [] => 1
  | w :: ws => w.denominator * combinedDen ws

def combinedNum : List GroupWitness → Nat
  | [] => 0
  | w :: ws => cellSum w.cells * combinedDen ws + w.denominator * combinedNum ws

def sumTargets : List DeclaredGroup → Nat
  | [] => 0
  | g :: gs => g.target + sumTargets gs

theorem matching_combines {gs : List DeclaredGroup} {ws : List GroupWitness}
    (matching : Matching gs ws) :
    0 < combinedDen ws ∧ combinedNum ws = combinedDen ws * sumTargets gs := by
  induction matching with
  | nil => simp [combinedDen, combinedNum, sumTargets]
  | @cons g w gs ws one rest ih =>
    have hd := one.1
    have heq := one.2.2.1
    constructor
    · simp only [combinedDen]
      exact Nat.mul_pos hd ih.1
    · simp only [combinedNum, combinedDen, sumTargets]
      rw [heq, ih.2]
      simp only [Nat.mul_add, Nat.mul_assoc]
      rw [Nat.mul_comm g.target (combinedDen ws)]


def groupKeys : List DeclaredGroup → List Nat
  | [] => []
  | g :: gs => g.groupKey :: groupKeys gs

def sourceAxis : List DeclaredGroup → List Nat
  | [] => []
  | g :: gs => g.bounds.map Bounds.key ++ sourceAxis gs

def witnessAxis : List GroupWitness → List Nat
  | [] => []
  | w :: ws => w.cells.map Cell.key ++ witnessAxis ws

theorem matching_axis {gs : List DeclaredGroup} {ws : List GroupWitness}
    (matching : Matching gs ws) : witnessAxis ws = sourceAxis gs := by
  induction matching with
  | nil => rfl
  | @cons g w gs ws one rest ih =>
    have axis := congrArg (List.map Bounds.key) one.2.1
    simp only [List.map_map] at axis
    change w.cells.map Cell.key = g.bounds.map Bounds.key at axis
    simp only [witnessAxis, sourceAxis, axis, ih]

/-- Construct all disjoint named groups on one common rational denominator. -/
theorem joint_partition_constructive (gs : List DeclaredGroup) (axis : List Nat) (total : Nat)
    (positive : 0 < total) (partition : sourceAxis gs = axis)
    (uniqueAxis : axis.Nodup) (uniqueGroups : (groupKeys gs).Nodup)
    (sums : sumTargets gs = total) (admitted : ∀ g ∈ gs, groupAdmitted g) :
    ∃ ws, 0 < total ∧ axis.Nodup ∧ (groupKeys gs).Nodup ∧
      Matching gs ws ∧ witnessAxis ws = axis ∧
      0 < combinedDen ws ∧ combinedNum ws = combinedDen ws * total := by
  obtain ⟨ws, matching⟩ := construct_groups gs admitted
  have combined := matching_combines matching
  refine ⟨ws, positive, uniqueAxis, uniqueGroups, matching, ?_, combined.1, ?_⟩
  · rw [matching_axis matching, partition]
  · rw [← sums]
    exact combined.2

theorem matching_admitted {gs : List DeclaredGroup} {ws : List GroupWitness}
    (matching : Matching gs ws)
    (well : ∀ g ∈ gs, ∀ b ∈ g.bounds, wellFormed b) :
    ∀ g ∈ gs, groupAdmitted g := by
  induction matching with
  | nil => simp
  | @cons g w gs ws one rest ih =>
    have headWell := well g List.mem_cons_self
    have tailWell : ∀ x ∈ gs, ∀ b ∈ x.bounds, wellFormed b :=
      fun x hx => well x (List.mem_cons_of_mem g hx)
    intro x hx
    simp only [List.mem_cons] at hx
    cases hx with
    | inl equal =>
      cases equal
      refine ⟨headWell, ?_⟩
      exact (feasible_iff_witness g.bounds g.target headWell).mpr
        ⟨w.denominator, one.1, w.cells, one.2⟩
    | inr memberTail => exact ih tailWell x memberTail

/-- The joint partition has a witness exactly when its group targets are feasible. -/
theorem joint_partition_iff (gs : List DeclaredGroup) (axis : List Nat) (total : Nat)
    (positive : 0 < total) (partition : sourceAxis gs = axis)
    (uniqueAxis : axis.Nodup) (uniqueGroups : (groupKeys gs).Nodup)
    (well : ∀ g ∈ gs, ∀ b ∈ g.bounds, wellFormed b) :
    (sumTargets gs = total ∧ ∀ g ∈ gs, feasible g.bounds g.target) ↔
      ∃ ws, Matching gs ws ∧ witnessAxis ws = axis ∧
        0 < combinedDen ws ∧ combinedNum ws = combinedDen ws * total := by
  constructor
  · intro h
    have admitted : ∀ g ∈ gs, groupAdmitted g := fun g hg => ⟨well g hg, h.2 g hg⟩
    obtain ⟨ws, _, _, _, matching, axis_eq, den, total_eq⟩ :=
      joint_partition_constructive gs axis total positive partition uniqueAxis uniqueGroups h.1 admitted
    exact ⟨ws, matching, axis_eq, den, total_eq⟩
  · rintro ⟨ws, matching, _, den, total_eq⟩
    have combined := matching_combines matching
    have sums : sumTargets gs = total := Nat.eq_of_mul_eq_mul_left den (by rw [← combined.2, total_eq])
    have admitted := matching_admitted matching well
    exact ⟨sums, fun g hg => (admitted g hg).2⟩

instance (g : DeclaredGroup) (w : GroupWitness) : Decidable (realizes g w) := by
  unfold realizes validCell
  infer_instance

def checkMatching : List DeclaredGroup → List GroupWitness → Bool
  | [], [] => true
  | g :: gs, w :: ws => decide (realizes g w) && checkMatching gs ws
  | _, _ => false

theorem check_matching_sound (gs : List DeclaredGroup) (ws : List GroupWitness)
    (accepted : checkMatching gs ws = true) : Matching gs ws := by
  induction gs generalizing ws with
  | nil =>
    cases ws with
    | nil => exact Matching.nil
    | cons w ws => simp [checkMatching] at accepted
  | cons g gs ih =>
    cases ws with
    | nil => simp [checkMatching] at accepted
    | cons w ws =>
      simp only [checkMatching, Bool.and_eq_true, decide_eq_true_eq] at accepted
      exact Matching.cons accepted.1 (ih ws accepted.2)

def Certificate (gs : List DeclaredGroup) (axis : List Nat) (total : Nat)
    (ws : List GroupWitness) : Prop :=
  0 < total ∧ gs.length ≤ 128 ∧ axis.length ≤ 1024 ∧
  sourceAxis gs = axis ∧ axis.Nodup ∧ (groupKeys gs).Nodup ∧
  sumTargets gs = total ∧ checkMatching gs ws = true

instance (gs : List DeclaredGroup) (axis : List Nat) (total : Nat)
    (ws : List GroupWitness) : Decidable (Certificate gs axis total ws) := by
  unfold Certificate
  infer_instance

def check (gs : List DeclaredGroup) (axis : List Nat) (total : Nat)
    (ws : List GroupWitness) : Bool := decide (Certificate gs axis total ws)

/-- Accepted witness preserves the named partition and its positive total. -/
theorem check_sound (gs : List DeclaredGroup) (axis : List Nat) (total : Nat)
    (ws : List GroupWitness) (accepted : check gs axis total ws = true) :
    Certificate gs axis total ws ∧ Matching gs ws ∧ witnessAxis ws = axis ∧
      0 < combinedDen ws ∧ combinedNum ws = combinedDen ws * total := by
  have cert : Certificate gs axis total ws := of_decide_eq_true accepted
  have matching := check_matching_sound gs ws cert.2.2.2.2.2.2.2
  have combined := matching_combines matching
  refine ⟨cert, matching, ?_, combined.1, ?_⟩
  · rw [matching_axis matching, cert.2.2.2.1]
  · rw [← cert.2.2.2.2.2.2.1]
    exact combined.2
end Pollenomics.GroupedSimplex
