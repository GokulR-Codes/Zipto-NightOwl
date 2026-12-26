"""Create the authoritative CFO memo and the illustrated decision guide."""

import argparse
import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf as fitz
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).resolve().parent
HOME = HERE.parent
SOURCE = HOME / "analysis"
if not SOURCE.exists():
    SOURCE = HOME.parent / "zippto_night_owl_analysis"
OUT = HOME.parent / "output" / "pdf" if SOURCE.parent != HOME else HOME
WIDTH, HEIGHT = 780, 900
BODY_WIDTH = WIDTH - 96
NAVY = colors.HexColor("#142643")
TEAL = colors.HexColor("#007D70")
SLATE = colors.HexColor("#425674")
LIGHT = colors.HexColor("#F0F5FB")
RULE = colors.HexColor("#D9E4F1")


def register_fonts():
    fonts = Path("C:/Windows/Fonts")
    pdfmetrics.registerFont(TTFont("Segoe", str(fonts / "segoeui.ttf")))
    pdfmetrics.registerFont(TTFont("Segoe-Bold", str(fonts / "segoeuib.ttf")))
    pdfmetrics.registerFont(TTFont("Code", str(fonts / "consola.ttf")))
    pdfmetrics.registerFontFamily("Segoe", normal="Segoe", bold="Segoe-Bold")


def styles():
    kwargs = dict(fontName="Segoe", textColor=NAVY)
    return {
        "body": ParagraphStyle("Body", **kwargs, fontSize=12, leading=17, spaceAfter=10),
        "small": ParagraphStyle("Small", **kwargs, fontSize=10.6, leading=14, spaceAfter=7),
        "cell": ParagraphStyle("Cell", **kwargs, fontSize=9.7, leading=12),
        "numeric": ParagraphStyle("Numeric", **kwargs, fontSize=9.7, leading=12, alignment=TA_RIGHT),
        "th": ParagraphStyle("TH", fontName="Segoe-Bold", textColor=colors.white, fontSize=9.7, leading=12),
        "title": ParagraphStyle("Title", fontName="Segoe-Bold", textColor=NAVY, fontSize=30, leading=36, spaceAfter=12),
        "subhead": ParagraphStyle("Subhead", fontName="Segoe-Bold", textColor=NAVY, fontSize=16, leading=20, spaceBefore=10, spaceAfter=6),
        "label": ParagraphStyle("Label", fontName="Segoe-Bold", textColor=TEAL, fontSize=10, leading=14, spaceAfter=5),
        "code": ParagraphStyle("Code", fontName="Code", textColor=NAVY, fontSize=9.5, leading=12, spaceAfter=8,
                               backColor=LIGHT, borderPadding=8),
    }


def money(amount, decimals=0, signed=False):
    prefix = "−" if amount < 0 else "+" if signed else ""
    integer, *fraction = f"{abs(amount):.{decimals}f}".split(".")
    if len(integer) > 3:
        before, last = integer[:-3], integer[-3:]
        groups = [before[max(i-2,0):i] for i in range(len(before),0,-2)]
        integer = ",".join([*reversed(groups),last])
    return f"{prefix}₹{integer}" + ("." + fraction[0] if fraction else "")


def marked(value):
    value = escape(str(value)).replace("&lt;br&gt;", "<br/>")
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)


def pdf_header(canvas, doc):
    canvas.setFillColor(NAVY)
    canvas.setFont("Segoe-Bold", 10)
    canvas.drawString(48, HEIGHT-35, "ZIPPTO / NIGHT OWL")
    canvas.setFillColor(TEAL)
    canvas.drawRightString(WIDTH-48, HEIGHT-35, "V1.1  /  2026 IST")
    canvas.setStrokeColor(RULE)
    canvas.line(48, HEIGHT-48, WIDTH-48, HEIGHT-48)
    canvas.line(48, 40, WIDTH-48, 40)
    canvas.setFillColor(SLATE)
    canvas.setFont("Segoe", 9)
    canvas.drawString(48, 25, "Zippto v1.1 · INR · Launch 28 September to 22 November 2026")
    canvas.drawRightString(WIDTH-48,25,str(doc.page + doc.page_offset))


def render(path, story, title, page_offset=0):
    doc = SimpleDocTemplate(str(path), pagesize=(WIDTH,HEIGHT), leftMargin=42,rightMargin=42,
                            topMargin=64,bottomMargin=54,title=title,author="Zippto Night Owl")
    doc.page_offset = page_offset
    doc.build(story,onFirstPage=pdf_header,onLaterPages=pdf_header)


