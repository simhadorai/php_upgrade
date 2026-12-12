from io import BytesIO
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.table import Table, TableStyleInfo


SEVERITIES = ("critical", "high", "medium", "low")


def build_tracking_workbook(project, scan, findings, workflows, proposals) -> BytesIO:
    """Create a filterable, review-ready workbook from persisted scan data."""
    workbook = Workbook()
    overview = workbook.active
    overview.title = "Overview"
    overview.sheet_view.showGridLines = False
    overview.merge_cells("B2:D2")
    overview["B2"] = "PHP Modernization Scan"
    overview["B2"].font = Font(name="Arial", size=16, bold=True, color="FFFFFF")
    overview["B2"].fill = PatternFill("solid", fgColor="172B4D")
    pairs = [("Project", project.name), ("PHP target", project.target_php), ("MySQL target", project.target_mysql), ("Scan status", scan.status.title()), ("Exported", datetime.now().strftime("%Y-%m-%d %H:%M"))]
    for row, (label, value) in enumerate(pairs, 4):
        overview.cell(row, 2, label).font = Font(bold=True, color="FFFFFF")
        overview.cell(row, 2).fill = PatternFill("solid", fgColor="1F6FEB")
        overview.cell(row, 3, value)
    overview["B11"] = "Findings by severity"
    overview["B11"].font = Font(bold=True, color="FFFFFF")
    overview["B11"].fill = PatternFill("solid", fgColor="172B4D")
    for row, severity in enumerate(SEVERITIES, 12):
        overview.cell(row, 2, severity.title())
        overview.cell(row, 3, sum(item.severity == severity for item in findings))
    overview.column_dimensions["A"].width = 3
    overview.column_dimensions["B"].width = 24
    overview.column_dimensions["C"].width = 55

    tab = workbook.create_sheet("Findings")
    headers = ["Severity", "Category", "Rule", "Finding", "File", "Line", "Workflow", "Confidence", "Recommendation", "Evidence", "Owner", "Status", "Target date", "Notes"]
    tab.append(headers)
    for item in findings:
        tab.append([item.severity.title(), item.category, item.rule_id, item.title, item.file_path, item.line_number, item.workflow or "Unmapped", item.confidence.title(), item.recommendation, item.evidence, "", "Open", "", ""])
    _style_table(tab, "FindingsTable", [12, 16, 24, 34, 42, 9, 24, 14, 55, 55, 18, 14, 16, 38])

    flow_tab = workbook.create_sheet("Workflows")
    flow_tab.append(["Workflow", "Entry point", "Dependency chain", "Confidence", "Business owner", "Notes"])
    for item in workflows:
        flow_tab.append([item.name, item.entrypoint, " -> ".join(item.dependency_chain), item.confidence.title(), "", ""])
    _style_table(flow_tab, "WorkflowsTable", [28, 42, 58, 14, 22, 42])

    proposal_tab = workbook.create_sheet("Refactor plan")
    proposal_tab.append(["Proposal", "Scope", "Risk", "Rationale", "Validation", "Owner", "Status"])
    for item in proposals:
        proposal_tab.append([item.title, item.scope, item.risk.title(), item.rationale, item.validation, "", "Proposed"])
    _style_table(proposal_tab, "RefactorPlanTable", [32, 52, 14, 55, 55, 22, 16])
    output = BytesIO(); workbook.save(output); output.seek(0)
    return output


def _style_table(sheet, name: str, widths: list[int]) -> None:
    sheet.freeze_panes = "A2"
    for index, cell in enumerate(sheet[1], 1):
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="172B4D")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.column_dimensions[cell.column_letter].width = widths[index - 1]
    for row in sheet.iter_rows(min_row=2):
        for cell in row: cell.alignment = Alignment(vertical="top", wrap_text=True)
    if sheet.max_row > 1:
        table = Table(displayName=name, ref=f"A1:{sheet.cell(1, len(widths)).column_letter}{sheet.max_row}")
        table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        sheet.add_table(table)
