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


theorem rational_bounds_conflict (low high lowDen highDen p q : Int)
    (positiveLow : 0 < lowDen) (positiveHigh : 0 < highDen) (positiveQ : 0 < q)
    (lowerBound : low * q ≤ p * lowDen)
    (upperBound : p * highDen ≤ high * q)
    (conflict : high * lowDen < low * highDen) : False := by
  have h1 := Int.mul_le_mul_of_nonneg_right lowerBound (Int.le_of_lt positiveHigh)
  have h2 := Int.mul_le_mul_of_nonneg_right upperBound (Int.le_of_lt positiveLow)
  have h3 := Int.mul_lt_mul_of_pos_right conflict positiveQ
  have a : low * highDen * q ≤ p * lowDen * highDen := by
    simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using h1
  have b : p * lowDen * highDen ≤ high * lowDen * q := by
    simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using h2
  have c : high * lowDen * q < low * highDen * q := by
    simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using h3
  exact Int.not_lt_of_ge (Int.le_trans a b) c
theorem scaled_pair (lo hi di dj p q scale oi oj c : Int)
    (posQ : 0 < q) (posScale : 0 < scale)
    (left : lo * scale ≤ c + oj)
    (right : c + oi ≤ hi * scale)
    (offsetI : oi * q = di * p * scale)
    (offsetJ : oj * q = dj * p * scale) :
    lo * q + di * p ≤ hi * q + dj * p := by
  have bounds : lo * scale + oi ≤ hi * scale + oj := by omega
  have multiplied := Int.mul_le_mul_of_nonneg_right bounds (Int.le_of_lt posQ)
  rw [Int.add_mul, Int.add_mul, offsetI, offsetJ] at multiplied
  have scaled : (lo*q + di*p)*scale ≤ (hi*q + dj*p)*scale := by
    simp only [Int.add_mul]
    simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using multiplied
  exact Int.le_of_mul_le_mul_right scaled posScale

theorem pair_to_difference (a b c d : Int) (h : a+b ≤ c+d) : a-c ≤ d-b := by
  simp only [Int.sub_eq_add_neg]
  omega
theorem pair_to_upper (a b c d : Int) (h : a+b ≤ c+d) : b-d ≤ c-a := by
  simp only [Int.sub_eq_add_neg]
  omega

theorem general_pair_lower (lo hi di dj p q scale oi oj c : Int)
    (posQ : 0 < q) (posScale : 0 < scale)
    (left : lo * scale ≤ c + oj) (right : c + oi ≤ hi * scale)
    (offsetI : oi * q = di * p * scale) (offsetJ : oj * q = dj * p * scale) :
    (lo-hi)*q ≤ p*(dj-di) := by
  have pair := scaled_pair lo hi di dj p q scale oi oj c posQ posScale left right offsetI offsetJ
  have diff := pair_to_difference (lo*q) (di*p) (hi*q) (dj*p) pair
  simpa only [Int.sub_mul, Int.mul_sub, Int.mul_comm] using diff

theorem general_pair_upper (lo hi di dj p q scale oi oj c : Int)
    (posQ : 0 < q) (posScale : 0 < scale)
    (left : lo * scale ≤ c + oi) (right : c + oj ≤ hi * scale)
    (offsetI : oi * q = di * p * scale) (offsetJ : oj * q = dj * p * scale) :
    p*(dj-di) ≤ (hi-lo)*q := by
  have pair := scaled_pair lo hi dj di p q scale oj oi c posQ posScale left right offsetJ offsetI
  have diff := pair_to_upper (lo*q) (dj*p) (hi*q) (di*p) pair
  simpa only [Int.sub_mul, Int.mul_sub, Int.mul_comm] using diff

/-- Two exact slope bounds with strictly empty intersection reject every rational slope and intercept. -/
theorem depthAffine_incompatible_pairs
    (loJ hiI di dj loK hiL dk dl p q scale c oi oj ok ol : Int)
    (posQ : 0 < q) (posScale : 0 < scale) (depth1 : di < dj) (depth2 : dk < dl)
    (lowerAtJ : loJ * scale ≤ c + oj) (upperAtI : c + oi ≤ hiI * scale)
    (lowerAtK : loK * scale ≤ c + ok) (upperAtL : c + ol ≤ hiL * scale)
    (offI : oi*q = di*p*scale) (offJ : oj*q = dj*p*scale)
    (offK : ok*q = dk*p*scale) (offL : ol*q = dl*p*scale)
    (conflict : (hiL-loK)*(dj-di) < (loJ-hiI)*(dl-dk)) : False := by
  have low := general_pair_lower loJ hiI di dj p q scale oi oj c posQ posScale lowerAtJ upperAtI offI offJ
  have high := general_pair_upper loK hiL dk dl p q scale ok ol c posQ posScale lowerAtK upperAtL offK offL
  have posD1 : 0 < dj-di := by simp only [Int.sub_eq_add_neg]; omega
  have posD2 : 0 < dl-dk := by simp only [Int.sub_eq_add_neg]; omega
  exact rational_bounds_conflict (loJ-hiI) (hiL-loK) (dj-di) (dl-dk) p q posD1 posD2 posQ low high conflict



