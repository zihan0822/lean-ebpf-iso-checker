import Std

namespace Xdp

/-- Map identifiers are shared across both programs. Keys are natural-number encodings. -/
inductive Loc where
  | packetByte (offset : Nat)
  | mapEntry (map key : Nat)
  deriving DecidableEq, Repr

inductive Mode where | read | write
  deriving DecidableEq, Repr

structure Event where
  mode : Mode
  loc : Loc
  deriving DecidableEq, Repr

inductive WordSize where | w32 | w64
  deriving DecidableEq, Repr

def WordSize.bits : WordSize → Nat
  | .w32 => 32
  | .w64 => 64

def WordSize.modulus (size : WordSize) : Nat := 2 ^ size.bits

inductive WordOp where | add | sub | mul | band | bor | xor | lsh | rsh
  deriving DecidableEq, Repr

def WordOp.apply (op : WordOp) (size : WordSize) (x y : Nat) : Nat :=
  let m := size.modulus
  match op with
  | .add => (x + y) % m
  | .sub => (x + m - y % m) % m
  | .mul => (x * y) % m
  | .band => (x &&& y) % m
  | .bor => (x ||| y) % m
  | .xor => (x ^^^ y) % m
  | .lsh => (x <<< (y % size.bits)) % m
  | .rsh => (x % m) >>> (y % size.bits)

inductive Expr where
  | lit (n : Nat)
  | reg (r : Nat)
  | add (a b : Expr)
  | narrow (size : WordSize) (a : Expr)
  | word (size : WordSize) (op : WordOp) (a b : Expr)
  deriving DecidableEq, Repr

inductive PacketArg where
  | reg (r : Nat)
  | imm (n : Int)
  deriving Repr

inductive PacketAlu where | mov | binary (op : WordOp)
  deriving DecidableEq, Repr

-- Keep the existing instruction syntax for decoded programs.
abbrev PacketAlu.add := PacketAlu.binary .add
abbrev PacketAlu.sub := PacketAlu.binary .sub
abbrev PacketAlu.mul := PacketAlu.binary .mul
abbrev PacketAlu.band := PacketAlu.binary .band
abbrev PacketAlu.bor := PacketAlu.binary .bor
abbrev PacketAlu.xor := PacketAlu.binary .xor
abbrev PacketAlu.lsh := PacketAlu.binary .lsh
abbrev PacketAlu.rsh := PacketAlu.binary .rsh

inductive PacketCmp where | eq | ne | lt | le | gt | ge
  deriving DecidableEq, Repr

def PacketCmp.test (op : PacketCmp) (x y : Nat) : Bool :=
  match op with
  | .eq => x == y
  | .ne => x != y
  | .lt => x < y
  | .le => x ≤ y
  | .gt => x > y
  | .ge => x ≥ y

inductive PacketOp where
  | jump (target : Nat)
  | branch (size : WordSize) (cmp : PacketCmp) (left : Nat) (right : PacketArg) (target : Nat)
  | alu (size : WordSize) (op : PacketAlu) (dst : Nat) (src : PacketArg)
  | load (width dst base : Nat) (disp : Int)
  | store (width base : Nat) (disp : Int) (src : Nat)
  | storeImm (width base : Nat) (disp imm : Int)
  | guardGt (left right target : Nat)
  | exit
  deriving Repr

structure PacketInstr where
  pc : Nat
  op : PacketOp
  deriving Repr

/-- A finite, structured XDP model. Stack slots are private scalar locals.
    A successful lookup binds its map-value pointer lexically in the hit branch. -/
inductive Program where
  | exit
  | unsupported
  | packetCode (code : List PacketInstr)
  | assign (dst : Nat) (src : Expr) (next : Program)
  | stackStore (slot : Nat) (src : Expr) (next : Program)
  | stackLoad (dst slot : Nat) (next : Program)
  | branchEq (a b : Expr) (yes no : Program)
  | packetLoad (dst : Nat) (offset : Expr) (width : Nat) (next : Program)
  | packetStore (offset : Expr) (width : Nat) (src : Expr) (next : Program)
  | lookup (map : Nat) (key : Expr) (hit miss : Program)
  | valueLoad (dst : Nat) (next : Program)
  | valueStore (src : Expr) (next : Program)
  | put (map : Nat) (key value : Expr) (next : Program)
  | erase (map : Nat) (key : Expr) (next : Program)
  deriving Repr

structure State where
  regs : Nat → Nat
  stack : Nat → Nat
  packet : List UInt8
  maps : Nat → Nat → Option Nat
  ptr : Option (Nat × Nat) := none

def setAt (f : Nat → α) (i : Nat) (v : α) : Nat → α :=
  fun j => if j = i then v else f j

namespace PacketCode

