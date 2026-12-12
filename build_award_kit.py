from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from pptx import Presentation
from pptx.util import Inches as PInches, Pt as PPt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor as PRGB
from pptx.enum.shapes import MSO_SHAPE
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

OUT = Path('award_kit'); OUT.mkdir(exist_ok=True)
NAVY, BLUE, SKY, GREEN, RED, TEXT, MUTED = '#172B4D', '#175CD3', '#E8F3FF', '#067647', '#B42318', '#101828', '#475467'

def hexrgb(value):
    value = value.lstrip('#'); return tuple(int(value[i:i+2], 16) for i in (0,2,4))

def doc_style(document):
    for name in ['Normal','Title','Heading 1','Heading 2']:
        style=document.styles[name]; style.font.name='Aptos'; style.font.color.rgb=RGBColor(*hexrgb(TEXT))
    document.styles['Normal'].font.size=Pt(11); document.styles['Normal'].paragraph_format.space_after=Pt(6)
    document.styles['Title'].font.size=Pt(20); document.styles['Heading 1'].font.size=Pt(15); document.styles['Heading 2'].font.size=Pt(12)
    for section in document.sections:
        section.top_margin=Inches(.75); section.bottom_margin=Inches(.7); section.left_margin=Inches(.8); section.right_margin=Inches(.8)

def add_bullets(document, items):
    for item in items: document.add_paragraph(item, style='List Bullet')

def nomination():
    d=Document(); doc_style(d)
    title=d.add_paragraph('Award Nomination: PHP Modernization Analyzer', style='Title'); title.alignment=WD_ALIGN_PARAGRAPH.CENTER
    subtitle=d.add_paragraph('A human-governed platform for reducing legacy application modernization risk'); subtitle.alignment=WD_ALIGN_PARAGRAPH.CENTER
    d.add_paragraph('Summary', style='Heading 1')
    d.add_paragraph('PHP Modernization Analyzer is a full-stack modernization platform designed for teams moving business-critical applications from PHP 5.6 toward PHP 8.x and MySQL 8.4. It converts a difficult code-upgrade exercise into an evidence-based, reviewable workflow that combines automated discovery with explicit human control.')
    d.add_paragraph('The challenge', style='Heading 1')
    d.add_paragraph('Legacy PHP upgrades are rarely only syntax changes. Database calls, implicit runtime behavior, undocumented business rules, SQL compatibility, and weak regression coverage can turn an upgrade into an operational risk. Traditional scanners identify issues but often leave delivery teams to translate thousands of findings into a safe plan.')
    d.add_paragraph('The innovation', style='Heading 1')
    add_bullets(d,[
        'Analyzes a local directory or Bitbucket repository with built-in rules plus tool-bundled PHPStan and PHPCompatibility checks for PHP 8 and MySQL 8.4 risks.',
        'Maps findings to source evidence, likely workflows, remediation guidance, and reviewable refactor proposals.',
        'Separates high-confidence syntax changes from database and behavior-sensitive work that requires a developer decision.',
        'Provides a built-in approve, reject, and needs-review workflow before any safe changes are applied.',
        'Creates PDF executive reports and Excel tracking workbooks for delivery governance.',
        'Uses PostgreSQL-backed background processing, audit logging, and encrypted Bitbucket credentials.'
    ])
    d.add_paragraph('Why it matters', style='Heading 1')
    d.add_paragraph('The project changes the modernization conversation from “Can we upgrade?” to “What can we safely change now, what must a human validate, and which workflows are affected?” This enables teams to move faster without disguising uncertainty as automation.')
    d.add_paragraph('Responsible AI and engineering controls', style='Heading 1')
    add_bullets(d,[
        'Read-only analysis is the default.', 'Unsafe SQL and business-logic changes are not auto-applied.', 'Every review decision and export is recorded in an audit trail.', 'Credentials are encrypted at rest.', 'Background workers isolate long-running scans from the web interface, show the active phase, and bound external analyzer runtime.', 'Large scan polling returns progress only until completion, keeping the reviewer interface responsive.'
    ])
    d.add_paragraph('Demonstration outcome', style='Heading 1')
    d.add_paragraph('A judge can submit a legacy repository, inspect prioritized findings, review workflow impact, approve a high-confidence correction, and obtain both the isolated safe-change folder and a human-review report. The result is a clear, defensible modernization plan rather than a black-box rewrite.')
    d.add_paragraph('Award criterion alignment', style='Heading 1')
    table=d.add_table(rows=1, cols=2); table.style='Table Grid'; table.rows[0].cells[0].text='Criterion'; table.rows[0].cells[1].text='Evidence'
    for a,b in [('Innovation','Combines upgrade analysis, workflow discovery, governed review, and remediation tracking in one product.'),('Impact','Reduces the operational uncertainty that delays legacy modernization.'),('Technical execution','React, FastAPI, PostgreSQL, worker-based processing, encryption, auditable APIs, PDF and Excel outputs.'),('Responsible design','Safe changes are isolated; uncertain changes are explicitly retained for human review.')]:
        cells=table.add_row().cells; cells[0].text=a; cells[1].text=b
    d.save(OUT/'Award_Nomination.docx')

