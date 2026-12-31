"""Tests for scripts/scoring/extract-run-signals.sh."""
import csv
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "scoring" / "extract-run-signals.sh"

BASE_HEADER = [
    "prompt", "skill_family", "skill_leaf", "model", "agent",
    "condition", "rep", "run_id", "exit_code", "skills_sha", "timestamp",
]


def write_manifest(out_dir: Path, rows: list[list[str]]) -> Path:
    manifest = out_dir / "manifest.csv"
    with manifest.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(BASE_HEADER)
        w.writerows(rows)
    return manifest


def read_manifest(manifest: Path) -> list[dict[str, str]]:
    with manifest.open(newline="") as f:
        return list(csv.DictReader(f))


def write_run(out_dir: Path, run_id: str, stdout: str | None = None, metadata: dict | None = None) -> None:
    run_dir = out_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    if stdout is not None:
        (run_dir / "stdout.txt").write_text(stdout)
    if metadata is not None:
        (run_dir / "metadata.json").write_text(json.dumps(metadata))


def valid_claude_stdout(family: str = "qdrant-sizing", leaf: str = "qdrant-sizing") -> str:
    events = [
        {
            "type": "system",
            "subtype": "init",
            "model": "claude-sonnet-4-6",
            "claude_code_version": "1.0.0",
            "skills": [family],
        },
        {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "tool_use", "name": "Skill", "input": {"skill": family}},
                    {"type": "tool_use", "name": "Read", "input": {"file_path": f"/repo/skills/{leaf}/SKILL.md"}},
                ]
            },
        },
        {
            "type": "result",
            "subtype": "success",
            "total_cost_usd": 0.12,
            "num_turns": 3,
            "duration_ms": 4500,
            "permission_denials": [],
        },
    ]
    return "\n".join(json.dumps(e, separators=(",", ":")) for e in events) + "\n"


def valid_codex_stdout(family: str = "qdrant-sizing", leaf: str = "qdrant-sizing") -> str:
    events = [
        {"type": "thread.started", "thread_id": "t1"},
        {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": f"cat skills/{leaf}/SKILL.md",
            },
        },
        {"type": "turn.completed"},
    ]
    return "\n".join(json.dumps(e, separators=(",", ":")) for e in events) + "\n"


