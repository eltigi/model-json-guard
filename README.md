# model-json-guard

model-json-guard checks JSONL responses produced by a language model against a
JSON Schema document and moves every rejected row into a SQLite quarantine
table. The validator implements the subset of the vocabulary that appears
when a decoder is constrained: `type`, `required`, `properties`, `items`,
`enum`, `minimum`, `maximum`, `minLength`, `maxLength` and
`additionalProperties`. Errors carry JSON pointers, so a failing field can be
traced back to the offending response.

## Quick start

    python -m schema_guard.cli responses.jsonl --schema out.schema.json --quarantine quarantine.db --report

The command walks the file once. Valid rows are counted, invalid rows are
stored with their error list and a UTC capture timestamp. Exit status is 0
when everything validated, 1 when at least one row was quarantined and 2 when
the schema document itself cannot be parsed.

## Flags

| Flag | Default | Purpose |
| --- | --- | --- |
| `responses` | required | JSONL input, one response per line |
| `--schema` | required | JSON Schema file applied to every row |
| `--quarantine` | `quarantine.db` | SQLite database receiving rejected rows |
| `--report` | off | Print one line per validation error |

## Sample run

Given `responses.jsonl`:

```json
{"event": "invoice.paid", "id": 41, "attempt": 1}
{"event": "invoice.paid", "attempt": 1}
{"event": 7, "id": 42}
```

and a schema that requires `event` and `id` and forbids unknown keys:

```
$ python -m schema_guard.cli responses.jsonl --schema out.schema.json --report
line 2 /id: missing required field
line 3 /event: expected string
valid=1 invalid=2 quarantined=2
```

## Quarantine layout

The database holds one table, `quarantine`, with the columns `line_no`,
`payload`, `errors` and `captured_at`. `payload` keeps the original record as
JSON text so it can be replayed after the schema is corrected.

## Development

    python -m unittest discover -s tests -v
    python -m py_compile schema_guard/*.py

## Limitations

Only the listed keywords are honoured; `oneOf`, `anyOf`, `$ref` and remote
schema resolution are out of scope. Blank lines in the input are skipped and
never counted as records.