/-- The base expression refers to immutable scalar snapshots. Keep constant
    displacements separate so a guard at p+width matches an access at p. -/
structure Offset where
  base : Expr := .lit 0
  disp : Int := 0
  deriving DecidableEq

private def wordLit (n : Int) : Expr := .lit ((n % (2 ^ 64)).toNat)

private def signed32 (n : Int) : Int :=
  let low := n % 2^32
  if low ≥ 2^31 then low - 2^32 else low

private def signedImm32 (n : Int) : Expr := wordLit (signed32 n)

def Offset.expr (o : Offset) : Expr :=
  .word .w64 .add o.base (wordLit o.disp)

inductive Value where
  | uninit | context | frame | packetEnd
  | scalar (value : Expr)
  | packet (offset : Offset)

structure StackSlot where
  depth : Nat
  width : Nat
  value : Expr

structure Cursor where
  regs : Nat → Value := fun r => if r = 1 then .context else if r = 10 then .frame else .uninit
  slots : List StackSlot := []
  bound : Option Offset := none

/-- Each scalar-producing instruction writes a fresh snapshot at its PC.
    Scalar expressions shared by the two interpreters refer to these snapshots. -/
inductive Action where
  | skip
  | assign (dst : Nat) (value : Expr)
  | load (dst : Nat) (offset : Expr) (width : Nat) (guarded : Bool)
  | store (offset : Expr) (width : Nat) (value : Expr) (guarded : Bool)

private def Cursor.bind (c : Cursor) (r : Nat) (v : Value) : Cursor :=
  { c with regs := setAt c.regs r v }

private def Cursor.scalar (c : Cursor) (pc r : Nat) (v : Expr) : Cursor × Action :=
  (c.bind r (.scalar (.reg pc)), .assign pc v)

private def alu (c : Cursor) (pc : Nat) (size : WordSize) (op : PacketAlu)
    (dst : Nat) (src : PacketArg) : Option (Cursor × Action) := do
  guard (dst < 10)
  let arg ← match src with
    | .reg r => do
      guard (r ≤ 10)
      pure (c.regs r)
    | .imm n => pure (.scalar (if op == .mov then wordLit n else signedImm32 n))
  match op with
  | .mov =>
    match arg with
    | .uninit => none
    | .scalar e => return c.scalar pc dst (.narrow size e)
    | ptr => do
      guard (size == .w64)
      return (c.bind dst ptr, .skip)
  | .binary kind =>
    let .scalar rhs := arg | none
    match c.regs dst with
    | .scalar lhs => return c.scalar pc dst (.word size kind lhs rhs)
    | .packet o =>
      guard (size == .w64 && (kind == .add || kind == .sub))
      let off := match src with
        | .imm n =>
          let delta := signed32 n
          { o with disp := o.disp + (if kind == .add then delta else -delta) }
        | .reg _ => { base := .word .w64 kind o.expr rhs, disp := 0 : Offset }
      return (c.bind dst (.packet off), .skip)
    | _ => none

private inductive MemoryAccess where
  | load (dst : Nat)
  | store (value : Expr)

private def memory (c : Cursor) (pc width base : Nat) (disp : Int) (access : MemoryAccess) :
    Option (Cursor × Action) := do
  guard (base ≤ 10 && [1,2,4,8].contains width)
  if let .load dst := access then
    guard (dst < 10)
  match c.regs base with
  | .context =>
    let .load dst := access | none
    guard (width == 4 && (disp == 0 || disp == 4))
    return (c.bind dst (if disp == 0 then .packet {} else .packetEnd), .skip)
  | .frame =>
    let slot := (-disp).toNat
    guard ((width == 4 || width == 8) && width ≤ slot && slot ≤ 512 && slot % width == 0)
    let size := if width == 4 then WordSize.w32 else .w64
    match access with
    | .load dst =>
      let some stored := c.slots.find? (fun x => x.depth == slot) | none
      guard (width ≤ stored.width)
      return c.scalar pc dst (.narrow size stored.value)
    | .store e =>
      let others := c.slots.filter (fun x => x.depth != slot)
      guard (others.all fun x => x.depth ≤ slot - width || slot ≤ x.depth - x.width)
      return ({ c with slots := ⟨slot, width, .narrow size e⟩ :: others }, .skip)
  | .packet o =>
    let off := { o with disp := o.disp + disp }
    let ok := c.bound == some { off with disp := off.disp + width }
    let next := { c with bound := none }
    match access with
    | .load dst => return (next.bind dst (.scalar (.reg pc)), .load pc off.expr width ok)
    | .store e => return (next, .store off.expr width e ok)
  | _ => none

inductive Condition where
  | scalar (op : PacketCmp) (x y : Expr)
  | inBounds (limit : Expr)

