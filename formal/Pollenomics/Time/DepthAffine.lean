import Pollenomics.Time.DepthGap
namespace Pollenomics

/-- A common intercept fitting every represented scaled band. -/
def DepthAffineFeasible (lower upper offset : Nat → Int) (limit : Nat) : Prop :=
  ∃ intercept : Int, ∀ i, i < limit → lower i ≤ intercept + offset i ∧ intercept + offset i ≤ upper i

/-- Every adjusted lower bound is at most every adjusted upper bound. -/
def DepthAffinePairs (lower upper offset : Nat → Int) (limit : Nat) : Prop :=
  ∀ i j, i < limit → j < limit → lower i - offset i ≤ upper j - offset j

/-- A finite family admits an intercept exactly when all cross-bounds hold. -/
theorem depthAffine_feasible_iff_pairs (lower upper offset : Nat → Int) (limit : Nat) :
    DepthAffineFeasible lower upper offset limit ↔ DepthAffinePairs lower upper offset limit := by
  constructor
  · intro ⟨c, bounds⟩ i j hi hj
    have a := (bounds i hi).1
    have b := (bounds j hj).2
    exact Int.le_trans (Int.sub_right_le_of_le_add a) (Int.le_sub_right_of_add_le b)
  · intro pairs
    by_cases empty : limit = 0
    · subst limit
      refine ⟨0, ?_⟩
      intro i hi
      omega
    · let adjusted := fun i => lower i - offset i
      let last := limit - 1
      let c := depthGapGreedy adjusted 0 last
      refine ⟨c, ?_⟩
      intro i hi
      have hiLast : i ≤ last := by dsimp [last]; omega
      have hlast : last < limit := by dsimp [last]; omega
      have next : ∀ k, k+1 < limit → depthGapGreedy adjusted 0 k + 0 ≤ depthGapGreedy adjusted 0 (k+1) := by
        intro k _
        exact depthGapGreedy_next adjusted 0 k
      have chain := depthGap_chain (depthGapGreedy adjusted 0) 0 limit next i (last-i) (by omega)
      have index : i+(last-i)=last := by omega
      rw [index] at chain
      simp at chain
      have ilower := depthGapGreedy_lower adjusted 0 i
      have cleft : lower i - offset i ≤ c := by
        change adjusted i ≤ depthGapGreedy adjusted 0 last
        omega
      obtain ⟨k, hk, heq⟩ := depthGapGreedy_witness adjusted 0 last
      have hkLimit : k < limit := by omega
      have cbound := pairs k i hkLimit hi
      have cright : c ≤ upper i - offset i := by
        dsimp [c]
        rw [heq]
        simp [adjusted]
        exact cbound
      exact ⟨Int.le_add_of_sub_right_le cleft, Int.add_le_of_le_sub_right cright⟩


/-- A band and source depth as an exact rational. -/
structure DepthAffineBand where
  lower : Int
  upper : Int
  depthNum : Int
  depthDen : Nat
  deriving DecidableEq, Repr, Lean.FromJson

def affineLower (bands : List DepthAffineBand) (scale : Nat) (i : Nat) : Int :=
  ((bands[i]?).getD ⟨0, 0, 0, 1⟩).lower * Int.ofNat scale

def affineUpper (bands : List DepthAffineBand) (scale : Nat) (i : Nat) : Int :=
  ((bands[i]?).getD ⟨0, 0, 0, 1⟩).upper * Int.ofNat scale

def affineOffset (offsets : List Int) (i : Nat) : Int := (offsets[i]?).getD 0

/-- Exact scaled slope/depth products and an intercept fitting each band. -/
def DepthAffineCertificate (bands : List DepthAffineBand) (offsets : List Int)
    (scale : Nat) (slopeNum : Int) (slopeDen : Nat) (intercept : Int) : Prop :=
  2 ≤ bands.length ∧ 0 < scale ∧ 0 < slopeDen ∧ 0 ≤ slopeNum ∧
  offsets.length = bands.length ∧
  (∀ k ∈ List.range bands.length,
    let band := (bands[k]?).getD ⟨0, 0, 0, 1⟩
    0 < band.depthDen ∧
    affineOffset offsets k * Int.ofNat band.depthDen * Int.ofNat slopeDen =
      band.depthNum * slopeNum * Int.ofNat scale ∧
    affineLower bands scale k ≤ intercept + affineOffset offsets k ∧
    intercept + affineOffset offsets k ≤ affineUpper bands scale k) ∧
  (∀ k ∈ List.range (bands.length - 1),
    let left := (bands[k]?).getD ⟨0, 0, 0, 1⟩
    let right := (bands[k+1]?).getD ⟨0, 0, 0, 1⟩
    left.depthNum * Int.ofNat right.depthDen < right.depthNum * Int.ofNat left.depthDen)

instance (bands : List DepthAffineBand) (offsets : List Int) (scale : Nat)
    (slopeNum : Int) (slopeDen : Nat) (intercept : Int) :
    Decidable (DepthAffineCertificate bands offsets scale slopeNum slopeDen intercept) := by
  unfold DepthAffineCertificate
  infer_instance

def depthAffineCheck (bands : List DepthAffineBand) (offsets : List Int)
    (scale : Nat) (slopeNum : Int) (slopeDen : Nat) (intercept : Int) : Bool :=
  decide (DepthAffineCertificate bands offsets scale slopeNum slopeDen intercept)

/-- Accepted exact scaled inputs satisfy every pairwise intercept constraint. -/
theorem depthAffineCheck_sound (bands : List DepthAffineBand) (offsets : List Int)
    (scale : Nat) (slopeNum : Int) (slopeDen : Nat) (intercept : Int)
    (accepted : depthAffineCheck bands offsets scale slopeNum slopeDen intercept = true) :
    DepthAffineCertificate bands offsets scale slopeNum slopeDen intercept ∧
    DepthAffinePairs (affineLower bands scale) (affineUpper bands scale)
      (affineOffset offsets) bands.length := by
  have cert : DepthAffineCertificate bands offsets scale slopeNum slopeDen intercept :=
    of_decide_eq_true accepted
  constructor
  · exact cert
  · rcases cert with ⟨_, _, _, _, _, bounds, _⟩
    apply (depthAffine_feasible_iff_pairs _ _ _ _).mp
    refine ⟨intercept, ?_⟩
    intro i hi
    have h := bounds i (List.mem_range.mpr hi)
    exact ⟨h.2.2.1, h.2.2.2⟩

end Pollenomics
