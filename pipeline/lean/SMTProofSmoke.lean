import Smt

set_option warningAsError true
set_option trace.smt.solve true

theorem rc4SmtInteger (a b : Int) (h : a < b) : ¬ b < a := by
  smt [h]

theorem rc4SmtCongruence {α : Type} (f : α → α) (a b : α) (h : a = b) : f a = f b := by
  smt [h]

theorem rc4SmtProposition (p q : Prop) (hp : p) (hpq : p → q) : q := by
  smt [hp, hpq]

#print axioms rc4SmtInteger
#print axioms rc4SmtCongruence
#print axioms rc4SmtProposition