private inductive Successor where
  | exit
  | next (cursor : Cursor) (act : Action)
  | jump (target : Nat)
  | branch (cond : Condition) (yes no : Cursor) (target : Nat) (jumpOnTrue : Bool)

private def branch (c : Cursor) (size : WordSize) (cmp : PacketCmp) (left : Nat)
    (right : PacketArg) (target : Nat) : Option Successor := do
  let rhs := match right with
    | .reg r => c.regs r
    | .imm n => .scalar (signedImm32 n)
  match c.regs left, rhs with
  | .scalar x, .scalar y =>
    return .branch (.scalar cmp (.narrow size x) (.narrow size y)) c c target true
  | lhs, rhs =>
    guard (size == .w64)
    let (off, jumpOnTrue) ← match lhs, rhs, cmp with
      | .packet o, .packetEnd, .le | .packetEnd, .packet o, .ge => some (o, true)
      | .packet o, .packetEnd, .gt | .packetEnd, .packet o, .lt => some (o, false)
      | _, _, _ => none
    return .branch (.inBounds off.expr) { c with bound := some off } c target jumpOnTrue

private def step (c : Cursor) (i : PacketInstr) : Option Successor :=
  match i.op with
  | .alu size op dst src => (alu c i.pc size op dst src).map (fun (n,a) => .next n a)
  | .load w dst base d => (memory c i.pc w base d (.load dst)).map (fun (n,a) => .next n a)
  | .store w base d src => do
    guard (src ≤ 10)
    let .scalar e := c.regs src | none
    (memory c i.pc w base d (.store e)).map (fun (n,a) => .next n a)
  | .storeImm w base d imm =>
    (memory c i.pc w base d (.store (signedImm32 imm))).map (fun (n,a) => .next n a)
  | .guardGt l r t => branch c .w64 .gt l (.reg r) t
  | .branch size cmp l r t => branch c size cmp l r t
  | .jump t => some (.jump t)
  | .exit => some .exit

private def valid (code : List PacketInstr) : Bool :=
  let pcs := code.map (·.pc)
  let targetOK := fun pc t => pc < t && pcs.contains t
  (pcs.zip (pcs.drop 1)).all (fun (a,b) => a < b) && code.all (fun i =>
    match i.op with
    | .branch _ _ _ _ t | .guardGt _ _ t | .jump t => targetOK i.pc t
    | _ => true) && (match code.getLast? with
      | some ⟨_, .exit⟩ => true
      | _ => false)

/-- A strictly forward path executes at most code.length instructions. A branch
    evaluates its successors with separate cursors, including across shared tails. -/
private def run (apply : Action → (σ → α) → σ → α)
    (choose : Condition → (σ → α) → (σ → α) → σ → α) (finish : Bool → σ → α) :
    Nat → Cursor → List PacketInstr → σ → α
  | 0, _, _ | _+1, _, [] => finish false
  | fuel+1, c, i :: rest =>
    let go := fun next ops s => run apply choose finish fuel next ops s
    let dest := fun t => rest.dropWhile (fun j => j.pc < t)
    match step c i with
    | none => finish false
    | some .exit => finish true
    | some (.next n act) => apply act (go n rest)
    | some (.jump t) => go c (dest t)
    | some (.branch cond yes no t take) =>
      choose cond (go yes (if take then dest t else rest)) (go no (if take then rest else dest t))

end PacketCode

def eval (s : State) : Expr → Nat
  | .lit n => n
  | .reg r => s.regs r
  | .add a b => eval s a + eval s b
  | .narrow size x => eval s x % size.modulus
  | .word size op x y => op.apply size (eval s x) (eval s y)

def bytes (m : Mode) (off width : Nat) : List Event :=
  (List.range width).map fun i => ⟨m, .packetByte (off + i)⟩

def entry (m : Mode) (id key : Nat) : Event := ⟨m, .mapEntry id key⟩

def changeMap (s : State) (id key : Nat) (v : Option Nat) : State :=
  { s with maps := setAt s.maps id (setAt (s.maps id) key v) }

private def loadBytes (packet : List UInt8) (o w : Nat) : Nat :=
  (List.range w).foldr (fun i acc => (packet[o+i]!).toNat + 256 * acc) 0

private def storeBytes (packet : List UInt8) (o w v : Nat) : List UInt8 :=
  packet.zipIdx.map fun (b,i) =>
    if o ≤ i ∧ i < o + w then UInt8.ofNat (v / 256^(i-o)) else b

