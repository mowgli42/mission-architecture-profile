"""Service-contract linter (contracts/README.md).

Stdlib plus PyYAML (already a repo dependency). Code sources are read with ast, never imported.
"""
from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

FORMAT = "map-contract/1"
TYPES = {"string", "integer", "number", "boolean", "object", "array"}
PY_TYPES = {"str": "string", "int": "integer", "float": "number", "bool": "boolean", "dict": "object", "list": "array"}
CONTRACT_KEYS = ("contract", "format", "version", "kind", "messages", "produces", "consumes")


@dataclass(frozen=True)
class Finding:
    path: str
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.rule}: {self.message}"


@dataclass
class Contract:
    path: Path
    data: dict[str, Any]
    body: str

    @property
    def id(self) -> str:
        return str(self.data.get("contract"))

    def message(self, name: str) -> dict[str, Any] | None:
        return next((m for m in self.data.get("messages") or [] if m.get("name") == name), None)


@dataclass
class System:
    root: Path
    contracts_dir: Path
    dictionary: dict[str, dict[str, Any]] = field(default_factory=dict)
    contracts: list[Contract] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def rel(self, p: Path) -> str:
        try:
            return str(p.resolve().relative_to(self.root.resolve()))
        except ValueError:
            return str(p)

    def add(self, p: Path, rule: str, msg: str) -> None:
        self.findings.append(Finding(self.rel(p), rule, msg))

    def contract(self, cid: str) -> Contract | None:
        return next((c for c in self.contracts if c.id == cid), None)


# ---------- parsing ----------

def split_front_matter(text: str) -> tuple[dict[str, Any] | None, str, str | None]:
    if not text.startswith("---\n"):
        return None, text, "missing YAML front matter"
    end = text.find("\n---\n", 4)
    if end < 0:
        return None, text, "unterminated YAML front matter"
    try:
        data = yaml.safe_load(text[4:end])
    except yaml.YAMLError as exc:
        return None, text, f"front matter is not valid YAML: {exc}"
    if not isinstance(data, dict):
        return None, text, "front matter must be a mapping"
    return data, text[end + 5:], None


def _list_of(value: Any, kind: type) -> bool:
    return isinstance(value, list) and all(isinstance(x, kind) for x in value)


def shape_errors(data: dict[str, Any]) -> list[str]:
    """Structural problems that would make later checks meaningless (reported as C001)."""
    errs: list[str] = []
    for key, kind in (("messages", dict), ("endpoints", dict), ("consumes", dict), ("produces", str), ("externals", str)):
        if key in data and data[key] is not None and not _list_of(data[key], kind):
            errs.append(f"'{key}' must be a list of {'mappings' if kind is dict else 'strings'}")
    if errs:
        return errs
    for m in data.get("messages") or []:
        if not isinstance(m.get("name"), str) or not _list_of(m.get("fields") or [], dict) or not _list_of(m.get("sources") or [], dict):
            errs.append(f"message {m.get('name')!r} needs a string name, a list of field mappings and a list of source mappings")
    for cons in data.get("consumes") or []:
        if not isinstance(cons.get("message"), str) or not _list_of(cons.get("fields") or [], dict) or not _list_of(cons.get("from") or [], str):
            errs.append(f"consumes entry {cons.get('message')!r} needs a string message, field mappings and an optional list of producer ids")
    return errs


