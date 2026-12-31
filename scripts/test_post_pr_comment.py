"""Tests for scripts/scoring/post-pr-comment.sh pagination handling."""
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parent / "scoring" / "post-pr-comment.sh"

_FAKE_GH = r"""#!/usr/bin/env python3
import json
import os
import subprocess
import sys

args = sys.argv[1:]
log_path = os.environ["FAKE_GH_LOG"]
with open(log_path, "a", encoding="utf-8") as f:
    f.write(json.dumps(args) + "\n")

if len(args) >= 2 and args[0] == "api" and args[1].endswith("/comments"):
    jq_expr = None
    for i, a in enumerate(args):
        if a == "--jq" and i + 1 < len(args):
            jq_expr = args[i + 1]
    pages = json.loads(os.environ["FAKE_GH_PAGES"])
    for page in pages:
        res = subprocess.run(
            ["jq", "-r", jq_expr],
            input=json.dumps(page),
            text=True,
            capture_output=True,
            check=False,
        )
        if res.returncode != 0:
            sys.stderr.write(res.stderr)
            sys.exit(res.returncode)
        sys.stdout.write(res.stdout)
    sys.exit(0)

if len(args) >= 4 and args[0] == "api" and args[1] == "--method" and args[2] == "PATCH":
    endpoint = args[3]
    comment_id = endpoint.rsplit("/", 1)[-1]
    if not comment_id.isdigit():
        sys.stderr.write(f"invalid comment id: {comment_id!r}\n")
        sys.exit(1)
    sys.exit(0)

if len(args) >= 2 and args[0] == "pr" and args[1] == "comment":
    sys.exit(0)

sys.stderr.write(f"unexpected gh invocation: {args!r}\n")
sys.exit(2)
"""


class PostPrCommentTest(unittest.TestCase):
    def _run_script(self, pages, marker="<!-- skill-ab-test:scorecard -->"):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_gh = tmp_path / "gh"
            fake_gh.write_text(_FAKE_GH, encoding="utf-8")
            fake_gh.chmod(fake_gh.stat().st_mode | stat.S_IXUSR)

            body_file = tmp_path / "body.md"
            body_file.write_text(f"{marker}\nhello\n", encoding="utf-8")

            log_file = tmp_path / "gh.log"
            env = os.environ.copy()
            env["PATH"] = f"{tmp_path}:{env.get('PATH', '')}"
            env["FAKE_GH_PAGES"] = json.dumps(pages)
            env["FAKE_GH_LOG"] = str(log_file)

            proc = subprocess.run(
                [
                    "bash",
                    str(_SCRIPT),
                    "--pr",
                    "123",
                    "--marker",
                    marker,
                    "--body-file",
                    str(body_file),
                ],
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            calls = []
            if log_file.exists():
                calls = [
                    json.loads(line)
                    for line in log_file.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
            return proc, calls

    def test_multipage_no_match_creates_comment(self):
        pages = [
            [{"id": 1, "body": "first comment"}],
            [{"id": 2, "body": "second page comment"}],
        ]
        proc, calls = self._run_script(pages)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Created new PR comment", proc.stdout)
        self.assertEqual(calls[-1][:3], ["pr", "comment", "123"])

    def test_multipage_match_on_second_page_updates_comment(self):
        pages = [
            [{"id": 1, "body": "unrelated"}],
            [{"id": 42, "body": "<!-- skill-ab-test:scorecard -->\nold"}],
        ]
        proc, calls = self._run_script(pages)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Updated PR comment 42", proc.stdout)
        self.assertEqual(
            calls[-1][:4],
            ["api", "--method", "PATCH", "repos/{owner}/{repo}/issues/comments/42"],
        )

    def test_multipage_match_on_first_page_updates_comment(self):
        pages = [
            [{"id": 17, "body": "<!-- skill-ab-test:scorecard -->\nold"}],
            [{"id": 2, "body": "later comment"}],
        ]
        proc, calls = self._run_script(pages)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Updated PR comment 17", proc.stdout)
        self.assertEqual(
            calls[-1][:4],
            ["api", "--method", "PATCH", "repos/{owner}/{repo}/issues/comments/17"],
        )

    def test_multipage_multiple_matches_updates_first(self):
        pages = [
            [{"id": 17, "body": "<!-- skill-ab-test:scorecard -->\nfirst"}],
            [{"id": 42, "body": "<!-- skill-ab-test:scorecard -->\nsecond"}],
        ]
        proc, calls = self._run_script(pages)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Updated PR comment 17", proc.stdout)
        self.assertEqual(
            calls[-1][:4],
            ["api", "--method", "PATCH", "repos/{owner}/{repo}/issues/comments/17"],
        )

    def test_single_page_empty_creates_comment(self):
        proc, calls = self._run_script([[]])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Created new PR comment", proc.stdout)
        self.assertEqual(calls[-1][:3], ["pr", "comment", "123"])

    def test_single_page_match_updates_comment(self):
        pages = [[{"id": 99, "body": "<!-- skill-ab-test:scorecard -->\nold"}]]
        proc, calls = self._run_script(pages)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Updated PR comment 99", proc.stdout)
        self.assertEqual(
            calls[-1][:4],
            ["api", "--method", "PATCH", "repos/{owner}/{repo}/issues/comments/99"],
        )

    def test_null_comment_body_does_not_break_matching(self):
        pages = [
            [
                {"id": 1, "body": None},
                {"id": 55, "body": "<!-- skill-ab-test:scorecard -->\nold"},
            ]
        ]
        proc, calls = self._run_script(pages)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Updated PR comment 55", proc.stdout)
        self.assertEqual(
            calls[-1][:4],
            ["api", "--method", "PATCH", "repos/{owner}/{repo}/issues/comments/55"],
        )


if __name__ == "__main__":
    unittest.main()
