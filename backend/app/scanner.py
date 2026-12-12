import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SKIP_DIRS = {"vendor", "node_modules", ".git", "cache", "storage", "dist"}
PARTIALLY_PARAMETERIZED_QUERY = re.compile(r"""(?ix)
    ["']\s*(?:select|insert|update|delete)\b
    [^"']*:[A-Za-z_][A-Za-z0-9_]*
    [^"']*\$[A-Za-z_][A-Za-z0-9_]*
""")

@dataclass
class RawFinding:
    category: str; rule_id: str; severity: str; confidence: str; title: str; detail: str; recommendation: str; file_path: str; line_number: int; evidence: str; workflow: str | None = None

RULES = [
    ("partially_parameterized_query", PARTIALLY_PARAMETERIZED_QUERY, "security", "high", "This query already uses named binding, but one or more values are still interpolated directly. Keep the existing placeholders, replace the interpolated value with a named placeholder such as :quarterID, and bind it through the same bind_param()/execute_query() wrapper before execution."),
    ("mysql_legacy", re.compile(r"\bmysql_[A-Za-z0-9_]+\s*\("), "database", "critical", "Replace mysql_* with PDO or mysqli and prepared statements."),
    ("ereg_removed", re.compile(r"\b(ereg|eregi|split|spliti)\s*\("), "php8", "high", "Replace removed ereg/split APIs with preg_* or explode, preserving behavior."),
    ("each_removed", re.compile(r"\beach\s*\("), "php8", "high", "Replace each() with foreach while preserving pointer-dependent behavior."),
    ("create_function_removed", re.compile(r"\bcreate_function\s*\("), "php8", "high", "Replace create_function() with a closure."),
    ("curly_string_offset", re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*\s*\{[^}]+\}"), "php8", "medium", "Use square-bracket string or array offset syntax."),
    ("mcrypt_removed", re.compile(r"\bmcrypt_[A-Za-z0-9_]+\s*\("), "php8", "high", "Replace the removed mcrypt extension with OpenSSL or libsodium, preserving cipher mode, IV handling, padding, and encoded output."),
    ("magic_quotes_removed", re.compile(r"\b(get_magic_quotes_gpc|set_magic_quotes_runtime)\s*\("), "php8", "high", "Remove magic-quotes compatibility logic; treat input as raw data and bind it through prepared statements instead of adding or removing slashes."),
    ("autoload_removed", re.compile(r"\bfunction\s+__autoload\s*\("), "php8", "high", "Replace the removed __autoload() function with spl_autoload_register() or Composer autoloading."),
    ("preg_replace_e_removed", re.compile(r"""\bpreg_replace\s*\(\s*["'][^"']*/e[A-Za-z]*["']""", re.I), "php8", "high", "Replace the removed preg_replace /e modifier with preg_replace_callback() and an explicit closure."),
    ("implode_argument_order", re.compile(r"""\bimplode\s*\(\s*\$[A-Za-z_][A-Za-z0-9_]*\s*,\s*["']"""), "php8", "medium", "Use implode(string $separator, array $array); the reversed argument order is not supported in PHP 8."),
    ("money_format_removed", re.compile(r"\bmoney_format\s*\("), "php8", "high", "Replace the removed money_format() function with NumberFormatter from the intl extension or an application formatter."),
    ("utf8_encode_deprecated", re.compile(r"\butf8_(encode|decode)\s*\("), "php8", "medium", "Replace deprecated utf8_encode()/utf8_decode() with mb_convert_encoding() after confirming the source and target encodings."),
    # Only consider SQL text that begins a query literal inside a query assignment
    # or database-call expression. This avoids HTML strings such as "Select: <a …>"
    # that also contain PHP variables for presentation purposes.
    ("unsafe_sql_interpolation", re.compile(r"""(?ix)
        (?:
            (?:mysql|mysqli)_query\s*\(\s* |
            (?:->query|->prepare)\s*\(\s* |
            \$[A-Za-z_][A-Za-z0-9_]*\s*\.?=\s*
        )
        ["']\s*(?:select|insert|update|delete)\b
        [^"']*(?:\$[A-Za-z_][A-Za-z0-9_]*|\.\s*\$)
    """), "security", "high", "Use a prepared statement and bind values instead of interpolating request or application data."),
    ("mysql_zero_date", re.compile(r"['\"]0{4}-0{2}-0{2}"), "mysql84", "medium", "Avoid zero dates; use NULL or valid dates compatible with strict SQL modes."),
    ("mysql_group_by", re.compile(r"\bGROUP\s+BY\b", re.I), "mysql84", "low", "Review under ONLY_FULL_GROUP_BY; every selected non-aggregate should be grouped or functionally dependent."),
    ("dynamic_like_clause", re.compile(r"""\$[A-Za-z_][A-Za-z0-9_]*\s*\.?=.*?\bLIKE\b.*?(?:mysqli_real_escape_string|\$[A-Za-z_][A-Za-z0-9_]*)""", re.I), "security", "high", "Use a prepared statement with TIM.FLD_NAME LIKE ? and bind a pattern made from percent signs plus the filter value; do not concatenate the value into SQL or rely on mysqli_real_escape_string()."),
]

