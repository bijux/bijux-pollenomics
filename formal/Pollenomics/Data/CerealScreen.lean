import Lean
namespace Pollenomics.CerealScreen
structure Row where
  window : Nat
  mean : Nat
  meanA : Nat
  meanB : Nat
  groupSe : Nat
  seA : Nat
  seB : Nat
  deriving Lean.FromJson, Repr, DecidableEq

def lower (r : Row) : Nat := let d := (r.seA - r.seB) + (r.seB - r.seA); d*d
def upper (r : Row) : Nat := (r.seA+r.seB)*(r.seA+r.seB)
def meansq (r : Row) : Nat := (r.meanA+r.meanB)*(r.meanA+r.meanB)

def stable : List Row → Nat → Bool
  | [], n => n == 0
  | r::rest, n => if meansq r ≤ lower r then stable rest n
                    else decide (upper r < meansq r) && (r.window == n)

def first (passes : Row → Bool) : List Row → Nat
  | [] => 0
  | r::rest => if passes r then r.window else first passes rest

def group (r : Row) : Bool := decide (r.groupSe < r.mean)
def components (r : Row) : Bool := decide (r.seA < r.meanA ∨ r.seB < r.meanB)
def combined (r : Row) : Nat := r.meanA + r.meanB
def maskConsistent (r : Row) : Bool :=
  decide ((r.groupSe < r.mean) = (r.seA*r.seA + r.seB*r.seB < combined r * combined r))

def compatible (passes : Row → Bool) (r : Row) : Prop :=
  (meansq r ≤ lower r → passes r = false) ∧
  (upper r < meansq r → passes r = true)

theorem sound (rows : List Row) (n : Nat) (passes : Row → Bool)
    (ok : stable rows n = true) (h : ∀ r ∈ rows, compatible passes r) :
    first passes rows = n := by
  induction rows with
  | nil => simp only [stable, beq_iff_eq] at ok; exact ok.symm
  | cons r rest ih =>
    simp only [stable] at ok
    split at ok
    · rename_i low
      rw [first, (h r (by simp)).1 low]
      exact ih ok (fun x hx => h x (by simp [hx]))
    · simp only [Bool.and_eq_true,decide_eq_true_eq,beq_iff_eq] at ok
      rw [first, (h r (by simp)).2 ok.1, ok.2]
      simp

theorem covariance_bounds (a b c : Int) (low : -(a*b) ≤ c) (high : c ≤ a*b) :
    (a-b)*(a-b) ≤ a*a+b*b+2*c ∧ a*a+b*b+2*c ≤ (a+b)*(a+b) := by
  have comm : b*a = a*b := Int.mul_comm b a
  constructor <;> simp only [Int.sub_mul, Int.mul_sub, Int.add_mul, Int.mul_add, comm] <;> omega

theorem covariance_endpoints (a b : Int) :
    a*a+b*b+2*(-(a*b)) = (a-b)*(a-b) ∧
    a*a+b*b+2*(a*b) = (a+b)*(a+b) := by
  have comm : b*a = a*b := Int.mul_comm b a
  constructor <;> simp only [Int.sub_mul, Int.mul_sub, Int.add_mul, Int.mul_add, comm, Int.mul_neg] <;> omega

theorem difference_square (a b : Nat) :
    (((a-b)+(b-a) : Nat) : Int) * (((a-b)+(b-a) : Nat) : Int) =
      ((a : Int) - (b : Int))*((a : Int) - (b : Int)) := by
  by_cases h : a ≤ b
  · have d : (((a-b)+(b-a) : Nat) : Int) = (b : Int) - (a : Int) := by omega
    rw [d]
    have e : (b : Int) - (a : Int) = -((a : Int) - (b : Int)) := by omega
    rw [e, Int.neg_mul_neg]
  · have d : (((a-b)+(b-a) : Nat) : Int) = (a : Int) - (b : Int) := by omega
    rw [d]

theorem represented_covariance_bounds (row : Row) (c : Int)
    (low : -((row.seA : Int)*(row.seB : Int)) ≤ c)
    (high : c ≤ (row.seA : Int)*(row.seB : Int)) :
    (lower row : Int) ≤ (row.seA : Int)*(row.seA : Int) +
      (row.seB : Int)*(row.seB : Int) + 2*c ∧
    (row.seA : Int)*(row.seA : Int) + (row.seB : Int)*(row.seB : Int) + 2*c ≤
      (upper row : Int) := by
  have bounds := covariance_bounds (row.seA : Int) (row.seB : Int) c low high
  simp only [lower, upper, Int.natCast_mul]
  rw [difference_square]
  simp only [Int.natCast_add]
  exact bounds

def descending : Nat → List Row → Bool
  | _, [] => true
  | previous, r::rest => decide (0 < r.window ∧ r.window < previous) && descending r.window rest

structure Grid where
  owner : Nat
  oldest : Nat
  rows : List Row
  deriving Lean.FromJson

structure Request where
  grids : List Grid
  always : Nat
  never : Nat
  uncertain : Nat
  groupingDifferences : Nat
  oldestHits : Nat
  deriving Lean.FromJson