private def traceAction (op : PacketCode.Action) (k : State → List Event) (s : State) : List Event :=
  match op with
  | .skip => k s
  | .assign r e => k { s with regs := setAt s.regs r (eval s e) }
  | .load r e w _ =>
    let o := eval s e
    if o + w ≤ s.packet.length then
      bytes .read o w ++ k { s with regs := setAt s.regs r (loadBytes s.packet o w) }
    else []
  | .store e w v _ =>
    let o := eval s e
    if o + w ≤ s.packet.length then
      bytes .write o w ++ k { s with packet := storeBytes s.packet o w (eval s v) }
    else []

private def evalCond (s : State) : PacketCode.Condition → Bool
  | .scalar op x y => op.test (eval s x) (eval s y)
  | .inBounds lim => eval s lim ≤ s.packet.length

private def traceBranch (cond : PacketCode.Condition) (yes no : State → List Event) (s : State) :=
  if evalCond s cond then yes s else no s

private def runTrace := PacketCode.run traceAction traceBranch (fun _ _ => [])

private def packetTrace (s : State) (code : List PacketInstr) : List Event :=
  if PacketCode.valid code then runTrace code.length {} code s else []

/-- Little-endian scalar packet accesses. A failed bounds check ends execution.
    The trace contains precisely the modeled accesses up to termination or failure. -/
def trace (s : State) : Program → List Event
  | .packetCode code => packetTrace s code
  | .exit | .unsupported => []
  | .assign r e k => trace { s with regs := setAt s.regs r (eval s e) } k
  | .stackStore i e k => trace { s with stack := setAt s.stack i (eval s e) } k
  | .stackLoad r i k => trace { s with regs := setAt s.regs r (s.stack i) } k
  | .branchEq a b t f => if eval s a = eval s b then trace s t else trace s f
  | .packetLoad r e w k =>
    let o := eval s e
    if o + w ≤ s.packet.length then
      let v := loadBytes s.packet o w
      bytes .read o w ++ trace { s with regs := setAt s.regs r v } k
    else []
  | .packetStore e w src k =>
    let o := eval s e
    if o + w ≤ s.packet.length then
      let updated := storeBytes s.packet o w (eval s src)
      bytes .write o w ++ trace { s with packet := updated } k
    else []
  | .lookup id e hit miss =>
    let key := eval s e
    entry .read id key :: (if (s.maps id key).isSome then
      trace { s with ptr := some (id,key) } hit else trace s miss)
  | .valueLoad r k =>
    match s.ptr with
    | none => []
    | some (id,key) =>
      entry .read id key :: (match s.maps id key with
        | none => []
        | some v => trace { s with regs := setAt s.regs r v } k)
  | .valueStore e k =>
    match s.ptr with
    | none => []
    | some (id,key) =>
      entry .read id key :: (if (s.maps id key).isSome then
        entry .write id key :: trace (changeMap s id key (some (eval s e))) k else [])
  | .put id e v k =>
    let key := eval s e
    entry .write id key :: trace (changeMap s id key (some (eval s v))) k
  | .erase id e k =>
    let key := eval s e
    entry .read id key :: (if (s.maps id key).isSome then
      entry .write id key :: trace (changeMap s id key none) k else [])

def accesses (p : Program) (m : Mode) (l : Loc) : Prop :=
  ∃ s : State, s.ptr = none ∧ ⟨m,l⟩ ∈ trace s p

abbrev reads (p : Program) := accesses p .read
abbrev writes (p : Program) := accesses p .write

def Disjoint (a b : Loc → Prop) := ∀ l, a l → b l → False

def Isolated (p q : Program) : Prop :=
  Disjoint (writes p) (reads q) ∧ Disjoint (reads p) (writes q) ∧
  Disjoint (writes p) (writes q)

/-- A missing scalar stands for every possible value, e.g. an input register. -/
abbrev Scalar := Option Nat
def Matches (a : Scalar) (n : Nat) := ∀ v, a = some v → n = v

structure Env where
  regs : Nat → Scalar := fun _ => none
  stack : Nat → Scalar := fun _ => none
  ptr : Option (Nat × Scalar) := none

def symEval (a : Env) : Expr → Scalar
  | .lit n => some n
  | .reg r => a.regs r
  | .add x y => Nat.add <$> symEval a x <*> symEval a y
  | .narrow size x => (· % size.modulus) <$> symEval a x
  | .word size op x y => op.apply size <$> symEval a x <*> symEval a y

structure Models (a : Env) (s : State) : Prop where
  regs : ∀ i, Matches (a.regs i) (s.regs i)
  stack : ∀ i, Matches (a.stack i) (s.stack i)
  ptr : match a.ptr, s.ptr with
    | none, none => True
    | some (id,k), some (j,n) => id = j ∧ Matches k n
    | _, _ => False

