import Lean

namespace Pollenomics.SwedishPollenPhase

/-- Every rational point in an interval shares the certified sample bin. -/
theorem scaled_cell (age left right lo hi p q : Int)
    (qpos : 0 < q) (inside : lo*q < p ∧ p ≤ hi*q)
    (lower : left + hi ≤ age) (upper : age ≤ right + lo) :
    left*q + p ≤ age*q ∧ age*q < right*q + p := by
  have hq : 0 ≤ q := by omega
  have low := Int.mul_le_mul_of_nonneg_right lower hq
  have high := Int.mul_le_mul_of_nonneg_right upper hq
  rw [Int.add_mul] at low high
  constructor <;> omega


def inBin (age bin phase scale : Int) : Prop :=
  (5000*bin)*scale + phase ≤ age*scale ∧
    age*scale < (5000*(bin+1))*scale + phase

theorem distinct_bins (age k j phase scale : Int) (positive : 0 < scale)
    (hk : inBin age k phase scale) (hj : inBin age j phase scale) : k = j := by
  have nonneg : 0 ≤ scale := by omega
  have kj : k ≤ j := by
    by_cases h : k ≤ j
    · exact h
    · have bound : 5000*(j+1) ≤ 5000*k := by omega
      have scaled := Int.mul_le_mul_of_nonneg_right bound nonneg
      unfold inBin at hk hj
      omega
  have jk : j ≤ k := by
    by_cases h : j ≤ k
    · exact h
    · have bound : 5000*(k+1) ≤ 5000*j := by omega
      have scaled := Int.mul_le_mul_of_nonneg_right bound nonneg
      unfold inBin at hk hj
      omega
  omega


structure Cell where
  lo : Int
  hi : Int
  bins : List Int
  statuses : List String
  deriving Lean.FromJson, DecidableEq

def chain (start finish : Int) : List Cell → Prop
  | [] => start = finish
  | c :: rest => c.lo = start ∧ c.lo < c.hi ∧ chain c.hi finish rest

def contains (c : Cell) (p q : Int) : Prop := c.lo*q < p ∧ p ≤ c.hi*q

theorem chain_select (cells : List Cell) (start finish p q : Int)
    (valid : chain start finish cells) (inside : start*q < p ∧ p ≤ finish*q) :
    ∃ c ∈ cells, contains c p q := by
  induction cells generalizing start with
  | nil =>
    simp only [chain] at valid
    subst start
    exact False.elim ((Int.not_lt_of_ge inside.2) inside.1)
  | cons c rest ih =>
    simp only [chain] at valid
    by_cases h : p ≤ c.hi*q
    · refine ⟨c, by simp, ?_⟩
      unfold contains
      rw [valid.1]
      exact ⟨inside.1, h⟩
    · have lower : c.hi*q < p := Int.lt_of_not_ge h
      obtain ⟨d, hd, hp⟩ := ih c.hi valid.2.2 ⟨lower, inside.2⟩
      exact ⟨d, by simp [hd], hp⟩

theorem chain_member_lower (cells : List Cell) (start finish q : Int)
    (qpos : 0 ≤ q) (valid : chain start finish cells) :
    ∀ c ∈ cells, start*q ≤ c.lo*q := by
  induction cells generalizing start with
  | nil => simp
  | cons c rest ih =>
    simp only [chain] at valid
    intro d member
    rcases List.mem_cons.mp member with eq | tail
    · subst d
      rw [valid.1]
      exact Int.le_refl _
    · have relation : start ≤ c.hi := by omega
      have scaled := Int.mul_le_mul_of_nonneg_right relation qpos
      exact Int.le_trans scaled (ih c.hi valid.2.2 d tail)

theorem chain_unique (cells : List Cell) (start finish p q : Int)
    (qpos : 0 ≤ q) (valid : chain start finish cells) :
    ∀ a ∈ cells, ∀ b ∈ cells, contains a p q → contains b p q → a = b := by
  induction cells generalizing start with
  | nil => simp
  | cons c rest ih =>
    simp only [chain] at valid
    intro a ha b hb pa pb
    rcases List.mem_cons.mp ha with ae | atail
    · subst a
      rcases List.mem_cons.mp hb with be | btail
      · exact be.symm
      · have later := chain_member_lower rest c.hi finish q qpos valid.2.2 b btail
        unfold contains at pa pb
        omega
    · rcases List.mem_cons.mp hb with be | btail
      · subst b
        have later := chain_member_lower rest c.hi finish q qpos valid.2.2 a atail
        unfold contains at pa pb
        omega
      · exact ih c.hi valid.2.2 a atail b btail pa pb


