"""Exercise only the notebook's local Parquet inspection helpers.

No setup, network, transform, IBM account or notebook output is executed.
"""
from contextlib import redirect_stdout
import io
import json
import os
import stat
from types import SimpleNamespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pyarrow as pa
import pyarrow.parquet as pq

NOTEBOOK = Path(__file__).resolve().parent / "Data_Prep_Kit_Demo (1).ipynb"


def source_text(cell):
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else source


def load_inspector():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    code_cells = [source_text(cell) for cell in notebook["cells"]
                  if cell.get("cell_type") == "code"]
    helper_cell = next(source for source in code_cells
                       if "def find_parquet_outputs(" in source)
    namespace = {}
    exec(compile(helper_cell, "<notebook inspector>", "exec"), namespace)
    return namespace, code_cells


class InspectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers, cls.code_cells = load_inspector()

    def test_discovery_is_root_limited_and_sorted(self):
        root = Path("/fictional/output")
        outside = Path("/fictional/elsewhere")
        nested = root / "nested"
        linked = root / "linked"
        alias = root / "alias.parquet"
        escape = root / "escape.parquet"
        regular = {root / "a.PARQUET", nested / "new-input.parquet", escape}

        def walk(directory, *, followlinks, onerror):
            self.assertEqual(directory, root)
            self.assertFalse(followlinks)
            subdirs = ["linked", "nested"]
            yield str(root), subdirs, ["alias.parquet", "a.PARQUET", "bad.txt", "escape.parquet", "not-a-file.parquet"]
            self.assertEqual(subdirs, ["nested"])
            yield str(nested), [], ["new-input.parquet"]

        def resolve(path):
            return outside / path.name if path == escape else path

        with patch.object(Path, "resolve", resolve), \
             patch.object(Path, "stat", lambda path: SimpleNamespace(st_mode=stat.S_IFDIR)), \
             patch.object(Path, "is_file", lambda path: path in regular), \
             patch.object(Path, "is_symlink", lambda path: path in (alias, linked)), \
             patch.object(os, "walk", side_effect=walk) as scoped_walk:
            inspected, files = self.helpers["find_parquet_outputs"](root)

        self.assertEqual(inspected, root)
        self.assertEqual(files, [root / "a.PARQUET", nested / "new-input.parquet"])
        scoped_walk.assert_called_once_with(root, followlinks=False, onerror=None)

    def test_missing_directory_does_not_walk_or_read(self):
        root = Path("/fictional/missing")
        with patch.object(Path, "resolve", lambda path: path), \
             patch.object(Path, "stat", side_effect=FileNotFoundError("missing")), \
             patch.object(os, "walk") as walk:
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.helpers["report_parquet_outputs"](root), [])
        walk.assert_not_called()
        self.assertIn("No Parquet files found", output.getvalue())

    def test_root_resolution_failure_is_reported_without_private_details(self):
        root = Path("/fictional/inaccessible")
        for error in (PermissionError("synthetic private location"),
                      RuntimeError("synthetic private symlink loop")):
            with self.subTest(error=type(error).__name__), \
                 patch.object(Path, "resolve", side_effect=error), \
                 patch.object(os, "walk") as walk, \
                 redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.helpers["report_parquet_outputs"](root), [])
                walk.assert_not_called()
                report = output.getvalue()
                self.assertIn("Could not inspect the selected output directory", report)
                self.assertNotIn("synthetic private", report)
                self.assertNotIn("No Parquet files found.", report)

    def test_unreadable_root_is_not_reported_as_empty(self):
        root = Path("/fictional/inaccessible")
        with patch.object(Path, "resolve", lambda path: path), \
             patch.object(Path, "stat", side_effect=PermissionError("private root")), \
             patch.object(Path, "is_dir", return_value=False), \
             patch.object(os, "walk") as walk, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.helpers["report_parquet_outputs"](root), [])
            walk.assert_not_called()
            self.assertIn("Could not inspect the selected output directory", output.getvalue())
            self.assertNotIn("private root", output.getvalue())
            self.assertNotIn("No Parquet files found.", output.getvalue())

    def test_describe_only_reads_metadata_from_real_parquet_buffer(self):
        stream = pa.BufferOutputStream()
        pq.write_table(pa.table({
            "document": ["synthetic_example_a", "synthetic_example_b"],
            "score": [1, 2],
        }), stream)
        source = pa.BufferReader(stream.getvalue())
        result = self.helpers["describe_parquet"](source)
        self.assertEqual(result, {"rows": 2, "columns": ["document", "score"]})
        self.assertNotIn("synthetic_example_a", repr(result))
        with self.assertRaises(ValueError):
            self.helpers["describe_parquet"](pa.BufferReader(b"not parquet"))

    def test_invalid_parquet_does_not_stop_remaining_files(self):
        root = Path("/fictional/output")
        bad, good = root / "invalid.parquet", root / "valid.parquet"

        def metadata(path):
            if path == bad:
                raise ValueError("synthetic confidential diagnostic")
            return {"rows": 3, "columns": ["text"]}

        with patch.dict(self.helpers, {
            "find_parquet_outputs": lambda _, **_kwargs: (root, [bad, good]),
            "describe_parquet": metadata,
        }):
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.helpers["report_parquet_outputs"](root), [bad, good])
        self.assertIn("invalid.parquet: could not inspect (ValueError)", output.getvalue())
        self.assertIn("valid.parquet: 3 rows; columns: text", output.getvalue())
        self.assertNotIn("synthetic confidential diagnostic", output.getvalue())

    def test_incomplete_directory_scan_is_reported_without_leaking_error_details(self):
        root = Path("/fictional/output")
        valid = root / "visible.parquet"

        def walk(directory, *, followlinks, onerror):
            self.assertEqual(root, directory)
            self.assertFalse(followlinks)
            yield str(root), [], ["visible.parquet"]
            onerror(PermissionError("synthetic private path"))

        with patch.object(Path, "resolve", lambda path: path), \
             patch.object(Path, "stat", lambda path: SimpleNamespace(st_mode=stat.S_IFDIR)), \
             patch.object(Path, "is_file", lambda path: path == valid), \
             patch.object(Path, "is_symlink", lambda path: False), \
             patch.object(os, "walk", side_effect=walk), \
             patch.dict(self.helpers, {"describe_parquet": lambda _: {"rows": 1, "columns": ["x"]}}):
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.helpers["report_parquet_outputs"](root), [valid])
        report = output.getvalue()
        self.assertIn("incomplete directory scan (1 error(s))", report)
        self.assertIn("visible.parquet: 1 rows; columns: x", report)
        self.assertNotIn("synthetic private path", report)

    def test_no_discovered_files_after_scan_error_is_not_reported_as_complete(self):
        root = Path("/fictional/output")

        def walk(_directory, *, followlinks, onerror):
            onerror(PermissionError("synthetic private path"))
            return iter(())

        with patch.object(Path, "resolve", lambda path: path), \
             patch.object(Path, "stat", lambda path: SimpleNamespace(st_mode=stat.S_IFDIR)), \
             patch.object(os, "walk", side_effect=walk):
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.helpers["report_parquet_outputs"](root), [])
        report = output.getvalue()
        self.assertIn("incomplete directory scan", report)
        self.assertIn("No readable Parquet files found in the scanned directories.", report)
        self.assertNotIn("No Parquet files found.", report)

    def test_one_unreadable_file_does_not_hide_readable_siblings(self):
        root = Path("/fictional/output")
        bad, good = root / "blocked.parquet", root / "visible.parquet"

        def walk(_directory, *, followlinks, onerror):
            yield str(root), [], [bad.name, good.name]

        def resolve(path):
            if path == bad:
                raise PermissionError("synthetic private diagnostic")
            return path

        with patch.object(Path, "resolve", resolve), \
             patch.object(Path, "stat", lambda path: SimpleNamespace(st_mode=stat.S_IFDIR)), \
             patch.object(Path, "is_file", lambda path: path in (bad, good)), \
             patch.object(Path, "is_symlink", lambda path: False), \
             patch.object(os, "walk", side_effect=walk), \
             patch.dict(self.helpers, {"describe_parquet": lambda _: {"rows": 2, "columns": ["x"]}}):
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.helpers["report_parquet_outputs"](root), [good])
        self.assertIn("incomplete directory scan (1 error(s))", output.getvalue())
        self.assertIn("visible.parquet: 2 rows; columns: x", output.getvalue())
        self.assertNotIn("synthetic private diagnostic", output.getvalue())

    def test_untrusted_metadata_cannot_add_terminal_control_or_fake_report_lines(self):
        root = Path("/fictional/output")
        name = root / "synthetic\nforged.parquet"
        with patch.dict(self.helpers, {
            "find_parquet_outputs": lambda _, **_kwargs: (root, [name]),
            "describe_parquet": lambda _: {"rows": 1, "columns": ["line\nextra", "red\x1b[31m", "दस्तावेज़"]},
        }):
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(self.helpers["report_parquet_outputs"](root), [name])
        report = output.getvalue()
        self.assertEqual(len(report.splitlines()), 1)
        self.assertNotIn("\x1b", report)
        self.assertIn("दस्तावेज़", report)
        self.assertIn(r"synthetic\u000aforged.parquet", report)
        self.assertIn(r"line\u000aextra", report)

    def test_notebook_no_longer_reads_hardcoded_names_or_walks_cwd(self):
        combined = "\n".join(self.code_cells)
        self.assertNotIn("pq.read_table('tmp/output/archive1.parquet')", combined)
        self.assertNotIn("pq.read_table('tmp/output/redp5110-ch1.parquet')", combined)
        self.assertNotIn("os.walk('.')", combined)
        self.assertNotIn("!find .", combined)

    def test_real_nested_directory_when_temporary_storage_available(self):
        try:
            temporary = tempfile.TemporaryDirectory()
        except OSError:
            self.skipTest("temporary directory unavailable")
        with temporary:
            base = Path(temporary.name)
            root = base / "output"
            nested = root / "nested"
            nested.mkdir(parents=True)
            target = nested / "renamed.parquet"
            pq.write_table(pa.table({"text": ["example"]}), target)
            invalid = root / "bad.parquet"
            invalid.write_bytes(b"not parquet")
            outside = base / "outside.parquet"
            pq.write_table(pa.table({"text": ["unrelated"]}), outside)
            try:
                (root / "linked.parquet").symlink_to(outside)
                (root / "linked-directory").symlink_to(base, target_is_directory=True)
            except OSError:
                # Symlink creation may be unavailable on Windows.
                pass
            with redirect_stdout(io.StringIO()) as output:
                files = self.helpers["report_parquet_outputs"](root)
            self.assertEqual(files, [invalid.resolve(), target.resolve()])
            self.assertIn("nested/renamed.parquet: 1 rows; columns: text", output.getvalue())
            self.assertIn("bad.parquet: could not inspect", output.getvalue())
            self.assertNotIn("linked", output.getvalue())
            self.assertNotIn("unrelated", output.getvalue())


if __name__ == "__main__":
    unittest.main()