private theorem eval_ok (h : Models a s) (e : Expr) : Matches (symEval a e) (eval s e) := by
  induction e with
  | lit => simp [symEval, eval, Matches]
  | reg r => exact h.regs r
  | narrow size x hx =>
    cases ex : symEval a x <;> simp_all [symEval, eval, Matches]
  | word size op x y hx hy =>
    cases ex : symEval a x <;> cases ey : symEval a y <;>
      simp_all [symEval, eval, Matches, Seq.seq]
  | add x y hx hy =>
    cases ex : symEval a x <;> cases ey : symEval a y <;>
      simp_all [symEval, eval, Matches, Seq.seq]

/-- A wildcard is confined to one address space (and to one map). -/
inductive Region where
  | packet (offset : Scalar)
  | map (id : Nat) (key : Scalar)
  deriving DecidableEq, Repr

def Region.contains : Region → Loc → Prop
  | .packet o, .packetByte n => Matches o n
  | .map i k, .mapEntry j n => i = j ∧ Matches k n
  | _, _ => False

abbrev Summary := List (Mode × Region)

def Covers (xs : Summary) (e : Event) :=
  ∃ r, (e.mode,r) ∈ xs ∧ r.contains e.loc

def packetRegions (m : Mode) (off : Scalar) (w : Nat) : Summary :=
  (List.range w).map fun i => (m, .packet ((· + i) <$> off))

private def summarizeAction (op : PacketCode.Action) (k : Env → Option Summary) (a : Env) :
    Option Summary :=
  match op with
  | .skip => k a
  | .assign r e => k { a with regs := setAt a.regs r (symEval a e) }
  | .load r e w ok =>
    if ok then (packetRegions .read (symEval a e) w ++ ·) <$>
      k { a with regs := setAt a.regs r none } else none
  | .store e w _ ok =>
    if ok then (packetRegions .write (symEval a e) w ++ ·) <$> k a else none

private def symCond (a : Env) : PacketCode.Condition → Option Bool
  | .scalar op x y => op.test <$> symEval a x <*> symEval a y
  | .inBounds _ => none

private def summarizeBranch (cond : PacketCode.Condition) (yes no : Env → Option Summary) (a : Env) :=
  match symCond a cond with
  | some true => yes a
  | some false => no a
  | none => List.append <$> yes a <*> no a

private def runSummary := PacketCode.run summarizeAction summarizeBranch
  (fun ok _ => if ok then some [] else none)

private def packetSummary (a : Env) (code : List PacketInstr) : Option Summary :=
  if PacketCode.valid code then runSummary code.length {} code a else none

/-- Symbolically execute both feasible successors. Unknown instructions yield
    no summary. Map presence and externally loaded scalar values are unconstrained. -/
def summarize (a : Env) : Program → Option Summary
  | .exit => some []
  | .unsupported => none
  | .packetCode code => packetSummary a code
  | .assign r e k => summarize { a with regs := setAt a.regs r (symEval a e) } k
  | .stackStore i e k => summarize { a with stack := setAt a.stack i (symEval a e) } k
  | .stackLoad r i k => summarize { a with regs := setAt a.regs r (a.stack i) } k
  | .branchEq x y t f =>
    match symEval a x, symEval a y with
    | some v, some w => if v = w then summarize a t else summarize a f
    | _, _ => List.append <$> summarize a t <*> summarize a f
  | .packetLoad r e w k =>
    (packetRegions .read (symEval a e) w ++ ·) <$>
      summarize { a with regs := setAt a.regs r none } k
  | .packetStore e w _ k =>
    (packetRegions .write (symEval a e) w ++ ·) <$> summarize a k
  | .lookup id e hit miss =>
    let key := symEval a e
    (fun t f => (.read, Region.map id key) :: (t ++ f)) <$>
      summarize { a with ptr := some (id,key) } hit <*> summarize a miss
  | .valueLoad r k =>
    match a.ptr with
    | none => some []
    | some (id,key) => (((.read, .map id key) :: ·) <$>
        summarize { a with regs := setAt a.regs r none } k)
  | .valueStore _ k =>
    match a.ptr with
    | none => some []
    | some (id,key) => ([(.read, .map id key), (.write, .map id key)] ++ ·) <$> summarize a k
  | .put id e _ k => (((.write, .map id (symEval a e)) :: ·) <$> summarize a k)
  | .erase id e k =>
    let r := Region.map id (symEval a e)
    ([(.read,r), (.write,r)] ++ ·) <$> summarize a k

private theorem set_ok {f : Nat → Scalar} {g : Nat → Nat}
    (h : ∀ i, Matches (f i) (g i)) (hv : Matches v n) :
    ∀ i, Matches (setAt f j v i) (setAt g j n i) := by
  intro i
  by_cases e : i = j <;> simp [setAt, e, hv, h]

private theorem reg_ok (h : Models a s) (hv : Matches v n) :
    Models {a with regs := setAt a.regs j v} {s with regs := setAt s.regs j n} :=
  ⟨set_ok h.regs hv, h.stack, h.ptr⟩

