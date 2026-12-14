import Pollenomics.Time.SeadClaimCover

namespace Pollenomics.SeadClaimWithdrawal

open Pollenomics.SeadClaimCover

def survives (supporters withdrawn : List Nat) : Bool :=
  supporters.any (fun identity => !(withdrawn.contains identity))

theorem survives_of_budget (supporters withdrawn : List Nat) (budget : Nat)
    (distinct : supporters.Nodup) (more : budget < supporters.length)
    (within : withdrawn.length ≤ budget) : survives supporters withdrawn = true := by
  cases noSurvivor : survives supporters withdrawn with
  | true => rfl
  | false =>
    have covered : ∀ tick ∈ supporters, ∃ claim ∈ withdrawn, claim = tick := by
      intro tick member
      have no := (List.any_eq_false.mp noSurvivor) tick member
      have present : tick ∈ withdrawn := by simpa [survives] using no
      exact ⟨tick, present, rfl⟩
    have packed : ∀ claim ∈ withdrawn, ∀ a ∈ supporters, ∀ b ∈ supporters,
        claim = a → claim = b → a = b := by
      intros claim _ a _ b _ ha hb
      exact ha.symm.trans hb
    have lower := witness_lower_bound (fun claim tick => claim = tick)
      supporters withdrawn distinct covered packed
    omega

theorem survival_iff (supporters : List Nat) (budget : Nat) (distinct : supporters.Nodup) :
    (∀ withdrawn : List Nat, withdrawn.length ≤ budget → survives supporters withdrawn = true) ↔
      budget < supporters.length := by
  constructor
  · intro all
    by_cases larger : budget < supporters.length
    · exact larger
    · have within : supporters.length ≤ budget := by omega
      have result := all supporters within
      have impossible : survives supporters supporters = false := by
        simp [survives, List.any_eq_false]
      rw [impossible] at result
      contradiction
  · intro more withdrawn within
    exact survives_of_budget supporters withdrawn budget distinct more within

def supporterIds (roster : List (Nat × Nat × Nat)) (tick : Nat) : List Nat :=
  roster.filterMap (fun claim => if claim.2.1 ≤ tick ∧ tick ≤ claim.2.2 then some claim.1 else none)

def resilienceCheck (roster : List (Nat × Nat × Nat)) (tick budget : Nat) (robust : Bool) : Bool :=
  let ids := supporterIds roster tick
  decide ids.Nodup && decide (robust = decide (budget < ids.length))

theorem resilienceCheck_sound (roster : List (Nat × Nat × Nat)) (tick budget : Nat)
    (robust : Bool) (accepted : resilienceCheck roster tick budget robust = true) :
    (robust = true ↔ ∀ withdrawn : List Nat, withdrawn.length ≤ budget →
      survives (supporterIds roster tick) withdrawn = true) := by
  simp only [resilienceCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rw [accepted.2]
  simp only [decide_eq_true_eq]
  exact (survival_iff (supporterIds roster tick) budget accepted.1).symm

theorem resilienceCheck_vulnerable_witness (roster : List (Nat × Nat × Nat))
    (tick budget : Nat) (accepted : resilienceCheck roster tick budget false = true) :
    ∃ withdrawn : List Nat, withdrawn.length ≤ budget ∧
      survives (supporterIds roster tick) withdrawn = false := by
  simp only [resilienceCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have notMore : ¬ budget < (supporterIds roster tick).length := by
    simpa using accepted.2
  refine ⟨supporterIds roster tick, by omega, ?_⟩
  simp [survives, List.any_eq_false]

end Pollenomics.SeadClaimWithdrawal
