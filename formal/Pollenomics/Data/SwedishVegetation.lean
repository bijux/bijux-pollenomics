import Lean

namespace Pollenomics.SwedishVegetation

/-- A retained source cell with exact integer-scaled proxy values. -/
structure Cell where
  grid : Nat
  slot : Nat
  source : Nat
  tree : Nat
  displayed : Nat
  high : Bool
  deriving DecidableEq, Lean.FromJson

/-- One target's displayed source value linked to a grid and source window. -/
structure TargetRow where
  target : Nat
  grid : Nat
  slot : Nat
  displayed : Nat
  deriving DecidableEq, Lean.FromJson

def cellKey (cell : Cell) : Nat × Nat := (cell.grid, cell.slot)
def rowKey (row : TargetRow) : Nat × Nat := (row.target, row.slot)
def grids : List Nat := [779, 829]
def gridRoster : List (Nat × Nat) := grids.flatMap fun grid => (List.range 25).map fun slot => (grid, slot)
def targetRoster : List (Nat × Nat) := (List.range 6).flatMap fun target => (List.range 25).map fun slot => (target, slot)
def ownerGrid (target : Nat) : Nat := if target = 5 then 829 else 779

def joins (cells : List Cell) (row : TargetRow) : Bool :=
  row.grid == ownerGrid row.target &&
    match cells.find? (fun c => c.grid == row.grid && c.slot == row.slot) with
    | none => false
    | some cell => row.displayed == cell.displayed

def opposite (a b c d : Nat) : Bool := (a < b && d < c) || (b < a && c < d)
def separated (a b e : Nat) : Bool := a + 2 * e < b || b + 2 * e < a
def transitions (cells : List Cell) : List (Cell × Cell) :=
  (cells.zip cells.tail).filter fun (a, b) => a.grid == b.grid
def reversals (pairs : List (Cell × Cell)) (reported : Bool) : Nat :=
  (pairs.filter fun (a, b) =>
    opposite (if reported then a.displayed else a.source)
      (if reported then b.displayed else b.source) a.tree b.tree).length
def highPairs (pairs : List (Cell × Cell)) : List (Cell × Cell) :=
  pairs.filter fun (a, b) => a.high && b.high
def gridPairs (pairs : List (Cell × Cell)) (grid : Nat) : List (Cell × Cell) :=
  pairs.filter fun (a, _) => a.grid == grid

/-- Exact source and retained-display deltas for the named grid 779 comparison. -/
def namedComparison (cells : List Cell) : Bool :=
  match cells[2]?, cells[3]? with
  | some a, some b =>
      b.source == a.source + 215771923913089000000000000 &&
      a.tree == b.tree + 166275378542139552000000000 &&
      b.displayed == a.displayed + 215771920000000000000000000
  | _, _ => false

/-- Exact ties and missing endpoints remain distinct from either direction. -/
inductive Direction where
  | up | down | tie | absent
  deriving DecidableEq, Repr

def direction (before after : Option Nat) : Direction :=
  match before, after with
  | some a, some b => if a < b then .up else if b < a then .down else .tie
  | _, _ => .absent

/-- An endpoint error bounded by e cannot change a direction separated by 2e. -/
theorem preserveOrder (x y a b e : Nat) (ha : a ≤ x + e)
    (hb : y ≤ b + e) (h : x + 2 * e < y) : a < b := by omega

def spec (cells : List Cell) (rows : List TargetRow) : Prop :=
  cells.map cellKey = gridRoster ∧ (cells.map cellKey).Nodup ∧
  rows.map rowKey = targetRoster ∧ (rows.map rowKey).Nodup ∧
  rows.all (joins cells) = true ∧
  cells.all (fun c => c.source ≤ c.displayed + 11000000000000000000 &&
    c.displayed ≤ c.source + 11000000000000000000) = true ∧
  (transitions cells).all (fun (a, b) =>
    separated a.source b.source 11000000000000000000 &&
    separated a.tree b.tree 11000000000000000000) = true ∧
  (transitions cells).length = 48 ∧
  reversals (transitions cells) false = 17 ∧
  reversals (transitions cells) true = 17 ∧
  reversals (gridPairs (transitions cells) 779) false = 10 ∧
  reversals (gridPairs (transitions cells) 829) false = 7 ∧
  5 * reversals (gridPairs (transitions cells) 779) false +
    reversals (gridPairs (transitions cells) 829) false = 57 ∧
  namedComparison cells = true ∧
  (highPairs (transitions cells)).length = 45 ∧
  reversals (highPairs (transitions cells)) false = 15

instance (cells : List Cell) (rows : List TargetRow) : Decidable (spec cells rows) := by
  unfold spec
  infer_instance

def check (cells : List Cell) (rows : List TargetRow) : Bool := decide (spec cells rows)

theorem sound (cells : List Cell) (rows : List TargetRow)
    (accepted : check cells rows = true) : spec cells rows := by
  exact of_decide_eq_true accepted

end Pollenomics.SwedishVegetation