private theorem changed_ok {id : Nat} (h : Models a s) : Models a (changeMap s id key v) :=
  ⟨h.regs, h.stack, h.ptr⟩

private theorem bytes_ok (h : Matches o n) (he : e ∈ bytes m n w) :
    Covers (packetRegions m o w) e := by
  obtain ⟨i, hi, rfl⟩ := List.mem_map.mp he
  refine ⟨_, List.mem_map.mpr ⟨i, hi, rfl⟩, ?_⟩
  cases o <;> simp_all [Region.contains, Matches]

private theorem cover_append (x y : Summary) :
    Covers (x ++ y) e ↔ Covers x e ∨ Covers y e := by
  simp only [Covers, List.mem_append]
  grind

private theorem cover_cons (r : Mode × Region) (xs : Summary) :
    Covers (r :: xs) e ↔ (e.mode = r.1 ∧ r.2.contains e.loc) ∨ Covers xs e := by
  rcases r with ⟨m,r⟩
  simp only [Covers, List.mem_cons, Prod.mk.injEq]
  grind

private theorem any_ok (n : Nat) : Matches none n := by simp [Matches]

private theorem ptr_hit (h : Models a s) (e : Expr) (id : Nat) :
    Models {a with ptr := some (id,symEval a e)} {s with ptr := some (id,eval s e)} :=
  ⟨h.regs,h.stack,rfl,eval_ok h e⟩

private theorem packet_ok (h : Models a s) (p : List UInt8) :
    Models a {s with packet := p} := ⟨h.regs,h.stack,h.ptr⟩

private theorem action_covers (op : PacketCode.Action)
    {traceK : State → List Event} {summaryK : Env → Option Summary}
    (ih : ∀ {a s xs}, Models a s → summaryK a = some xs → e ∈ traceK s → Covers xs e)
    (h : Models a s) (hs : summarizeAction op summaryK a = some xs)
    (he : e ∈ traceAction op traceK s) : Covers xs e := by
  cases op with
  | skip => exact ih h hs he
  | assign r v => exact ih (reg_ok h (eval_ok h v)) hs he
  | load r off w ok =>
    cases ok <;> simp only [summarizeAction, Bool.false_eq_true, if_false, reduceCtorEq,
      if_true] at hs
    cases ek : summaryK {a with regs := setAt a.regs r none} <;> simp [ek] at hs
    subst xs
    simp only [traceAction] at he
    split at he <;> simp_all only [List.not_mem_nil, List.mem_append, cover_append]
    exact he.elim (fun he => Or.inl (bytes_ok (eval_ok h off) he))
      (fun he => Or.inr (ih (reg_ok h (any_ok _)) ek he))
  | store off w v ok =>
    cases ok <;> simp only [summarizeAction, Bool.false_eq_true, if_false, reduceCtorEq,
      if_true] at hs
    cases ek : summaryK a <;> simp [ek] at hs
    subst xs
    simp only [traceAction] at he
    split at he <;> simp_all only [List.not_mem_nil, List.mem_append, cover_append]
    exact he.elim (fun he => Or.inl (bytes_ok (eval_ok h off) he))
      (fun he => Or.inr (ih (packet_ok h _) ek he))

private theorem cond_ok {cond : PacketCode.Condition} (h : Models a s) (hc : symCond a cond = some b) : evalCond s cond = b := by
  cases cond with
  | inBounds => simp [symCond] at hc
  | scalar op x y =>
    cases hx : symEval a x <;> cases hy : symEval a y <;> simp [symCond, hx, hy, Seq.seq] at hc
    simp [evalCond, eval_ok h x _ hx, eval_ok h y _ hy, hc]

private theorem branch_covers (cond : PacketCode.Condition)
    {ty tn : State → List Event} {sy sn : Env → Option Summary}
    (yes : ∀ {a s xs}, Models a s → sy a = some xs → e ∈ ty s → Covers xs e)
    (no : ∀ {a s xs}, Models a s → sn a = some xs → e ∈ tn s → Covers xs e)
    (h : Models a s) (hs : summarizeBranch cond sy sn a = some xs)
    (he : e ∈ traceBranch cond ty tn s) : Covers xs e := by
  cases hc : symCond a cond with
  | some b =>
    cases b <;> simp [summarizeBranch, traceBranch, hc, cond_ok h hc] at hs he
    · exact no h hs he
    · exact yes h hs he
  | none =>
    cases ey : sy a <;> cases en : sn a <;> simp [summarizeBranch, hc, ey, en, Seq.seq] at hs
    subst xs
    rw [cover_append]
    simp only [traceBranch] at he
    split at he
    · exact Or.inl (yes h ey he)
    · exact Or.inr (no h en he)