def gridCheck (g : Grid) : Bool :=
  decide (0 < g.owner ∧ 0 < g.rows.length ∧ g.rows.length ≤ 25) && descending 26 g.rows &&
  g.rows.all maskConsistent && stable g.rows g.oldest &&
  decide (first group g.rows = g.oldest ∧ first components g.rows = g.oldest)

def allRows (r : Request) : List Row := r.grids.flatMap Grid.rows

def censusCheck (r : Request) : Bool :=
  decide (r.always = ((allRows r).filter (fun row => decide (upper row < meansq row))).length ∧
    r.never = ((allRows r).filter (fun row => decide (meansq row ≤ lower row))).length ∧
    r.uncertain = ((allRows r).filter (fun row => decide (lower row < meansq row ∧ meansq row ≤ upper row))).length ∧
    r.groupingDifferences = ((allRows r).filter (fun row => group row != components row)).length ∧
    r.oldestHits = (r.grids.filter (fun grid => grid.oldest != 0)).length)

def check (r : Request) : Bool :=
  decide (0 < r.grids.length ∧ r.grids.length ≤ 100 ∧
    (r.grids.map Grid.owner).Nodup) && r.grids.all gridCheck && censusCheck r

theorem check_sound (r : Request) (accepted : check r = true) :
    ∀ g ∈ r.grids, descending 26 g.rows = true ∧
      (∀ row ∈ g.rows, maskConsistent row = true) ∧
      stable g.rows g.oldest = true ∧
      first group g.rows = g.oldest ∧ first components g.rows = g.oldest := by
  simp only [check, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at accepted
  intro g hg
  have h := accepted.1.2 g hg
  simp only [gridCheck, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at h
  exact ⟨h.1.1.1.2, h.1.1.2, h.1.2, h.2⟩

theorem checked_census (r : Request) (accepted : check r = true) :
    r.always = ((allRows r).filter (fun row => decide (upper row < meansq row))).length ∧
    r.never = ((allRows r).filter (fun row => decide (meansq row ≤ lower row))).length ∧
    r.uncertain = ((allRows r).filter (fun row => decide (lower row < meansq row ∧ meansq row ≤ upper row))).length ∧
    r.groupingDifferences = ((allRows r).filter (fun row => group row != components row)).length ∧
    r.oldestHits = (r.grids.filter (fun grid => grid.oldest != 0)).length := by
  simp only [check, censusCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact accepted.2

theorem checked_stability (r : Request) (accepted : check r = true)
    (g : Grid) (member : g ∈ r.grids) (passes : Row → Bool)
    (admitted : ∀ row ∈ g.rows, compatible passes row) :
    first passes g.rows = g.oldest := by
  exact sound g.rows g.oldest passes (check_sound r accepted g member).2.2.1 admitted

theorem checked_integer_variances (r : Request) (accepted : check r = true)
    (g : Grid) (member : g ∈ r.grids) (variance : Row → Int)
    (bounded : ∀ row ∈ g.rows, (lower row : Int) ≤ variance row ∧
      variance row ≤ (upper row : Int)) :
    first (fun row => decide (variance row < (meansq row : Int))) g.rows = g.oldest := by
  apply checked_stability r accepted g member
  intro row inRows
  have h := bounded row inRows
  unfold compatible
  constructor
  · intro nohit
    have nohitInt : (meansq row : Int) ≤ (lower row : Int) := by exact Int.ofNat_le.mpr nohit
    have notLess : ¬variance row < (meansq row : Int) := by omega
    simp only [decide_eq_false_iff_not]
    exact notLess
  · intro hit
    have hitInt : (upper row : Int) < (meansq row : Int) := by exact Int.ofNat_lt.mpr hit
    have yes : variance row < (meansq row : Int) := by omega
    simp only [decide_eq_true_eq]
    exact yes

theorem checked_integer_covariances (r : Request) (accepted : check r = true)
    (g : Grid) (member : g ∈ r.grids) (covariance : Row → Int)
    (admitted : ∀ row ∈ g.rows,
      -((row.seA : Int)*(row.seB : Int)) ≤ covariance row ∧
      covariance row ≤ (row.seA : Int)*(row.seB : Int)) :
    first (fun row => decide ((row.seA : Int)*(row.seA : Int) +
      (row.seB : Int)*(row.seB : Int) + 2*covariance row < (meansq row : Int)))
      g.rows = g.oldest := by
  apply checked_integer_variances r accepted g member
  intro row inRows
  have h := admitted row inRows
  exact represented_covariance_bounds row (covariance row) h.1 h.2

theorem checked_masks (r : Request) (accepted : check r = true)
    (g : Grid) (member : g ∈ r.grids) (row : Row) (hrow : row ∈ g.rows) :
    (row.groupSe < row.mean) ↔
      (row.seA*row.seA + row.seB*row.seB < combined row * combined row) := by
  have h := (check_sound r accepted g member).2.1 row hrow
  simp only [maskConsistent, decide_eq_true_eq] at h
  exact Iff.of_eq h

end Pollenomics.CerealScreen