RECOMMENDATION_EXAMPLES = {
    "ereg_removed": """Replace removed ereg/split APIs while preserving the original pattern semantics.
Example:
if (preg_match('/^customer-/i', $value)) {
    // existing matching behavior
}
For a literal delimiter, use explode(',', $value) instead of split().""",
    "each_removed": """Replace each() with foreach and verify whether the code depended on the array pointer.
Example:
foreach ($items as $key => $value) {
    // existing loop body
}""",
    "create_function_removed": """Replace create_function() with a closure.
Example:
$formatter = function ($value) {
    return trim($value);
};""",
    "curly_string_offset": """Use square-bracket offset syntax.
Example:
$firstCharacter = $name[0];
Review that the value is a string or array and that the index can exist.""",
    "mcrypt_removed": """Replace mcrypt deliberately; encryption changes need compatibility testing.
Example:
$ciphertext = openssl_encrypt(
    $plaintext,
    'aes-256-cbc',
    $key,
    OPENSSL_RAW_DATA,
    $iv
);
Review key size, IV generation, padding, storage encoding, and previously encrypted records before release.""",
    "magic_quotes_removed": """Remove magic-quotes branching and bind input values instead.
Example:
$statement = $pdo->prepare('SELECT * FROM customer WHERE name = :name');
$statement->execute(['name' => $rawInput]);
Do not replace magic_quotes behavior with addslashes().""",
    "autoload_removed": """Register an explicit autoloader or use Composer.
Example:
spl_autoload_register(function ($class) {
    require __DIR__ . '/classes/' . $class . '.php';
});
Review namespace and class-to-file mapping before changing production loading behavior.""",
    "preg_replace_e_removed": """Use preg_replace_callback() instead of evaluating replacement text.
Example:
$result = preg_replace_callback(
    '/\\{([A-Za-z_][A-Za-z0-9_]*)\\}/',
    function ($match) use ($values) { return $values[$match[1]] ?? ''; },
    $template
);""",
    "implode_argument_order": """Use the PHP 8 argument order.
Example:
$csv = implode(',', $values);
Review callers to ensure the first argument is the separator and the second is the array.""",
    "money_format_removed": """Use NumberFormatter for locale-aware monetary display.
Example:
$formatter = new NumberFormatter('en_US', NumberFormatter::CURRENCY);
$display = $formatter->formatCurrency($amount, 'USD');
Review locale, currency, and rounding rules before replacing existing output.""",
    "utf8_encode_deprecated": """Convert only after confirming the current source encoding.
Example:
$utf8 = mb_convert_encoding($value, 'UTF-8', 'ISO-8859-1');
Do not assume ISO-8859-1; verify the source encoding from the data contract or stored content.""",
    "unsafe_sql_interpolation": """Use a prepared statement and bind every runtime value.
Example:
$statement = $pdo->prepare('SELECT * FROM orders WHERE customer_id = :customerId');
$statement->execute(['customerId' => $customerId]);""",
    "dynamic_like_clause": """Use a prepared statement for the LIKE condition.
Example:
$pattern = '%' . $filterValue . '%';
$statement = $pdo->prepare('SELECT ... WHERE TIM.FLD_NAME LIKE :pattern');
$statement->execute(['pattern' => $pattern]);""",
    "partially_parameterized_query": """Keep existing named bindings and convert the remaining interpolated value to a placeholder.
Example:
$stmt = '... FLD_ACCOUNT_SITE_INTERNAL_ID = :accountSiteinternalID AND FLD_PERIOD_ID = :quarterID';
$this->vDbConn->bind_param('accountSiteinternalID', $vUserID);
$this->vDbConn->bind_param('quarterID', (int) $quarterID);""",
    "mysql_zero_date": """Avoid zero dates under strict MySQL SQL modes; use NULL when the date is unknown.
Example:
UPDATE plan SET start_date = NULL WHERE start_date = '0000-00-00';
Review application code for assumptions that a missing date is represented by a string.""",
    "mysql_group_by": """Make each selected non-aggregate column part of GROUP BY, aggregate it, or prove functional dependency.
Example:
SELECT account_id, MAX(updated_at) AS latest_update
FROM activity
GROUP BY account_id;""",
}