private theorem packet_run_covers (fuel : Nat) (c : PacketCode.Cursor) (ops : List PacketInstr)
    (h : Models a s) (hs : runSummary fuel c ops a = some xs)
    (he : e ∈ runTrace fuel c ops s) : Covers xs e := by
  induction fuel generalizing c ops a s xs with
  | zero => simp [runTrace, PacketCode.run] at he
  | succ fuel ih =>
    cases ops with
    | nil => simp [runTrace, PacketCode.run] at he
    | cons i rest =>
      cases eq : PacketCode.step c i with
      | none => simp [runTrace, PacketCode.run, eq] at he
      | some succ =>
        cases succ <;> simp only [runTrace, runSummary, PacketCode.run, eq] at he hs
        case exit => simp at he
        case next n act => exact action_covers act (ih n rest) h hs he
        case jump => exact ih _ _ h hs he
        case branch cond yes no t take => exact branch_covers cond (ih yes _) (ih no _) h hs he

private theorem packet_covers (code : List PacketInstr) (h : Models a s)
    (hs : packetSummary a code = some xs) (he : e ∈ packetTrace s code) : Covers xs e := by
  cases hc : PacketCode.valid code <;> simp [packetTrace, packetSummary, hc] at he hs
  exact packet_run_covers _ _ _ h hs he

/-- Each event of each concrete run is represented in every successful summary. -/
theorem summary_covers (p : Program) (h : Models a s)
    (hs : summarize a p = some xs) (he : e ∈ trace s p) : Covers xs e := by
  induction p generalizing a s xs with
  | packetCode code => exact packet_covers _ h hs he
  | exit | unsupported => simp [trace] at he
  | assign r v k ih => exact ih (reg_ok h (eval_ok h v)) hs he
  | stackStore i v k ih =>
    exact ih (a := {a with stack := setAt a.stack i (symEval a v)}) (s := {s with stack := setAt s.stack i (eval s v)}) ⟨h.regs, set_ok h.stack (eval_ok h v), h.ptr⟩ hs he
  | stackLoad r i k ih => exact ih (reg_ok h (h.stack i)) hs he
  | branchEq x y t f iht ihf =>
    have hx := eval_ok h x
    have hy := eval_ok h y
    have both {ts fs : Summary} (et : summarize a t = some ts) (ef : summarize a f = some fs)
        (eqn : ts ++ fs = xs) : Covers xs e := by
      subst xs
      rw [cover_append]
      simp only [trace] at he
      split at he
      · exact Or.inl (iht h et he)
      · exact Or.inr (ihf h ef he)
    cases ex : symEval a x <;> cases ey : symEval a y <;>
      simp only [summarize, ex, ey] at hs
    all_goals first
      | (split at hs <;> simp_all [trace, Matches] <;> solve_by_elim)
      | (cases et : summarize a t <;> cases ef : summarize a f <;>
          simp [et, ef, Seq.seq] at hs
         exact both et ef hs)
  | packetLoad r o w k ih =>
    cases ek : summarize {a with regs := setAt a.regs r none} k <;>
      simp [summarize, ek] at hs
    subst xs
    simp only [trace] at he
    split at he <;> simp_all only [List.not_mem_nil, List.mem_append, cover_append]
    rcases he with he | he
    · exact Or.inl (bytes_ok (eval_ok h o) he)
    · exact Or.inr (ih (reg_ok h (any_ok _)) ek he)
  | packetStore o w v k ih =>
    cases ek : summarize a k <;> simp [summarize, ek] at hs
    subst xs
    simp only [trace] at he
    split at he <;> simp_all only [List.not_mem_nil, List.mem_append, cover_append]
    rcases he with he | he
    · exact Or.inl (bytes_ok (eval_ok h o) he)
    · exact Or.inr (ih (packet_ok h _) ek he)
  | lookup id k t f iht ihf =>
    cases et : summarize {a with ptr := some (id,symEval a k)} t <;>
      cases ef : summarize a f <;> simp [summarize, et, ef, Seq.seq] at hs
    subst xs
    simp only [trace, List.mem_cons] at he
    rw [cover_cons, cover_append]
    rcases he with rfl | he
    · exact Or.inl ⟨rfl,rfl,eval_ok h k⟩
    · split at he
      · exact Or.inr (Or.inl (iht (ptr_hit h k id) et he))
      · exact Or.inr (Or.inr (ihf h ef he))
  | put id k v c ih =>
    cases ec : summarize a c <;> simp [summarize, ec] at hs
    subst xs
    rw [cover_cons]
    rcases List.mem_cons.mp he with rfl | he
    · exact Or.inl ⟨rfl,rfl,eval_ok h k⟩
    · exact Or.inr (ih (changed_ok h) ec he)
  | erase id k c ih =>
    cases ec : summarize a c <;> simp [summarize, ec] at hs
    subst xs
    simp only [cover_cons]
    rcases List.mem_cons.mp he with rfl | he
    · exact Or.inl ⟨rfl,rfl,eval_ok h k⟩
    · split at he <;> try contradiction
      rcases List.mem_cons.mp he with rfl | he
      · exact Or.inr (Or.inl ⟨rfl,rfl,eval_ok h k⟩)
      · exact Or.inr (Or.inr (ih (changed_ok h) ec he))
  | valueLoad r c ih =>
    have hp := h.ptr
    cases ea : a.ptr <;> cases es : s.ptr <;> simp [ea,es] at hp <;>
      simp [trace,es] at he
    rename_i ak sk
    rcases ak with ⟨i,k⟩
    rcases sk with ⟨j,n⟩
    obtain ⟨rfl,hk⟩ := hp
    cases ec : summarize {a with regs := setAt a.regs r none} c <;>
      simp only [summarize, ea] at hs
    all_goals rw [← ea, ec] at hs
    all_goals simp at hs
    subst xs
    rw [cover_cons]
    rcases he with rfl | he
    · exact Or.inl ⟨rfl,rfl,hk⟩
    · split at he <;> simp_all only [List.not_mem_nil]
      rw [← es] at he
      rw [← ea] at ec
      exact Or.inr (ih (reg_ok h (any_ok _)) ec he)
  | valueStore v c ih =>
    have hp := h.ptr
    cases ea : a.ptr <;> cases es : s.ptr <;> simp [ea,es] at hp <;>
      simp [trace,es] at he
    rename_i ak sk
    rcases ak with ⟨i,k⟩
    rcases sk with ⟨j,n⟩
    obtain ⟨rfl,hk⟩ := hp
    cases ec : summarize a c <;> simp [summarize, ea, ec] at hs
    subst xs
    simp only [cover_cons]
    rcases he with rfl | he
    · exact Or.inl ⟨rfl,rfl,hk⟩
    · rcases he.2 with rfl | he
      · exact Or.inr (Or.inl ⟨rfl,rfl,hk⟩)
      · exact Or.inr (Or.inr (ih (changed_ok h) ec he))

