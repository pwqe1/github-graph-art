"""Unit and integration tests for github-graph-art."""

from __future__ import annotations

import datetime
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import fonts
import graph_art


class TestFonts(unittest.TestCase):
    def test_all_glyphs_valid(self) -> None:
        fonts.validate_glyphs()
        for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -_.!?+/:@<>#":
            self.assertIn(ch, fonts.GLYPHS, f"Missing glyph for {ch!r}")

    def test_render_lowercase_preserves_descenders(self) -> None:
        grid = fonts.render_text("pwqe1", spacing=2)
        self.assertEqual(len(grid), 7)
        self.assertIn("#", grid[5])
        self.assertIn("#", grid[6])
        self.assertEqual(len({len(r) for r in grid}), 1)

    def test_render_uppercase_auto_centers(self) -> None:
        grid = fonts.render_text("HELLO", spacing=1)
        self.assertEqual(len(grid), 7)
        self.assertNotIn("#", grid[0])
        self.assertNotIn("#", grid[6])
        self.assertIn("#", grid[1])
        self.assertIn("#", grid[5])

    def test_render_digits_and_symbols(self) -> None:
        grid = fonts.render_text("hi-2026!", spacing=1)
        self.assertEqual(len(grid), 7)
        self.assertEqual(len({len(r) for r in grid}), 1)

    def test_unsupported_character_raises(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            fonts.render_text("hi~there")
        self.assertIn("Unsupported", str(ctx.exception))


class TestLayoutAndShading(unittest.TestCase):
    def test_width_overflow_raises_helpful_error(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            graph_art.compute_year_layout(2026, 60)
        self.assertIn("exceeds", str(ctx.exception))
        self.assertIn("--spacing 1", str(ctx.exception))

    def test_styles_produce_valid_shades_and_anchor_level_4(self) -> None:
        binary = fonts.render_text("pwqe1", spacing=2)
        for style in graph_art.VALID_STYLES:
            shaded = graph_art.assign_shades(binary, style=style, seed=7)
            self.assertEqual(len(shaded), 7)
            flat = "".join(shaded)
            self.assertIn("4", flat, f"Style {style} must anchor max at Level 4")
            self.assertTrue(set(flat).issubset({".", "2", "3", "4"}))
            if style == "solid":
                self.assertEqual(set(flat) - {"."}, {"4"})
            if style == "mixed":
                self.assertTrue({"2", "3", "4"}.issubset(set(flat)))

    def test_background_dots_respect_halo(self) -> None:
        binary = fonts.render_text("hi", spacing=2)
        shaded = graph_art.assign_shades(binary, style="mixed", seed=42)
        schedule, start_d, end_d, counts = graph_art.build_schedule(
            shaded, year=2025, intensity=20, include_bg=True, seed=42
        )
        self.assertGreater(counts["1"], 0)
        halo_start = start_d - datetime.timedelta(weeks=graph_art.HALO_WEEKS)
        halo_end = end_d + datetime.timedelta(weeks=graph_art.HALO_WEEKS)
        for d, count, label in schedule:
            if label == "bg":
                self.assertFalse(halo_start <= d <= halo_end, f"bg dot {d} entered halo")
                self.assertEqual(count, graph_art.level_commit_counts(20)["1"])


class TestGenerateRepoIntegration(unittest.TestCase):
    def test_generate_repo_and_preserve_remote(self) -> None:
        binary = fonts.render_text("hi", spacing=2)
        shaded = graph_art.assign_shades(binary, style="mixed", seed=123)
        schedule, _, _, _ = graph_art.build_schedule(
            shaded, year=2025, intensity=10, include_bg=True, seed=123
        )
        expected_counts = {d.isoformat(): n for d, n, _ in schedule}
        expected_total = sum(expected_counts.values())

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "art-repo"
            test_email = "tester@example.com"
            test_name = "Test User"

            graph_art.generate_repo(
                out_dir=out_dir,
                schedule=schedule,
                author_name=test_name,
                author_email=test_email,
                text="hi",
                year=2025,
                style="mixed",
                shade_grid=shaded,
                force=False,
            )

            # Verify git state
            count = int(subprocess.check_output(["git", "rev-list", "--count", "HEAD"], cwd=out_dir, text=True).strip())
            branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=out_dir, text=True).strip()
            status = subprocess.check_output(["git", "status", "--short"], cwd=out_dir, text=True).strip()
            emails = set(subprocess.check_output(["git", "log", "--format=%ae"], cwd=out_dir, text=True).splitlines())
            dates = Counter(
                subprocess.check_output(["git", "log", "--format=%ad", "--date=short"], cwd=out_dir, text=True).splitlines()
            )

            self.assertEqual(count, expected_total)
            self.assertEqual(branch, "main")
            self.assertEqual(status, "")
            self.assertEqual(emails, {test_email})
            self.assertEqual(dict(dates), expected_counts)

            # Existing folder without --force must fail clearly
            with self.assertRaises(FileExistsError):
                graph_art.generate_repo(
                    out_dir=out_dir,
                    schedule=schedule,
                    author_name=test_name,
                    author_email=test_email,
                    text="hi",
                    year=2025,
                    style="mixed",
                    shade_grid=shaded,
                    force=False,
                )

            # Add a remote and rebuild with --force; verify remote is preserved
            remote_url = "https://github.com/example/my-art.git"
            subprocess.run(["git", "remote", "add", "origin", remote_url], cwd=out_dir, check=True)
            preserved = graph_art.generate_repo(
                out_dir=out_dir,
                schedule=schedule,
                author_name=test_name,
                author_email=test_email,
                text="hi",
                year=2025,
                style="mixed",
                shade_grid=shaded,
                force=True,
            )
            self.assertEqual(preserved, [("origin", remote_url)])
            actual_url = subprocess.check_output(["git", "remote", "get-url", "origin"], cwd=out_dir, text=True).strip()
            self.assertEqual(actual_url, remote_url)


if __name__ == "__main__":
    unittest.main()
