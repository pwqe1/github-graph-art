#!/usr/bin/env python3
"""Draw custom text on any year of your GitHub contribution graph.

Zero external dependencies — requires only Python 3 and Git.
Run with no arguments for a guided interactive prompt, or pass CLI flags.
"""

from __future__ import annotations

import argparse
import datetime
import os
import random
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from fonts import render_text

DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
VALID_STYLES = ("mixed", "solid", "gradient")
BG_DENSITY = 0.18
HALO_WEEKS = 1


def level_commit_counts(intensity: int) -> dict[str, int]:
    """Map GitHub shade levels 1-4 to daily commit counts for a given max intensity."""
    if intensity < 1:
        raise ValueError("Intensity must be at least 1.")
    return {
        "1": max(1, round(intensity * 0.12)),
        "2": max(1, round(intensity * 0.40)),
        "3": max(1, round(intensity * 0.65)),
        "4": intensity,
    }


def compute_year_layout(year: int, grid_width: int) -> tuple[datetime.date, int]:
    """Return (start_sunday, total_full_weeks) centered inside the given year."""
    jan1 = datetime.date(year, 1, 1)
    # weekday(): Mon=0 .. Sun=6 -> days until Sunday = (6 - weekday) % 7
    first_sun = jan1 + datetime.timedelta(days=(6 - jan1.weekday()) % 7)

    dec31 = datetime.date(year, 12, 31)
    # days back to Saturday: Saturday is weekday 5
    last_sat = dec31 - datetime.timedelta(days=(dec31.weekday() - 5) % 7)

    full_weeks = (last_sat - first_sun).days // 7 + 1
    if grid_width > full_weeks:
        raise ValueError(
            f"Text is {grid_width} weeks wide, which exceeds the {full_weeks} full weeks in {year}. "
            "Try shorter text or pass --spacing 1."
        )

    offset_weeks = (full_weeks - grid_width) // 2
    start_sunday = first_sun + datetime.timedelta(weeks=offset_weeks)
    return start_sunday, full_weeks


def assign_shades(grid: list[str], style: str = "mixed", seed: int = 42) -> list[str]:
    """Convert a 7-row binary '#' / '.' grid into shade digits ('2', '3', '4', '.')."""
    if style not in VALID_STYLES:
        raise ValueError(f"Unknown style {style!r}. Choose from: {', '.join(VALID_STYLES)}")

    height = len(grid)
    width = len(grid[0])
    out = [["." for _ in range(width)] for _ in range(height)]

    if style == "solid":
        for r in range(height):
            for c in range(width):
                if grid[r][c] == "#":
                    out[r][c] = "4"
        return ["".join(row) for row in out]

    if style == "gradient":
        wave = ["2", "3", "4", "3", "2"]
        has_four = False
        lit_positions: list[tuple[int, int]] = []
        for r in range(height):
            for c in range(width):
                if grid[r][c] == "#":
                    lit_positions.append((r, c))
                    lvl = wave[(c + r) % len(wave)]
                    if lvl == "4":
                        has_four = True
                    out[r][c] = lvl
        if lit_positions and not has_four:
            r0, c0 = lit_positions[len(lit_positions) // 2]
            out[r0][c0] = "4"
        return ["".join(row) for row in out]

    # style == "mixed": deterministic blend (~40% L2, ~45% L3, ~15% L4) without clumping L4
    rng = random.Random(seed)
    lit_positions = []
    for c in range(width):
        for r in range(height):
            if grid[r][c] != "#":
                continue
            lit_positions.append((r, c))
            neighbors = [
                out[nr][nc]
                for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))
                if 0 <= nr < height and 0 <= nc < width
            ]
            roll = rng.random()
            if roll < 0.40:
                out[r][c] = "2"
            elif roll < 0.85 or "4" in neighbors:
                out[r][c] = "3"
            else:
                out[r][c] = "4"

    # Guarantee at least one Level 4 pixel so GitHub anchors the full color scale
    if lit_positions and not any("4" in row for row in out):
        r0, c0 = rng.choice(lit_positions)
        out[r0][c0] = "4"

    return ["".join(row) for row in out]


