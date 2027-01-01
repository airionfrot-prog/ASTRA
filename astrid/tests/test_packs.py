import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / 'packages' / 'subject-packs'


def load_validator():
    path = PACKS / 'validate.py'
    spec = importlib.util.spec_from_file_location('astrid_pack_validator', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SubjectPacks(unittest.TestCase):
    def test_sixteen_declarative_packs(self):
        validator = load_validator()
        data = json.loads((PACKS / 'packs.json').read_text(encoding='utf8'))
        validator.validate(data)
        self.assertEqual(len(data['packs']), 16)
        self.assertEqual(len({p['id'] for p in data['packs']}), 16)
        for pack in data['packs']:
            self.assertEqual(pack['version'], '1.0.0')
            self.assertTrue(pack['competencies'])
            self.assertTrue(pack['first_result'])
            self.assertFalse(any(key in pack for key in ('code', 'entrypoint', 'script', 'url')))

    def test_validator_rejects_duplicate_code(self):
        validator = load_validator()
        data = json.loads((PACKS / 'packs.json').read_text(encoding='utf8'))
        data['packs'][1]['id'] = data['packs'][0]['id']
        with self.assertRaises(validator.ValidationError):
            validator.validate(data)


if __name__ == '__main__':
    unittest.main()
