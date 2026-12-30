from collections import defaultdict
from pathlib import Path

import normalize_tags
from generate_tags import sanitize_filename

CONTENTS_DIR = Path(__file__).resolve().parent.parent / "contents"


def test_tag_paths_do_not_differ_only_by_case():
    """docs/tags/AI and docs/tags/ai overwrite each other on macOS builds."""
    variants = defaultdict(set)
    for path in normalize_tags.iter_markdown_files(CONTENTS_DIR):
        match = normalize_tags.FRONTMATTER_RE.match(path.read_text(encoding="utf-8"))
        section = normalize_tags.find_tags_section(match.group(1)) if match else None
        for tag in section.tags if section else []:
            name = sanitize_filename(tag)
            variants[name.casefold()].add(name)

    collisions = [sorted(names) for names in variants.values() if len(names) > 1]

    assert variants
    assert collisions == [], "add a rule to consolidate_tags.py, then run normalize_tags.py --apply"
