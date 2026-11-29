namespace FormalAdmission

theorem direct : True := by sorry

theorem transitive : True := direct

axiom witness : Nonempty Nat

noncomputable def fromChoice : Nat := Classical.choice witness

end FormalAdmission
