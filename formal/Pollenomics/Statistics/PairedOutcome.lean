import Lean
namespace Pollenomics.PairedOutcome

def wins : List (Option Bool) → Nat
  | [] => 0
  | some true :: xs => 1 + wins xs
  | _ :: xs => wins xs

def missing : List (Option Bool) → Nat
  | [] => 0
  | none :: xs => 1 + missing xs
  | _ :: xs => missing xs

def completedWins : List Bool → Nat
  | [] => 0
  | true :: xs => 1 + completedWins xs
  | false :: xs => completedWins xs

inductive Compatible : List (Option Bool) → List Bool → Prop where
  | nil : Compatible [] []
  | fixed (b : Bool) {xs ys} : Compatible xs ys → Compatible (some b :: xs) (b :: ys)
  | absent (b : Bool) {xs ys} : Compatible xs ys → Compatible (none :: xs) (b :: ys)

theorem completion_bounds {xs ys} (compat : Compatible xs ys) :
    wins xs ≤ completedWins ys ∧ completedWins ys ≤ wins xs + missing xs := by
  induction compat with
  | nil => simp [wins, completedWins, missing]
  | fixed b h ih =>
    cases b <;> simp only [wins, missing, completedWins] at * <;> constructor <;> omega
  | absent b h ih =>
    cases b <;> simp only [wins, missing, completedWins] at * <;> constructor <;> omega

def lower : List (Option Bool) → List Bool
  | [] => []
  | some b :: xs => b :: lower xs
  | none :: xs => false :: lower xs

def upper : List (Option Bool) → List Bool
  | [] => []
  | some b :: xs => b :: upper xs
  | none :: xs => true :: upper xs

theorem lower_attained (xs : List (Option Bool)) :
    Compatible xs (lower xs) ∧ completedWins (lower xs) = wins xs := by
  induction xs with
  | nil => simp [lower, Compatible.nil, completedWins, wins]
  | cons x xs ih =>
    cases x with
    | none =>
      simp only [lower]
      exact ⟨Compatible.absent false ih.1, by simpa [completedWins, wins] using ih.2⟩
    | some b =>
      cases b <;> simp_all [lower, completedWins, wins, Compatible.fixed]

theorem upper_attained (xs : List (Option Bool)) :
    Compatible xs (upper xs) ∧ completedWins (upper xs) = wins xs + missing xs := by
  induction xs with
  | nil => simp [upper, Compatible.nil, completedWins, wins, missing]
  | cons x xs ih =>
    cases x with
    | none =>
      simp only [upper]
      refine ⟨Compatible.absent true ih.1, ?_⟩
      simp only [completedWins, wins, missing]
      omega
    | some b =>
      cases b <;> simp_all [upper, completedWins, wins, missing, Compatible.fixed] <;> omega


def encoded (code : Nat) : Option Bool :=
  if code = 1 then some true else if code = 0 then none else some false

def tally (codes : List Nat) (code : Nat) : Nat :=
  (codes.filter (fun item => item == code)).length


def Certificate (codes : List Nat) (claimedWins claimedLosses claimedTies claimedMissing : Nat) : Prop :=
  0 < codes.length ∧ codes.length ≤ 2048 ∧
 (∀ code ∈ codes, code ≤ 3) ∧
 claimedWins = wins (codes.map encoded) ∧
 claimedLosses = tally codes 2 ∧ claimedTies = tally codes 3 ∧
 claimedMissing = missing (codes.map encoded) ∧
 codes.length = claimedWins + claimedLosses + claimedTies + claimedMissing

instance (codes : List Nat) (w l t m : Nat) : Decidable (Certificate codes w l t m) := by
  unfold Certificate
  infer_instance

def check (codes : List Nat) (w l t m : Nat) : Bool :=
  decide (Certificate codes w l t m)

theorem check_sound (codes : List Nat) (w l t m : Nat)
    (accepted : check codes w l t m = true) :
    Certificate codes w l t m ∧
    (∀ completed, Compatible (codes.map encoded) completed →
      w ≤ completedWins completed ∧ completedWins completed ≤ w+m) ∧
    (∃ completed, Compatible (codes.map encoded) completed ∧ completedWins completed = w) ∧
    (∃ completed, Compatible (codes.map encoded) completed ∧ completedWins completed = w+m) := by
  have cert : Certificate codes w l t m := of_decide_eq_true accepted
  refine ⟨cert, ?_, ?_, ?_⟩
  · intro completed h
    have bound := completion_bounds h
    rw [cert.2.2.2.1, cert.2.2.2.2.2.2.1]
    exact bound
  · refine ⟨lower (codes.map encoded), ?_⟩
    rw [cert.2.2.2.1]
    exact lower_attained _
  · refine ⟨upper (codes.map encoded), ?_⟩
    rw [cert.2.2.2.1, cert.2.2.2.2.2.2.1]
    exact upper_attained _

end Pollenomics.PairedOutcome
