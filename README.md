# YAML Structure Audit

Validate YAML syntax and reject duplicate mapping keys at any nesting level. Uses PyYAML `SafeLoader`; it does not construct arbitrary Python objects. Findings include only line numbers and issue codes, not source keys or values. Input is read only. Python 3.11+.

## Install and run

```powershell
python -m pip install PyYAML
python yaml_structure_audit.py .\config.yaml
python -m unittest discover -s tests -v
```

The parser supports multiple YAML documents. Exit codes: `0` valid, `1` invalid YAML or duplicate key, `2` input read/encoding error. The only runtime dependency is PyYAML.

Inputs deeper than the parser can process return a `parser_limit` issue with no source line rather than an uncaught recursion traceback.

## License

MIT. See [LICENSE](LICENSE).