def script_storyboard():
    d=Document(); doc_style(d)
    d.add_paragraph('PHP Modernization Analyzer', style='Title')
    d.add_paragraph('Two-minute demo script and video storyboard', style='Subtitle')
    scenes=[
        ('0:00-0:15','The problem','“A PHP 5.6 upgrade is not just a version change. Hidden database calls, undocumented workflows, and fragile business rules make it difficult to know what is safe to change.”','Show a legacy project and a large upgrade-risk list.'),
        ('0:15-0:35','The platform','“PHP Modernization Analyzer accepts a local directory or Bitbucket repository and creates an evidence-backed modernization plan.”','Show the project intake and Run analysis action.'),
        ('0:35-0:55','Prioritized intelligence','“Built-in rules, PHPStan, and PHPCompatibility identify PHP 8 incompatibilities, legacy mysql_* access, unsafe SQL, and MySQL 8.4 risks. Every finding points back to a file and line.”','Show scan phase, summary metrics, severity filter, and a finding.'),
        ('0:55-1:15','Workflow impact','“It connects technical findings to likely application workflows, helping teams see what may affect authentication, checkout, reporting, or scheduled jobs.”','Show workflows and refactor proposals.'),
        ('1:15-1:35','Human governance','“Automation does not replace engineering judgment. Reviewers approve, reject, or flag findings for further review inside the tool.”','Click Approve, Reject, and Needs review on a finding.'),
        ('1:35-1:52','Safe changes','“Only approved, high-confidence syntax changes are copied into a separate safe-corrections folder. SQL and behavior-sensitive work remains clearly highlighted in HUMAN_REVIEW.md.”','Show correction bundle output and human review file.'),
        ('1:52-2:00','Close','“The result is a faster, safer modernization workflow: measurable, reviewable, and ready for enterprise delivery.”','Show PDF/Excel export buttons and closing title.')]
    table=d.add_table(rows=1,cols=4); table.style='Table Grid'
    for cell,text in zip(table.rows[0].cells,['Timing','Scene','Voiceover','Screen action']): cell.text=text
    for row in scenes:
        cells=table.add_row().cells
        for cell,text in zip(cells,row): cell.text=text
    d.add_paragraph('Live demo checklist', style='Heading 1')
    add_bullets(d,['Use a non-sensitive legacy sample repository.', 'Prepare a completed scan to avoid waiting during the demonstration.', 'Show one high-confidence syntax finding and one blocked SQL finding.', 'End with PDF/Excel output and the audit-oriented review flow.'])
    d.save(OUT/'Demo_Script_and_Storyboard.docx')

def add_textbox(slide,x,y,w,h,text,size=18,color=TEXT,bold=False,align=PP_ALIGN.LEFT):
    box=slide.shapes.add_textbox(PInches(x),PInches(y),PInches(w),PInches(h)); p=box.text_frame.paragraphs[0]; p.text=text; p.alignment=align
    for run in p.runs: run.font.name='Aptos'; run.font.size=PPt(size); run.font.bold=bold; run.font.color.rgb=PRGB(*hexrgb(color))
    return box