class Content:
    def __init__(self):
        self.style = styles()
        self.story = []

    def p(self, value, kind="body"):
        self.story.append(Paragraph(marked(value), self.style[kind]))

    def title(self, label, value):
        self.p(label, "label")
        self.p(value, "title")

    def table(self, headers, rows, widths=None, numbers=(), padding=6):
        widths = widths or [BODY_WIDTH/len(headers)]*len(headers)
        cells = [[Paragraph(marked(h),self.style["th"]) for h in headers]]
        for row in rows:
            cells.append([Paragraph(marked(value),self.style["numeric" if i in numbers else "cell"])
                          for i,value in enumerate(row)])
        table = Table(cells,colWidths=widths,repeatRows=1,hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),NAVY),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,LIGHT]),
            ("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),padding),
            ("BOTTOMPADDING",(0,0),(-1,-1),padding),("LINEBELOW",(0,-1),(-1,-1),.7,RULE),
        ]))
        self.story.extend([table,Spacer(1,10)])

    def next_page(self):
        self.story.append(PageBreak())

    def markdown(self, text):
        lines = text.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if line.startswith("|"):
                header = [s.strip() for s in line.strip("|").split("|")]
                rows = []
                i += 2
                while i < len(lines) and lines[i].startswith("|"):
                    rows.append([s.strip() for s in lines[i].strip("|").split("|")])
                    i += 1
                first = 158 if len(header)<6 else 105
                if header[:2] == ["City","Baseline metric"]:
                    widths = [76,208,110,110,108,72]
                else:
                    widths = [first]+[(BODY_WIDTH-first)/(len(header)-1)]*(len(header)-1)
                if header[:2] == ["City","Paid demand"]:
                    widths=[100,87,100,101,100,196]
                self.table(header,rows,widths,padding=4 if len(rows)>12 else 6)
                continue
            if line.startswith("## "):
                self.p(line[3:],"subhead")
            elif line.startswith("### "):
                self.p(line[4:],"subhead")
            elif line:
                self.p(line.removeprefix("- "),"small")
            i += 1


def memo(path, audit):
    content = Content()
    content.title("CFO DECISION MEMO", "Test ₹25 paid delivery in Bengaluru")
    content.p("End blanket free delivery. Run a four-week Bengaluru pilot only with a refund-reconciled exit gate. "
              "Hold Mumbai and pause Gurugram and Hyderabad, subject to confirming which overnight costs are avoidable.")
    values = audit["pilot"]
    decisions = {"Bengaluru":"Conditional pilot","Mumbai":"Hold","Gurugram":"Pause","Hyderabad":"Pause"}
    def scenario(city,demand,leakage):
        return next(row for row in values[city]["scenarios"] if row["demand"]==demand and row["leakage"]==leakage)
    rows = [[city,money(scenario(city,1,0)["margin"],signed=True),
             f"{values[city]['floor']:.1%}",decisions[city]] for city in decisions]
    content.table(["City","4-week CM at 100% paid demand","Break-even demand","Decision"],rows,[126,207,148,203],(1,2))

    content.p("Evidence", "subhead")
    content.p("**1. Unit economics.** Night lost ₹6.32 lakh over eight weeks. Each order generated ₹48.71 before store costs and "
              "absorbed ₹70.23 in store cost, leaving −₹21.52. Bengaluru clears the full store bill at 87.2% of paid-control demand. Mumbai needs 101.2%.", "small")
    content.p("**2. Demand and subsidy.** Night generated 29,343 orders (16.89% of launch orders) and an 85.72% repeat rate. "
              "Free delivery lifted frequency by +14.85% (95% CI +10.09% to +19.83%) while lowering variable contribution by "
              "₹12.48 per assigned user (Holm p = 1.65e-47). Weekly lift fell from +36.57% to −0.03% (Wald p = 5.27e-12).", "small")
    content.p("**3. Stores and refunds.** Refunded GMV was 2.72% at night versus 1.81% by day and 2.89% for Bengaluru control. "
              "Bengaluru store SBEN01 already earned +₹637 under blended pricing.", "small")

    content.p("Risks and week-four exit gate", "subhead")
    base = scenario("Bengaluru",1,0)["margin"]
    full = scenario("Bengaluru",1,1)["margin"]
    partial = scenario("Bengaluru",1,.22)["margin"]
    reduced = scenario("Bengaluru",.9,.22)["margin"]
    low = scenario("Bengaluru",.9,0)["low"]
    high = scenario("Bengaluru",.9,0)["high"]
    content.p(f"**Refund leakage.** A 22% margin reversal reduces Bengaluru’s 100%-demand profit by 38%, from {money(base,signed=True)} to "
              f"{money(partial,signed=True)}, and makes the 90% case {money(reduced,signed=True)}. Full refund write-off makes the 100% case {money(full,signed=True)}.", "small")
    content.p(f"**Sampling and attrition.** Bengaluru’s 90%-demand point estimate before refunds is +₹8,184, with a 95% CI of "
              f"{money(low,signed=True)} to {money(high,signed=True)}. Former free-delivery users may order less often at ₹25 than the paid control cohort did.", "small")
    content.p("**Operations and continuation.** Confirm what portion of ₹2,300 per store-night disappears when a site closes. "
              "Monitor 28.35% within 10 minutes and 80.31% within 15 minutes. After four weeks, continue only if contribution is positive "
              "after posting all refunds, reserving for unresolved refund exposure and charging actual store costs. If the gate fails, end the pilot or test a smaller footprint starting with SBEN01.", "small")
    render(path,content.story,"Night Owl - CFO Memo")
    with fitz.open(path) as doc:
        assert len(doc)==1, "CFO memo must fit on one page"


