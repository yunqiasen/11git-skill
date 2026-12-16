#!/usr/bin/env python3
"""
Skill Packager - Creates a distributable .skill file of a skill folder

Usage:
    python -m scripts.package_skill <path/to/skill-folder> [output-directory]
    python -m scripts.package_skill <path/to/skill-folder> --dry-run
    python -m scripts.package_skill <path/to/skill-folder> --include .venv --include node_modules

Example:
    python -m scripts.package_skill skills/public/my-skill
    python -m scripts.package_skill skills/public/my-skill ./dist
    python -m scripts.package_skill skills/public/my-skill --dry-run
    python -m scripts.package_skill skills/public/my-skill --include .venv
"""

import argparse
import fnmatch
import sys
import zipfile
from pathlib import Path
from scripts.quick_validate import validate_skill

# Patterns to exclude when packaging skills.
EXCLUDE_DIRS = {
    "__pycache__", "node_modules", ".venv", "venv",
    ".idea", ".vscode",
    "dist", "build", ".eggs",
    "evals",
}
EXCLUDE_GLOBS = {"*.pyc", "*.pyo", "*.log", "*.egg-info", "*.tmp", "*.swp", "*.swo"}
EXCLUDE_FILES = {".DS_Store", "Thumbs.db", ".env", "cookies.json"}


def should_exclude(rel_path: Path, includes: set = None) -> bool:
    """Check if a path should be excluded from packaging.

    Args:
        rel_path: Path relative to skill_path.parent
        includes: Set of dir/file names to force-include even if they match
                  an exclude rule. Any path component matching an include
                  entry causes the entire path to be kept.
    """
    includes = includes or set()
    parts = rel_path.parts
    # Include override: if any path component matches, keep the file
    if any(part in includes for part in parts):
        return False
    if any(part in EXCLUDE_DIRS for part in parts):
        return True
    name = rel_path.name
    if name in EXCLUDE_FILES:
        return True
    return any(fnmatch.fnmatch(name, pat) for pat in EXCLUDE_GLOBS)


def package_skill(skill_path, output_dir=None, includes=None, dry_run=False):
    """
    Package a skill folder into a .skill file.

    Args:
        skill_path: Path to the skill folder
        output_dir: Optional output directory for the .skill file (defaults to current directory)
        includes: Optional set of dir/file names to force-include
        dry_run: If True, preview what would be packaged without creating the file

    Returns:
        Path to the created .skill file, or None if error.
        In dry_run mode, returns the list of files that would be packaged.
    """
    skill_path = Path(skill_path).resolve()
    includes = set(includes) if includes else set()

    # Validate skill folder exists
    if not skill_path.exists():
        print(f"❌ Error: Skill folder not found: {skill_path}")
        return None

    if not skill_path.is_dir():
        print(f"❌ Error: Path is not a directory: {skill_path}")
        return None

    # Validate SKILL.md exists
    skill_md = skill_path / "SKILL.md"
    if not skill_md.exists():
        print(f"❌ Error: SKILL.md not found in {skill_path}")
        return None

    # Run validation before packaging
    print("🔍 Validating skill...")
    valid, message = validate_skill(skill_path)
    if not valid:
        print(f"❌ Validation failed: {message}")
        print("   Please fix the validation errors before packaging.")
        return None
    print(f"✅ {message}\n")

    # Collect files and exclusions
    included_files = []
    excluded_entries = []
    seen_excluded_dirs = set()

    for file_path in sorted(skill_path.rglob('*')):
        if not file_path.is_file():
            continue
        arcname = file_path.relative_to(skill_path.parent)
        if should_exclude(arcname, includes):
            # For dry-run output, show excluded directories once rather than every file
            parts = arcname.parts
            excluded_dir = None
            for part in parts:
                if part in EXCLUDE_DIRS and part not in includes:
                    # Find the full path up to and including this dir
                    idx = parts.index(part)
                    excluded_dir = str(Path(*parts[: idx + 1])) + "/"
                    break
            if excluded_dir and excluded_dir not in seen_excluded_dirs:
                seen_excluded_dirs.add(excluded_dir)
                excluded_entries.append(excluded_dir)
            elif not excluded_dir:
                excluded_entries.append(str(arcname))
        else:
            included_files.append((file_path, arcname))

    if dry_run:
        print(f"📦 Dry run for: {skill_path.name}\n")
        for _, arcname in included_files:
            print(f"  + {arcname}")
        for entry in excluded_entries:
            print(f"  - {entry:30s} (excluded: default)")
        print(f"\nTotal: {len(included_files)} files would be packaged")
        return [arcname for _, arcname in included_files]

    # Determine output location
    skill_name = skill_path.name
    if output_dir:
        output_path = Path(output_dir).resolve()
        output_path.mkdir(parents=True, exist_ok=True)
    else:
        output_path = Path.cwd()

    skill_filename = output_path / f"{skill_name}.skill"

    # Create the .skill file (zip format)
    try:
        with zipfile.ZipFile(skill_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file_path, arcname in included_files:
                zipf.write(file_path, arcname)
                print(f"  Added: {arcname}")
            for entry in excluded_entries:
                print(f"  Skipped: {entry}")

        print(f"\n✅ Successfully packaged skill to: {skill_filename}")
        return skill_filename

    except Exception as e:
        print(f"❌ Error creating .skill file: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Package a skill folder into a distributable .skill file",
    )
    parser.add_argument("skill_path", help="Path to the skill folder")
    parser.add_argument("output_dir", nargs="?", default=None, help="Output directory for the .skill file")
    parser.add_argument("--include", action="append", default=[],
                        help="Force-include a dir/file name that would otherwise be excluded (repeatable)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview what would be packaged without creating the file")
    args = parser.parse_args()

    print(f"📦 Packaging skill: {args.skill_path}")
    if args.output_dir:
        print(f"   Output directory: {args.output_dir}")
    if args.include:
        print(f"   Force-including: {', '.join(args.include)}")
    if args.dry_run:
        print("   Mode: dry run")
    print()

    result = package_skill(args.skill_path, args.output_dir,
                           includes=args.include, dry_run=args.dry_run)

    if result:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