def _with_example(rule_id: str, recommendation: str) -> str:
    return RECOMMENDATION_EXAMPLES.get(rule_id, recommendation)

def _without_quoted_literals(line: str, in_block_comment: bool = False) -> tuple[str, bool]:
    """Remove PHP literals and comments while retaining actual function calls.

    This prevents messages such as "Fix mysql_escape_string() call!" from
    being classified as a legacy mysql_* function invocation, and skips
    commented examples such as // mysql_query(...).
    """
    output: list[str] = []
    quote: str | None = None
    escaped = False
    index = 0
    while index < len(line):
        char = line[index]
        pair = line[index:index + 2]
        if in_block_comment:
            output.append(" ")
            if pair == "*/":
                output.append(" ")
                index += 2
                in_block_comment = False
                continue
            index += 1
            continue
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            output.append(" ")
            index += 1
            continue
        if pair == "/*":
            output.extend([" ", " "])
            index += 2
            in_block_comment = True
            continue
        if pair == "//" or char == "#":
            output.extend(" " * (len(line) - index))
            break
        elif char in ("'", '"'):
            quote = char
            output.append(" ")
        else:
            output.append(char)
        index += 1
    return "".join(output), in_block_comment

def _workflow_for(path: Path, text: str) -> tuple[str, str] | None:
    lower = f"{path} {text[:1000]}".lower()
    if any(x in lower for x in ("login", "auth", "signin")): return ("Authentication", "inferred")
    if any(x in lower for x in ("checkout", "cart", "payment", "order")): return ("Checkout and orders", "inferred")
    if any(x in lower for x in ("cron", "schedule", "job")): return ("Scheduled processing", "inferred")
    if "admin" in lower: return ("Administration", "inferred")
    return None

def _query_context(lines: list[str], line_index: int) -> tuple[str, str]:
    """Explain a SQL finding using nearby binding and execution code."""
    start, end = max(0, line_index - 4), min(len(lines), line_index + 9)
    window = "\n".join(lines[start:end])
    line = lines[line_index]
    placeholders = set(re.findall(r":([A-Za-z_][A-Za-z0-9_]*)", line))
    bound = set(re.findall(r"""bind_param\s*\(\s*["']([A-Za-z_][A-Za-z0-9_]*)["']""", window))
    direct_values = set(re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)", line)) - {"stmt"}
    has_custom_wrapper = "execute_query" in window and "bind_param" in window
    has_result_object = "fetch_object" in window
    direct = ", ".join("$" + name for name in sorted(direct_values)) or "a runtime value"
    if has_custom_wrapper and placeholders:
        existing = ", ".join(f":{name}" for name in sorted(placeholders))
        missing = ", ".join(f":{name}" for name in sorted(direct_values)) or "a named placeholder"
        detail = (
            f"Context detected: this query is executed through the custom bind_param()/execute_query() wrapper. "
            f"Existing placeholder(s) {existing} are present; {direct} is still interpolated into the SQL text."
        )
        recommendation = (
            f"Keep the existing wrapper flow and debug/error handling. Replace the interpolated value {direct} with "
            f"{missing} in the SQL, then add a matching bind_param() call before execute_query(). "
            "Human review: verify the intended value and type before binding"
            + ("; preserve the existing result fetch behavior." if has_result_object else ".")
        )
        return detail, recommendation + "\n\n" + RECOMMENDATION_EXAMPLES["partially_parameterized_query"]
    if "mysqli_real_escape_string" in window:
        return (
            "Context detected: a LIKE SQL fragment is built through concatenation and mysqli_real_escape_string().",
            "Use a prepared statement with LIKE ? (or a named equivalent) and bind a pattern consisting of percent signs around the filter value. Keep the query assembly only if the wrapper cannot prepare statements.\n\n" + RECOMMENDATION_EXAMPLES["dynamic_like_clause"]
        )
    return (
        f"Detected a query text that interpolates {direct}.",
        "Replace every runtime value in the query text with a parameter supported by the active database API, then bind values with explicit types before execution."
    )