/-- Exact scaled depth alongside the original rational depth and age band. -/
structure DepthConflictBand where
  lower : Int
  upper : Int
  depth : Int
  depthNum : Int
  depthDen : Nat
  deriving DecidableEq, Repr, Lean.FromJson

def depthConflictBand (bands : List DepthConflictBand) (i : Nat) : DepthConflictBand :=
  (bands[i]?).getD ⟨0, 0, 0, 0, 1⟩

/-- Four indexed source bands whose slope bounds have a strict empty intersection. -/
def DepthConflictCertificate (bands : List DepthConflictBand) (depthScale : Nat)
    (i j k l : Nat) : Prop :=
  0 < depthScale ∧ i < j ∧ k < l ∧ j < bands.length ∧ l < bands.length ∧
  (∀ n ∈ List.range bands.length,
    let band := depthConflictBand bands n
    0 < band.depthDen ∧ band.lower ≤ band.upper ∧
      band.depth * Int.ofNat band.depthDen = band.depthNum * Int.ofNat depthScale) ∧
  (∀ n ∈ List.range (bands.length - 1),
    (depthConflictBand bands n).depth < (depthConflictBand bands (n+1)).depth) ∧
  (depthConflictBand bands i).depth < (depthConflictBand bands j).depth ∧
  (depthConflictBand bands k).depth < (depthConflictBand bands l).depth ∧
  ((depthConflictBand bands l).upper - (depthConflictBand bands k).lower) *
    ((depthConflictBand bands j).depth - (depthConflictBand bands i).depth) <
  ((depthConflictBand bands j).lower - (depthConflictBand bands i).upper) *
    ((depthConflictBand bands l).depth - (depthConflictBand bands k).depth)

instance (bands : List DepthConflictBand) (depthScale i j k l : Nat) :
    Decidable (DepthConflictCertificate bands depthScale i j k l) := by
  unfold DepthConflictCertificate
  infer_instance

def depthConflictCheck (bands : List DepthConflictBand) (depthScale i j k l : Nat) : Bool :=
  decide (DepthConflictCertificate bands depthScale i j k l)

/-- A checked conflict excludes every scaled rational slope and intercept fitting these bands. -/
theorem depthConflictCheck_sound (bands : List DepthConflictBand) (depthScale i j k l : Nat)
    (accepted : depthConflictCheck bands depthScale i j k l = true)
    (p q scale c oi oj ok ol : Int) (posQ : 0 < q) (posScale : 0 < scale)
    (lowerAtJ : (depthConflictBand bands j).lower * scale ≤ c + oj)
    (upperAtI : c + oi ≤ (depthConflictBand bands i).upper * scale)
    (lowerAtK : (depthConflictBand bands k).lower * scale ≤ c + ok)
    (upperAtL : c + ol ≤ (depthConflictBand bands l).upper * scale)
    (offI : oi*q = (depthConflictBand bands i).depth*p*scale)
    (offJ : oj*q = (depthConflictBand bands j).depth*p*scale)
    (offK : ok*q = (depthConflictBand bands k).depth*p*scale)
    (offL : ol*q = (depthConflictBand bands l).depth*p*scale) : False := by
  have cert : DepthConflictCertificate bands depthScale i j k l := of_decide_eq_true accepted
  rcases cert with ⟨_, _, _, _, _, _, _, depth1, depth2, conflict⟩
  exact depthAffine_incompatible_pairs _ _ _ _ _ _ _ _ p q scale c oi oj ok ol
    posQ posScale depth1 depth2 lowerAtJ upperAtI lowerAtK upperAtL offI offJ offK offL conflict


theorem cross_inequality (a b c d : Int) : a - b ≤ c - d ↔ a+d ≤ c+b := by
  constructor <;> intro h <;> simp only [Int.sub_eq_add_neg] at * <;> omega

theorem cross_product_inequality (lo hi di dj p q : Int) :
    p*(dj-di) ≤ (hi-lo)*q ↔ lo*q + dj*p ≤ hi*q + di*p := by
  rw [Int.mul_sub, Int.sub_mul, Int.mul_comm p dj, Int.mul_comm p di]
  constructor <;> intro h <;> simp only [Int.sub_eq_add_neg] at * <;> omega

