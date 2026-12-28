import Lean

namespace Pollenomics.RootsiLandClimSupport

/-- Exact BP endpoints of a single modeled grid window. -/
structure Window where
  youngerBp : Nat
  olderBp : Nat
  deriving BEq, DecidableEq, Lean.FromJson

/-- A grid-local metadata roster, eligible windows and a singleton witness. -/
structure Grid where
  gridId : Nat
  sites : List String
  windows : List Window
  forced : Bool
  witness : String
  deriving Lean.FromJson

structure Request where
  held : List String
  grids : List Grid
  forcedGrids : Nat
  eligibleWindows : Nat
  forcedWindows : Nat
  deriving Lean.FromJson

abbrev Support := Grid → Window → List String

def within (actual listed : List String) : Prop := ∀ key ∈ actual, key ∈ listed

def meets (actual held : List String) : Bool := actual.any held.contains

/-- Every nonempty subset has a held owner exactly when the whole roster is held.
    A singleton of an unheld owner is a countermodel to universal exposure. -/
theorem forced_iff (listed held : List String) :
    (∀ actual : List String, actual ≠ [] → within actual listed → meets actual held = true) ↔
      listed.all held.contains = true := by
  constructor
  · intro forced
    apply List.all_eq_true.mpr
    intro key listedKey
    have witness := forced [key] (by simp) (by simpa [within] using listedKey)
    simpa [meets] using witness
  · intro allHeld actual present subset
    cases actual with
    | nil => contradiction
    | cons key tail =>
      have keyHeld := List.all_eq_true.mp allHeld key (subset key (by simp))
      simp only [meets, List.any_cons, keyHeld, Bool.true_or]

def gridValid (held : List String) (grid : Grid) : Prop :=
  0 < grid.gridId ∧ grid.sites ≠ [] ∧ grid.windows.Nodup ∧
  (∀ window ∈ grid.windows, window.youngerBp < window.olderBp) ∧
  grid.forced = grid.sites.all held.contains ∧
  grid.witness ∈ grid.sites ∧ grid.forced = held.contains grid.witness

instance (held : List String) (grid : Grid) : Decidable (gridValid held grid) := by
  unfold gridValid
  infer_instance

def lowerCount (grids : List Grid) : Nat :=
  (grids.map fun grid => if grid.forced then grid.windows.length else 0).sum

def exposedCount (held : List String) (choose : Support) (grids : List Grid) : Nat :=
  (grids.map fun grid => (grid.windows.filter fun window => meets (choose grid window) held).length).sum

def admissible (grids : List Grid) (choose : Support) : Prop :=
  ∀ grid ∈ grids, ∀ window ∈ grid.windows,
    choose grid window ≠ [] ∧ within (choose grid window) grid.sites

def check (request : Request) : Bool :=
  decide (request.grids ≠ [] ∧ request.held ≠ [] ∧ request.held.Nodup ∧
    (request.grids.map Grid.gridId).Nodup ∧ (request.grids.flatMap Grid.sites).Nodup ∧
    request.forcedGrids = (request.grids.filter Grid.forced).length ∧
    request.eligibleWindows = (request.grids.map fun grid => grid.windows.length).sum ∧
    request.forcedWindows = lowerCount request.grids) &&
  request.grids.all (fun grid => decide (gridValid request.held grid))

private theorem grid_lower (held : List String) (choose : Support) (grid : Grid)
    (valid : gridValid held grid)
    (contained : ∀ window ∈ grid.windows,
      choose grid window ≠ [] ∧ within (choose grid window) grid.sites) :
    (if grid.forced then grid.windows.length else 0) ≤
      (grid.windows.filter fun window => meets (choose grid window) held).length := by
  obtain ⟨_, _, _, _, classification, _, _⟩ := valid
  cases force : grid.forced with
  | false => simp
  | true =>
    have every : ∀ window ∈ grid.windows, meets (choose grid window) held = true := by
      intro window member
      obtain ⟨nonempty, inside⟩ := contained window member
      exact (forced_iff grid.sites held).mpr (classification ▸ force) _ nonempty inside
    rw [List.filter_eq_self.mpr every]
    simp

private theorem lower (held : List String) (grids : List Grid) (choose : Support)
    (valid : ∀ grid ∈ grids, gridValid held grid)
    (contained : admissible grids choose) :
    lowerCount grids ≤ exposedCount held choose grids := by
  induction grids with
  | nil => simp [lowerCount, exposedCount]
  | cons grid tail ih =>
    have headBound := grid_lower held choose grid (valid grid (by simp)) (contained grid (by simp))
    have tailBound := ih
      (fun row member => valid row (by simp [member]))
      (fun row member => contained row (by simp [member]))
    simpa [lowerCount, exposedCount] using Nat.add_le_add headBound tailBound

private def singleton (grid : Grid) (_window : Window) : List String := [grid.witness]

private theorem filterNone (windows : List Window) :
    windows.filter (fun _ => false) = [] := by
  induction windows with
  | nil => rfl
  | cons window tail ih =>
    rw [List.filter_cons_of_neg (p := fun _ => false) Bool.false_ne_true, ih]

private theorem witness_exact (held : List String) (grids : List Grid)
    (valid : ∀ grid ∈ grids, gridValid held grid) :
    exposedCount held singleton grids = lowerCount grids := by
  induction grids with
  | nil => rfl
  | cons grid tail ih =>
    obtain ⟨_, _, _, _, _, _, equality⟩ := valid grid (by simp)
    have rest := ih (fun row member => valid row (by simp [member]))
    simp only [exposedCount, lowerCount, List.map_cons, List.sum_cons] at rest ⊢
    rw [rest]
    have membership (window : Window) : meets (singleton grid window) held = grid.forced := by
      simpa only [singleton, meets, List.any_cons, List.any_nil, Bool.or_false] using equality.symm
    cases forced : grid.forced with
    | true =>
      rw [List.filter_eq_self.mpr (fun window _ => (membership window).trans forced)]
      simp only [if_true]
    | false =>
      rw [List.filter_congr (q := fun _ => false) (fun window _ => (membership window).trans forced)]
      rw [filterNone]
      simp only [Bool.false_eq_true, if_false, List.length_nil]

/-- The count is a lower bound over every admissible assignment. With no
    additional constraints on reuse, the checked singleton assignment attains
    the bound. The checker does not authenticate the supplied source roster. -/
theorem check_sound (request : Request) (accepted : check request = true) :
    (∀ choose, admissible request.grids choose →
      request.forcedWindows ≤ exposedCount request.held choose request.grids) ∧
    (∃ choose, admissible request.grids choose ∧
      exposedCount request.held choose request.grids = request.forcedWindows) := by
  simp only [check, Bool.and_eq_true, decide_eq_true_eq] at accepted
  obtain ⟨_, _, _, _, _, _, _, totals⟩ := accepted.1
  have valid : ∀ grid ∈ request.grids, gridValid request.held grid := by
    intro grid member
    exact of_decide_eq_true (List.all_eq_true.mp accepted.2 grid member)
  constructor
  · intro choose contained
    rw [totals]
    exact lower request.held request.grids choose valid contained
  · refine ⟨singleton, ?_, (witness_exact request.held request.grids valid).trans totals.symm⟩
    intro grid member window _
    obtain ⟨_, _, _, _, _, belongs, _⟩ := valid grid member
    simpa [singleton, within] using belongs

end Pollenomics.RootsiLandClimSupport
