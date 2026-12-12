from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

OUT = 'PHP_Modernization_Analyzer_Requirements.docx'

doc = Document()
section = doc.sections[0]
section.top_margin = Inches(0.8)
section.bottom_margin = Inches(0.75)
section.left_margin = Inches(0.85)
section.right_margin = Inches(0.85)

styles = doc.styles
styles['Normal'].font.name = 'Times New Roman'
styles['Normal']._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
styles['Normal'].font.size = Pt(11)
styles['Normal'].paragraph_format.line_spacing = 1.1
styles['Normal'].paragraph_format.space_after = Pt(6)
for name, size in [('Title', 18), ('Heading 1', 15), ('Heading 2', 12)]:
    s = styles[name]
    s.font.name = 'Times New Roman'
    s._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    s.font.size = Pt(size)
    s.font.color.rgb = RGBColor(0, 0, 0)
    s.font.bold = True
    s.paragraph_format.space_before = Pt(12 if name != 'Title' else 0)
    s.paragraph_format.space_after = Pt(6)

title = doc.add_paragraph(style='Title')
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.add_run('PHP Modernization Analyzer\nRequirements Specification')
subtitle = doc.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
subtitle.add_run('PHP 5.6 to PHP 8.x and MySQL 8.4 upgrade support').italic = True

doc.add_paragraph('Purpose', style='Heading 1')
doc.add_paragraph(
    'Define the requirements for an analysis and modernization tool that accepts a local PHP directory or Bitbucket repository and produces evidence-backed upgrade findings, regression protection, and small reviewable change proposals. The tool must preserve behavior by default and make uncertainty explicit.'
)

def bullet(text, level=0):
    p = doc.add_paragraph(style='List Bullet' if level == 0 else 'List Bullet 2')
    p.add_run(text)
    return p

def numbered(text):
    p = doc.add_paragraph(style='List Number')
    p.add_run(text)
    return p

def heading(text, level=1):
    doc.add_paragraph(text, style='Heading %d' % level)

heading('1. Inputs and Repository Access')
for item in [
    'Accept a local PHP project directory.',
    'Accept a Bitbucket repository URL with a branch, tag, or commit; support an optional subdirectory.',
    'Support private Bitbucket repositories using user-authorized OAuth, app passwords, or SSH credentials.',
    'Detect composer manifests and lock files, declared PHP versions, frameworks, test runners, database configuration, CI pipelines, Docker files, and migration folders.',
    'Allow user-defined exclusions for vendor code, generated files, fixtures, archives, and sensitive paths.'
]: bullet(item)

heading('2. PHP 5.6 to PHP 8.x Compatibility Analysis')
doc.add_paragraph('The tool shall identify upgrade blockers and risks for a configurable PHP target version, including PHP 8.1 through 8.4 where relevant.')
for item in [
    'Detect removed or deprecated functions, extensions, syntax, configuration directives, and runtime behaviors.',
    'Identify changed type behavior, stricter comparisons, warnings promoted to errors, exception and error-handling differences, and dynamic-property risks.',
    'Assess Composer dependencies for target-PHP compatibility and required extension changes.',
    'For every finding, provide source location, affected PHP version, severity, confidence, explanation, and recommended remediation.',
    'Provide a patch only when the change is safe enough to preserve behavior with high confidence.'
]: bullet(item)

heading('3. Database Modernization')
doc.add_paragraph('The tool shall locate and provide migration paths for legacy database access while preserving expected behavior.')
for item in [
    'Find direct mysql_* calls, custom wrappers, and dynamically constructed calls where detection is possible.',
    'Support a project-level preference for PDO or mysqli and apply it consistently in recommendations.',
    'Replace string-concatenated query values with parameterized prepared statements; classify potential injection risk.',
    'Preserve connection options, character set, transaction boundaries, error behavior, result shapes, and caller expectations.',
    'Identify affected callers where return values, null handling, or error behavior would change.',
    'Do not automatically alter ambiguous queries or business-critical writes without explicit review.'
]: bullet(item)

heading('4. Dependency and Business-Logic Discovery')
for item in [
    'Build navigable dependency chains from web routes, CLI scripts, cron jobs, queue workers, APIs, and other entry points through PHP modules, database calls, templates, and external services.',
    'Infer undocumented behavior from conditionals, transformations, feature flags, configuration, and database interactions.',
    'Label conclusions as confirmed or inferred and link each explanation to supporting code evidence.',
    'Identify workflows affected by each finding or proposed change, such as authentication, checkout, reporting, imports, scheduled jobs, and administration.'
]: bullet(item)

