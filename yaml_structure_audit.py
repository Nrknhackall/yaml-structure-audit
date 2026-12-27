"""Safe YAML syntax and duplicate mapping-key audit."""
from __future__ import annotations
import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
import yaml
from yaml.constructor import ConstructorError

@dataclass
class Issue:
    line: int | None
    code: str

@dataclass
class Report:
    path: str
    documents: int
    issues: list[Issue]

class UniqueKeySafeLoader(yaml.SafeLoader):
    """SafeLoader variant that rejects duplicate keys at every mapping level."""
    def construct_mapping(self, node, deep=False):
        if not isinstance(node, yaml.MappingNode):
            raise ConstructorError(None, None, "expected mapping", node.start_mark)
        seen: set[tuple[str, object]] = set()
        for key_node, _value_node in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue  # Merge-provided keys may be explicitly overridden.
            key = self.construct_object(key_node, deep=deep)
            # YAML key equality includes the resolved tag. Python compares
            # bool and int values as equal, even though YAML treats their
            # distinct tags as distinct keys.
            identity = (key_node.tag, key)
            try:
                duplicate = identity in seen
                seen.add(identity)
            except TypeError:
                raise ConstructorError("while constructing a mapping", node.start_mark,
                                       "found an unhashable key", key_node.start_mark)
            if duplicate:
                raise ConstructorError("while constructing a mapping", node.start_mark,
                                       "found duplicate key", key_node.start_mark)
        return super().construct_mapping(node, deep=deep)

def audit_text(text: str, path: str = "<input>") -> Report:
    issues: list[Issue] = []
    documents = 0
    try:
        for _document in yaml.load_all(text, Loader=UniqueKeySafeLoader):
            documents += 1
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None) or getattr(exc, "context_mark", None)
        line = mark.line + 1 if mark is not None else 1
        code = "duplicate_key" if "duplicate key" in str(exc).lower() else "invalid_yaml"
        issues.append(Issue(line, code))
    except RecursionError:
        issues.append(Issue(None, "parser_limit"))
    return Report(path, documents, issues)

def audit_file(path: Path) -> Report:
    return audit_text(path.read_text(encoding="utf-8-sig", errors="strict"), str(path))

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Validate YAML syntax and duplicate keys using SafeLoader.")
    parser.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        report = audit_file(args.file)
    except UnicodeError:
        print("error: input is not valid UTF-8", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: cannot read input ({exc.__class__.__name__})", file=sys.stderr)
        return 2
    print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    return 1 if report.issues else 0

if __name__ == "__main__":
    raise SystemExit(main())