class ExtractRunSignalsTests(unittest.TestCase):
    def _run_script(self, out_dir: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["bash", str(SCRIPT), "--out-dir", str(out_dir)],
            capture_output=True,
            text=True,
        )

    def test_claude_malformed_stdout_marks_signals_ok_zero_and_continues(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            manifest = write_manifest(out_dir, [
                ["p1", "qdrant-sizing", "qdrant-sizing", "sonnet", "claude", "with-skill", "1", "run-bad", "1", "abc", "2026-01-01T00:00:00Z"],
                ["p1", "qdrant-sizing", "qdrant-sizing", "sonnet", "claude", "with-skill", "2", "run-ok", "0", "abc", "2026-01-01T00:01:00Z"],
            ])
            # Truncated / non-JSON transcript causes jq -rs to exit 5.
            write_run(out_dir, "run-bad", stdout='{"type":"system","subtype":"init"\nnot valid json\n')
            write_run(out_dir, "run-ok", stdout=valid_claude_stdout())

            res = self._run_script(out_dir)
            self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")

            rows = {r["run_id"]: r for r in read_manifest(manifest)}
            self.assertIn("signals_ok", rows["run-bad"])
            self.assertEqual(rows["run-bad"]["signals_ok"], "0")
            self.assertEqual(rows["run-bad"]["skill_activation"], "none")
            self.assertEqual(rows["run-bad"]["reached_leaf"], "0")

            self.assertEqual(rows["run-ok"]["signals_ok"], "1")
            self.assertEqual(rows["run-ok"]["skill_available"], "1")
            self.assertEqual(rows["run-ok"]["skill_activation"], "skill_tool")
            self.assertEqual(rows["run-ok"]["reached_leaf"], "1")
            self.assertEqual(rows["run-ok"]["model_snapshot"], "claude-sonnet-4-6")
            self.assertIn("run-bad", res.stderr)

    def test_codex_malformed_stdout_marks_signals_ok_zero_and_continues(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            manifest = write_manifest(out_dir, [
                ["p1", "qdrant-sizing", "qdrant-sizing", "gpt-5", "codex", "with-skill", "1", "codex-bad", "1", "abc", "2026-01-01T00:00:00Z"],
                ["p1", "qdrant-sizing", "qdrant-sizing", "gpt-5", "codex", "with-skill", "2", "codex-ok", "0", "abc", "2026-01-01T00:01:00Z"],
            ])
            write_run(
                out_dir,
                "codex-bad",
                stdout="Error: connection reset before JSON stream\n{truncated",
                metadata={"cli_version": "0.1.0", "skill_probe_available": True},
            )
            write_run(
                out_dir,
                "codex-ok",
                stdout=valid_codex_stdout(),
                metadata={
                    "cli_version": "0.1.0",
                    "skill_probe_available": True,
                    "started_at": "2026-01-01T00:01:00Z",
                    "finished_at": "2026-01-01T00:01:05Z",
                },
            )

            res = self._run_script(out_dir)
            self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")

            rows = {r["run_id"]: r for r in read_manifest(manifest)}
            self.assertEqual(rows["codex-bad"]["signals_ok"], "0")
            self.assertEqual(rows["codex-bad"]["skill_activation"], "none")
            self.assertEqual(rows["codex-bad"]["num_turns"], "0")

            self.assertEqual(rows["codex-ok"]["signals_ok"], "1")
            self.assertEqual(rows["codex-ok"]["skill_available"], "1")
            self.assertEqual(rows["codex-ok"]["skill_activation"], "file_read")
            self.assertEqual(rows["codex-ok"]["reached_leaf"], "1")
            self.assertEqual(rows["codex-ok"]["num_turns"], "1")
            self.assertEqual(rows["codex-ok"]["duration_ms"], "5000")
            self.assertIn("codex-bad", res.stderr)

    def test_empty_and_missing_stdout_mark_signals_ok_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            manifest = write_manifest(out_dir, [
                ["p1", "qdrant-sizing", "qdrant-sizing", "sonnet", "claude", "with-skill", "1", "claude-empty", "0", "abc", "2026-01-01T00:00:00Z"],
                ["p1", "qdrant-sizing", "qdrant-sizing", "gpt-5", "codex", "with-skill", "1", "codex-empty", "0", "abc", "2026-01-01T00:00:00Z"],
                ["p1", "qdrant-sizing", "qdrant-sizing", "sonnet", "claude", "with-skill", "2", "claude-missing", "1", "abc", "2026-01-01T00:00:00Z"],
                ["p1", "qdrant-sizing", "qdrant-sizing", "gpt-5", "codex", "with-skill", "2", "codex-missing", "1", "abc", "2026-01-01T00:00:00Z"],
            ])
            write_run(out_dir, "claude-empty", stdout="")
            write_run(out_dir, "codex-empty", stdout="")

            res = self._run_script(out_dir)
            self.assertEqual(res.returncode, 0, f"stderr: {res.stderr}")

            rows = {r["run_id"]: r for r in read_manifest(manifest)}
            for run_id in ("claude-empty", "codex-empty", "claude-missing", "codex-missing"):
                self.assertEqual(rows[run_id]["signals_ok"], "0")
                self.assertEqual(rows[run_id]["skill_activation"], "none")
            self.assertEqual(rows["claude-missing"]["model_snapshot"], "MISSING_TRANSCRIPT")
            self.assertEqual(rows["codex-missing"]["model_snapshot"], "MISSING_TRANSCRIPT")


if __name__ == "__main__":
    unittest.main()