def _legacy_mysql_guidance(line: str) -> tuple[str, str]:
    """Provide a useful example without pretending a one-line API swap is safe."""
    if re.search(r"\bmysql_query\s*\(", line):
        return (
            "PHP 8 blocker: mysql_query() belongs to the removed mysql extension. Review how $sql is constructed before choosing the migration.",
            """Recommended PDO pattern:
$statement = $pdo->prepare('SELECT ... WHERE account_id = :accountId');
$statement->execute(['accountId' => $accountId]);
$rows = $statement->fetchAll(PDO::FETCH_ASSOC);

Do not mechanically change this to mysqli_query() when $sql contains concatenated runtime values; convert those values to bound parameters first."""
        )
    if re.search(r"\bmysql_fetch_object\s*\(", line):
        return (
            "PHP 8 blocker: mysql_fetch_object() belongs to the removed mysql extension.",
            """Example MySQLi result handling:
$result = $mysqli->execute_query('SELECT ... WHERE id = ?', [$id]);
while ($row = $result->fetch_object()) {
    // Preserve the existing property-based access pattern.
}

Alternatively, with PDO use $statement->fetch(PDO::FETCH_OBJ). Review loop termination and null/error behavior."""
        )
    return (
        "PHP 8 blocker: this mysql_* function belongs to the removed mysql extension.",
        "Migrate the related connection, query execution, result handling, and error behavior together. Prefer PDO or MySQLi prepared statements; bind runtime values instead of concatenating them into SQL."
    )

def scan_directory(root_path: str, on_progress: Callable[[int, int], None] | None = None) -> tuple[list[RawFinding], list[dict], list[dict]]:
    root = Path(root_path).resolve()
    if not root.is_dir(): raise ValueError("The supplied directory does not exist or is not accessible to the API service.")
    findings: list[RawFinding] = []; workflows: list[dict] = []; proposals: list[dict] = []
    paths = [path for path in root.rglob("*") if not any(part in SKIP_DIRS for part in path.parts) and path.suffix.lower() in {".php", ".inc", ".sql"}]
    if on_progress: on_progress(len(paths), 0)
    for completed, path in enumerate(paths, 1):
        try: text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            if on_progress: on_progress(len(paths), completed)
            continue
        relative = str(path.relative_to(root)).replace("\\", "/")
        wf = _workflow_for(path, text)
        if wf and not any(w["name"] == wf[0] and w["entrypoint"] == relative for w in workflows):
            workflows.append({"name": wf[0], "entrypoint": relative, "dependency_chain": [relative], "confidence": wf[1]})
        lines = text.splitlines()
        in_block_comment = False
        for line_number, line in enumerate(lines, 1):
            code_line, in_block_comment = _without_quoted_literals(line, in_block_comment)
            for rule_id, pattern, category, severity, recommendation in RULES:
                # A named placeholder plus a directly interpolated value merits
                # one specific finding, rather than a duplicate generic warning.
                if rule_id == "unsafe_sql_interpolation" and PARTIALLY_PARAMETERIZED_QUERY.search(line):
                    continue
                # mysql_* identifiers inside error messages and quoted UI text
                # are not extension calls. SQL rules intentionally inspect the
                # original line because their query text is inside literals.
                match_line = code_line if rule_id == "mysql_legacy" else line
                if pattern.search(match_line):
                    title = rule_id.replace("_", " ").title()
                    detail = f"Detected {title.lower()}."
                    contextual_recommendation = _with_example(rule_id, recommendation)
                    if rule_id == "mysql_legacy":
                        detail, contextual_recommendation = _legacy_mysql_guidance(line)
                    if rule_id in {"partially_parameterized_query", "unsafe_sql_interpolation", "dynamic_like_clause"}:
                        detail, contextual_recommendation = _query_context(lines, line_number - 1)
                    findings.append(RawFinding(category, rule_id, severity, "high" if rule_id != "mysql_group_by" else "medium", title, detail, contextual_recommendation, relative, line_number, line.strip()[:500], wf[0] if wf else None))
        if on_progress: on_progress(len(paths), completed)
    mysql_findings = [f for f in findings if f.rule_id == "mysql_legacy"]
    if mysql_findings:
        proposals.append({"title": "Migrate one database access boundary", "scope": f"Replace {len(mysql_findings)} detected mysql_* call(s), beginning with a single shared connection or repository module.", "risk": "medium", "rationale": "The legacy mysql extension is unavailable in PHP 8. Prepared statements also reduce SQL injection risk.", "validation": "Add characterization tests for result shape, errors, encoding, and transaction behavior before merging."})
    php8 = [f for f in findings if f.category == "php8"]
    if php8:
        proposals.append({"title": "Remove PHP 8 runtime blockers", "scope": f"Address {len(php8)} removed API or syntax finding(s) in isolated commits.", "risk": "low", "rationale": "These APIs cannot execute on the PHP 8 target.", "validation": "Run the existing suite and generated characterization tests against the PHP 5.6 baseline and target runtime."})
    return findings, workflows, proposals

