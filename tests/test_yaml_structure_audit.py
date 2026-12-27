import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from yaml_structure_audit import audit_text, audit_file

ROOT = Path(__file__).resolve().parents[1]

class YamlAuditTests(unittest.TestCase):
    def test_valid_nested_mapping_sequence_and_multidocument(self):
        r = audit_text('name: app\nitems:\n  - id: 1\n  - id: 2\n---\nready: true\n')
        self.assertEqual((r.documents, r.issues), (2, []))

    def test_duplicate_top_level_key(self):
        r = audit_text('token: first\ntoken: second\n')
        self.assertEqual((r.issues[0].line, r.issues[0].code), (2, 'duplicate_key'))

    def test_distinct_yaml_key_tags_do_not_collide_in_python(self):
        r = audit_text('true: boolean\n1: integer\n')
        self.assertEqual((r.documents, r.issues), (1, []))

    def test_same_tag_numeric_keys_are_still_duplicates(self):
        r = audit_text('1: first\n01: second\n')
        self.assertEqual((r.issues[0].line, r.issues[0].code), (2, 'duplicate_key'))

    def test_nested_duplicate_key(self):
        r = audit_text('outer:\n  key: one\n  key: two\n')
        self.assertEqual((r.issues[0].line, r.issues[0].code), (3, 'duplicate_key'))

    def test_merge_key_override_is_valid(self):
        r = audit_text('base: &base\n  key: inherited\ncopy:\n  <<: *base\n  key: override\n')
        self.assertEqual(r.issues, [])

    def test_invalid_yaml_syntax(self):
        r = audit_text('items: [one, two\n')
        self.assertEqual(r.issues[0].code, 'invalid_yaml')
        self.assertGreaterEqual(r.issues[0].line, 1)

    def test_unhashable_mapping_key_is_sanitized_error(self):
        r = audit_text('? [a, b]\n: value\n')
        self.assertEqual(r.issues[0].code, 'invalid_yaml')

    def test_no_values_or_key_text_in_output(self):
        r = audit_text('password: TOP-SECRET\npassword: SECOND-SECRET\n')
        output = json.dumps(r.__dict__, default=lambda x: x.__dict__)
        self.assertNotIn('TOP-SECRET', output)
        self.assertNotIn('SECOND-SECRET', output)

    def test_safe_loader_rejects_python_object_tags(self):
        r = audit_text('!!python/object/apply:os.system [echo unsafe]\n')
        self.assertEqual(r.issues[0].code, 'invalid_yaml')

    def test_deep_nesting_reports_parser_limit_without_traceback_or_values(self):
        text = 'private_value: ' + '[' * 1500 + 'TOP-SECRET' + ']' * 1500
        r = audit_text(text)
        self.assertEqual((r.issues[0].line, r.issues[0].code), (None, 'parser_limit'))

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'deep.yaml'
            path.write_text(text, encoding='utf-8')
            result = subprocess.run(
                [sys.executable, str(ROOT / 'yaml_structure_audit.py'), str(path)],
                capture_output=True, text=True, errors='replace'
            )
            self.assertEqual(result.returncode, 1)
            self.assertIsNone(json.loads(result.stdout)['issues'][0]['line'])
            self.assertNotIn('Traceback', result.stdout + result.stderr)
            self.assertNotIn('TOP-SECRET', result.stdout + result.stderr)

    def test_bom_utf8_and_source_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'config.yaml'; data = b'\xef\xbb\xbfname: valid\n'
            p.write_bytes(data)
            self.assertEqual(audit_file(p).issues, [])
            self.assertEqual(p.read_bytes(), data)

    def test_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'bad.yaml'; p.write_bytes(b'name: \xff')
            with self.assertRaises(UnicodeDecodeError):
                audit_file(p)

    def test_cli_status_and_sanitized_output(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / 'good.yaml'; bad = Path(td) / 'bad.yaml'
            good.write_text('a: 1\n', encoding='utf-8')
            bad.write_text('password: DO-NOT-LEAK\npassword: HIDDEN\n', encoding='utf-8')
            g = subprocess.run([sys.executable, str(ROOT / 'yaml_structure_audit.py'), str(good)], capture_output=True, text=True, errors='replace')
            b = subprocess.run([sys.executable, str(ROOT / 'yaml_structure_audit.py'), str(bad)], capture_output=True, text=True, errors='replace')
            self.assertEqual((g.returncode, b.returncode), (0, 1))
            self.assertNotIn('DO-NOT-LEAK', b.stdout)

if __name__ == '__main__':
    unittest.main()