def write_methods(path, audit, experiment, page_offset):
    content=Content()
    content.title("M1 / DATA QUALITY", "From 340,249 raw rows to 316,981 deliveries")
    content.p("The full observation window runs from 3 August through 22 November 2026 IST. Launch spans 28 September through "
              "22 November (W9–W16). Night covers 00:00 inclusive to 04:00 exclusive IST.")
    content.table(["Stage","Rows removed","Rows left"],[
        ("Raw rows","—","340,249"),("Resolve duplicates","3,702","336,547"),("Exclude canonical test rows","900","335,647"),
        ("Exclude non-test cancellations","8,661","326,986"),("Link refund adjustments to original deliveries","10,005","316,981")
    ],[444,120,120],(1,2))
    answer_text=(SOURCE/"answer_table.md").read_text(encoding="utf8")
    for line in answer_text.splitlines():
        if line.startswith(("- **Clock audit","- **City standardization","- **Duplicates and SLA","- **Refund attribution","- **Store costs")):
            content.p(line[2:],"small")

    content.next_page()
    content.title("M2 / UNIT ECONOMICS", "Where the store charge changes the result")
    content.p("Since launch. Net revenue is 22% × (gross GMV − discount) + delivery fee. Rider cost follows the IST hour. "
              "Contribution deducts rider, packaging and applicable store costs. All money columns below are per delivered order.")
    rows = audit["economics"]
    fields = ("gross","discount","fee","revenue","rider","pack","fixed","margin","refund")
    formatted=[]
    for band in ("Night","Day"):
        subtotal=[row for row in rows if row["band"]==band]
        for row in subtotal:
            formatted.append([row["city"],band,f"{row['orders']:,}",*[money(row[k]/row["orders"],2) for k in fields]])
        orders=sum(row["orders"] for row in subtotal)
        formatted.append(["**Total**",band,f"**{orders:,}**",*[money(sum(row[k] for row in subtotal)/orders,2) for k in fields]])
    orders=sum(row["orders"] for row in rows)
    formatted.append(["**All**","Both",f"**{orders:,}**",*[money(sum(row[k] for row in rows)/orders,2) for k in fields]])
    content.table(["City","Band","Orders","Gross GMV","Discount","Fee","Net rev.","Rider","Pack","Store","CM","Refunded GMV"],
                  formatted,[77,38,50,63,51,48,64,50,44,57,66,76],tuple(range(2,12)))
    content.p("Contribution reconciles to −₹631,513.43 at night and ₹14,030,313.76 by day. Store cost is ₹2,060,800 across "
              "16 stores and 56 nights, including any night with zero orders. The observed extract has 0 idle nights.", "small")
    content.p("Break-even by fee policy", "subhead")
    content.table(["Launch Night pricing","Fee / order","Variable CM / order","Orders / store-night at break-even"],
                  [["Paid control" if arm=="control" else "Free delivery",money(fee,2),money(variable,2),f"{density:.1f}"]
                   for arm,_,fee,variable,density in audit["arms"]],[178,130,144,232],(1,2,3))
    content.p("Observed refund sensitivity", "subhead")
    sensitivity=[]
    for band in ("Night","Day"):
        selection=[row for row in rows if row["band"]==band]
        n=sum(row["orders"] for row in selection)
        base=sum(row["margin"] for row in selection)
        refund=sum(row["refund"] for row in selection)
        sensitivity.append([band,*[money((base-leak*refund)/n,2) for leak in (0,.22,1)]])
    content.table(["CM / order","0% · Cost sheet","22% · Margin reversal","100% · Refund write-off"],
                  sensitivity,[144,167,184,189],(1,2,3))

    content.next_page()
    content.title("M2 / STORE ECONOMICS", "Night contribution by enabled store")
    content.p("Observed CM combines both arms. Paid-scaled CM projects each store’s assigned-control demand and variable CM to its "
              "city’s whole assigned population for eight weeks and charges the store’s full schedule.")
    stores=[]
    for city,store,nights,cost,n,cm,paid_orders,paid_cm,refund in audit["stores"]:
        stores.append([city,store,f"{nights:,}",f"{n:,}",money(cost),money(cm,2,signed=True),money(cm/n,2,signed=True) if n else "—",
                       f"{paid_orders:,.0f}",money(paid_cm,2,signed=True),money(refund,2)])
    content.table(["City","Store","Nights","Orders","Store cost","Observed CM","CM / order","Paid orders","Paid-scaled CM","Refunded GMV"],
                  stores,[81,59,43,51,65,77,62,66,88,92],tuple(range(2,10)))
    content.p("SBEN01 was already positive under blended pricing (+₹636.62 or +₹0.25 per order). "
              "Mumbai’s SMUM02 clears its stand-alone store bill at the paid-scaled eight-week rate (+₹1,748.71).", "small")

    content.next_page()
    content.title("M4 / EXPERIMENT READOUT", "Free delivery increased orders and reduced contribution")
    sections=re.split(r"(?m)^## ",experiment)
    for section in sections[1:]:
        title,body=section.split("\n",1)
        if title=="Assignment and randomization checks":
            content.markdown(sections[0].split("\n",1)[1])
        elif title in ("Treatment effects","Weekly novelty check","Four-week paid-pilot uncertainty and refund sensitivity"):
            content.next_page()
            content.title("M4 / EXPERIMENT READOUT", title)
            content.markdown(body)
            continue
        if title=="Assignment and randomization checks":
            lead,sub=body.split("### Within-city baseline balance",1)
            content.p(title,"subhead")
            sub,fee=sub.split("**Delivery fees on delivered night orders.**",1)
            content.markdown(lead + "\n**Delivery fees on delivered night orders.**" + fee)
            content.next_page()
            content.title("M4 / RANDOMIZATION AUDIT", "Baseline balance within each city")
            content.markdown(sub)
        else:
            content.p(title,"subhead")
            content.markdown(body)

    content.next_page()
    content.title("M3 / VERIFIED ANSWERS", "Twelve business questions")
    sys_path = __import__("sys").path
    sys_path.insert(0,str(SOURCE))
    from run_analysis import result_text
    rendered=result_text(audit["answers"])
    content.table(["#","Business question","Verified result"],
                  [(number,title,result) for (number,title,_),result in zip(audit["queries"],rendered)],
                  [43,302,339])
    content.p("Q6 follows the literal cost sheet. Reversing 22% of refunded GMV would change CM per order to "
              "−₹24.36 at night and ₹94.88 by day. The queries require the tables and views created by analysis.sql.", "small")
    for offset in range(0,12,3):
        content.next_page()
        content.title("M3 / SQL QUERIES", f"Questions {offset+1}–{offset+3}")
        for number,title,query in audit["queries"][offset:offset+3]:
            content.p(f"Q{number}  {title}","subhead")
            content.story.append(Preformatted(query.strip(),content.style["code"]))
    render(path,content.story,"Night Owl - Decision Guide analysis",page_offset)


