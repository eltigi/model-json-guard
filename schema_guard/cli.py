'''Command line entry point for the model response guard.'''

import argparse
import json
import sys
from pathlib import Path

from .quarantine import Quarantine
from .schema import SchemaError, load_schema, validate


def iter_records(path):
    '''Yield (line number, record, parse error) for every non-empty line.'''
    with Path(path).open(encoding='utf-8') as handle:
        for line_no, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                yield line_no, json.loads(stripped), None
            except json.JSONDecodeError as exc:
                yield line_no, None, f'invalid json: {exc}'


def build_parser():
    parser = argparse.ArgumentParser(
        prog='schema-guard',
        description='Validate model JSON responses against a schema and quarantine bad rows.',
    )
    parser.add_argument('responses', type=Path, help='JSONL file with one model response per line')
    parser.add_argument('--schema', type=Path, required=True, help='JSON Schema document')
    parser.add_argument('--quarantine', type=Path, default=Path('quarantine.db'), help='SQLite file for rejected rows')
    parser.add_argument('--report', action='store_true', help='print one line per validation error')
    return parser


def run(args):
    try:
        schema = load_schema(args.schema)
    except SchemaError as exc:
        print(f'schema error: {exc}', file=sys.stderr)
        return 2

    valid = 0
    invalid = 0
    with Quarantine(args.quarantine) as store:
        for line_no, record, parse_error in iter_records(args.responses):
            if parse_error is not None:
                errors = [{'path': '/', 'message': parse_error}]
                store.add(line_no, {'unparsed': True}, errors)
                invalid += 1
                if args.report:
                    print(f'line {line_no} /: {parse_error}')
                continue
            errors = validate(record, schema)
            if not errors:
                valid += 1
                continue
            store.add(line_no, record, errors)
            invalid += 1
            if args.report:
                for error in errors:
                    location = error['path']
                    message = error['message']
                    print(f'line {line_no} {location}: {message}')
        quarantined = store.count()
    print(f'valid={valid} invalid={invalid} quarantined={quarantined}')
    return 1 if invalid else 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    return run(args)


if __name__ == '__main__':
    raise SystemExit(main())