def build_schedule(
    shade_grid: list[str],
    year: int,
    intensity: int,
    include_bg: bool = False,
    seed: int = 42,
) -> tuple[list[tuple[datetime.date, int, str]], datetime.date, datetime.date, dict[str, int]]:
    """Build chronological list of (date, commit_count, label) tuples."""
    grid_width = len(shade_grid[0])
    start_sunday, _ = compute_year_layout(year, grid_width)
    end_date = start_sunday + datetime.timedelta(days=(grid_width - 1) * 7 + 6)
    targets = level_commit_counts(intensity)

    schedule: list[tuple[datetime.date, int, str]] = []
    level_counts = {"1": 0, "2": 0, "3": 0, "4": 0}

    for col in range(grid_width):
        for row in range(7):
            level = shade_grid[row][col]
            if level == ".":
                continue
            d = start_sunday + datetime.timedelta(days=col * 7 + row)
            level_counts[level] += 1
            schedule.append((d, targets[level], f"L{level}"))

    if include_bg:
        halo_start = start_sunday - datetime.timedelta(weeks=HALO_WEEKS)
        halo_end = end_date + datetime.timedelta(weeks=HALO_WEEKS)
        rng = random.Random(seed + 1000)
        bg_end = min(datetime.date(year, 12, 31), datetime.date.today() - datetime.timedelta(days=1))
        current = datetime.date(year, 1, 1)
        while current <= bg_end:
            if not (halo_start <= current <= halo_end):
                if rng.random() < BG_DENSITY:
                    level_counts["1"] += 1
                    schedule.append((current, targets["1"], "bg"))
            current += datetime.timedelta(days=1)

    schedule.sort(key=lambda item: item[0])
    return schedule, start_sunday, end_date, level_counts


def _supports_unicode_blocks() -> bool:
    enc = sys.stdout.encoding or "ascii"
    try:
        "░▒▓█".encode(enc)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def format_preview(shade_grid: list[str]) -> str:
    """Format a 7-row shade grid for terminal display with automatic ASCII fallback."""
    if _supports_unicode_blocks():
        palette = {".": "·", "1": "░", "2": "▒", "3": "▓", "4": "█"}
    else:
        palette = {".": ".", "1": "1", "2": "2", "3": "3", "4": "4"}

    lines = []
    for r, row in enumerate(shade_grid):
        rendered = "".join(palette[ch] for ch in row)
        lines.append(f"{DAY_NAMES[r]}: {rendered}")
    return "\n".join(lines)


def get_git_config(key: str) -> str:
    result = subprocess.run(
        ["git", "config", key],
        capture_output=True,
        text=True,
        check=False,
    )
    value = result.stdout.strip()
    if result.returncode != 0 or not value:
        raise RuntimeError(
            f"Git '{key}' is not configured. Set it with:\n"
            f'  git config --global {key} "your_value"'
        )
    return value