WALKTHROUGH = [
    ("Decision","Read the seven headline metrics, then select Night to see 29,343 orders, 85.72% repeat and −₹21.52 contribution per order.",
     "Use the hierarchy arrows on the contribution chart to drill from City to Store, Hour and Date. The table keeps all-hours and Night Net GMV visibly labeled."),
    ("Service","Compare on-time performance against the actual promise, then use the common 10-minute cutoff. Night reached 28.35% at 10 minutes versus 66.58% by day.",
     "Select Night to see 80.31% against the 15-minute promise and 2.72% refunded GMV. Select Day to see 66.58% against the 10-minute promise and 1.81% refunded GMV."),
    ("Economics","Read the city-by-band economics table before filtering. Change the refund deduction to test a 22% margin reversal or full refund write-off.",
     "At the pooled night rates, paid delivery needs 37.1 orders per store-night. Free delivery needs 61.7. Use individual city bars to inspect local thresholds."),
    ("Experiment","Pick W09 and W16 to compare launch-week lift (+36.57%) with final-week lift (−0.03%). Each estimate uses the complete selected-city assignment roster.",
     "Choose both arms to display the experiment contrast. The confidence lines are customer-level pointwise intervals. The detailed readout reports Holm-adjusted headline tests."),
    ("Paid pilot","Select Bengaluru, 90% paid demand and the literal cost sheet. Compare +₹8,184 with the 95% interval of −₹6,665 to +₹23,032.",
     "Select 22% refund deduction to see contribution fall to −₹4,772. The paid scenario holds the fee policy at control and charges the full selected store footprint."),
]


