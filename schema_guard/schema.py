'''Subset JSON Schema validation for model responses.'''

import json
from pathlib import Path

TYPE_CHECKS = {
    'object': lambda value: isinstance(value, dict),
    'array': lambda value: isinstance(value, list),
    'string': lambda value: isinstance(value, str),
    'integer': lambda value: isinstance(value, int) and not isinstance(value, bool),
    'number': lambda value: isinstance(value, (int, float)) and not isinstance(value, bool),
    'boolean': lambda value: isinstance(value, bool),
    'null': lambda value: value is None,
}


class SchemaError(ValueError):
    '''Raised when the schema document cannot be used.'''


def load_schema(path):
    text = Path(path).read_text(encoding='utf-8')
    try:
        schema = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaError(f'schema is not valid JSON: {exc}') from exc
    if not isinstance(schema, dict):
        raise SchemaError('schema root must be a JSON object')
    return schema


def _pointer(parts):
    if not parts:
        return '/'
    return '/' + '/'.join(str(part) for part in parts)


def _check_type(value, expected, parts, errors):
    names = expected if isinstance(expected, list) else [expected]
    checks = [TYPE_CHECKS[name] for name in names if name in TYPE_CHECKS]
    if checks and not any(check(value) for check in checks):
        errors.append({'path': _pointer(parts), 'message': f'expected {expected}'})
        return False
    return True


def validate(value, schema, parts=None):
    parts = list(parts or [])
    errors = []
    expected = schema.get('type')
    if expected is not None and not _check_type(value, expected, parts, errors):
        return errors

    enum = schema.get('enum')
    if enum is not None and value not in enum:
        errors.append({'path': _pointer(parts), 'message': 'value not in enum'})

    if isinstance(value, str):
        minimum = schema.get('minLength')
        if minimum is not None and len(value) < minimum:
            errors.append({'path': _pointer(parts), 'message': f'shorter than {minimum}'})
        maximum = schema.get('maxLength')
        if maximum is not None and len(value) > maximum:
            errors.append({'path': _pointer(parts), 'message': f'longer than {maximum}'})

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        low = schema.get('minimum')
        if low is not None and value < low:
            errors.append({'path': _pointer(parts), 'message': f'below minimum {low}'})
        high = schema.get('maximum')
        if high is not None and value > high:
            errors.append({'path': _pointer(parts), 'message': f'above maximum {high}'})

    if isinstance(value, dict):
        for key in schema.get('required', []):
            if key not in value:
                errors.append({'path': _pointer(parts + [key]), 'message': 'missing required field'})
        properties = schema.get('properties', {})
        for key, subschema in properties.items():
            if key in value:
                errors.extend(validate(value[key], subschema, parts + [key]))
        if schema.get('additionalProperties') is False:
            for key in value:
                if key not in properties:
                    errors.append({'path': _pointer(parts + [key]), 'message': 'unexpected field'})

    if isinstance(value, list):
        items = schema.get('items')
        if isinstance(items, dict):
            for index, item in enumerate(value):
                errors.extend(validate(item, items, parts + [index]))

    return errors
