(* A direct-mapped cache from a term and the values it reads to one
   result. An entry is a cache line of sixteen 32-bit words: the term, a
   second key, up to [most] values and last the result. Nbe finds and
   fills entries where it walks a frame. An entry whose first word is
   -1 is free. *)
type t = { slots : Ints.t; mask : int }

let width = 16
let most = 13                (* values an entry has room for *)
let result = width - 1

let create bits = { slots = Ints.make (width lsl bits) (-1); mask = (1 lsl bits) - 1 }
let clear t = Ints.fill t.slots (-1)
let[@inline] slot t h = width * ((h lxor (h lsr 29)) land t.mask)