def load_system(root: Path | str, contracts_dir: Path | str | None = None) -> System:
    root = Path(root)
    cdir = Path(contracts_dir) if contracts_dir else root / "contracts"
    sys_ = System(root=root, contracts_dir=cdir)
    dpath = cdir / "data-dictionary.md"
    if dpath.exists():
        data, body, err = split_front_matter(dpath.read_text())
        if err or not isinstance((data or {}).get("fields"), dict):
            sys_.add(dpath, "C001", err or "dictionary front matter needs a 'fields' mapping")
        else:
            sys_.dictionary = data["fields"]
            check_table(sys_, dpath, body, None, [dict(v, name=k) for k, v in sys_.dictionary.items() if isinstance(v, dict)], dictionary=True)
    else:
        sys_.add(dpath, "C001", "data-dictionary.md is missing")
    for p in sorted(cdir.glob("*/CONTRACT.md")):
        data, body, err = split_front_matter(p.read_text())
        if err or data is None:
            sys_.add(p, "C001", err or "empty front matter")
            continue
        shape = shape_errors(data)
        if shape:
            for err in shape:
                sys_.add(p, "C001", err)
            continue
        missing = [k for k in CONTRACT_KEYS if k not in data]
        if missing or data.get("format") != FORMAT:
            sys_.add(p, "C001", f"missing keys {missing}" if missing else f"format must be {FORMAT!r}")
            continue
        sys_.contracts.append(Contract(p, data, body))
    ids = [c.id for c in sys_.contracts]
    for c in sys_.contracts:
        if ids.count(c.id) > 1:
            sys_.add(c.path, "C001", f"duplicate contract id {c.id!r}")
    return sys_


# ---------- dictionary checks ----------

def enum_values(sys_: System, spec: str) -> list[str] | None:
    path_s, _, name = spec.partition("#")
    p = sys_.root / path_s
    try:
        if p.suffix == ".json":
            node: Any = json.loads(p.read_text())
            for part in [x for x in name.split("/") if x]:
                node = node[part]
            return [str(v) for v in node]
        tree = ast.parse(p.read_text())
        for n in ast.walk(tree):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
            if any(isinstance(t, ast.Name) and t.id == name for t in targets) and n.value is not None:
                val = ast.literal_eval(n.value)
                return [str(v) for v in (val.keys() if isinstance(val, dict) else val)]
    except (OSError, ValueError, KeyError, IndexError, TypeError, SyntaxError):
        return None
    return None


def check_dictionary(sys_: System) -> None:
    dpath = sys_.contracts_dir / "data-dictionary.md"
    for name, d in sys_.dictionary.items():
        if not isinstance(d, dict) or d.get("type") not in TYPES or not d.get("meaning") or not d.get("owner"):
            sys_.add(dpath, "C001", f"entry {name!r} needs type (one of {sorted(TYPES)}), meaning and owner")
            continue
        if "enum_from" in d:
            vals = enum_values(sys_, d["enum_from"])
            if vals is None:
                sys_.add(dpath, "C013", f"entry {name!r}: cannot read enum_from {d['enum_from']!r}")
            else:
                d["enum"] = vals


def check_field(sys_: System, c: Contract, where: str, f: dict[str, Any]) -> None:
    name = f.get("name")
    if not name or f.get("type") not in TYPES or not isinstance(f.get("required"), bool):
        sys_.add(c.path, "C001", f"{where}: field {name!r} needs name, type (one of {sorted(TYPES)}) and required (bool)")
        return
    ref = f.get("ref", name.split("[].")[-1])
    d = sys_.dictionary.get(ref)
    if d is None:
        sys_.add(c.path, "C002", f"{where}.{name}: no dictionary entry {ref!r}")
        return
    if d.get("type") != f["type"]:
        sys_.add(c.path, "C003", f"{where}.{name}: type {f['type']} but dictionary {ref!r} is {d.get('type')}")
    if "format" in f and f["format"] != d.get("format"):
        sys_.add(c.path, "C003", f"{where}.{name}: format {f['format']!r} but dictionary {ref!r} has {d.get('format')!r}")
    if f.get("units", d.get("units")) != d.get("units"):
        sys_.add(c.path, "C004", f"{where}.{name}: units {f.get('units')!r} but dictionary {ref!r} has {d.get('units')!r}")
    allowed = d.get("enum")
    if allowed is not None:
        vals = list(f.get("enum") or []) + ([f["const"]] if "const" in f else [])
        bad = [v for v in vals if str(v) not in allowed]
        if bad:
            sys_.add(c.path, "C004", f"{where}.{name}: values {bad} not allowed by dictionary {ref!r} {allowed}")


# ---------- sources ----------

def _pointer(doc: Any, frag: str) -> Any:
    for part in [x for x in frag.split("/") if x]:
        doc = doc[part.replace("~1", "/").replace("~0", "~")]
    return doc