structure Sample where
  owner : Nat
  site : Nat
  age : Int
  native : Nat
  panel : Nat
  alnus : Nat
  plantago : Nat
  deriving Lean.FromJson

structure Comparison where
  older : Int
  taxon : Nat
  threshold : Nat
  deriving Lean.FromJson, DecidableEq

def comparisons : List Comparison :=
  [1, 2].flatMap fun threshold =>
    (List.range 12).flatMap fun (older : Nat) =>
      [⟨Int.ofNat older, 0, threshold⟩, ⟨Int.ofNat older, 1, threshold⟩]

def totals (samples : List Sample) (bins : List Int) (site : Nat) (bin : Int) : Nat × Nat × Nat × Nat :=
  ((samples.zip bins).filter (fun x => x.1.site == site && x.2 == bin)).foldl
    (fun accum x => (accum.1 + x.1.native, accum.2.1 + x.1.panel,
      accum.2.2.1 + x.1.alnus, accum.2.2.2 + x.1.plantago)) (0, 0, 0, 0)

def deltaSign (oldCount oldDen newCount newDen threshold : Nat) : Int :=
  let d := (newCount : Int) * oldDen - (oldCount : Int) * newDen
  let limit := (threshold : Int) * oldDen * newDen
  if 200*d ≥ limit then 1 else if 200*d ≤ -limit then -1 else 0

def siteSigns (samples : List Sample) (bins : List Int) (site : Nat)
    (comparison : Comparison) : Option (Int × Int) :=
  let old := totals samples bins site comparison.older
  let young := totals samples bins site (comparison.older - 1)
  if old.1 = 0 ∨ old.2.1 = 0 ∨ young.1 = 0 ∨ young.2.1 = 0 then none
  else
    let a := if comparison.taxon = 0 then old.2.2.1 else old.2.2.2
    let b := if comparison.taxon = 0 then young.2.2.1 else young.2.2.2
    some (deltaSign a old.1 b young.1 comparison.threshold,
      deltaSign a old.2.1 b young.2.1 comparison.threshold)

def hasSample (samples : List Sample) (bins : List Int) (site : Nat) (bin : Int) : Bool :=
  (samples.zip bins).any (fun x => x.1.site == site && x.2 == bin)

def classify (samples : List Sample) (bins : List Int) (comparison : Comparison) : String :=
  if !(hasSample samples bins 0 comparison.older &&
      hasSample samples bins 0 (comparison.older - 1) &&
      hasSample samples bins 1 comparison.older &&
      hasSample samples bins 1 (comparison.older - 1)) then "missing"
  else
  match siteSigns samples bins 0 comparison, siteSigns samples bins 1 comparison with
  | some (a,b), some (c,d) =>
    if a = 0 ∨ c = 0 ∨ a ≠ b ∨ c ≠ d then "weak"
    else if a = 1 ∧ c = 1 then "++"
    else if a = -1 ∧ c = -1 then "--"
    else if a = 1 ∧ c = -1 then "+-"
    else if a = -1 ∧ c = 1 then "-+"
    else "weak"
  | _, _ => "zero_support"

def classifyAll (samples : List Sample) (bins : List Int) : List String :=
  comparisons.map (classify samples bins)


def chainCheck (start finish : Int) : List Cell → Bool
  | [] => decide (start = finish)
  | c :: rest => decide (c.lo = start ∧ c.lo < c.hi) && chainCheck c.hi finish rest

