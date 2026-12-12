import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from zipfile import ZipFile
from pathlib import Path

from app.scanner import scan_directory
from app.xlsx_export import build_tracking_workbook
from app.corrections import build_safe_corrections
from app.security import decrypt_secret, encrypt_secret
from app.external_analyzers import find_analyzer_binary


class ScannerTests(unittest.TestCase):
    def test_uses_tool_vendor_analyzer_before_scanned_project_vendor(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            root = Path(directory)
            tool_binary = root / "tool-vendor" / "bin" / "phpstan"
            project_binary = root / "source" / "vendor" / "bin" / "phpstan"
            tool_binary.parent.mkdir(parents=True)
            project_binary.parent.mkdir(parents=True)
            tool_binary.touch()
            project_binary.touch()
            with patch.dict("os.environ", {"ANALYZER_VENDOR_DIR": str(root / "tool-vendor")}, clear=False):
                selected = find_analyzer_binary("phpstan", root / "source")
        self.assertEqual(selected, tool_binary)

    def test_reports_legacy_php_and_sql_risks(self):
        # Use the writable test directory rather than the Windows app sandbox temp path.
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "login.php"
            source.write_text(
                "<?php\nmysql_query(\"SELECT * FROM users WHERE id=$id\");\n"
                "$piece = $name{0};\n$match = ereg('a', $name);\n"
                "$date = '0000-00-00';\nSELECT id, email FROM users GROUP BY id;\n",
                encoding="utf-8",
            )
            findings, workflows, proposals = scan_directory(directory)
        rule_ids = {finding.rule_id for finding in findings}
        self.assertTrue({"mysql_legacy", "unsafe_sql_interpolation", "curly_string_offset", "ereg_removed", "mysql_zero_date", "mysql_group_by"}.issubset(rule_ids))
        self.assertEqual(workflows[0]["name"], "Authentication")
        self.assertGreaterEqual(len(proposals), 2)

    def test_builds_filterable_excel_tracker(self):
        project = SimpleNamespace(name="Legacy Store", target_php="8.3", target_mysql="8.4")
        scan = SimpleNamespace(id=7, status="completed")
        finding = SimpleNamespace(severity="critical", category="database", rule_id="mysql_legacy", title="Mysql Legacy", file_path="login.php", line_number=12, workflow="Authentication", confidence="high", recommendation="Use PDO.", evidence="mysql_query($sql)")
        workflow = SimpleNamespace(name="Authentication", entrypoint="login.php", dependency_chain=["login.php", "db.php"], confidence="inferred")
        proposal = SimpleNamespace(title="Migrate database access", scope="db.php", risk="medium", rationale="PHP 8 requirement", validation="Run tests")
        data = build_tracking_workbook(project, scan, [finding], [workflow], [proposal])
        with ZipFile(data) as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("xl/worksheets/sheet2.xml", archive.namelist())

    def test_safe_bundle_separates_human_review(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            root = Path(directory) / "source"; root.mkdir()
            (root / "legacy.php").write_text("<?php $first = $name{0}; mysql_query($sql);", encoding="utf-8")
            findings, _, _ = scan_directory(str(root))
            output = Path(directory) / "output"
            result = build_safe_corrections(root, output, findings, overwrite=False)
            self.assertEqual(result["corrected_files"], ["legacy.php"])
            self.assertIn("$name[0]", (output / "safe-corrections" / "legacy.php").read_text(encoding="utf-8"))
            self.assertIn("Mysql Legacy", (output / "HUMAN_REVIEW.md").read_text(encoding="utf-8"))

    def test_encrypts_bitbucket_secret(self):
        encrypted = encrypt_secret("token-value")
        self.assertNotIn("token-value", encrypted)
        self.assertEqual(decrypt_secret(encrypted), "token-value")

    def test_does_not_treat_html_select_label_as_sql(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "selection.php"
            source.write_text(
                '''<?php
$this->vHtmlCode .= "<TD ALIGN='left' COLSPAN=3>Select : <a href=# OnClick='javascript:OnSelectAllClick(this);'>All</a> <a href=# OnClick='javascript: OnSelectNoneClick(this);'>None</a> <a href=# OnClick='javascript:OnGroupAddSyncRemoveClick($onclick_event)'>$action_link</a></TD>";
''',
                encoding="utf-8",
            )
            findings, _, _ = scan_directory(directory)
        self.assertNotIn("unsafe_sql_interpolation", {finding.rule_id for finding in findings})

    def test_does_not_treat_mysql_name_in_error_message_as_legacy_call(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "query.php"
            source.write_text(
                '''<?php
$stmt .= $sep . " TIM.FLD_NAME LIKE \\"" . ((isset($GLOBALS["___mysqli_ston"]) && is_object($GLOBALS["___mysqli_ston"])) ? mysqli_real_escape_string($GLOBALS["___mysqli_ston"], $this->vFltrItemName) : ((trigger_error("[MySQLConverterToo] Fix the mysql_escape_string() call! This code does not work.", E_USER_ERROR)) ? "" : "")) . "%\\"";
''',
                encoding="utf-8",
            )
            findings, _, _ = scan_directory(directory)
        rule_ids = {finding.rule_id for finding in findings}
        self.assertNotIn("mysql_legacy", rule_ids)
        self.assertIn("dynamic_like_clause", rule_ids)

    def test_does_not_treat_commented_mysql_call_as_legacy_call(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "comment.php"
            source.write_text(
                "<?php\n// mysql_query($conn_info_stmt, $conn_log);\n/* mysql_fetch_object($result); */\n",
                encoding="utf-8",
            )
            findings, _, _ = scan_directory(directory)
        self.assertNotIn("mysql_legacy", {finding.rule_id for finding in findings})

    def test_explains_partially_parameterized_query(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "quarter.php"
            source.write_text(
                '''<?php
$stmt = "SELECT SUM(FLD_TURNOVER) FROM plan WHERE FLD_ACCOUNT_SITE_INTERNAL_ID=:accountSiteinternalID AND FLD_PERIOD_ID=$quarterID";
$this->vDbConn->bind_param("accountSiteinternalID", $vUserID);
$rs = $this->vDbConn->execute_query($stmt, $err_msg, $affected_rows);
$currentQuarterObject = $rs->fetch_object();
''',
                encoding="utf-8",
            )
            findings, _, _ = scan_directory(directory)
        findings_by_rule = {finding.rule_id: finding for finding in findings}
        self.assertIn("partially_parameterized_query", findings_by_rule)
        self.assertNotIn("unsafe_sql_interpolation", findings_by_rule)
        finding = findings_by_rule["partially_parameterized_query"]
        self.assertIn("custom bind_param()/execute_query() wrapper", finding.detail)
        self.assertIn("matching bind_param()", finding.recommendation)
        self.assertIn("result fetch behavior", finding.recommendation)

    def test_mysql_query_finding_includes_migration_example(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "legacy_query.php"
            source.write_text("<?php\n$r = mysql_query($sql);\n", encoding="utf-8")
            findings, _, _ = scan_directory(directory)
        finding = next(item for item in findings if item.rule_id == "mysql_legacy")
        self.assertIn("PHP 8 blocker", finding.detail)
        self.assertIn("$pdo->prepare", finding.recommendation)
        self.assertIn("mysqli_query()", finding.recommendation)

    def test_non_mysql_rules_include_reviewer_examples(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "legacy_syntax.php"
            source.write_text("<?php\n$first = $name{0};\n$match = ereg('a', $name);\neach($items);\n", encoding="utf-8")
            findings, _, _ = scan_directory(directory)
        examples = {finding.rule_id: finding.recommendation for finding in findings}
        self.assertIn("$name[0]", examples["curly_string_offset"])
        self.assertIn("preg_match", examples["ereg_removed"])
        self.assertIn("foreach", examples["each_removed"])

    def test_php8_removed_apis_include_specific_examples(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "removed.php"
            source.write_text(
                "<?php\nfunction __autoload($class) {}\n$encrypted = mcrypt_encrypt(1, $key, $data, 1, $iv);\n$quotes = get_magic_quotes_gpc();\n",
                encoding="utf-8",
            )
            findings, _, _ = scan_directory(directory)
        examples = {finding.rule_id: finding.recommendation for finding in findings}
        self.assertIn("spl_autoload_register", examples["autoload_removed"])
        self.assertIn("openssl_encrypt", examples["mcrypt_removed"])
        self.assertIn("$pdo->prepare", examples["magic_quotes_removed"])

    def test_additional_php8_rules_include_examples(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            source = Path(directory) / "php8.php"
            source.write_text(
                "<?php\n$list = implode($values, ',');\n$cash = money_format('%i', $amount);\n$utf8 = utf8_encode($raw);\n",
                encoding="utf-8",
            )
            findings, _, _ = scan_directory(directory)
        examples = {finding.rule_id: finding.recommendation for finding in findings}
        self.assertIn("implode(',', $values)", examples["implode_argument_order"])
        self.assertIn("NumberFormatter", examples["money_format_removed"])
        self.assertIn("mb_convert_encoding", examples["utf8_encode_deprecated"])


if __name__ == "__main__":
    unittest.main()