def schema_fields(schema_path: Path) -> tuple[dict[str, str], set[str], dict[str, Any]]:
    """Flatten a JSON Schema to {dotted: type}, required dotted names and consts.

    Follows $ref to other files and JSON-pointer fragments (#/$defs/X); list items appear as "name[].x".
    """
    types: dict[str, str] = {}
    required: set[str] = set()
    consts: dict[str, Any] = {}
    cache: dict[Path, Any] = {}

    def load(path: Path) -> Any:
        if path not in cache:
            cache[path] = json.loads(path.read_text())
        return cache[path]

    def resolve(node: Any, base: Path) -> tuple[dict[str, Any], Path]:
        seen = 0
        while isinstance(node, dict) and "$ref" in node:
            seen += 1
            if seen > 20:
                raise ValueError("$ref cycle")
            file_part, _, frag = node["$ref"].partition("#")
            base = (base.parent / file_part).resolve() if file_part else base
            node = _pointer(load(base), frag)
        return (node if isinstance(node, dict) else {}), base

    def walk(node: Any, base: Path, prefix: str, parent_required: bool) -> None:
        node, base = resolve(node, base)
        req = set(node.get("required", []))
        props = node.get("properties") or {}
        if parent_required:
            required.update(prefix + key for key in req - set(props))  # required but undeclared: still required
        for key, sub in props.items():
            sub, sub_base = resolve(sub, base)
            dotted = prefix + key
            types[dotted] = sub.get("type", "object" if "properties" in sub else "")
            if "const" in sub:
                consts[dotted] = sub["const"]
            is_req = key in req and parent_required
            if is_req:
                required.add(dotted)
            if "properties" in sub:
                walk(sub, sub_base, dotted + ".", is_req)
            elif sub.get("type") == "array" and isinstance(sub.get("items"), dict):
                walk(sub["items"], sub_base, dotted + "[].", False)

    walk(load(schema_path.resolve()), schema_path.resolve(), "", True)
    return types, required, consts


def py_type(ann: ast.expr | None) -> str:
    """Map an annotation to a JSON type; Optional/Union/Annotated use their non-None member."""
    if ann is None:
        return ""
    if isinstance(ann, ast.BinOp):  # X | None
        return next((t for t in (py_type(ann.left), py_type(ann.right)) if t != "null"), "")
    if isinstance(ann, ast.Constant):
        return "null" if ann.value is None else ""
    if isinstance(ann, ast.Subscript):
        head = ann.value.attr if isinstance(ann.value, ast.Attribute) else getattr(ann.value, "id", "")
        if head in ("Optional", "Union", "Annotated"):
            members = ann.slice.elts if isinstance(ann.slice, ast.Tuple) else [ann.slice]
            if head == "Annotated":
                members = members[:1]
            return next((t for t in map(py_type, members) if t != "null"), "")
        return py_type(ann.value)
    if isinstance(ann, ast.Attribute):
        return PY_TYPES.get(ann.attr, ann.attr)
    if isinstance(ann, ast.Name):
        return PY_TYPES.get(ann.id, "null" if ann.id == "None" else ann.id)
    return ""


def pydantic_fields(path: Path, cls: str) -> dict[str, tuple[str, bool]] | None:
    """Fields of a pydantic model read with ast (bases defined in the same file are followed)."""
    classes = {n.name: n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.ClassDef)}
    if cls not in classes:
        return None
    out: dict[str, tuple[str, bool]] = {}
    node = classes[cls]
    for base in node.bases:
        if isinstance(base, ast.Name) and base.id in classes:
            out.update(pydantic_fields(path, base.id) or {})
    for st in node.body:
        if not (isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name)):
            continue
        ann = st.annotation
        if isinstance(ann, ast.Subscript) and getattr(ann.value, "id", getattr(ann.value, "attr", "")) == "ClassVar":
            continue
        if st.target.id == "model_config":
            continue
        required = st.value is None
        v = st.value
        func = v.func if isinstance(v, ast.Call) else None
        if func is not None and (getattr(func, "id", None) == "Field" or getattr(func, "attr", None) == "Field"):
            has_default = any(k.arg in ("default", "default_factory") for k in v.keywords)
            first = v.args[0] if v.args else None
            required = not has_default and (first is None or (isinstance(first, ast.Constant) and first.value is Ellipsis))
        out[st.target.id] = (py_type(ann), required)
    return out