def mayEqual : Scalar → Scalar → Bool
  | some x, some y => x == y
  | _, _ => true

def Region.overlaps : Region → Region → Bool
  | .packet x, .packet y => mayEqual x y
  | .map i x, .map j y => i == j && mayEqual x y
  | _, _ => false

private theorem matches_overlap (hx : Matches x n) (hy : Matches y n) :
    mayEqual x y = true := by
  cases x <;> cases y <;> simp_all [Matches, mayEqual]

private theorem regions_overlap {p q : Region} (hp : p.contains l) (hq : q.contains l) :
    p.overlaps q = true := by
  cases p <;> cases q <;> cases l <;>
    simp_all [Region.contains, Region.overlaps]
  · exact matches_overlap hp hq
  · exact matches_overlap hp.2 hq.2

def compatible (x y : Mode × Region) : Bool :=
  (x.1 == .read && y.1 == .read) || !(x.2.overlaps y.2)

inductive Verdict where
  | verified | possibleConflict | unknown
  deriving DecidableEq, Repr

def checkIsolation (p q : Program) : Verdict :=
  match summarize {} p, summarize {} q with
  | some ps, some qs =>
    if ps.all (fun x => qs.all (compatible x)) then .verified else .possibleConflict
  | _, _ => .unknown

private theorem initial_covers (hs : summarize {} p = some xs) (ha : accesses p m l) :
    Covers xs ⟨m,l⟩ := by
  obtain ⟨s, hp, he⟩ := ha
  apply summary_covers p (s := s) _ hs he
  exact ⟨fun _ => any_ok _, fun _ => any_ok _, by simp [hp]⟩

theorem checkIsolation_sound (p q : Program)
    (h : checkIsolation p q = .verified) : Isolated p q := by
  cases hp : summarize {} p <;> cases hq : summarize {} q <;>
    simp [checkIsolation, hp, hq] at h
  have onlyReads {m n : Mode} {l : Loc} (a : accesses p m l) (b : accesses q n l) :
      m = .read ∧ n = .read := by
    obtain ⟨x,hx,hl⟩ := initial_covers hp a
    obtain ⟨y,hy,hr⟩ := initial_covers hq b
    have hc := h m x hx n y hy
    simpa [compatible, regions_overlap hl hr] using hc
  refine ⟨?_, ?_, ?_⟩ <;> intro l a b
  · cases (onlyReads a b).1
  · cases (onlyReads a b).2
  · cases (onlyReads a b).1

end Xdp