theorem chainCheck_sound (cells : List Cell) (start finish : Int)
    (accepted : chainCheck start finish cells = true) : chain start finish cells := by
  induction cells generalizing start with
  | nil => simpa [chainCheck, chain] using accepted
  | cons c rest ih =>
    simp only [chainCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
    exact ⟨accepted.1.1, accepted.1.2, ih c.hi accepted.2⟩

def assignmentCheck (sample : Sample) (bin : Int) (cell : Cell) : Bool :=
  decide (5000*bin + cell.hi ≤ sample.age ∧ sample.age ≤ 5000*(bin+1) + cell.lo)

def cellCheck (samples : List Sample) (cell : Cell) : Bool :=
  decide (samples.length = cell.bins.length) &&
  (samples.zip cell.bins).all (fun pair => assignmentCheck pair.1 pair.2 cell) &&
  decide (cell.statuses = classifyAll samples cell.bins)

structure Request where
  samples : List Sample
  cells : List Cell
  deriving Lean.FromJson

def sampleCheck (s : Sample) : Bool :=
  decide (0 < s.owner ∧ s.site < 2 ∧ s.panel ≤ s.native ∧
    s.alnus + s.plantago ≤ s.panel)

def check (r : Request) : Bool :=
  decide (0 < r.samples.length ∧ r.samples.length ≤ 256 ∧ r.cells.length ≤ 256 ∧
    (r.samples.map Sample.owner).Nodup) &&
  r.samples.all sampleCheck && chainCheck (-2500) 2500 r.cells &&
  r.cells.all (cellCheck r.samples)

theorem check_sound (r : Request) (accepted : check r = true) :
    0 < r.samples.length ∧ r.samples.length ≤ 256 ∧ r.cells.length ≤ 256 ∧
    (r.samples.map Sample.owner).Nodup ∧
    (∀ s ∈ r.samples, sampleCheck s = true) ∧ chain (-2500) 2500 r.cells ∧
    (∀ c ∈ r.cells, cellCheck r.samples c = true) := by
  unfold check at accepted
  simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at accepted
  exact ⟨accepted.1.1.1.1, accepted.1.1.1.2.1, accepted.1.1.1.2.2.1,
    accepted.1.1.1.2.2.2, accepted.1.1.2,
    chainCheck_sound r.cells (-2500) 2500 accepted.1.2, accepted.2⟩

theorem checked_cell (r : Request) (c : Cell) (accepted : check r = true)
    (member : c ∈ r.cells) :
    r.samples.length = c.bins.length ∧
    (∀ pair ∈ r.samples.zip c.bins, assignmentCheck pair.1 pair.2 c = true) ∧
    c.statuses = classifyAll r.samples c.bins := by
  have h := (check_sound r accepted).2.2.2.2.2.2 c member
  unfold cellCheck at h
  simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at h
  exact ⟨h.1.1, h.1.2, h.2⟩

theorem checked_assignment (r : Request) (c : Cell) (sample : Sample) (bin p q : Int)
    (accepted : check r = true) (member : c ∈ r.cells)
    (pair : (sample, bin) ∈ r.samples.zip c.bins) (qpos : 0 < q)
    (phase : contains c p q) :
    inBin sample.age bin p q ∧ ∀ other, inBin sample.age other p q → other = bin := by
  have h := (checked_cell r c accepted member).2.1 (sample,bin) pair
  unfold assignmentCheck at h
  simp only [decide_eq_true_eq] at h
  have stable := scaled_cell sample.age (5000*bin) (5000*(bin+1)) c.lo c.hi p q qpos phase h.1 h.2
  constructor
  · exact stable
  · intro other alternative
    exact distinct_bins sample.age other bin p q qpos alternative stable


theorem checked_phase (r : Request) (p q : Int) (accepted : check r = true)
    (qpos : 0 < q) (inside : (-2500)*q < p ∧ p ≤ 2500*q) :
    ∃ c ∈ r.cells, contains c p q ∧
      (∀ other ∈ r.cells, contains other p q → other = c) ∧
      c.statuses = classifyAll r.samples c.bins ∧
      (∀ pair ∈ r.samples.zip c.bins,
        inBin pair.1.age pair.2 p q ∧
          ∀ other, inBin pair.1.age other p q → other = pair.2) := by
  have report := check_sound r accepted
  have partition := report.2.2.2.2.2.1
  obtain ⟨c, member, hit⟩ := chain_select r.cells (-2500) 2500 p q partition inside
  refine ⟨c, member, hit, ?_, (checked_cell r c accepted member).2.2, ?_⟩
  · intro other inCells inPhase
    have nonneg : 0 ≤ q := by omega
    exact chain_unique r.cells (-2500) 2500 p q nonneg partition other inCells c member inPhase hit
  · intro pair hpair
    exact checked_assignment r c pair.1 pair.2 p q accepted member hpair qpos hit


theorem positive_sign_sound (a ad b bd threshold : Nat)
    (h : deltaSign a ad b bd threshold = 1) :
    (threshold : Int)*ad*bd ≤ 200*((b : Int)*ad - (a : Int)*bd) := by
  unfold deltaSign at h
  dsimp only at h
  split at h
  · assumption
  · split at h <;> simp at h

theorem negative_sign_sound (a ad b bd threshold : Nat)
    (h : deltaSign a ad b bd threshold = -1) :
    200*((b : Int)*ad - (a : Int)*bd) ≤ -((threshold : Int)*ad*bd) := by
  unfold deltaSign at h
  dsimp only at h
  split at h
  · simp at h
  · split at h
    · assumption
    · simp at h


theorem zip_covers {α β : Type} (xs : List α) (ys : List β)
    (lengths : xs.length = ys.length) : ∀ x ∈ xs, ∃ y, (x,y) ∈ xs.zip ys := by
  induction xs generalizing ys with
  | nil => simp
  | cons x rest ih =>
    cases ys with
    | nil => simp at lengths
    | cons y following =>
      simp only [List.length_cons, Nat.succ.injEq] at lengths
      intro value member
      rcases List.mem_cons.mp member with eq | tail
      · subst value
        exact ⟨y, by simp⟩
      · obtain ⟨z, hz⟩ := ih following lengths value tail
        exact ⟨z, by simp [hz]⟩

theorem checked_all_samples (r : Request) (c : Cell) (p q : Int)
    (accepted : check r = true) (member : c ∈ r.cells)
    (qpos : 0 < q) (phase : contains c p q) :
    ∀ sample ∈ r.samples, ∃ bin, (sample, bin) ∈ r.samples.zip c.bins ∧
      inBin sample.age bin p q ∧ ∀ other, inBin sample.age other p q → other = bin := by
  intro sample inSamples
  obtain ⟨bin, pair⟩ := zip_covers r.samples c.bins (checked_cell r c accepted member).1 sample inSamples
  exact ⟨bin, pair, checked_assignment r c sample bin p q accepted member pair qpos phase⟩

/-- A phase is represented by its monotone comparison with integer cut points. -/
def MonotoneCut (phase : Int → Bool) : Prop :=
  ∀ a b, a ≤ b → phase a = true → phase b = true

def containsCut (cell : Cell) (phase : Int → Bool) : Prop :=
  phase cell.lo = false ∧ phase cell.hi = true

theorem chain_select_cut (cells : List Cell) (start finish : Int) (phase : Int → Bool)
    (valid : chain start finish cells) (inside : phase start = false ∧ phase finish = true) :
    ∃ cell ∈ cells, containsCut cell phase := by
  induction cells generalizing start with
  | nil =>
    simp only [chain] at valid
    subst start
    rw [inside.1] at inside
    contradiction
  | cons c rest ih =>
    simp only [chain] at valid
    cases h : phase c.hi with
    | true =>
      refine ⟨c, by simp, ?_⟩
      unfold containsCut
      rw [valid.1]
      exact ⟨inside.1, h⟩
    | false =>
      obtain ⟨d, hd, hp⟩ := ih c.hi valid.2.2 ⟨h, inside.2⟩
      exact ⟨d, by simp [hd], hp⟩

theorem chain_member_cut_lower (cells : List Cell) (start finish : Int)
    (valid : chain start finish cells) : ∀ cell ∈ cells, start ≤ cell.lo := by
  induction cells generalizing start with
  | nil => simp
  | cons c rest ih =>
    simp only [chain] at valid
    intro d member
    rcases List.mem_cons.mp member with eq | tail
    · subst d
      rw [valid.1]
      exact Int.le_refl _
    · have h : start ≤ c.hi := by omega
      exact Int.le_trans h (ih c.hi valid.2.2 d tail)

theorem chain_unique_cut (cells : List Cell) (start finish : Int) (phase : Int → Bool)
    (monotone : MonotoneCut phase) (valid : chain start finish cells) :
    ∀ a ∈ cells, ∀ b ∈ cells, containsCut a phase → containsCut b phase → a = b := by
  induction cells generalizing start with
  | nil => simp
  | cons c rest ih =>
    simp only [chain] at valid
    intro a ha b hb pa pb
    rcases List.mem_cons.mp ha with ae | atail
    · subst a
      rcases List.mem_cons.mp hb with be | btail
      · exact be.symm
      · have later := chain_member_cut_lower rest c.hi finish valid.2.2 b btail
        have impossible := monotone c.hi b.lo later pa.2
        rw [pb.1] at impossible
        contradiction
    · rcases List.mem_cons.mp hb with be | btail
      · subst b
        have later := chain_member_cut_lower rest c.hi finish valid.2.2 a atail
        have impossible := monotone c.hi a.lo later pb.2
        rw [pa.1] at impossible
        contradiction
      · exact ih c.hi valid.2.2 a atail b btail pa pb

def cutInBin (sample : Sample) (bin : Int) (phase : Int → Bool) : Prop :=
  phase (sample.age - 5000*bin) = true ∧
    phase (sample.age - 5000*(bin+1)) = false

theorem checked_assignment_cut (r : Request) (c : Cell) (sample : Sample) (bin : Int)
    (accepted : check r = true) (member : c ∈ r.cells)
    (pair : (sample,bin) ∈ r.samples.zip c.bins) (phase : Int → Bool)
    (monotone : MonotoneCut phase) (inside : containsCut c phase) :
    cutInBin sample bin phase := by
  have h := (checked_cell r c accepted member).2.1 (sample,bin) pair
  unfold assignmentCheck at h
  simp only [decide_eq_true_eq] at h
  constructor
  · apply monotone c.hi (sample.age - 5000*bin) ?_ inside.2
    omega
  · cases ht : phase (sample.age - 5000*(bin+1)) with
    | false => rfl
    | true =>
      have le : sample.age - 5000*(bin+1) ≤ c.lo := by omega
      have conflict := monotone (sample.age - 5000*(bin+1)) c.lo le ht
      rw [inside.1] at conflict
      contradiction

theorem unique_cut_bins (sample : Sample) (phase : Int → Bool) (a b : Int)
    (monotone : MonotoneCut phase) (ha : cutInBin sample a phase)
    (hb : cutInBin sample b phase) : a = b := by
  have ab : a ≤ b := by
    apply Int.le_of_not_gt
    intro h
    have le : sample.age - 5000*a ≤ sample.age - 5000*(b+1) := by omega
    have conflict := monotone _ _ le ha.1
    rw [hb.2] at conflict
    contradiction
  have ba : b ≤ a := by
    apply Int.le_of_not_gt
    intro h
    have le : sample.age - 5000*b ≤ sample.age - 5000*(a+1) := by omega
    have conflict := monotone _ _ le hb.1
    rw [ha.2] at conflict
    contradiction
  omega

theorem checked_all_samples_cut (r : Request) (c : Cell) (phase : Int → Bool)
    (accepted : check r = true) (member : c ∈ r.cells)
    (monotone : MonotoneCut phase) (inside : containsCut c phase) :
    ∀ sample ∈ r.samples, ∃ bin, (sample, bin) ∈ r.samples.zip c.bins ∧
      cutInBin sample bin phase ∧ ∀ other, cutInBin sample other phase → other = bin := by
  intro sample inSamples
  obtain ⟨bin, pair⟩ := zip_covers r.samples c.bins (checked_cell r c accepted member).1 sample inSamples
  have inBin := checked_assignment_cut r c sample bin accepted member pair phase monotone inside
  exact ⟨bin, pair, inBin, fun other h => unique_cut_bins sample phase other bin monotone h inBin⟩

theorem checked_phase_cut (r : Request) (phase : Int → Bool)
    (accepted : check r = true) (monotone : MonotoneCut phase)
    (domain : phase (-2500) = false ∧ phase 2500 = true) :
    ∃ c ∈ r.cells, containsCut c phase ∧
      (∀ other ∈ r.cells, containsCut other phase → other = c) ∧
      c.statuses = classifyAll r.samples c.bins ∧
      (∀ sample ∈ r.samples, ∃ bin, (sample, bin) ∈ r.samples.zip c.bins ∧
        cutInBin sample bin phase ∧ ∀ other, cutInBin sample other phase → other = bin) := by
  have valid := (check_sound r accepted).2.2.2.2.2.1
  obtain ⟨c, member, inside⟩ := chain_select_cut r.cells (-2500) 2500 phase valid domain
  refine ⟨c, member, inside, ?_, (checked_cell r c accepted member).2.2, ?_⟩
  · intro other hother hinside
    exact chain_unique_cut r.cells (-2500) 2500 phase monotone valid other hother c member hinside inside
  · exact checked_all_samples_cut r c phase accepted member monotone inside

end Pollenomics.SwedishPollenPhase