def _own_returns(fn: ast.FunctionDef) -> list[ast.Return]:
    """Return statements of fn itself, not of nested functions or lambdas."""
    out: list[ast.Return] = []
    stack: list[ast.AST] = list(fn.body)
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(n, ast.Return):
            out.append(n)
        stack.extend(ast.iter_child_nodes(n))
    return out


def _dict_paths(d: ast.Dict, prefix: str = "") -> dict[str, str]:
    """{dotted key: "dict" | "list" | "value"} for a dict literal; nested literals recurse."""
    out: dict[str, str] = {}
    for k, v in zip(d.keys, d.values):
        if k is None:  # {**spread}
            out[prefix + "**"] = "value"
            continue
        if not isinstance(k, ast.Constant):
            continue
        key = prefix + str(k.value)
        if isinstance(v, ast.Dict):
            out[key] = "dict"
            out.update(_dict_paths(v, key + "."))
        elif isinstance(v, ast.ListComp) and isinstance(v.elt, ast.Dict):
            out[key] = "list"
            out.update(_dict_paths(v.elt, key + "[]."))
        else:
            out[key] = "value"
    return out


def code_dict_keys(path: Path, funcs: list[str]) -> list[tuple[str, dict[str, str] | None]] | None:
    """For each function: (name, paths of a returned dict literal) or (name, None) for a non-literal return."""
    tree = ast.parse(path.read_text())
    out: list[tuple[str, dict[str, str] | None]] = []
    for fn in funcs:
        node = next((n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == fn), None)
        if node is None:
            return None
        for ret in _own_returns(node):
            out.append((fn, _dict_paths(ret.value) if isinstance(ret.value, ast.Dict) else None))
    return out


def _covered(name: str, code: dict[str, str]) -> bool:
    """A contract field is grounded if the code has it, or a prefix of it is an opaque value (e.g. a call)."""
    if name in code:
        return True
    parts = re.split(r"(\[\]\.|\.)", name)
    prefix = ""
    for i in range(0, len(parts) - 1, 2):
        prefix += parts[i]
        if code.get(prefix) == "value":
            return True
        prefix += parts[i + 1]
    return False


def check_sources(sys_: System, c: Contract, m: dict[str, Any]) -> None:
    all_fields = {f["name"]: f for f in m.get("fields") or [] if isinstance(f, dict) and isinstance(f.get("name"), str)}
    where = f"message {m.get('name')}"
    for src in m.get("sources") or []:
        kinds = [k for k in src if k in ("json_schema", "pydantic", "code_dict")] if isinstance(src, dict) else []
        if len(kinds) != 1:
            sys_.add(c.path, "C011", f"{where}: a source needs exactly one of json_schema, pydantic, code_dict: {src!r}")
            continue
        kind, spec = kinds[0], str(src[kinds[0]])
        under = src.get("under")
        fields = {n[len(under) + 1:]: f for n, f in all_fields.items() if n.startswith(under + ".")} if under else all_fields
        path_s, _, sym = spec.partition("#")
        p = sys_.root / path_s
        if not p.is_file():
            sys_.add(c.path, "C011", f"{where}: source {spec!r} not found")
            continue
        try:
            if kind == "json_schema":
                _check_schema(sys_, c, where, fields, p, path_s)
            elif kind == "pydantic":
                _check_pydantic(sys_, c, where, fields, p, path_s, sym)
            else:
                _check_code_dict(sys_, c, where, fields, p, path_s, spec, sym)
        except (OSError, SyntaxError, ValueError, KeyError, IndexError, TypeError) as exc:
            sys_.add(c.path, "C011", f"{where}: cannot read source {spec!r}: {exc}")