def get_git_remotes(repo_dir: Path) -> list[tuple[str, str]]:
    if not (repo_dir / ".git").exists():
        return []
    result = subprocess.run(
        ["git", "remote"],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    remotes: list[tuple[str, str]] = []
    for name in result.stdout.splitlines():
        name = name.strip()
        if not name:
            continue
        url_res = subprocess.run(
            ["git", "remote", "get-url", name],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if url_res.returncode == 0 and url_res.stdout.strip():
            remotes.append((name, url_res.stdout.strip()))
    return remotes


def remove_readonly_and_rmtree(path: Path) -> None:
    def on_rm_error(func, target_path, _exc_info):
        os.chmod(target_path, stat.S_IWRITE)
        func(target_path)

    shutil.rmtree(path, onerror=on_rm_error)


def _generated_readme(text: str, year: int, style: str, shade_grid: list[str]) -> bytes:
    body = (
        f"# Contribution Graph Art — `{text}` ({year})\n\n"
        f"Generated with `github-graph-art` using style **`{style}`**.\n\n"
        "```text\n"
        + "\n".join(f"{DAY_NAMES[r]}: {row}" for r, row in enumerate(shade_grid))
        + "\n```\n\n"
        "Delete this repository on GitHub at any time to remove these squares from your graph.\n"
    )
    return body.encode("utf-8")


def generate_repo(
    out_dir: Path,
    schedule: list[tuple[datetime.date, int, str]],
    author_name: str,
    author_email: str,
    text: str,
    year: int,
    style: str,
    shade_grid: list[str],
    force: bool = False,
) -> list[tuple[str, str]]:
    """Create a clean Git repo at out_dir with backdated commits on branch 'main'."""
    out_dir = out_dir.resolve()
    remotes: list[tuple[str, str]] = []

    if out_dir.exists():
        if not force:
            raise FileExistsError(
                f"Output directory already exists: {out_dir}\n"
                "Choose a different --out folder or pass --force to rebuild it (preserves remotes)."
            )
        remotes = get_git_remotes(out_dir)
        git_dir = out_dir / ".git"
        if git_dir.exists():
            remove_readonly_and_rmtree(git_dir)
    else:
        out_dir.mkdir(parents=True, exist_ok=True)

    subprocess.run(["git", "init", "-b", "main"], cwd=out_dir, check=True, capture_output=True)
    for name, url in remotes:
        subprocess.run(["git", "remote", "add", name, url], cwd=out_dir, check=True, capture_output=True)

    readme_bytes = _generated_readme(text, year, style, shade_grid)
    chunks: list[bytes] = []
    first_commit = True

    for commit_date, count, label in schedule:
        base_dt = datetime.datetime(
            commit_date.year,
            commit_date.month,
            commit_date.day,
            12,
            0,
            0,
            tzinfo=datetime.timezone.utc,
        )
        for i in range(count):
            dt = base_dt + datetime.timedelta(seconds=i)
            unix_ts = int(dt.timestamp())
            ident = f"{author_name} <{author_email}> {unix_ts} +0000"
            message = f"{label} {commit_date.isoformat()} ({i + 1}/{count})\n".encode("utf-8")

            chunks.append(b"commit refs/heads/main\n")
            chunks.append(f"author {ident}\n".encode("utf-8"))
            chunks.append(f"committer {ident}\n".encode("utf-8"))
            chunks.append(f"data {len(message)}\n".encode("utf-8"))
            chunks.append(message)
            chunks.append(b"\n")

            if first_commit:
                chunks.append(b"M 100644 inline README.md\n")
                chunks.append(f"data {len(readme_bytes)}\n".encode("utf-8"))
                chunks.append(readme_bytes)
                chunks.append(b"\n")
                first_commit = False

    chunks.append(b"done\n")
    stream = b"".join(chunks)

    subprocess.run(
        ["git", "fast-import", "--quiet", "--done"],
        cwd=out_dir,
        input=stream,
        check=True,
    )
    subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=out_dir, check=True, capture_output=True)
    return remotes


def _prompt_with_default(label: str, default: str) -> str:
    raw = input(f"{label} [{default}]: ").strip()
    return raw if raw else default


def run_interactive(args: argparse.Namespace) -> None:
    print("=== GitHub Contribution Graph Art ===")
    print("Leave any prompt blank to use the [default].\n")

    while True:
        text = input("Text to draw (e.g. hi, pwqe1, 2026): ").strip()
        if text:
            break
        print("Please enter at least one character.")

    default_year = str(args.year)
    while True:
        raw_year = _prompt_with_default("Year", default_year)
        try:
            year = int(raw_year)
            break
        except ValueError:
            print("Please enter a valid 4-digit year.")

    while True:
        style = _prompt_with_default("Style (mixed / solid / gradient)", args.style).lower()
        if style in VALID_STYLES:
            break
        print(f"Please choose one of: {', '.join(VALID_STYLES)}")

    raw_bg = _prompt_with_default("Add subtle dark background dots? (y/N)", "y" if args.bg else "N").lower()
    include_bg = raw_bg in ("y", "yes")

    while True:
        raw_intensity = _prompt_with_default("Max commits on brightest day (intensity)", str(args.intensity))
        try:
            intensity = int(raw_intensity)
            if intensity >= 1:
                break
        except ValueError:
            pass
        print("Please enter a positive whole number.")

    out_str = _prompt_with_default("Output folder", str(args.out))

    args.text = text
    args.year = year
    args.style = style
    args.bg = include_bg
    args.intensity = intensity
    args.out = Path(out_str)

    execute_from_args(args, ask_confirm=True)


def print_summary(
    text: str,
    year: int,
    style: str,
    intensity: int,
    include_bg: bool,
    shade_grid: list[str],
    schedule: list[tuple[datetime.date, int, str]],
    start_date: datetime.date,
    end_date: datetime.date,
    level_counts: dict[str, int],
) -> None:
    targets = level_commit_counts(intensity)
    total_commits = sum(c for _, c, _ in schedule)
    print()
    print(f"Text       : {text!r} ({len(shade_grid[0])} weeks wide)")
    print(f"Date span  : {start_date.isoformat()} -> {end_date.isoformat()} ({year})")
    print(f"Style      : {style} (bg={'on' if include_bg else 'off'})")
    print(
        f"Commits/day: L1={targets['1']}, L2={targets['2']}, "
        f"L3={targets['3']}, L4={targets['4']}"
    )
    print(
        f"Total      : {total_commits} commits across {len(schedule)} dates "
        f"(L1={level_counts['1']}, L2={level_counts['2']}, "
        f"L3={level_counts['3']}, L4={level_counts['4']})"
    )
    print()
    print(format_preview(shade_grid))
    print()

    today = datetime.date.today()
    future_dates = [d for d, _, _ in schedule if d > today]
    if future_dates:
        print(
            f"Note: {len(future_dates)} scheduled date(s) are after today ({today.isoformat()}). "
            "GitHub only shows commits on past dates and today."
        )
        print()


def execute_from_args(args: argparse.Namespace, ask_confirm: bool = False) -> None:
    binary_grid = render_text(args.text, spacing=args.spacing)
    shade_grid = assign_shades(binary_grid, style=args.style, seed=args.seed)
    schedule, start_date, end_date, level_counts = build_schedule(
        shade_grid=shade_grid,
        year=args.year,
        intensity=args.intensity,
        include_bg=args.bg,
        seed=args.seed,
    )

    print_summary(
        text=args.text,
        year=args.year,
        style=args.style,
        intensity=args.intensity,
        include_bg=args.bg,
        shade_grid=shade_grid,
        schedule=schedule,
        start_date=start_date,
        end_date=end_date,
        level_counts=level_counts,
    )

    if args.preview:
        return

    if ask_confirm:
        confirm = input(f"Generate repo in '{args.out}'? (Y/n): ").strip().lower()
        if confirm in ("n", "no"):
            print("Cancelled.")
            return

    author_name = args.name or get_git_config("user.name")
    author_email = args.email or get_git_config("user.email")

    remotes = generate_repo(
        out_dir=args.out,
        schedule=schedule,
        author_name=author_name,
        author_email=author_email,
        text=args.text,
        year=args.year,
        style=args.style,
        shade_grid=shade_grid,
        force=args.force,
    )

    resolved = args.out.resolve()
    print(f"Done! Created repo at: {resolved}")
    print(f"Author identity      : {author_name} <{author_email}>")
    if remotes:
        print("Preserved remote(s)  : " + ", ".join(f"{n}={u}" for n, u in remotes))
        print("\nPush your updated graph with:")
        print(f'  cd "{resolved}"')
        print("  git push --force origin main")
    else:
        print("\nNext steps to show it on your GitHub profile:")
        print("  1. Create a new EMPTY repo on https://github.com/new (no README, .gitignore, or license).")
        print("  2. Run these commands (replace <USERNAME> and <REPO>):")
        print(f'       cd "{resolved}"')
        print("       git remote add origin https://github.com/<USERNAME>/<REPO>.git")
        print("       git push -u origin main")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Draw custom text on your GitHub contribution graph."
    )
    parser.add_argument(
        "text",
        nargs="?",
        help="Text to draw (omit to launch interactive mode).",
    )
    parser.add_argument(
        "--year",
        type=int,
        default=datetime.date.today().year,
        help="Target year (default: current year).",
    )
    parser.add_argument(
        "--style",
        choices=VALID_STYLES,
        default="mixed",
        help="Shading style: mixed (default), solid, or gradient.",
    )
    parser.add_argument(
        "--intensity",
        type=int,
        default=20,
        help="Max commits on the brightest day (default: 20).",
    )
    parser.add_argument(
        "--bg",
        action="store_true",
        help="Add subtle dark Level-1 background dots outside a clean halo around your text.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for 'mixed' shading and --bg scatter (default: 42).",
    )
    parser.add_argument(
        "--spacing",
        type=int,
        default=2,
        help="Blank columns between characters (default: 2; try 1 for longer words).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("output-repo"),
        help="Folder to generate the Git repo in (default: ./output-repo).",
    )
    parser.add_argument("--name", help="Override Git author name.")
    parser.add_argument("--email", help="Override Git author email (must match your GitHub email).")
    parser.add_argument(
        "--preview",
        "--dry-run",
        dest="preview",
        action="store_true",
        help="Preview the pattern and commit counts without creating a repo.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebuild an existing output folder (preserves existing Git remotes).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.text is None:
            run_interactive(args)
        else:
            execute_from_args(args, ask_confirm=False)
        return 0
    except (ValueError, RuntimeError, FileExistsError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCancelled.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
