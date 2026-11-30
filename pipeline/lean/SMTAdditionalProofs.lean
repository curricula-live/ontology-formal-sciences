import Smt

set_option warningAsError true
set_option trace.smt.solve true

theorem rc5SmtBitwiseCommutativity (x y : BitVec 32) : x &&& y = y &&& x := by
  smt

theorem rc5SmtUniversalInstantiation {U : Type} (p : U → Prop) (h : ∀ x, p x) (a : U) : p a := by
  smt [h]

#print axioms rc5SmtBitwiseCommutativity
#print axioms rc5SmtUniversalInstantiation
