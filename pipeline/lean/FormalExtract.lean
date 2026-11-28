import Lean
import Lean.Compiler.ModPkgExt
import Lean.DeclarationRange
import Lean.DocString
import Lean.Structure

open Lean Elab Command

namespace FormalSciences.Extract

private def names (xs : Array Name) : Json :=
  toJson ((xs.map Name.toString).qsort (· < ·))

private def listNames (xs : List Name) : Json :=
  names xs.toArray

private def kind : ConstantInfo → String
  | .axiomInfo _ => "axiom"
  | .defnInfo value => if value.hints.isAbbrev then "abbreviation" else "definition"
  | .thmInfo _ => "theorem"
  | .opaqueInfo _ => "opaque"
  | .quotInfo _ => "quotient"
  | .inductInfo _ => "inductive"
  | .ctorInfo _ => "constructor"
  | .recInfo _ => "recursor"

private def body? : ConstantInfo → Option Expr
  | .defnInfo value => some value.value
  | .thmInfo value => some value.value
  | .opaqueInfo value => some value.value
  | _ => none

private def related : ConstantInfo → List Name
  | .inductInfo value => value.ctors
  | .ctorInfo value => [value.induct]
  | .recInfo value => value.all
  | _ => []

private def boolJson (value : Bool) : Json := toJson value

private def positionJson (range : DeclarationRange) : Json :=
  Json.mkObj [
    ("start_line", toJson range.pos.line),
    ("start_column", toJson range.pos.column),
    ("end_line", toJson range.endPos.line),
    ("end_column", toJson range.endPos.column)]

private def matchesModule (requested : Array String) (moduleName : Name) : Bool :=
  requested.contains moduleName.toString

private def compactDoc? (doc? : Option String) : Json :=
  match doc? with
  | some doc => toJson doc
  | none => Json.null

private def compactRange? (range? : Option DeclarationRanges) : Json :=
  match range? with
  | some ranges => positionJson ranges.range
  | none => Json.null

private def compactName? (name? : Option String) : Json :=
  match name? with
  | some name => toJson name
  | none => Json.null

private def declarationJson (env : Environment) (source revision : String)
    (name : Name) (info : ConstantInfo) : CommandElabM Json := do
  let some moduleIdx := env.getModuleIdxFor? name
    | throwError "declaration has no imported module owner: {name}"
  let moduleName := env.header.moduleNames[moduleIdx]!
  let package? := env.getModulePackageByIdx? moduleIdx
  let typeText ← liftTermElabM fun _ => return (← Meta.ppExpr info.type).pretty
  let doc? ← liftIO <| findDocString? env name
  let range? ← findDeclarationRanges? name
  let axioms ← collectAxioms name
  let typeConstants := info.type.getUsedConstants
  let valueConstants := (body? info).map (·.getUsedConstants) |>.getD #[]
  let bodyText? ← (body? info).mapM fun value =>
    liftTermElabM fun _ => return (← Meta.ppExpr value).pretty
  let structure? := getStructureInfo? env name
  let structureFields := structure?.map (·.fieldNames) |>.getD #[]
  let structureParents := structure?.map (·.parentInfo.map (·.structName)) |>.getD #[]
  let generated := isPrivateName name || range?.isNone
  return Json.mkObj [
    ("record_type", toJson "formal_declaration"),
    ("source", toJson source),
    ("revision", toJson revision),
    ("name", toJson name.toString),
    ("kind", toJson (kind info)),
    ("module", toJson moduleName.toString),
    ("package_metadata", compactName? package?),
    ("universe_parameters", listNames info.levelParams),
    ("elaborated_type", toJson typeText),
    ("body", match bodyText? with | some value => toJson value | none => Json.null),
    ("body_available", boolJson bodyText?.isSome),
    ("type_dependencies", names typeConstants),
    ("value_dependencies", names valueConstants),
    ("transitive_axioms", names axioms),
    ("related_declarations", listNames (related info)),
    ("structure_fields", names structureFields),
    ("structure_parents", names structureParents),
    ("is_structure", boolJson structure?.isSome),
    ("is_type_class", boolJson (isClass env name)),
    ("is_unsafe", boolJson info.isUnsafe),
    ("is_partial", boolJson info.isPartial),
    ("is_generated_or_internal", boolJson generated),
    ("documentation", compactDoc? doc?),
    ("source_range", compactRange? range?)]

syntax (name := formalExtract) "#formal_extract " str str str : command

elab_rules : command
  | `(#formal_extract $source:str $revision:str $modules:str) => do
      let env ← getEnv
      let requested := modules.getString.splitOn "," |>.filter (!·.isEmpty) |>.toArray
      if requested.isEmpty then
        throwError "formal extraction requires at least one exact module name"
      for moduleName in requested do
        unless env.header.moduleNames.any (·.toString == moduleName) do
          throwError "requested module is not present in the imported environment: {moduleName}"
      let source := source.getString
      let revision := revision.getString
      let mut declarations : Array (Name × ConstantInfo) := #[]
      for (name, info) in env.constants do
        if let some moduleIdx := env.getModuleIdxFor? name then
          let moduleName := env.header.moduleNames[moduleIdx]!
          if matchesModule requested moduleName then
            declarations := declarations.push (name, info)
      declarations := declarations.qsort (fun left right => left.1.toString < right.1.toString)
      for (name, info) in declarations do
        let data ← declarationJson env source revision name info
        liftIO <| IO.println data.compress
      let summary := Json.mkObj [
        ("record_type", toJson "extraction_summary"),
        ("source", toJson source),
        ("revision", toJson revision),
        ("modules", toJson requested),
        ("discovered", toJson declarations.size),
        ("imported", toJson declarations.size),
        ("excluded", toJson (0 : Nat)),
        ("failed", toJson (0 : Nat))]
      liftIO <| IO.println summary.compress

end FormalSciences.Extract
