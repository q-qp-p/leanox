(* Which terms of a store are copies of others.

   A file has each term once, but a term that reads variables is written
   again wherever it stands at another depth: [f #2 #0] and [f #5 #1] say
   the same of two values. They are copies: one term, once each loose
   variable is known by its place among those the term reads. What the
   kernel learns about a term from the values it reads holds for all of
   its copies, so it remembers it under the first of them. On Mathlib 44%
   of the terms that read variables are copies of an earlier one. The
   idea is PluPlu's and Orleans's.

   All domains that write terms share one table. A slot holds everything
   that makes a term a copy: its kind, the first copies of its parts, and
   which of the term's variables each part reads. So nothing rests on a
   hash. Which of a term's copies counts as the first is up to the
   domains, and changes no answer. *)
module S = Store

type words = (int64, Bigarray.int64_elt, Bigarray.c_layout) Bigarray.Array1.t

(* Two words a slot. The first is the kind and the parts' first copies,
   claimed atomically. The domain that claimed it writes the second next:
   the parts' variables and the term, and a bit that tells it from 0. *)
type t = { slots : words; mask : int }

external reserve : int -> words = "leanox_reserve64"
external unreserve : words -> unit = "leanox_unreserve"
external claim : words -> (int [@untagged]) -> (int64 [@unboxed]) -> (int [@untagged])
  = "leanox_claim_boxed" "leanox_claim" [@@noalloc]
external popcount : (int [@untagged]) -> (int [@untagged])
  = "leanox_popcount_boxed" "caml_int_popcnt_untagged_to_untagged" [@@noalloc] [@@builtin]

(* A table for about [terms] terms; [give_back] ends it. *)
let create terms =
  let bits = ref 10 in
  while 1 lsl !bits < terms do incr bits done;
  { slots = reserve (2 lsl !bits); mask = (1 lsl !bits) - 1 }
let give_back t = unreserve t.slots

(* A term that reads more variables, or finds no slot, stays itself. *)
let most = 16 and tries = 16

(* Every variable alone is a copy of every other. The kernel never asks
   for the copy of one; its parents' keys do. *)
let variable = S.max_terms

(* The places, among the variables in [all], of those in [some]. *)
let among some all =
  if some = all then (1 lsl popcount all) - 1
  else if some = 0 then 0
  else begin
    let rest = ref all and at = ref 1 and r = ref 0 in
    while !rest <> 0 do
      if some land !rest land (- !rest) <> 0 then r := !r lor !at;
      rest := !rest land (!rest - 1); at := !at lsl 1
    done;
    !r
  end

let[@inline] get (a : words) i = Bigarray.Array1.unsafe_get a i

(* The term with this key that got here first. *)
let find t term parts reads =
  let mine = Int64.(logor (logor (of_int reads) (shift_left (of_int term) 32)) min_int) in
  let h = Int64.(mul (logxor parts (mul (of_int reads) 0x9E3779B97F4A7C15L)) 0xD6E8FEB86659FD93L) in
  let home = Int64.(to_int (logxor h (shift_right_logical h 32))) in
  let rec look k =
    if k = tries then term else begin
      let p = 2 * ((home + k) land t.mask) in
      let there = get t.slots p in
      if Int64.equal there 0L then
        if claim t.slots p parts <> 0 then begin
          Bigarray.Array1.unsafe_set t.slots (p+1) mine; term
        end else look k   (* another domain has it now *)
      else if Int64.equal there parts then begin
        let second = ref (get t.slots (p+1)) in
        while Int64.equal !second 0L do Domain.cpu_relax (); second := get t.slots (p+1) done;
        if Int64.to_int !second land 0xFFFFFFFF = reads
        then Int64.(to_int (shift_right_logical !second 32)) land 0x7FFFFFFF
        else look (k+1)
      end
      else look (k+1)
    end in
  look 0

(* Record the first copy of a term just written, whose parts have theirs.
   [name] tells the structures of projections apart, by any number the
   file has for them, -1 when it is not known. *)
let record t nodes ~name term =
  let[@inline] word t k = Ints.get nodes (S.width * t + k) in
  let h = word term 0 and all = word term 4 in
  let k = h land 15 in
  let set c = Ints.set nodes (S.width * term + 5) c in
  if k = S.bound then set variable
  else if h lsr S.range_shift <> 0 && all land S.beyond = 0 && popcount all <= most then begin
    let[@inline] key kind x y =
      Int64.(logor (of_int (x lor (y lsl 31))) (shift_left (of_int kind) 62)) in
    let x = word term 1 and y = word term 2 in
    if k = S.app then
      set (find t term (key 1 (word x 5) (word y 5))
             (among (word x 4) all lor (among (word y 4) all lsl 16)))
    else if k = S.lam || k = S.pi then begin
      (* The body's own variable is the first bit of its half. A body
         that reads it beside [most] others does not fit. *)
      let inner = word y 4 in
      let reads = (among (inner lsr 1) all lsl 1) lor (inner land 1) in
      if reads < 1 lsl 16 then
        set (find t term (key (if k = S.lam then 2 else 3) (word x 5) (word y 5))
               (among (word x 4) all lor (reads lsl 16)))
    end
    else if k = S.proj && name >= 0 then
      (* All that a projection reads, its structure reads. *)
      set (find t term (key 0 (word (word term 3) 5) (name + 1)) y)
  end