def walkthrough(doc, native):
    for i,(page_name,summary,action) in enumerate(WALKTHROUGH):
        page=doc.new_page(width=WIDTH,height=HEIGHT)
        font=Path("C:/Windows/Fonts/segoeui.ttf")
        bold=Path("C:/Windows/Fonts/segoeuib.ttf")
        page.insert_font(fontname="SG",fontfile=str(font))
        page.insert_font(fontname="SGB",fontfile=str(bold))
        ink=(.08,.15,.26)
        teal=(0,.49,.44)
        page.insert_text((48,36),"ZIPPTO / NIGHT OWL",fontname="SGB",fontsize=10,color=ink)
        page.insert_text((48,76),f"M5 / POWER BI WALKTHROUGH  /  {i+1:02d}",fontname="SGB",fontsize=11,color=teal)
        page.insert_text((48,119),page_name,fontname="SGB",fontsize=30,color=ink)
        rect=fitz.Rect(48,145,732,630)
        page.show_pdf_page(rect,native,i)
        page.insert_textbox(fitz.Rect(48,663,732,724),summary,fontname="SG",fontsize=13,color=ink,lineheight=1.38)
        page.insert_textbox(fitz.Rect(48,740,732,822),action,fontname="SG",fontsize=13,color=ink,lineheight=1.38)
        page.draw_line((48,860),(732,860),color=(.84,.89,.94))
        page.insert_text((726,875),str(i+2),fontname="SG",fontsize=9,color=ink)
        page.insert_text((48,875),"Default period W09–W16 · Week slicer exposes W01–W16 · Source: Power BI Desktop",fontname="SG",fontsize=9,color=ink)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native",type=Path,default=HERE/"native.pdf")
    parser.add_argument("--without-native",action="store_true")
    args=parser.parse_args()
    register_fonts()
    OUT.mkdir(parents=True,exist_ok=True)
    audit=json.loads((HERE/"checks.json").read_text(encoding="utf8"))
    experiment=(SOURCE/"experiment_readout.md").read_text(encoding="utf8")
    memo_path=OUT/"Night Owl - CFO Memo.pdf"
    guide_path=OUT/"Night Owl - Decision Guide.pdf"
    methods_path=HERE/"guide_sections.pdf"
    memo(memo_path,audit)
    native_count = 0 if args.without_native else len(WALKTHROUGH)
    write_methods(methods_path,audit,experiment,1+native_count)
    with fitz.open() as doc, fitz.open(memo_path) as first, fitz.open(methods_path) as sections:
        doc.insert_pdf(first)
        if not args.without_native:
            with fitz.open(args.native) as native:
                assert len(native)==len(WALKTHROUGH)
                walkthrough(doc,native)
        doc.insert_pdf(sections)
        toc=[[1,"CFO decision memo",1]]
        if native_count:
            toc.extend([1,name,i+2] for i,(name,_,_) in enumerate(WALKTHROUGH))
        for i,page in enumerate(sections,2+native_count):
            match=re.search(r"(?m)^M[1-4] / [^\n]+\n([^\n]+)",page.get_text())
            if match:
                toc.append([1,match[1],i])
        doc.set_toc(toc)
        doc.set_metadata(dict(title="Night Owl - Decision Guide",author="Zippto Night Owl"))
        doc.save(guide_path,garbage=4,deflate=True)
    methods_path.unlink()
    print(memo_path,guide_path,sep="\n")


if __name__=="__main__":
    main()