theorem affine_upper_pair_iff (lo hi di dj p q scale oi oj : Int)
    (posQ : 0 < q) (posScale : 0 < scale)
    (offI : oi*q = di*p*scale) (offJ : oj*q = dj*p*scale) :
    lo*scale - oi ≤ hi*scale - oj ↔ p*(dj-di) ≤ (hi-lo)*q := by
  rw [cross_inequality]
  constructor
  · intro cross
    have multiplied := Int.mul_le_mul_of_nonneg_right cross (Int.le_of_lt posQ)
    rw [Int.add_mul, Int.add_mul, offI, offJ] at multiplied
    have scaled : (lo*q + dj*p)*scale ≤ (hi*q + di*p)*scale := by
      simp only [Int.add_mul]
      simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using multiplied
    have target := Int.le_of_mul_le_mul_right scaled posScale
    exact (cross_product_inequality lo hi di dj p q).mpr target
  · intro bound
    have cross := (cross_product_inequality lo hi di dj p q).mp bound
    have scaled := Int.mul_le_mul_of_nonneg_right cross (Int.le_of_lt posScale)
    have multiplied : (lo*scale + oj)*q ≤ (hi*scale + oi)*q := by
      rw [Int.add_mul, Int.add_mul, offI, offJ]
      simp only [Int.add_mul] at scaled
      simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using scaled
    exact Int.le_of_mul_le_mul_right multiplied posQ


theorem reversed_slope_bound (lo hi di dj p q : Int) :
    p*(di-dj) ≤ (hi-lo)*q ↔ (lo-hi)*q ≤ p*(dj-di) := by
  rw [Int.mul_sub, Int.sub_mul, Int.sub_mul, Int.mul_sub]
  constructor <;> intro h <;> simp only [Int.sub_eq_add_neg] at * <;> omega

/-- Exact pairwise bounds on a common rational slope for depth-ordered bands. -/
def DepthSlopeBounds (lower upper depth : Nat → Int) (p q : Int) (limit : Nat) : Prop :=
  ∀ i j, i < j → j < limit →
    (lower j - upper i) * q ≤ p * (depth j - depth i) ∧
    p * (depth j - depth i) ≤ (upper j - lower i) * q

/-- For any fixed rational slope, pair bounds are equivalent to a shared intercept.
The offsets use a common positive scale and exactly represent that slope at each depth. -/
theorem depthSlope_feasible_iff_bounds (lower upper depth offsets : Nat → Int)
    (p q scale : Int) (limit : Nat) (posQ : 0 < q) (posScale : 0 < scale)
    (wellFormed : ∀ i, i < limit → lower i ≤ upper i)
    (offsetExact : ∀ i, i < limit → offsets i * q = depth i * p * scale) :
    DepthAffineFeasible (fun i => lower i * scale) (fun i => upper i * scale) offsets limit ↔
      DepthSlopeBounds lower upper depth p q limit := by
  rw [depthAffine_feasible_iff_pairs]
  constructor
  · intro pairs i j hij hj
    have hi : i < limit := by omega
    have upperPair := pairs i j hi hj
    have lowerPair := pairs j i hj hi
    constructor
    · have inverse := (affine_upper_pair_iff (lower j) (upper i) (depth j) (depth i) p q scale
          (offsets j) (offsets i) posQ posScale (offsetExact j hj) (offsetExact i hi)).mp lowerPair
      exact (reversed_slope_bound (lower j) (upper i) (depth i) (depth j) p q).mp inverse
    · exact (affine_upper_pair_iff (lower i) (upper j) (depth i) (depth j) p q scale
          (offsets i) (offsets j) posQ posScale (offsetExact i hi) (offsetExact j hj)).mp upperPair
  · intro bounds i j hi hj
    by_cases less : i < j
    · have upperBound := (bounds i j less hj).2
      exact (affine_upper_pair_iff (lower i) (upper j) (depth i) (depth j) p q scale
        (offsets i) (offsets j) posQ posScale (offsetExact i hi) (offsetExact j hj)).mpr upperBound
    · by_cases greater : j < i
      · have lowerBound := (bounds j i greater hi).1
        have inverse := (reversed_slope_bound (lower i) (upper j) (depth j) (depth i) p q).mpr lowerBound
        exact (affine_upper_pair_iff (lower i) (upper j) (depth i) (depth j) p q scale
          (offsets i) (offsets j) posQ posScale (offsetExact i hi) (offsetExact j hj)).mpr inverse
      · have equal : i = j := by omega
        subst j
        exact Int.sub_le_sub_right (Int.mul_le_mul_of_nonneg_right (wellFormed i hi) (Int.le_of_lt posScale)) (offsets i)


end Pollenomics
