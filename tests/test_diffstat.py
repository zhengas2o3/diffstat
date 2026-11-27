import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from diffstat.cli import main
from diffstat.core import group_by_extension, parse_unified_diff, render_summary

SAMPLE_PATCH = """\
diff --git a/src/app.py b/src/app.py
index 1111111..2222222 100644
--- a/src/app.py
+++ b/src/app.py
@@ -1,4 +1,6 @@ def run():
 import os
-print("old")
+import sys
+print("new")
+print("extra")
 return 0
diff --git a/README.md b/README.md
new file mode 100644
--- /dev/null
+++ b/README.md
@@ -0,0 +1,2 @@
+# Title
+Hello
diff --git a/assets/logo.png b/assets/logo.png
Binary files /dev/null and b/assets/logo.png differ
"""


class TestDiffStat(unittest.TestCase):
    def test_parse_counts_and_extensions(self) -> None:
        rep = parse_unified_diff(SAMPLE_PATCH)
        self.assertEqual(len(rep.files), 3)
        self.assertEqual(rep.total_added, 5)
        self.assertEqual(rep.total_removed, 1)
        self.assertEqual(rep.files[1].status, "added")
        self.assertTrue(rep.files[2].binary)

        exts = {r["extension"]: r for r in group_by_extension(rep)}
        self.assertEqual(exts[".py"]["added"], 3)
        self.assertEqual(exts[".md"]["added"], 2)

        hot = rep.hotspots(limit=2)
        self.assertEqual(hot[0].file_path, "src/app.py")
        self.assertIn("insertions(+)", render_summary(rep))

    def test_cli_summary_json(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False, encoding="utf-8") as tmp:
            tmp.write(SAMPLE_PATCH)
            path = tmp.name
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main(["--json", "summary", path])
            self.assertEqual(code, 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(data["files_changed"], 3)
            self.assertEqual(data["added"], 5)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