def _check_schema(sys_: System, c: Contract, where: str, fields: dict[str, Any], p: Path, path_s: str) -> None:
    types, required, consts = schema_fields(p)
    for name, f in fields.items():
        if name not in types:
            sys_.add(c.path, "C011", f"{where}.{name}: not in {path_s}")
            continue
        if not types[name]:
            sys_.add(c.path, "C011", f"{where}.{name}: {path_s} gives it no single type; cannot check")
        elif types[name] != f.get("type"):
            sys_.add(c.path, "C011", f"{where}.{name}: type {f.get('type')} but {path_s} says {types[name]}")
        if name in consts and "const" in f and f["const"] != consts[name]:
            sys_.add(c.path, "C011", f"{where}.{name}: const {f['const']!r} but {path_s} says {consts[name]!r}")
    for name in sorted(required):
        if name not in fields and any(n.startswith(name + ".") for n in fields):
            continue  # an object is implied by its listed children
        if name not in fields:
            sys_.add(c.path, "C011", f"{where}: {path_s} requires {name!r}, missing from contract")
        elif not fields[name].get("required"):
            sys_.add(c.path, "C011", f"{where}.{name}: {path_s} requires it; mark required: true")


def _check_pydantic(sys_: System, c: Contract, where: str, fields: dict[str, Any], p: Path, path_s: str, sym: str) -> None:
    model = pydantic_fields(p, sym)
    if model is None:
        sys_.add(c.path, "C011", f"{where}: class {sym!r} not found in {path_s}")
        return
    for name in sorted(set(model) ^ set(fields)):
        side = "contract" if name in model else f"{path_s}#{sym}"
        sys_.add(c.path, "C011", f"{where}.{name}: missing from {side}")
    for name in sorted(set(model) & set(fields)):
        t, req = model[name]
        if t != fields[name].get("type"):
            sys_.add(c.path, "C011", f"{where}.{name}: type {fields[name].get('type')} but {sym} says {t or 'unknown'}")
        if req != fields[name].get("required"):
            sys_.add(c.path, "C011", f"{where}.{name}: required={fields[name].get('required')} but {sym} says {req}")


def _check_code_dict(sys_: System, c: Contract, where: str, fields: dict[str, Any], p: Path, path_s: str, spec: str, sym: str) -> None:
    found = code_dict_keys(p, sym.split(","))
    if not found:
        sys_.add(c.path, "C011", f"{where}: no function or no return found for {spec!r}")
        return
    for fn, code in found:
        if code is None:
            sys_.add(c.path, "C011", f"{where}: {path_s}#{fn} returns something other than a dict literal; cannot check")
            continue
        if "**" in code:
            sys_.add(c.path, "C011", f"{where}: {path_s}#{fn} returns a dict with ** spread; cannot check")
        for name in sorted(n for n in fields if not _covered(n, code)):
            sys_.add(c.path, "C011", f"{where}.{name}: missing from {path_s}#{fn}")
        for key, kind in sorted(code.items()):
            if key.endswith("**") or kind != "value" and any(k.startswith(key + ".") or k.startswith(key + "[].") for k in code):
                continue
            if key not in fields and not any(n.startswith(key + ".") or n.startswith(key + "[].") for n in fields):
                sys_.add(c.path, "C011", f"{where}.{key}: missing from contract (returned by {path_s}#{fn})")


# ---------- body tables ----------

TABLE_ROW = re.compile(r"^\|\s*`([^`]+)`\s*\|(.*)$")


def check_table(sys_: System, path: Path, body: str, heading: str | None, fields: list[dict[str, Any]], dictionary: bool = False) -> None:
    """The body table lists each front-matter field once, with the same type (and required flag for messages)."""
    lines = body.splitlines()
    if heading is not None:
        start = next((i for i, ln in enumerate(lines) if ln.strip() == heading), None)
        if start is None:
            sys_.add(path, "C012", f"missing section '{heading}'")
            return
        lines = lines[start + 1:]
        lines = lines[:next((i for i, ln in enumerate(lines) if ln.startswith("#")), len(lines))]
    label = "dictionary table" if dictionary else f"table under '{heading}'"
    rows: dict[str, list[str]] = {}
    for ln in lines:
        if (m := TABLE_ROW.match(ln)):
            if m.group(1) in rows:
                sys_.add(path, "C012", f"{label} lists {m.group(1)!r} twice")
            rows[m.group(1)] = [x.strip() for x in m.group(2).split("|")]
    want = {f.get("name"): f for f in fields}
    for n in sorted(set(want) - set(rows), key=str):
        sys_.add(path, "C012", f"{label} is missing {n!r}")
    for n in sorted(set(rows) - set(want)):
        sys_.add(path, "C012", f"{label} lists {n!r}, not in front matter")
    for n in sorted(set(rows) & set(want), key=str):
        cols, f = rows[n], want[n]
        if cols and cols[0] != f.get("type"):
            sys_.add(path, "C012", f"{label}: {n!r} type column says {cols[0]!r}, front matter says {f.get('type')!r}")
        if not dictionary and len(cols) > 1 and cols[1] != ("yes" if f.get("required") else "no"):
            sys_.add(path, "C012", f"{label}: {n!r} required column says {cols[1]!r}, front matter says {f.get('required')}")