def add_slide_title(slide, title, subtitle=None):
    add_textbox(slide,.65,.45,11.7,.5,title,25,NAVY,True)
    if subtitle: add_textbox(slide,.67,1.0,11.1,.35,subtitle,11,MUTED)

def deck():
    p=Presentation(); p.slide_width=PInches(13.333); p.slide_height=PInches(7.5); blank=p.slide_layouts[6]
    # Cover
    s=p.slides.add_slide(blank); bg=s.background.fill; bg.solid(); bg.fore_color.rgb=PRGB(*hexrgb(NAVY))
    add_textbox(s,.8,.85,8.8,.4,'AWARD PROJECT',12,'#B8D9FF',True)
    add_textbox(s,.8,1.45,9.5,1.15,'PHP Modernization\nAnalyzer',38,'#FFFFFF',True)
    add_textbox(s,.85,3.1,8.6,.55,'Human-governed modernization for legacy PHP applications',18,'#D6E4FF')
    add_textbox(s,.85,6.55,8.5,.3,'React  |  FastAPI  |  PostgreSQL  |  PHPStan  |  PHPCompatibility  |  Secure worker architecture',10,'#B8D9FF')
    # Slides helper
    def basic(title, subtitle=''):
        sl=p.slides.add_slide(blank); sl.background.fill.solid(); sl.background.fill.fore_color.rgb=PRGB(*hexrgb('#F7F9FC')); add_slide_title(sl,title,subtitle); return sl
    s=basic('Modernization risk is a business problem','Legacy upgrades fail when technical findings cannot be connected to workflow impact and safe action')
    for x,head,body in [(0.8,'Hidden behavior','Undocumented rules and implicit PHP runtime behavior'),(4.55,'Legacy data access','mysql_* calls, unsafe interpolation, changing SQL modes'),(8.3,'Delivery uncertainty','Thousands of findings with no clear review or ownership path')]:
        sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,PInches(x),PInches(2),PInches(3.25),PInches(2.7)); sh.fill.solid(); sh.fill.fore_color.rgb=PRGB(*hexrgb('#FFFFFF')); sh.line.color.rgb=PRGB(*hexrgb('#D9E2F1')); add_textbox(s,x+.25,2.35,2.75,.35,head,17,NAVY,True); add_textbox(s,x+.25,3.05,2.65,1.1,body,13,MUTED)
    s=basic('A governed platform from discovery to delivery','The tool turns source analysis into an auditable modernization workflow')
    steps=['Ingest repository','Analyze PHP and SQL','Map workflows','Review findings','Apply safe changes','Export tracking']
    for i,step in enumerate(steps):
        x=.65+i*2.08; sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,PInches(x),PInches(2.55),PInches(1.75),PInches(1.35)); sh.fill.solid(); sh.fill.fore_color.rgb=PRGB(*hexrgb(BLUE if i in (1,3,4) else SKY)); sh.line.fill.background(); add_textbox(s,x+.12,2.82,1.5,.6,step,12,'#FFFFFF' if i in (1,3,4) else NAVY,True,PP_ALIGN.CENTER)
    s=basic('Evidence-backed findings create a defensible upgrade plan','Each issue contains source location, severity, recommendation, and likely workflow impact')
    add_textbox(s,.85,1.8,4.1,.4,'What the analyzer detects',18,NAVY,True)
    for i,t in enumerate(['Built-in PHP 8 compatibility rules','PHPStan static-analysis diagnostics','PHPCompatibility checks for PHP 8.4','mysql_* access, unsafe SQL, and MySQL 8.4 risks','Undocumented workflow signals']): add_textbox(s,1.0,2.18+i*.55,4.0,.32,'• '+t,13,TEXT)
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,PInches(5.6),PInches(1.75),PInches(6.6),PInches(3.8)); sh.fill.solid(); sh.fill.fore_color.rgb=PRGB(*hexrgb('#FFFFFF')); sh.line.color.rgb=PRGB(*hexrgb('#D9E2F1')); add_textbox(s,5.95,2.08,5.8,.35,'[CRITICAL] Mysql Legacy',18,RED,True); add_textbox(s,5.95,2.65,5.6,.3,'login.php:42  |  Workflow: Authentication',12,MUTED); add_textbox(s,5.95,3.2,5.5,.55,'Replace mysql_* with PDO or mysqli and prepared statements.',13,TEXT); add_textbox(s,5.95,4.15,5.6,.6,'Evidence: mysql_query("SELECT ... WHERE id=$id")',11,MUTED)
    s=basic('Human judgment is built into the product','The platform refuses to disguise uncertain change as automation')
    for x,head,body,color in [(1.0,'Approve','High-confidence syntax correction is eligible for the safe folder',GREEN),(4.55,'Needs review','Developer validates business behavior, data semantics, and regression impact','#B54708'),(8.1,'Reject','Finding is intentionally preserved or not relevant',RED)]:
        sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,PInches(x),PInches(2.05),PInches(3.05),PInches(2.8)); sh.fill.solid(); sh.fill.fore_color.rgb=PRGB(*hexrgb('#FFFFFF')); sh.line.color.rgb=PRGB(*hexrgb(color)); add_textbox(s,x+.22,2.35,2.55,.35,head,19,color,True); add_textbox(s,x+.22,3.05,2.55,1.1,body,13,MUTED)
    s=basic('Safe changes and human-review work remain separate','Automation is narrow by design, while risk remains visible and traceable')
    add_textbox(s,.85,1.7,5.3,.35,'safe-corrections/',18,GREEN,True); add_textbox(s,.95,2.2,4.8,1.2,'Approved high-confidence syntax updates, copied without altering the original source.',14,TEXT)
    add_textbox(s,6.8,1.7,5.3,.35,'HUMAN_REVIEW.md',18,RED,True); add_textbox(s,6.9,2.2,4.8,1.2,'SQL, database behavior, and business-logic risks that require engineering ownership.',14,TEXT)
    s=basic('Enterprise-ready controls support real delivery teams','Security and governance are features, not afterthoughts')
    controls=[('Encrypted credentials','Bitbucket tokens are encrypted at rest'),('Bounded background analysis','PostgreSQL workers show scan phase and limit external-analyzer runtime'),('Audit trail','Project, scan, review, export, and correction events are recorded'),('Exportable governance','PDF review reports and Excel trackers support delivery planning')]
    for i,(h,b) in enumerate(controls):
        y=1.65+(i//2)*2.1; x=.9+(i%2)*6.1; sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,PInches(x),PInches(y),PInches(5.4),PInches(1.55)); sh.fill.solid(); sh.fill.fore_color.rgb=PRGB(*hexrgb('#FFFFFF')); sh.line.color.rgb=PRGB(*hexrgb('#D9E2F1')); add_textbox(s,x+.25,y+.25,4.8,.3,h,15,NAVY,True); add_textbox(s,x+.25,y+.75,4.8,.5,b,12,MUTED)
    s=basic('Award criteria: innovation, impact, execution, responsibility','A pragmatic modernization platform with a demonstrable end-to-end workflow')
    for i,(h,b) in enumerate([('Innovation','Connects legacy-code analysis to governed remediation.'),('Impact','Reduces uncertainty in business-critical upgrade work.'),('Execution','Full-stack product with persistent data and exports.'),('Responsible design','Only safe changes are applied; uncertainty is retained.')]):
        x=.9+(i%2)*6.05; y=1.75+(i//2)*2.05; add_textbox(s,x,y,5.3,.35,h,18,BLUE,True); add_textbox(s,x,y+.5,5.0,.7,b,13,MUTED)
    s=basic('The ask: recognize modernization that teams can trust','PHP Modernization Analyzer makes upgrades visible, reviewable, and safer to deliver')
    add_textbox(s,.85,2.0,11.5,.6,'From legacy code to a governed change plan',29,NAVY,True,PP_ALIGN.CENTER); add_textbox(s,1.4,3.0,10.4,.8,'A live demonstration can show intake, analysis, human review, safe correction isolation, audit evidence, and executive exports in under two minutes.',16,MUTED,False,PP_ALIGN.CENTER)
    p.save(OUT/'PHP_Modernization_Analyzer_Award_Deck.pptx')

def poster():
    path=OUT/'PHP_Modernization_Analyzer_Executive_Brief.pdf'; c=Canvas(str(path),pagesize=landscape(A4)); W,H=landscape(A4)
    c.setFillColor(HexColor(NAVY)); c.rect(0,H-120,W,120,fill=1,stroke=0); c.setFillColor(white); c.setFont('Helvetica-Bold',28); c.drawString(38,H-58,'PHP Modernization Analyzer'); c.setFont('Helvetica',14); c.drawString(40,H-84,'Human-governed legacy modernization for PHP 5.6 to PHP 8.x and MySQL 8.4')
    c.setFillColor(HexColor(TEXT)); c.setFont('Helvetica-Bold',16); c.drawString(40,H-153,'The project in one sentence')
    c.setFont('Helvetica',12); c.drawString(40,H-174,'A platform that turns legacy-code risks into a prioritized, reviewable, and auditable modernization plan.')
    cards=[('DISCOVER','Built-in rules, PHPStan, and PHPCompatibility identify PHP 8, SQL, and MySQL 8.4 risks'),('EXPLAIN','Source evidence, affected workflows, and small reviewable refactor proposals'),('GOVERN','Approve, reject, or escalate findings before changes are applied'),('DELIVER','Safe-corrections folder, HUMAN_REVIEW.md, PDF reports, and Excel trackers')]
    for i,(h,b) in enumerate(cards):
        x=40+(i%2)*390; y=H-285-(i//2)*120; c.setFillColor(HexColor('#FFFFFF')); c.roundRect(x,y,345,75,10,fill=1,stroke=0); c.setStrokeColor(HexColor('#D9E2F1')); c.roundRect(x,y,345,75,10,fill=0,stroke=1); c.setFillColor(HexColor(BLUE)); c.setFont('Helvetica-Bold',13); c.drawString(x+18,y+51,h); c.setFillColor(HexColor(MUTED)); c.setFont('Helvetica',10); text=c.beginText(x+18,y+33); text.setLeading(12)
        words=b.split(); line=''
        for word in words:
            if stringWidth(line+' '+word,'Helvetica',10)>305: text.textLine(line); line=word
            else: line=(line+' '+word).strip()
        text.textLine(line); c.drawText(text)
    c.setFillColor(HexColor(NAVY)); c.setFont('Helvetica-Bold',16); c.drawString(40,160,'Enterprise controls')
    c.setFont('Helvetica',11); c.setFillColor(HexColor(TEXT));
    for i,line in enumerate(['Background workers with visible phases and bounded analyzer runtime','Bundled PHPStan and PHPCompatibility for every input directory','Encrypted Bitbucket credentials and audit logging','High-confidence changes isolated from human-review work']): c.drawString(55,132-i*22,'• '+line)
    c.setFillColor(HexColor('#E8F3FF')); c.roundRect(460,58,330,114,10,fill=1,stroke=0); c.setFillColor(HexColor(NAVY)); c.setFont('Helvetica-Bold',15); c.drawString(482,142,'Why it deserves recognition')
    c.setFont('Helvetica',10.5); c.setFillColor(HexColor(TEXT)); text=c.beginText(482,120); text.setLeading(14); [text.textLine(x) for x in ['Modernization is often delayed by uncertainty.', 'This project makes uncertainty visible, assigns', 'human judgment where it belongs, and gives teams', 'a governed path to safe progress.']]; c.drawText(text)
    c.showPage(); c.save()

nomination(); script_storyboard(); deck(); poster(); print(OUT.resolve())
