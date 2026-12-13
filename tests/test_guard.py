import json
import tempfile
import unittest
from pathlib import Path

from schema_guard.cli import main
from schema_guard.schema import SchemaError, load_schema, validate

SCHEMA = {
    'type': 'object',
    'required': ['event', 'id'],
    'properties': {
        'event': {'type': 'string', 'minLength': 1},
        'id': {'type': 'integer'},
        'attempt': {'type': 'integer', 'minimum': 0},
        'tags': {'type': 'array', 'items': {'type': 'string'}},
    },
    'additionalProperties': False,
}


class ValidateTest(unittest.TestCase):
    def test_accepts_valid_payload(self):
        record = {'event': 'invoice.paid', 'id': 7, 'tags': ['billing']}
        self.assertEqual(validate(record, SCHEMA), [])

    def test_reports_missing_required_field(self):
        errors = validate({'event': 'invoice.paid'}, SCHEMA)
        self.assertEqual(errors, [{'path': '/id', 'message': 'missing required field'}])

    def test_reports_unexpected_field(self):
        errors = validate({'event': 'a', 'id': 1, 'extra': True}, SCHEMA)
        self.assertEqual(errors, [{'path': '/extra', 'message': 'unexpected field'}])

    def test_reports_nested_item_type(self):
        errors = validate({'event': 'a', 'id': 1, 'tags': [1]}, SCHEMA)
        self.assertEqual(errors[0]['path'], '/tags/0')

    def test_stops_at_type_mismatch(self):
        errors = validate({'event': 5, 'id': 1}, SCHEMA)
        self.assertEqual(errors, [{'path': '/event', 'message': 'expected string'}])

    def test_checks_numeric_bounds(self):
        errors = validate({'event': 'a', 'id': 1, 'attempt': -1}, SCHEMA)
        self.assertEqual(errors[0]['message'], 'below minimum 0')

    def test_load_schema_rejects_broken_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'broken.json'
            path.write_text('{', encoding='utf-8')
            with self.assertRaises(SchemaError):
                load_schema(path)

    def test_load_schema_rejects_non_object_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'list.json'
            path.write_text('[]', encoding='utf-8')
            with self.assertRaises(SchemaError):
                load_schema(path)


class CliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.schema_path = self.root / 'schema.json'
        self.schema_path.write_text(json.dumps(SCHEMA), encoding='utf-8')
        self.db_path = self.root / 'quarantine.db'

    def tearDown(self):
        self._tmp.cleanup()

    def _responses(self, rows):
        path = self.root / 'responses.jsonl'
        body = '\n'.join(json.dumps(row) for row in rows) + '\n'
        path.write_text(body, encoding='utf-8')
        return path

    def test_valid_file_exits_zero(self):
        path = self._responses([{'event': 'invoice.paid', 'id': 1}])
        code = main([str(path), '--schema', str(self.schema_path), '--quarantine', str(self.db_path)])
        self.assertEqual(code, 0)

    def test_invalid_rows_are_quarantined(self):
        path = self._responses([
            {'event': 'invoice.paid', 'id': 1},
            {'event': '', 'id': 2},
            {'event': 'invoice.paid'},
        ])
        code = main([str(path), '--schema', str(self.schema_path), '--quarantine', str(self.db_path)])
        self.assertEqual(code, 1)
        self.assertTrue(self.db_path.exists())

    def test_broken_schema_exits_two(self):
        broken = self.root / 'broken.json'
        broken.write_text('{', encoding='utf-8')
        path = self._responses([{'event': 'a', 'id': 1}])
        code = main([str(path), '--schema', str(broken), '--quarantine', str(self.db_path)])
        self.assertEqual(code, 2)