# ---------- mermaid ----------

MERMAID = re.compile(r"```mermaid\n(.*?)```", re.S)
PARTICIPANT = re.compile(r"^\s*(?:participant|actor)\s+([\w.]+(?:-[\w.]+)*)(?:\s+as\s+(.+?))?\s*$")
ARROW = re.compile(r"^\s*([\w.]+(?:-[\w.]+)*)\s*(-->>|->>|--\)|-\)|-->|->|--x|-x)[+-]?\s*([\w.]+(?:-[\w.]+)*)\s*:\s*(.+?)\s*$")
ARROWISH = re.compile(r"\S\s*(--?>>?|--?\)|--?x)[+-]?\s*\S+\s*:")


def endpoint_matches(c: Contract | None, label: str) -> bool:
    parts = label.split()
    return c is not None and len(parts) >= 2 and any(
        e.get("method") == parts[0] and e.get("path") == parts[1] for e in c.data.get("endpoints") or [])


def check_mermaid(sys_: System, c: Contract) -> None:
    known = {x.id for x in sys_.contracts} | {e for x in sys_.contracts for e in x.data.get("externals") or []}
    all_messages = {m.get("name") for x in sys_.contracts for m in x.data.get("messages") or []}
    blocks = MERMAID.findall(c.body)
    if c.data.get("kind") == "service" and not blocks:
        sys_.add(c.path, "C010", "a service contract needs at least one Mermaid sequence diagram")
    for block in blocks:
        alias: dict[str, str] = {}
        for ln in block.splitlines():
            if (pm := PARTICIPANT.match(ln)):
                alias[pm.group(1)] = pm.group(2) or pm.group(1)
                if alias[pm.group(1)] not in known:
                    sys_.add(c.path, "C009", f"Mermaid participant {alias[pm.group(1)]!r} is not a contract or declared external")
                continue
            if not (am := ARROW.match(ln)):
                if ARROWISH.search(ln) and not ln.strip().startswith("%%"):
                    sys_.add(c.path, "C010", f"Mermaid line not understood: {ln.strip()!r}")
                continue
            src, arrow, dst, label = am.groups()
            src, dst = alias.get(src, src), alias.get(dst, dst)
            for n in {src, dst} - known:
                sys_.add(c.path, "C009", f"Mermaid participant {n!r} is not a contract or declared external")
            words = label.split()
            if not words:
                sys_.add(c.path, "C010", f"Mermaid arrow {src} {arrow} {dst} has no label")
                continue
            if arrow in ("-->>", "-->", "--x"):
                if not words[0].isdigit() or (len(words) > 1 and words[1] not in all_messages):
                    sys_.add(c.path, "C010", f"Mermaid reply '{label}' must be '<status> [<declared message>]'")
            elif arrow in ("-)", "--)"):
                producer = sys_.contract(src)
                if producer is None or words[0] not in (producer.data.get("produces") or []):
                    sys_.add(c.path, "C010", f"Mermaid event '{words[0]}' is not produced by {src!r}")
            elif words[0] not in all_messages and not endpoint_matches(sys_.contract(dst), label):
                sys_.add(c.path, "C010", f"Mermaid request '{label}' is not a declared message or an endpoint of {dst!r}")


# ---------- per contract + system ----------