heading('5. Characterization and Regression Tests')
for item in [
    'Detect the existing test framework or recommend a compatible setup, preferably PHPUnit.',
    'Generate characterization tests from existing behavior before refactoring, including HTTP responses, CLI output and exit codes, database results, edge cases, and error paths.',
    'Use fixtures, fakes, or containerized dependencies where practical; avoid production-data assumptions.',
    'Mark tests that rely on inferred behavior or incomplete environmental evidence.',
    'Run generated tests against the baseline revision before presenting them as regression protection.'
]: bullet(item)

heading('6. Small, Reviewable Refactors')
for item in [
    'Propose independently reviewable and mergeable changes rather than broad rewrites.',
    'Include scope, affected files, rationale, expected behavior preservation, workflow impact, test coverage, risk level, rollback guidance, and a focused diff for each proposal.',
    'Sequence changes into low-risk migration units, such as modernizing the database bootstrap before migrating a user lookup query.',
    'Require explicit approval before applying changes, creating commits, or opening pull requests.'
]: bullet(item)

heading('7. MySQL 8.4 SQL Compatibility')
for item in [
    'Analyze SQL in PHP source, SQL files, migrations, query builders or ORMs where possible, and supplied stored-procedure references.',
    'Report MySQL 8.4 risks involving syntax, reserved words, SQL modes, character sets and collations, authentication assumptions, and storage-engine behavior.',
    'Identify invalid GROUP BY use, zero dates, implicit conversions, unsigned arithmetic, identifier quoting, incompatible functions, deprecated constructs, and material query-performance risks.',
    'Link each SQL finding to its source query and calling workflow; provide rewritten SQL only when semantics can be preserved with reasonable confidence.'
]: bullet(item)

heading('8. Deliverables')
table = doc.add_table(rows=1, cols=2)
table.alignment = WD_TABLE_ALIGNMENT.CENTER
table.style = 'Table Grid'
hdr = table.rows[0].cells
hdr[0].text = 'Deliverable'
hdr[1].text = 'Required content'
rows = [
    ('Executive summary', 'Readiness, upgrade blockers, risk areas, migration phases, and affected workflows.'),
    ('Human-readable report', 'Markdown or HTML report with findings, dependency chains, proposed patches, and a test plan.'),
    ('Machine-readable report', 'JSON or SARIF output suitable for CI and issue tracking.'),
    ('Patch series', 'Optional pull-request-ready changes; never applied or submitted without approval.'),
    ('Change summary', 'Behavior, compatibility, database impact, affected workflows, and verification steps per patch or release.')
]
for a, b in rows:
    cells = table.add_row().cells
    cells[0].text = a
    cells[1].text = b
for row in table.rows:
    for cell in row.cells:
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        for p in cell.paragraphs:
            p.paragraph_format.space_after = Pt(3)
            for r in p.runs:
                r.font.name = 'Times New Roman'; r.font.size = Pt(10)
for cell in hdr:
    for p in cell.paragraphs:
        for r in p.runs:
            r.font.bold = True

heading('9. Safety, Privacy, and Operational Requirements')
for item in [
    'Operate in read-only analysis mode by default.',
    'Do not transmit source code, credentials, environment values, customer data, or database dumps outside the approved execution environment.',
    'Redact secrets from reports, logs, patches, and generated tests.',
    'Make analysis reproducible from the selected repository revision and configuration; cache results by commit hash where appropriate.',
    'Support configurable target PHP versions and MySQL 8.4 as the database compatibility target.'
]: bullet(item)

heading('10. Acceptance Criteria')
criteria = [
    'Given a PHP 5.6 repository, the tool reports PHP 8.x incompatibilities with file and line references, severity, explanation, and actionable remediation.',
    'Every detected mysql_* call is mapped to a reviewed PDO or mysqli migration path or is explicitly marked unresolved.',
    'Critical workflows can be traced through relevant code and database dependencies.',
    'Generated characterization tests pass on the baseline before they are relied upon as regression protection.',
    'Each proposed change is small, reviewable, and includes impact and validation guidance.',
    'MySQL 8.4 findings identify source locations, calling workflows, and compatible alternatives where safe.'
]
for item in criteria: numbered(item)

footer = section.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
fr = footer.add_run('PHP Modernization Analyzer Requirements  |  Page ')
fr.font.name = 'Times New Roman'; fr.font.size = Pt(9)
fld = OxmlElement('w:fldSimple'); fld.set(qn('w:instr'), 'PAGE'); footer._p.append(fld)

doc.core_properties.title = 'PHP Modernization Analyzer Requirements Specification'
doc.core_properties.subject = 'Requirements for PHP 5.6 to PHP 8.x and MySQL 8.4 modernization analysis'
doc.save(OUT)
print(OUT)
