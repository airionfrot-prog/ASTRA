#!/usr/bin/env python3
"""Проверка декларативной конфигурации предметных пакетов ASTRID (schema_version 1)."""

import json
import sys
from pathlib import Path

SCHEMA_VERSION = 1
PACK_COUNT = 16
PACK_IDS = (
    "ANAT-HN",
    "HIST-ORAL",
    "BIOMECH",
    "LAT",
    "LANG",
    "MED-HIST",
    "SAFETY",
    "RU-HIST",
    "BIOCHEM-ORAL",
    "PHYS-MF",
    "PHIL",
    "DENT-PROP",
    "PE",
    "CHEM-DENT",
    "PE-EL",
    "RU-SCI",
)
ALLOWED_SCOPES = (
    "library.read",
    "atlas.read",
    "notes.draft",
    "cards.propose",
    "calendar.read",
    "calendar.write",
    "templates.read",
)
TOP_LEVEL_FIELDS = ("schema_version", "packs")
PACK_FIELDS = (
    "id",
    "version",
    "title",
    "languages",
    "templates",
    "blocks",
    "skills",
    "assessment",
    "proposed_scopes",
    "required_sources",
    "dictionaries",
    "competencies",
    "lesson_modes",
    "first_result",
)
ASSESSMENT_FIELDS = ("verified_regions_only", "answer_modes")


class ValidationError(Exception):
    """Ошибка структуры или значений packs.json."""


def require_exact_keys(value, expected, where):
    if not isinstance(value, dict):
        raise ValidationError(f"{where}: ожидается объект")
    missing = [key for key in expected if key not in value]
    extra = [key for key in value if key not in expected]
    if missing:
        raise ValidationError(f"{where}: отсутствуют обязательные поля: {', '.join(missing)}")
    if extra:
        raise ValidationError(f"{where}: лишние поля: {', '.join(extra)}")


def require_non_empty_string(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{where}: ожидается непустая строка")
    return value


def require_string_list(value, where, minimum=1, maximum=None, unique=False):
    if not isinstance(value, list):
        raise ValidationError(f"{where}: ожидается массив строк")
    if len(value) < minimum:
        raise ValidationError(f"{where}: требуется не менее {minimum} элементов")
    if maximum is not None and len(value) > maximum:
        raise ValidationError(f"{where}: допускается не более {maximum} элементов")
    for index, item in enumerate(value):
        require_non_empty_string(item, f"{where}[{index}]")
    if unique and len(set(value)) != len(value):
        raise ValidationError(f"{where}: значения не должны повторяться")


def validate_pack(pack, index, seen):
    where = f"packs[{index}]"
    require_exact_keys(pack, PACK_FIELDS, where)

    pack_id = pack["id"]
    if not isinstance(pack_id, str) or pack_id not in PACK_IDS:
        raise ValidationError(f"{where}.id: недопустимый код; допустимы: {', '.join(PACK_IDS)}")
    if pack_id in seen:
        raise ValidationError(f"{where}.id: код {pack_id} уже встречался в packs[{seen[pack_id]}]")
    seen[pack_id] = index
    where = f"{where}({pack_id})"

    if pack["version"] != "1.0.0":
        raise ValidationError(f"{where}.version: ожидается строка '1.0.0'")
    require_non_empty_string(pack["title"], f"{where}.title")
    require_string_list(pack["languages"], f"{where}.languages")
    require_string_list(pack["templates"], f"{where}.templates")
    require_string_list(pack["blocks"], f"{where}.blocks")
    require_string_list(pack["skills"], f"{where}.skills")

    assessment = pack["assessment"]
    assessment_where = f"{where}.assessment"
    require_exact_keys(assessment, ASSESSMENT_FIELDS, assessment_where)
    if type(assessment["verified_regions_only"]) is not bool:
        raise ValidationError(f"{assessment_where}.verified_regions_only: ожидается boolean")
    require_string_list(assessment["answer_modes"], f"{assessment_where}.answer_modes")

    scopes_where = f"{where}.proposed_scopes"
    require_string_list(pack["proposed_scopes"], scopes_where, unique=True)
    unknown_scopes = sorted(set(pack["proposed_scopes"]) - set(ALLOWED_SCOPES))
    if unknown_scopes:
        raise ValidationError(f"{scopes_where}: недопустимые области доступа: {', '.join(unknown_scopes)}")

    require_string_list(pack["required_sources"], f"{where}.required_sources")
    require_string_list(pack["dictionaries"], f"{where}.dictionaries")
    require_string_list(pack["competencies"], f"{where}.competencies", minimum=1, maximum=3)
    require_string_list(pack["lesson_modes"], f"{where}.lesson_modes")
    require_non_empty_string(pack["first_result"], f"{where}.first_result")


def validate(data):
    require_exact_keys(data, TOP_LEVEL_FIELDS, "корень")
    if type(data["schema_version"]) is not int or data["schema_version"] != SCHEMA_VERSION:
        raise ValidationError(f"schema_version: ожидается целое число {SCHEMA_VERSION}")

    packs = data["packs"]
    if not isinstance(packs, list):
        raise ValidationError("packs: ожидается массив")
    if len(packs) != PACK_COUNT:
        raise ValidationError(f"packs: требуется ровно {PACK_COUNT} записей, получено {len(packs)}")

    seen = {}
    for index, pack in enumerate(packs):
        validate_pack(pack, index, seen)

    missing = [pack_id for pack_id in PACK_IDS if pack_id not in seen]
    if missing:
        raise ValidationError(f"packs: отсутствуют коды: {', '.join(missing)}")


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1:
        print("Использование: python validate.py [путь к packs.json]", file=sys.stderr)
        return 1
    path = Path(args[0]) if args else Path(__file__).resolve().parent / "packs.json"

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        validate(data)
    except OSError as exc:
        print(f"ОШИБКА: не удалось прочитать {path}: {exc}", file=sys.stderr)
        return 1
    except UnicodeDecodeError as exc:
        print(f"ОШИБКА: файл {path} не является корректным UTF-8: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"ОШИБКА: некорректный JSON в {path}: {exc}", file=sys.stderr)
        return 1
    except ValidationError as exc:
        print(f"ОШИБКА: {exc}", file=sys.stderr)
        return 1

    print("OK 16 packs")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(errors="replace")
    sys.exit(main())