def check_contract(sys_: System, c: Contract) -> None:
    names = [m.get("name") for m in c.data.get("messages") or []]
    for m in c.data.get("messages") or []:
        if m.get("kind") not in ("event", "request", "response"):
            sys_.add(c.path, "C001", f"message {m.get('name')!r}: kind must be event, request or response")
        for f in m.get("fields") or []:
            check_field(sys_, c, f"message {m.get('name')}", f)
        check_sources(sys_, c, m)
        check_table(sys_, c.path, c.body, f"### Message: {m.get('name')}", m.get("fields") or [])
    for e in c.data.get("endpoints") or []:
        for key in ("request", "response", "emits"):
            if e.get(key) and e[key] not in names:
                sys_.add(c.path, "C014", f"endpoint {e.get('id')!r}: {key} {e[key]!r} is not a declared message")
        for f in e.get("params") or []:
            check_field(sys_, c, f"endpoint {e.get('id')} param", f)
    for p in c.data.get("produces") or []:
        m = c.message(p)
        if m is None or m.get("kind") != "event":
            sys_.add(c.path, "C014", f"produces {p!r} but no event message of that name is declared")
    for cons in c.data.get("consumes") or []:
        for f in cons.get("fields") or []:
            check_field(sys_, c, f"consumes {cons.get('message')}", f)
        check_table(sys_, c.path, c.body, f"### Consumes: {cons.get('message')}", cons.get("fields") or [])
    check_mermaid(sys_, c)


def check_compatibility(sys_: System, consumer: Contract, cons: dict[str, Any]) -> None:
    msg = cons.get("message")
    producers = [p for p in sys_.contracts if msg in (p.data.get("produces") or [])]
    wanted = cons.get("from")
    if wanted:
        for pid in wanted:
            if pid not in {p.id for p in producers}:
                sys_.add(consumer.path, "C005", f"consumes {msg!r} from {pid!r}, which does not produce it")
        producers = [p for p in producers if p.id in wanted]
    elif not producers:
        sys_.add(consumer.path, "C005", f"consumes {msg!r} but no contract produces it")
    for p in producers:
        pf = {f.get("name"): f for f in (p.message(msg) or {}).get("fields") or []}
        for f in cons.get("fields") or []:
            name = f.get("name")
            have = pf.get(name)
            if have is None:
                if f.get("required"):
                    sys_.add(consumer.path, "C006", f"{msg}.{name}: required by {consumer.id} but missing from {p.id}'s {msg}")
                continue
            if have.get("type") != f.get("type"):
                sys_.add(consumer.path, "C007", f"{msg}.{name}: {consumer.id} expects {f.get('type')}, {p.id} produces {have.get('type')}")
            if have.get("ref", name) != f.get("ref", name):
                sys_.add(consumer.path, "C007", f"{msg}.{name}: dictionary ref {f.get('ref', name)!r} differs from {p.id}'s {have.get('ref', name)!r}")
            if f.get("required") and not have.get("required"):
                sys_.add(consumer.path, "C008", f"{msg}.{name}: required by {consumer.id} but optional in {p.id}")


def lint(root: Path | str = ".", contracts_dir: Path | str | None = None) -> System:
    sys_ = load_system(root, contracts_dir)
    check_dictionary(sys_)
    for c in sys_.contracts:
        check_contract(sys_, c)
    for c in sys_.contracts:
        for cons in c.data.get("consumes") or []:
            check_compatibility(sys_, c, cons)
    return sys_


def compatibility(sys_: System, producer: str, consumer: str) -> list[Finding]:
    """Findings for one producer -> consumer pair only (used by the MCP tool)."""
    cons = sys_.contract(consumer)
    if cons is None or sys_.contract(producer) is None:
        missing = consumer if cons is None else producer
        return [Finding(sys_.rel(sys_.contracts_dir), "C005", f"unknown contract {missing!r}")]
    scoped = System(root=sys_.root, contracts_dir=sys_.contracts_dir, dictionary=sys_.dictionary, contracts=sys_.contracts)
    for entry in cons.data.get("consumes") or []:
        named = producer in (entry.get("from") or [])
        if entry.get("from") and not named:
            continue
        if not named and entry.get("message") not in (sys_.contract(producer).data.get("produces") or []):
            continue  # this pair doesn't exchange that message
        check_compatibility(scoped, cons, dict(entry, **{"from": [producer]}))
    return scoped.findings
