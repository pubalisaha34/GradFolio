"""Create the evaluation set: realistic resumes in many layouts, each with the right answers.

Run from the backend folder:

    python -m scripts.make_eval_resumes

It writes tests/eval_resumes/*.pdf and *.docx plus truth.json, which lists what a perfect
parser would extract from each file. scripts/eval_parser.py compares the parser's output
with truth.json and prints accuracy per field. Every person, college project and contact
detail below is made up; colleges and companies are real names used only as examples.

The files cover the layouts students in India actually use:

    latex_classic.pdf       LaTeX "one page" template: Times font, small headings, dates pushed right
    indian_table.pdf        "CURRICULUM VITAE" title, academic table (Class X / XII / B.Tech),
                            "Technology Used:" lines, personal details and declaration
    sidebar_two_column.pdf  Canva-style layout: contact and skills in a left sidebar
    letter_spaced.pdf       spaced-out headings ("E D U C A T I O N"), "Aug. 2024 -- Dec. 2024"
                            dates, "Role at Company" lines and a GPA out of 4
    inline_headings.pdf     "Skills: Java, Spring Boot, ..." with the heading on the same line
    mechanical.pdf          a non-software branch: CAD tools, industrial training, positions of responsibility
    commerce_mba.pdf        BBA / MBA student: finance and business tools
    word_styled.docx        Word file with heading styles, bullet styles, an education table and the
                            contact details in the page header
    word_plain.docx         Word file with bold text instead of heading styles and tab-separated dates
    word_two_column.docx    Word file laid out with a two-column table
"""

import json
from pathlib import Path

import pymupdf

OUT = Path(__file__).resolve().parent.parent / "tests" / "eval_resumes"

# Real TrueType fonts (Liberation: metric-compatible with Arial and Times New Roman), embedded in the
# PDF like Word or LaTeX would. The built-in PDF fonts cannot show "–" or "•".
_LIB = Path("/usr/share/fonts/truetype/liberation")
FONTS = {
    "helv": ("LiberationSans-Regular", "LiberationSans-Bold", "LiberationSans-Italic"),
    "times": ("LiberationSerif-Regular", "LiberationSerif-Bold", "LiberationSerif-Italic"),
}
_FONT_CACHE: dict[str, pymupdf.Font] = {}


def _font_obj(name: str) -> pymupdf.Font:
    if name not in _FONT_CACHE:
        _FONT_CACHE[name] = pymupdf.Font(fontfile=str(_LIB / f"{name}.ttf"))
    return _FONT_CACHE[name]


class Pdf:
    """Writes text on A4 pages at exact positions, like a word processor or LaTeX would."""

    W, H = 595, 842

    def __init__(self, family: str = "helv", left: float = 50, right: float = 545) -> None:
        self.doc = pymupdf.open()
        self.regular, self.bold, self.italic = FONTS[family]
        self.left, self.right = left, right
        self.page = self.doc.new_page(width=self.W, height=self.H)
        self.y = 50.0

    def _font(self, bold: bool, italic: bool) -> str:
        return self.bold if bold else self.italic if italic else self.regular

    def text(self, x: float, y: float, text: str, size: float = 10, bold: bool = False, italic: bool = False,
             page: pymupdf.Page | None = None) -> None:
        name = self._font(bold, italic)
        (page or self.page).insert_text((x, y), text, fontsize=size, fontname=name.replace("-", ""),
                                        fontfile=str(_LIB / f"{name}.ttf"))

    def width(self, text: str, size: float, bold: bool = False, italic: bool = False) -> float:
        return _font_obj(self._font(bold, italic)).text_length(text, fontsize=size)

    def line(self, text: str, size: float = 10, bold: bool = False, italic: bool = False, x: float | None = None,
             right_text: str | None = None, right_italic: bool = False, gap: float = 3.5, center: bool = False) -> None:
        if self.y > self.H - 50:
            self.page = self.doc.new_page(width=self.W, height=self.H)
            self.y = 50.0
        self.y += size
        if center:
            x = (self.W - self.width(text, size, bold, italic)) / 2
        self.text(x if x is not None else self.left, self.y, text, size, bold, italic)
        if right_text:
            rx = self.right - self.width(right_text, size, False, right_italic)
            self.text(rx, self.y, right_text, size, False, right_italic)
        self.y += gap

    def rule(self) -> None:
        self.page.draw_line((self.left, self.y), (self.right, self.y), width=0.6)
        self.y += 3

    def bullet(self, text: str, glyph: str = "•", size: float = 10, indent: float = 12, wrap: int = 105) -> None:
        """A bullet point, wrapped onto more lines like a word processor does."""
        words, lines, current = text.split(), [], ""
        for word in words:
            if len(current) + len(word) + 1 > wrap:
                lines.append(current)
                current = word
            else:
                current = f"{current} {word}".strip()
        lines.append(current)
        for i, part in enumerate(lines):
            if i == 0:
                self.line(f"{glyph} {part}", size=size, x=self.left + indent, gap=2)
            else:
                self.line(part, size=size, x=self.left + indent + 8, gap=2)
        self.y += 1.5

    def save(self, name: str) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        self.doc.subset_fonts()
        self.doc.save(OUT / name, garbage=3, deflate=True)
        self.doc.close()


TRUTH: dict[str, dict] = {}


def truth(name: str, **fields) -> None:
    TRUTH[name] = fields


# --- 1. LaTeX classic ----------------------------------------------------------


def latex_classic() -> None:
    p = Pdf("times", left=40, right=555)
    p.line("Arjun Mehta", size=22, bold=True, center=True, gap=4)
    p.line("+91 98300 12345 | arjun.mehta.demo@example.com | linkedin.com/in/arjun-mehta-demo | github.com/arjunm-demo",
           size=9.5, center=True)

    def heading(text: str) -> None:
        p.y += 6
        p.line(text, size=12, bold=True, gap=1)
        p.rule()

    heading("Education")
    p.line("Jadavpur University", bold=True, right_text="Kolkata, India")
    p.line("Bachelor of Engineering in Computer Science and Engineering; CGPA: 9.12/10", italic=True,
           right_text="Aug 2022 – May 2026", right_italic=True)
    p.line("South Point High School", bold=True, right_text="Kolkata, India")
    p.line("Class XII, CBSE; 94.2%", italic=True, right_text="2022", right_italic=True)

    heading("Experience")
    p.line("Software Engineering Intern", bold=True, right_text="May 2025 – Jul 2025")
    p.line("Razorpay", italic=True, right_text="Bengaluru, India", right_italic=True)
    p.bullet("Built a reconciliation microservice in Go that matched 2M+ daily settlement records with 99.98% accuracy")
    p.bullet("Reduced p95 latency of the payouts API from 480 ms to 210 ms by adding Redis caching and batching")
    p.bullet("Wrote 60+ unit and integration tests, raising coverage of the module from 41% to 83%")
    p.line("Undergraduate Researcher", bold=True, right_text="Aug 2024 – Present")
    p.line("CMATER Lab, Jadavpur University", italic=True, right_text="Kolkata, India", right_italic=True)
    p.bullet("Trained a handwritten Bangla character recogniser with PyTorch reaching 96.4% test accuracy")
    p.bullet("Co-authored a paper accepted at ICDAR 2025 workshop on low-resource scripts")

    heading("Projects")
    p.line("Gitlytics | Python, FastAPI, React, PostgreSQL", bold=True, right_text="Jan 2025")
    p.bullet("Developed a dashboard that analyses commit history of any GitHub repository; used by 300+ students")
    p.bullet("Designed REST APIs with caching, cutting GitHub API calls by 70%")
    p.line("ChessVision | PyTorch, OpenCV", bold=True, right_text="Oct 2024")
    p.bullet("Built a model that reads a chess position from a photo and suggests the best move with Stockfish")

    heading("Technical Skills")
    p.line("Languages: C++, Python, Go, JavaScript, TypeScript, SQL")
    p.line("Frameworks: React, Node.js, FastAPI, PyTorch")
    p.line("Developer Tools: Git, Docker, Kubernetes, AWS, Linux, Redis")

    heading("Achievements")
    p.bullet("ICPC Asia West Regionalist 2024; ranked 48 of 1,200 teams")
    p.bullet("Codeforces Expert with a maximum rating of 1720")
    p.save("latex_classic.pdf")

    truth(
        "latex_classic.pdf",
        contact={"name": "Arjun Mehta", "email": "arjun.mehta.demo@example.com", "phone": "9830012345",
                 "linkedin": "linkedin.com/in/arjun-mehta-demo", "github": "github.com/arjunm-demo"},
        sections=["education", "experience", "projects", "skills", "achievements"],
        education=[
            {"institution": "Jadavpur University", "degree": "Bachelor of Engineering in Computer Science and Engineering",
             "end_year": 2026, "score": 9.12},
            {"institution": "South Point High School", "degree": "Class XII", "end_year": 2022, "score": 94.2},
        ],
        skills=["C++", "Python", "Go", "JavaScript", "TypeScript", "SQL", "React", "Node.js", "FastAPI", "PyTorch",
                "Git", "Docker", "Kubernetes", "AWS", "Linux", "Redis"],
        projects=["Gitlytics", "ChessVision"],
        experience=[
            {"organization": "Razorpay", "role": "Software Engineering Intern", "start": "2025-05"},
            {"organization": "CMATER Lab, Jadavpur University", "role": "Undergraduate Researcher", "start": "2024-08"},
        ],
        certifications=[],
        achievements=2,
    )


# --- 2. Indian CV with an academic table -----------------------------------------


def indian_table() -> None:
    p = Pdf("helv", left=45, right=550)
    p.line("CURRICULUM VITAE", size=14, bold=True, center=True, gap=10)
    p.line("SNEHA BANERJEE", size=16, bold=True, gap=4)
    p.line("Email: sneha.banerjee.demo@example.com", size=10)
    p.line("Mobile: +91-9123456780", size=10)
    p.line("Address: 24/1 Lake Road, Kolkata - 700029", size=10)

    def heading(text: str) -> None:
        p.y += 8
        p.line(text, size=11, bold=True, gap=4)

    heading("CAREER OBJECTIVE")
    p.line("To work in a challenging environment where I can use my programming skills and grow with the organisation.")

    heading("ACADEMIC QUALIFICATIONS")
    cols = [45, 150, 330, 420, 480]
    rows = [
        ("Qualification", "Institute", "Board/University", "Year", "Marks"),
        ("B.Tech (CSE)", "Heritage Institute of Technology", "MAKAUT", "2022-2026", "8.21 CGPA"),
        ("Class XII", "Delhi Public School, Ruby Park", "CBSE", "2022", "92.6%"),
        ("Class X", "Delhi Public School, Ruby Park", "CBSE", "2020", "95.2%"),
    ]
    for i, row in enumerate(rows):
        p.y += 14
        for x, cell in zip(cols, row):
            p.text(x, p.y, cell, size=9.5, bold=i == 0)
        p.y += 4

    heading("TECHNICAL SKILLS")
    p.line("Programming Languages : C, Java, Python")
    p.line("Web Technologies : HTML, CSS, JavaScript, PHP")
    p.line("Database : MySQL")
    p.line("Tools : VS Code, Git, Eclipse")

    heading("PROJECTS UNDERTAKEN")
    p.line("1. Online Blood Bank Management System", bold=True)
    p.line("Technology Used: PHP, MySQL, HTML, CSS", x=60)
    p.line("Description: A web portal that connects donors and hospitals; handled 150+ test requests during the demo.", x=60)
    p.line("2. Fake News Detection using Machine Learning", bold=True)
    p.line("Technology Used: Python, Scikit-learn, NLTK", x=60)
    p.line("Description: Trained a logistic regression model on 20,000 news articles with 91% accuracy.", x=60)

    heading("INTERNSHIPS / TRAININGS")
    p.bullet("Summer Training on Java Full Stack Development – Ardent Computech Pvt. Ltd. (June 2024 – July 2024)")
    p.bullet("Web Development Intern – Webskitters Technology Solutions (Jan 2025 – Mar 2025)")

    heading("CERTIFICATIONS")
    p.bullet("Python for Data Science – NPTEL (IIT Madras), 2024")
    p.bullet("Java (Basic) – HackerRank")

    heading("EXTRA-CURRICULAR ACTIVITIES")
    p.bullet("Volunteer, NSS unit of Heritage Institute of Technology (2023)")
    p.bullet("Won 2nd prize in the college coding contest Code Rush 2024")

    heading("STRENGTHS")
    p.line("Quick learner, team player, punctual")

    heading("PERSONAL DETAILS")
    p.line("Date of Birth : 12/04/2004")
    p.line("Father's Name : Subrata Banerjee")
    p.line("Languages Known : English, Bengali, Hindi")

    heading("DECLARATION")
    p.line("I hereby declare that the above information is true to the best of my knowledge.")
    p.line("Place: Kolkata", gap=2)
    p.line("Date:", gap=2)
    p.save("indian_table.pdf")

    truth(
        "indian_table.pdf",
        contact={"name": "Sneha Banerjee", "email": "sneha.banerjee.demo@example.com", "phone": "9123456780",
                 "linkedin": None, "github": None},
        sections=["summary", "education", "skills", "projects", "experience", "certifications", "achievements"],
        education=[
            {"institution": "Heritage Institute of Technology", "degree": "B.Tech (CSE)", "end_year": 2026, "score": 8.21},
            {"institution": "Delhi Public School, Ruby Park", "degree": "Class XII", "end_year": 2022, "score": 92.6},
            {"institution": "Delhi Public School, Ruby Park", "degree": "Class X", "end_year": 2020, "score": 95.2},
        ],
        skills=["C", "Java", "Python", "HTML", "CSS", "JavaScript", "PHP", "MySQL", "VS Code", "Git", "Eclipse"],
        projects=["Online Blood Bank Management System", "Fake News Detection using Machine Learning"],
        experience=[
            {"organization": "Ardent Computech Pvt. Ltd.", "role": "Summer Training on Java Full Stack Development",
             "start": "2024-06"},
            {"organization": "Webskitters Technology Solutions", "role": "Web Development Intern", "start": "2025-01"},
        ],
        certifications=["Python for Data Science", "Java (Basic)"],
        achievements=2,
    )


# --- 3. Sidebar, two columns ---------------------------------------------------------


def sidebar_two_column() -> None:
    p = Pdf("helv")
    page = p.page
    page.draw_rect(pymupdf.Rect(0, 0, 190, 842), color=None, fill=(0.93, 0.95, 0.98))
    y = 60.0

    def side(text: str, size: float = 9, bold: bool = False, gap: float = 13) -> None:
        nonlocal y
        p.text(25, y, text, size, bold)
        y += gap

    side("RITIKA GHOSH", 15, True, 18)
    side("Data Analyst", 10, False, 26)
    side("CONTACT", 11, True, 16)
    side("ritika.ghosh.demo@example.com")
    side("+91 90510 23456")
    side("linkedin.com/in/ritika-ghosh-demo")
    side("Kolkata, India", gap=26)
    side("SKILLS", 11, True, 16)
    for skill in ["Python", "SQL", "Power BI", "Tableau", "Advanced Excel", "Pandas", "Statistics", "A/B Testing"]:
        side(skill)
    y += 13
    side("CERTIFICATIONS", 11, True, 16)
    side("Google Data Analytics", gap=11)
    side("Certificate – Coursera")
    side("Microsoft Power BI Data", gap=11)
    side("Analyst Associate – Microsoft", gap=26)
    side("LANGUAGES", 11, True, 16)
    side("English, Bengali, Hindi")

    p.left, p.right = 215, 560
    p.y = 50

    def heading(text: str) -> None:
        p.y += 8
        p.line(text, size=11.5, bold=True, gap=5)

    heading("PROFILE")
    p.line("Statistics graduate who turns messy sales and customer data into dashboards", size=9.5)
    p.line("that managers use every week.", size=9.5)
    heading("EXPERIENCE")
    p.line("Data Analyst Intern", size=10, bold=True)
    p.line("Deloitte USI, Hyderabad | Jan 2025 – Apr 2025", size=9.5, italic=True)
    p.bullet("Automated a weekly revenue report in Python and SQL, saving 6 hours of manual work", size=9.5, wrap=70)
    p.bullet("Built 4 Power BI dashboards tracking 30+ KPIs for the retail client", size=9.5, wrap=70)
    p.line("Business Analyst Intern", size=10, bold=True)
    p.line("Tata Steel, Jamshedpur | May 2024 – Jul 2024", size=9.5, italic=True)
    p.bullet("Analysed 3 years of dispatch data and found delays costing Rs. 12 lakh a month", size=9.5, wrap=70)
    heading("PROJECTS")
    p.line("Sales Forecasting Dashboard", size=10, bold=True)
    p.bullet("Forecast monthly sales with Prophet; error under 8% on 2 years of data", size=9.5, wrap=70)
    p.line("Customer Churn Analysis", size=10, bold=True)
    p.bullet("Identified the 5 factors behind 70% of churn using logistic regression", size=9.5, wrap=70)
    heading("EDUCATION")
    p.line("B.Sc. (Hons) Statistics", size=10, bold=True)
    p.line("St. Xavier's College, Kolkata | 2021 – 2024 | CGPA 8.7/10", size=9.5)
    p.save("sidebar_two_column.pdf")

    truth(
        "sidebar_two_column.pdf",
        contact={"name": "Ritika Ghosh", "email": "ritika.ghosh.demo@example.com", "phone": "9051023456",
                 "linkedin": "linkedin.com/in/ritika-ghosh-demo", "github": None},
        sections=["summary", "experience", "projects", "education", "skills", "certifications"],
        education=[{"institution": "St. Xavier's College", "degree": "B.Sc. (Hons) Statistics", "end_year": 2024,
                    "score": 8.7}],
        skills=["Python", "SQL", "Power BI", "Tableau", "Excel", "Pandas", "Statistics", "A/B Testing"],
        projects=["Sales Forecasting Dashboard", "Customer Churn Analysis"],
        experience=[
            {"organization": "Deloitte USI", "role": "Data Analyst Intern", "start": "2025-01"},
            {"organization": "Tata Steel", "role": "Business Analyst Intern", "start": "2024-05"},
        ],
        certifications=["Google Data Analytics Certificate", "Microsoft Power BI Data Analyst Associate"],
        achievements=0,
    )


# --- 4. Spaced-out headings, "--" dates, GPA out of 4 ------------------------------------


def letter_spaced() -> None:
    p = Pdf("helv")
    p.line("KARTHIK IYER", size=20, bold=True, gap=4)
    p.line("karthik.iyer.demo@example.com  ·  (+91) 98450 12345  ·  github.com/karthik-iyer-demo", size=9.5)

    def heading(text: str) -> None:
        p.y += 9
        p.line(" ".join(text), size=11, gap=4)
        p.rule()

    heading("EDUCATION")
    p.line("Vellore Institute of Technology, Vellore", bold=True)
    p.line("B.Tech in Electronics and Communication Engineering -- GPA 3.6/4.0 -- 2021 -- 2025")

    heading("WORK EXPERIENCE")
    p.line("Machine Learning Intern at Samsung R&D Institute, Bengaluru (Aug. 2024 -- Dec. 2024)", bold=True)
    p.bullet("Compressed an on-device speech model by 4x with quantisation while keeping accuracy within 1%")
    p.bullet("Worked on the data pipeline for the model")
    p.line("Embedded Systems Intern at Bharat Electronics Limited, Chennai (Jun. 2023 -- Jul. 2023)", bold=True)
    p.bullet("Was responsible for testing firmware on ARM Cortex-M boards")

    heading("PROJECTS")
    p.line("Smart Irrigation Controller (Arduino, C, IoT)", bold=True)
    p.bullet("Designed a soil-moisture based irrigation controller that cut water use by 35% in a 2-acre field trial")
    p.line("Keyword Spotting on Microcontrollers (TensorFlow Lite, Python)", bold=True)
    p.bullet("I trained a tiny CNN that detects 10 voice commands in under 50 ms on a microcontroller")

    heading("SKILLS")
    p.line("Python, C, Embedded C, MATLAB, TensorFlow, TensorFlow Lite, Arduino, Verilog, IoT, Signal Processing")

    heading("CERTIFICATIONS")
    p.bullet("Deep Learning Specialization, Coursera (Aug. 2023)")
    p.bullet("Embedded Systems Essentials with Arm, edX (Jan. 2023)")
    p.save("letter_spaced.pdf")

    truth(
        "letter_spaced.pdf",
        contact={"name": "Karthik Iyer", "email": "karthik.iyer.demo@example.com", "phone": "9845012345",
                 "linkedin": None, "github": "github.com/karthik-iyer-demo"},
        sections=["education", "experience", "projects", "skills", "certifications"],
        education=[{"institution": "Vellore Institute of Technology",
                    "degree": "B.Tech in Electronics and Communication Engineering", "end_year": 2025, "score": 9.0}],
        skills=["Python", "C", "Embedded C", "MATLAB", "TensorFlow", "TensorFlow Lite", "Arduino", "Verilog", "IoT",
                "Signal Processing"],
        projects=["Smart Irrigation Controller", "Keyword Spotting on Microcontrollers"],
        experience=[
            {"organization": "Samsung R&D Institute", "role": "Machine Learning Intern", "start": "2024-08"},
            {"organization": "Bharat Electronics Limited", "role": "Embedded Systems Intern", "start": "2023-06"},
        ],
        certifications=["Deep Learning Specialization", "Embedded Systems Essentials with Arm"],
        achievements=0,
    )


# --- 5. Heading and content on the same line ---------------------------------------------


def inline_headings() -> None:
    p = Pdf("helv")
    p.line("Aditya Kumar", size=18, bold=True, gap=3)
    p.line("Durgapur, West Bengal | aditya.kumar.demo@example.com | 7003123456 | linkedin.com/in/aditya-kumar-demo",
           size=9.5)

    def heading(text: str) -> None:
        p.y += 8
        p.line(text, size=12, bold=True, gap=4)

    heading("Education")
    p.line("National Institute of Technology, Durgapur — B.Tech, Computer Science and Engineering (2021–2025)")
    p.line("CGPA: 8.04", x=60)

    heading("Work Experience")
    p.line("Tata Consultancy Services | Assistant System Engineer Trainee | Jun 2025 – Present", bold=True)
    p.bullet("Developed 8 REST APIs in Spring Boot for an insurance claims portal serving 40,000 users")
    p.bullet("Helped the team with testing")

    heading("Projects")
    p.line("Hotel Booking API (Java, Spring Boot, MySQL)", bold=True)
    p.bullet("Implemented booking, payments and cancellations with optimistic locking to stop double bookings")
    p.line("Expense Splitter App (Kotlin, Firebase)", bold=True)
    p.bullet("Built an Android app that splits group expenses; 1,000+ downloads on the Play Store")

    p.y += 8
    p.line("Skills: Java, Spring Boot, Hibernate, MySQL, REST APIs, Git, Jenkins, Kotlin, Firebase", gap=4)
    p.line("Certifications: Oracle Certified Associate, Java SE 8 Programmer (Oracle)", gap=4)
    p.line("Achievements: Secured AIR 2,314 in GATE CSE 2025", gap=4)
    p.save("inline_headings.pdf")

    truth(
        "inline_headings.pdf",
        contact={"name": "Aditya Kumar", "email": "aditya.kumar.demo@example.com", "phone": "7003123456",
                 "linkedin": "linkedin.com/in/aditya-kumar-demo", "github": None},
        sections=["education", "experience", "projects", "skills", "certifications", "achievements"],
        education=[{"institution": "National Institute of Technology, Durgapur",
                    "degree": "B.Tech, Computer Science and Engineering", "end_year": 2025, "score": 8.04}],
        skills=["Java", "Spring Boot", "Hibernate", "MySQL", "REST APIs", "Git", "Jenkins", "Kotlin", "Firebase"],
        projects=["Hotel Booking API", "Expense Splitter App"],
        experience=[{"organization": "Tata Consultancy Services", "role": "Assistant System Engineer Trainee",
                     "start": "2025-06"}],
        certifications=["Oracle Certified Associate, Java SE 8 Programmer"],
        achievements=1,
    )


# --- 6. Mechanical engineering ------------------------------------------------------


def mechanical() -> None:
    p = Pdf("times", left=45, right=550)
    p.line("ROHAN VERMA", size=18, bold=True, center=True, gap=3)
    p.line("B.Tech, Mechanical Engineering | rohan.verma.demo@example.com | +91 8017 654321", size=10, center=True)

    def heading(text: str) -> None:
        p.y += 7
        p.line(text.upper(), size=11.5, bold=True, gap=1)
        p.rule()

    heading("Academic Details")
    p.line("Indian Institute of Engineering Science and Technology, Shibpur", bold=True, right_text="2021 - 2025")
    p.line("B.Tech in Mechanical Engineering, CGPA 7.9/10")
    p.line("Kendriya Vidyalaya Fort William, Kolkata", bold=True, right_text="2021")
    p.line("AISSCE (CBSE), 89.4%")

    heading("Technical Proficiency")
    p.line("CAD/CAE: SolidWorks, AutoCAD, CATIA, ANSYS")
    p.line("Programming: MATLAB, Python")
    p.line("Manufacturing: CNC Programming, GD&T, Lean Manufacturing")

    heading("Industrial Training")
    p.line("Tata Motors, Jamshedpur — Vocational Trainee", bold=True, right_text="Jun 2024 - Jul 2024")
    p.bullet("Studied the engine assembly line and suggested a fixture change that cut cycle time by 12%")

    heading("Key Projects")
    p.line("Design and Analysis of a Formula Student Chassis", bold=True)
    p.bullet("Modelled a tubular space-frame chassis in SolidWorks and validated torsional stiffness in ANSYS")
    p.bullet("Reduced chassis weight by 9 kg while keeping a safety factor above 1.5")
    p.line("Solar-Powered Water Pump", bold=True)
    p.bullet("Built a 1 HP solar pump prototype for a village in Bankura that lifts 8,000 litres a day")

    heading("Positions of Responsibility")
    p.bullet("Captain, Team Ojas Racing — led 25 members to Formula Student India 2025")

    heading("Certifications")
    p.bullet("Six Sigma Yellow Belt – KPMG (2024)")
    p.save("mechanical.pdf")

    truth(
        "mechanical.pdf",
        contact={"name": "Rohan Verma", "email": "rohan.verma.demo@example.com", "phone": "8017654321",
                 "linkedin": None, "github": None},
        sections=["education", "skills", "experience", "projects", "achievements", "certifications"],
        education=[
            {"institution": "Indian Institute of Engineering Science and Technology, Shibpur",
             "degree": "B.Tech in Mechanical Engineering", "end_year": 2025, "score": 7.9},
            {"institution": "Kendriya Vidyalaya Fort William", "degree": "AISSCE (CBSE)", "end_year": 2021,
             "score": 89.4},
        ],
        skills=["SolidWorks", "AutoCAD", "CATIA", "ANSYS", "MATLAB", "Python", "CNC Programming", "GD&T",
                "Lean Manufacturing"],
        projects=["Design and Analysis of a Formula Student Chassis", "Solar-Powered Water Pump"],
        experience=[{"organization": "Tata Motors", "role": "Vocational Trainee", "start": "2024-06"}],
        certifications=["Six Sigma Yellow Belt"],
        achievements=1,
    )


# --- 7. Commerce / MBA -----------------------------------------------------------------


def commerce_mba() -> None:
    p = Pdf("helv")
    p.line("Neha Agarwal", size=18, bold=True, gap=3)
    p.line("neha.agarwal.demo@example.com | +91 98310 77889 | linkedin.com/in/neha-agarwal-demo", size=9.5)

    def heading(text: str) -> None:
        p.y += 8
        p.line(text, size=11.5, bold=True, gap=4)

    heading("Professional Summary")
    p.line("MBA (Finance) student with a year of experience in audit and a strong interest in equity research.")

    heading("Education")
    p.line("MBA, Finance — Indian Institute of Management Shillong", bold=True, right_text="2025 - 2027")
    p.line("Bachelor of Business Administration (BBA) — The Bhawanipur Education Society College", bold=True,
           right_text="2020 - 2023")
    p.line("Percentage: 84.5%", x=60)

    heading("Professional Experience")
    p.line("Audit Associate, KPMG India, Kolkata", bold=True, right_text="Jul 2023 - May 2024")
    p.bullet("Audited the books of 6 manufacturing clients with combined revenue of Rs. 2,400 crore")
    p.bullet("Responsible for vouching and ledger scrutiny")
    p.line("Summer Intern, ICICI Securities, Mumbai", bold=True, right_text="May 2026 - Jun 2026")
    p.bullet("Prepared an initiating-coverage report on 3 mid-cap FMCG companies with DCF valuations")

    heading("Key Skills")
    p.line("Financial Modelling | Excel | Tally ERP 9 | SAP FICO | Power BI | Market Research | Equity Research")

    heading("Academic Projects")
    p.line("Working Capital Analysis of Indian Cement Companies", bold=True)
    p.bullet("Compared cash conversion cycles of 10 listed cement firms over 5 years")

    heading("Awards & Honours")
    p.bullet("Winner, Finance case competition at IIM Shillong (2025), out of 140 teams")

    heading("Certifications")
    p.bullet("NISM Series V-A: Mutual Fund Distributors (NISM)")
    p.bullet("Financial Modelling & Valuation Analyst (CFI), 2024")
    p.save("commerce_mba.pdf")

    truth(
        "commerce_mba.pdf",
        contact={"name": "Neha Agarwal", "email": "neha.agarwal.demo@example.com", "phone": "9831077889",
                 "linkedin": "linkedin.com/in/neha-agarwal-demo", "github": None},
        sections=["summary", "education", "experience", "skills", "projects", "achievements", "certifications"],
        education=[
            {"institution": "Indian Institute of Management Shillong", "degree": "MBA, Finance", "end_year": 2027,
             "score": None},
            {"institution": "The Bhawanipur Education Society College",
             "degree": "Bachelor of Business Administration (BBA)", "end_year": 2023, "score": 84.5},
        ],
        skills=["Financial Modelling", "Excel", "Tally ERP 9", "SAP FICO", "Power BI", "Market Research",
                "Equity Research"],
        projects=["Working Capital Analysis of Indian Cement Companies"],
        experience=[
            {"organization": "KPMG India", "role": "Audit Associate", "start": "2023-07"},
            {"organization": "ICICI Securities", "role": "Summer Intern", "start": "2026-05"},
        ],
        certifications=["NISM Series V-A: Mutual Fund Distributors", "Financial Modelling & Valuation Analyst"],
        achievements=1,
    )


# --- 8-10. Word files ---------------------------------------------------------------


def word_styled() -> None:
    import docx
    from docx.shared import Pt

    d = docx.Document()
    header = d.sections[0].header.paragraphs[0]
    header.text = "ishita.sen.demo@example.com | +91 98741 55566 | linkedin.com/in/ishita-sen-demo"
    d.add_heading("Ishita Sen", level=0)
    d.add_heading("Education", level=1)
    table = d.add_table(rows=3, cols=4)
    for r, row in enumerate([
        ("Degree", "Institution", "Year", "Score"),
        ("B.Tech, Information Technology", "Techno Main Salt Lake", "2022 - 2026", "CGPA 8.45"),
        ("Higher Secondary (WBCHSE)", "Mahadevi Birla Shishu Vihar", "2022", "88%"),
    ]):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    d.add_heading("Experience", level=1)
    para = d.add_paragraph()
    para.add_run("Cognizant – Programmer Analyst Trainee").bold = True
    para.add_run("\tJan 2026 – Present")
    d.add_paragraph("Migrated 12 legacy reports from Crystal Reports to Power BI, cutting refresh time by 60%",
                    style="List Bullet")
    d.add_paragraph("Automated test-data creation with Python scripts", style="List Bullet")
    d.add_heading("Projects", level=1)
    para = d.add_paragraph()
    para.add_run("Campus Event Hub").bold = True
    para.add_run(" | React, Firebase")
    d.add_paragraph("Built an events app for 3,000 students with push notifications and QR check-in",
                    style="List Bullet")
    para = d.add_paragraph()
    para.add_run("Resume Screener").bold = True
    para.add_run(" | Python, spaCy, Streamlit")
    d.add_paragraph("Ranked 500 resumes against job descriptions using TF-IDF similarity", style="List Bullet")
    d.add_heading("Skills", level=1)
    d.add_paragraph("Python, Java, React, Firebase, SQL, Power BI, Streamlit, spaCy, Git")
    d.add_heading("Certifications", level=1)
    d.add_paragraph("AWS Certified Cloud Practitioner – Amazon Web Services (2025)", style="List Bullet")
    d.add_heading("Achievements", level=1)
    d.add_paragraph("Top 10 finalist, Smart India Hackathon 2024", style="List Bullet")
    for p in d.paragraphs:
        for run in p.runs:
            if run.font.size is None and p.style.name == "Normal":
                run.font.size = Pt(10.5)
    OUT.mkdir(parents=True, exist_ok=True)
    d.save(OUT / "word_styled.docx")

    truth(
        "word_styled.docx",
        contact={"name": "Ishita Sen", "email": "ishita.sen.demo@example.com", "phone": "9874155566",
                 "linkedin": "linkedin.com/in/ishita-sen-demo", "github": None},
        sections=["education", "experience", "projects", "skills", "certifications", "achievements"],
        education=[
            {"institution": "Techno Main Salt Lake", "degree": "B.Tech, Information Technology", "end_year": 2026,
             "score": 8.45},
            {"institution": "Mahadevi Birla Shishu Vihar", "degree": "Higher Secondary (WBCHSE)", "end_year": 2022,
             "score": 88.0},
        ],
        skills=["Python", "Java", "React", "Firebase", "SQL", "Power BI", "Streamlit", "spaCy", "Git"],
        projects=["Campus Event Hub", "Resume Screener"],
        experience=[{"organization": "Cognizant", "role": "Programmer Analyst Trainee", "start": "2026-01"}],
        certifications=["AWS Certified Cloud Practitioner"],
        achievements=1,
    )


def word_plain() -> None:
    import docx
    from docx.shared import Pt

    d = docx.Document()

    def para(text: str = "", bold: bool = False, size: float = 10.5):
        p = d.add_paragraph()
        run = p.add_run(text)
        run.bold, run.font.size = bold, Pt(size)
        return p

    para("VIKRAM SINGH", bold=True, size=16)
    para("Noida, Uttar Pradesh | vikram.singh.demo@example.com | 9876501234 | github.com/vikram-singh-demo")
    para("OBJECTIVE", bold=True, size=12)
    para("BCA graduate looking for a role as a backend developer.")
    para("EDUCATION", bold=True, size=12)
    para("Bachelor of Computer Applications (BCA)\t2020 – 2023", bold=True)
    para("Amity University, Noida – 78%")
    para("WORK EXPERIENCE", bold=True, size=12)
    para("Systems Engineer – Infosys, Mysuru\tOct 2023 – Present", bold=True)
    para("- Maintained Node.js microservices for a banking client handling 1M requests a day")
    para("- Reduced build time from 14 to 5 minutes by caching Docker layers")
    para("PROJECTS", bold=True, size=12)
    para("URL Shortener (Node.js, Express, MongoDB)", bold=True)
    para("- Built a URL shortener with rate limiting and click analytics; 5,000 links created")
    para("TECHNICAL SKILLS", bold=True, size=12)
    para("Languages: JavaScript, Python, SQL")
    para("Backend: Node.js, Express.js, MongoDB, PostgreSQL, Docker, Jenkins")
    para("CERTIFICATIONS", bold=True, size=12)
    para("- Infosys Certified Node.js Developer – Infosys (2024)")
    OUT.mkdir(parents=True, exist_ok=True)
    d.save(OUT / "word_plain.docx")

    truth(
        "word_plain.docx",
        contact={"name": "Vikram Singh", "email": "vikram.singh.demo@example.com", "phone": "9876501234",
                 "linkedin": None, "github": "github.com/vikram-singh-demo"},
        sections=["summary", "education", "experience", "projects", "skills", "certifications"],
        education=[{"institution": "Amity University", "degree": "Bachelor of Computer Applications (BCA)",
                    "end_year": 2023, "score": 78.0}],
        skills=["JavaScript", "Python", "SQL", "Node.js", "Express.js", "MongoDB", "PostgreSQL", "Docker", "Jenkins"],
        projects=["URL Shortener"],
        experience=[{"organization": "Infosys", "role": "Systems Engineer", "start": "2023-10"}],
        certifications=["Infosys Certified Node.js Developer"],
        achievements=0,
    )


def word_two_column() -> None:
    import docx
    from docx.shared import Pt

    d = docx.Document()
    table = d.add_table(rows=1, cols=2)
    left, right = table.cell(0, 0), table.cell(0, 1)

    def add(cell, text: str, bold: bool = False, size: float = 10, style: str | None = None, first: bool = False):
        p = cell.paragraphs[0] if first else cell.add_paragraph(style=style)
        run = p.add_run(text)
        run.bold, run.font.size = bold, Pt(size)

    add(left, "MEERA PILLAI", True, 16, first=True)
    add(left, "meera.pillai.demo@example.com")
    add(left, "+91 94470 11223")
    add(left, "github.com/meera-pillai-demo")
    add(left, "SKILLS", True, 12)
    for skill in ["Python", "Django", "PostgreSQL", "Docker", "AWS", "Celery", "Redis"]:
        add(left, skill)
    add(left, "LANGUAGES", True, 12)
    add(left, "English, Malayalam, Hindi")

    add(right, "EXPERIENCE", True, 12, first=True)
    add(right, "Backend Developer Intern, Zoho Corporation", True)
    add(right, "Jun 2025 – Aug 2025")
    add(right, "Built a Django service that sends 200,000 invoice reminders a day using Celery", style="List Bullet")
    add(right, "PROJECTS", True, 12)
    add(right, "Library Seat Booking | Django, PostgreSQL", True)
    add(right, "Created a seat booking system used by 1,200 students during exam weeks", style="List Bullet")
    add(right, "EDUCATION", True, 12)
    add(right, "College of Engineering Trivandrum", True)
    add(right, "B.Tech, Computer Science and Engineering | 2022 – 2026 | CGPA 8.9")
    OUT.mkdir(parents=True, exist_ok=True)
    d.save(OUT / "word_two_column.docx")

    truth(
        "word_two_column.docx",
        contact={"name": "Meera Pillai", "email": "meera.pillai.demo@example.com", "phone": "9447011223",
                 "linkedin": None, "github": "github.com/meera-pillai-demo"},
        sections=["skills", "experience", "projects", "education"],
        education=[{"institution": "College of Engineering Trivandrum",
                    "degree": "B.Tech, Computer Science and Engineering", "end_year": 2026, "score": 8.9}],
        skills=["Python", "Django", "PostgreSQL", "Docker", "AWS", "Celery", "Redis"],
        projects=["Library Seat Booking"],
        experience=[{"organization": "Zoho Corporation", "role": "Backend Developer Intern", "start": "2025-06"}],
        certifications=[],
        achievements=0,
    )


# --- Holdout set ---------------------------------------------------------------------
# Written after the parser was tuned on the files above, and not used for tuning, so the
# score on these is an honest estimate of accuracy on resumes the parser has not seen.

HOLDOUT = OUT / "holdout"
HOLDOUT_TRUTH: dict[str, dict] = {}


def _save_holdout(p: Pdf, name: str) -> None:
    HOLDOUT.mkdir(parents=True, exist_ok=True)
    p.doc.subset_fonts()
    p.doc.save(HOLDOUT / name, garbage=3, deflate=True)
    p.doc.close()


def holdout_tagline() -> None:
    p = Pdf("helv")
    p.line("PRIYANKA NAIR | Full Stack Developer", size=17, bold=True, gap=4)
    p.line("Phone: +91 99620 44871   Email: priyanka.nair.demo@example.com   GitHub: github.com/priyanka-nair-demo",
           size=9)

    def heading(text: str) -> None:
        p.y += 8
        p.line(text, size=11, bold=True, gap=2)
        p.rule()

    heading("EDUCATION")
    p.line("B.E. (Computer Engineering), PSG College of Technology, Coimbatore", bold=True, right_text="2020-24")
    p.line("CGPA: 8.7 / 10")
    heading("WORK HISTORY")
    p.line("Freshworks — Software Engineer I", bold=True)
    p.line("July 2024 – Present", italic=True)
    p.bullet("Shipped a customer-segmentation API used by 2,000+ businesses, written in Ruby on Rails and React")
    p.bullet("Cut CI pipeline time by 40% by parallelising RSpec suites")
    p.line("Chargebee — Software Engineering Intern", bold=True)
    p.line("Jan 2024 – Jun 2024", italic=True)
    p.bullet("Built webhooks retry dashboard in React and TypeScript")
    heading("TECHNICAL TOOLKIT")
    p.line("Ruby, JavaScript, TypeScript, React, Ruby on Rails, PostgreSQL, Redis, AWS, Docker")
    heading("PROJECTS")
    p.line("DevLog – a markdown blog engine (Next.js, MongoDB)", bold=True)
    p.bullet("Static site generator with full-text search; 150 GitHub stars")
    _save_holdout(p, "tagline_header.pdf")
    HOLDOUT_TRUTH["tagline_header.pdf"] = dict(
        contact={"name": "Priyanka Nair", "email": "priyanka.nair.demo@example.com", "phone": "9962044871",
                 "linkedin": None, "github": "github.com/priyanka-nair-demo"},
        sections=["education", "experience", "skills", "projects"],
        education=[{"institution": "PSG College of Technology", "degree": "B.E. (Computer Engineering)",
                    "end_year": 2024, "score": 8.7}],
        skills=["Ruby", "JavaScript", "TypeScript", "React", "Ruby on Rails", "PostgreSQL", "Redis", "AWS", "Docker"],
        projects=["DevLog – a markdown blog engine"],
        experience=[{"organization": "Freshworks", "role": "Software Engineer I", "start": "2024-07"},
                    {"organization": "Chargebee", "role": "Software Engineering Intern", "start": "2024-01"}],
        certifications=[], achievements=0,
    )


def holdout_right_sidebar() -> None:
    p = Pdf("helv", left=40, right=380)
    page = p.page
    p.line("Sourav Mondal", size=18, bold=True, gap=3)
    p.line("Cloud & DevOps Engineer", size=11, gap=6)

    def heading(text: str) -> None:
        p.y += 8
        p.line(text.upper(), size=11, bold=True, gap=4)

    heading("Experience")
    p.line("DevOps Intern, Tata Consultancy Services", bold=True, size=10)
    p.line("Kolkata | Jun 2025 – Nov 2025", size=9.5)
    p.bullet("Migrated 14 Jenkins jobs to GitHub Actions and Terraform", size=9.5, wrap=60)
    p.bullet("Set up Prometheus and Grafana alerts for 30 services", size=9.5, wrap=60)
    heading("Projects")
    p.line("Kubernetes Autoscaling Demo", bold=True, size=10)
    p.bullet("Load-tested a three-tier app on EKS; HPA kept p95 latency under 300 ms", size=9.5, wrap=60)
    p.line("Infra-as-Code Starter Kit", bold=True, size=10)
    p.bullet("Terraform modules for VPC, EKS and RDS reused by 3 college teams", size=9.5, wrap=60)
    heading("Education")
    p.line("Kalyani Government Engineering College", bold=True, size=10)
    p.line("B.Tech, Electrical Engineering, 2021 – 2025, DGPA 8.02", size=9.5)

    y = 60.0
    for text, size, bold in [
        ("CONTACT", 11, True), ("sourav.mondal.demo@example.com", 8.5, False), ("+91 70440 98765", 8.5, False),
        ("linkedin.com/in/sourav-mondal-demo", 8.5, False), ("", 8, False),
        ("SKILLS", 11, True), ("AWS", 8.5, False), ("Terraform", 8.5, False), ("Kubernetes", 8.5, False),
        ("Docker", 8.5, False), ("Jenkins", 8.5, False), ("GitHub Actions", 8.5, False), ("Linux", 8.5, False),
        ("Bash", 8.5, False), ("Python", 8.5, False), ("", 8, False),
        ("CERTIFICATIONS", 11, True), ("AWS Certified Solutions", 8.5, False), ("Architect – Associate", 8.5, False),
        ("CKA – CNCF", 8.5, False),
    ]:
        if text:
            p.text(410, y, text, size, bold, page=page)
        y += size + 6
    _save_holdout(p, "right_sidebar.pdf")
    HOLDOUT_TRUTH["right_sidebar.pdf"] = dict(
        contact={"name": "Sourav Mondal", "email": "sourav.mondal.demo@example.com", "phone": "7044098765",
                 "linkedin": "linkedin.com/in/sourav-mondal-demo", "github": None},
        sections=["experience", "projects", "education", "skills", "certifications"],
        education=[{"institution": "Kalyani Government Engineering College", "degree": "B.Tech, Electrical Engineering",
                    "end_year": 2025, "score": 8.02}],
        skills=["AWS", "Terraform", "Kubernetes", "Docker", "Jenkins", "GitHub Actions", "Linux", "Bash", "Python"],
        projects=["Kubernetes Autoscaling Demo", "Infra-as-Code Starter Kit"],
        experience=[{"organization": "Tata Consultancy Services", "role": "DevOps Intern", "start": "2025-06"}],
        certifications=["AWS Certified Solutions Architect – Associate", "CKA"],
        achievements=0,
    )


def holdout_prose_cv() -> None:
    p = Pdf("times")
    p.line("RESUME", size=14, bold=True, center=True, gap=8)
    p.line("Amit Kumar Yadav", size=14, bold=True)
    p.line("Mob: 9450012345", size=10.5)
    p.line("E-mail: amit.yadav.demo@example.com", size=10.5)

    def heading(text: str) -> None:
        p.y += 8
        p.line(text, size=12, bold=True, gap=4)

    heading("Objective:")
    p.line("Seeking a position as a Java developer where I can apply my knowledge and skills.")
    heading("Educational Qualification:")
    p.bullet("B.Tech (Computer Science) from Dr. A.P.J. Abdul Kalam Technical University, Lucknow in 2025 with 72%.")
    p.bullet("12th passed from UP Board in 2021 with 81%.")
    p.bullet("10th passed from UP Board in 2019 with 85%.")
    heading("Technical Skills:")
    p.bullet("Core Java, Advanced Java (JSP, Servlets), HTML, CSS")
    p.bullet("MySQL, Oracle")
    heading("Work Experience:")
    p.bullet("6 months internship as Java Developer Intern at Ducat India, Noida (Jan 2025 – Jun 2025).")
    heading("Project:")
    p.bullet("Title: Online Examination System")
    p.bullet("Technology: Java, JSP, MySQL")
    p.bullet("Description: Students can take MCQ tests and get results instantly.")
    heading("Personal Details:")
    p.line("Father's Name: Ram Prasad Yadav")
    p.line("Date of Birth: 05/08/2003")
    _save_holdout(p, "prose_cv.pdf")
    HOLDOUT_TRUTH["prose_cv.pdf"] = dict(
        contact={"name": "Amit Kumar Yadav", "email": "amit.yadav.demo@example.com", "phone": "9450012345",
                 "linkedin": None, "github": None},
        sections=["summary", "education", "skills", "experience", "projects"],
        education=[
            {"institution": "Dr. A.P.J. Abdul Kalam Technical University", "degree": "B.Tech (Computer Science)",
             "end_year": 2025, "score": 72.0},
            {"institution": "UP Board", "degree": "12th", "end_year": 2021, "score": 81.0},
            {"institution": "UP Board", "degree": "10th", "end_year": 2019, "score": 85.0},
        ],
        skills=["Java", "JSP", "Servlets", "HTML", "CSS", "MySQL", "Oracle Database"],
        projects=["Online Examination System"],
        experience=[{"organization": "Ducat India", "role": "Java Developer Intern", "start": "2025-01"}],
        certifications=[], achievements=0,
    )


def holdout_ece_month_range() -> None:
    p = Pdf("times", left=45, right=550)
    p.line("Debjani Chatterjee", size=19, bold=True, center=True, gap=3)
    p.line("debjani.c.demo@example.com • +91-83370-11234 • linkedin.com/in/debjani-demo", size=9.5, center=True)

    def heading(text: str) -> None:
        p.y += 7
        p.line(text, size=12, bold=True, gap=1)
        p.rule()

    heading("Education")
    p.line("Institute of Engineering & Management, Kolkata", bold=True, right_text="2022 – 2026")
    p.line("B.Tech in Electronics & Communication Engineering — CGPA 9.01", italic=True)
    heading("Internships")
    p.line("Intern | DRDO (DLRL), Hyderabad", bold=True, right_text="May–July 2025")
    p.bullet("Designed a 2.4 GHz microstrip patch antenna in HFSS with a return loss below –20 dB")
    p.line("Summer Research Intern | IIT Kharagpur", bold=True, right_text="Jun 2024 – Jul 2024")
    p.bullet("Implemented a CNN-based modulation classifier in Python reaching 93% accuracy at 10 dB SNR")
    heading("Projects")
    p.line("FPGA-based Traffic Light Controller — Verilog, Xilinx Vivado", bold=True)
    p.bullet("Synthesised a finite-state machine on a Basys-3 board with pedestrian override")
    heading("Skills")
    p.line("Verilog, MATLAB, Python, HFSS, Xilinx Vivado, Embedded C, Arduino, PCB Design")
    heading("Awards")
    p.bullet("DST INSPIRE Scholarship (2022–2027)")
    _save_holdout(p, "ece_month_range.pdf")
    HOLDOUT_TRUTH["ece_month_range.pdf"] = dict(
        contact={"name": "Debjani Chatterjee", "email": "debjani.c.demo@example.com", "phone": "8337011234",
                 "linkedin": "linkedin.com/in/debjani-demo", "github": None},
        sections=["education", "experience", "projects", "skills", "achievements"],
        education=[{"institution": "Institute of Engineering & Management",
                    "degree": "B.Tech in Electronics & Communication Engineering", "end_year": 2026, "score": 9.01}],
        skills=["Verilog", "MATLAB", "Python", "HFSS", "FPGA", "Embedded C", "Arduino", "PCB Design"],
        projects=["FPGA-based Traffic Light Controller"],
        experience=[{"organization": "DRDO (DLRL)", "role": "Intern", "start": "2025-05"},
                    {"organization": "IIT Kharagpur", "role": "Summer Research Intern", "start": "2024-06"}],
        certifications=[], achievements=1,
    )


def holdout_docx_contact_table() -> None:
    import docx
    from docx.shared import Pt

    d = docx.Document()
    title = d.add_paragraph()
    run = title.add_run("Farhan Qureshi")
    run.bold, run.font.size = True, Pt(20)
    contact = d.add_table(rows=1, cols=3)
    for cell, value in zip(contact.rows[0].cells, ["+91 98110 22334", "farhan.q.demo@example.com",
                                                   "github.com/farhan-q-demo"]):
        cell.text = value
    d.add_heading("Academic Profile", level=2)
    table = d.add_table(rows=3, cols=5)
    for r, row in enumerate([
        ("Course", "Specialization", "Institute", "Year", "CGPA/%"),
        ("M.Tech", "Data Science", "Jamia Millia Islamia, New Delhi", "2026", "8.6"),
        ("B.Tech", "Computer Science", "Galgotias University", "2024", "7.95"),
    ]):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    d.add_heading("Professional Experience", level=2)
    p = d.add_paragraph()
    p.add_run("Data Science Intern").bold = True
    p.add_run(", Paytm, Noida (Feb 2025 – May 2025)")
    d.add_paragraph("Built a fraud-score model with LightGBM that flagged 18% more fraudulent transactions",
                    style="List Bullet")
    d.add_heading("Projects", level=2)
    p = d.add_paragraph()
    p.add_run("Urdu OCR").bold = True
    p.add_run(": CRNN model in PyTorch for printed Urdu text, 91% character accuracy")
    d.add_heading("Skills", level=2)
    d.add_paragraph("Python • SQL • PyTorch • LightGBM • Pandas • Tableau • Spark")
    d.add_heading("Certifications", level=2)
    d.add_paragraph("TensorFlow Developer Certificate (Google), 2024", style="List Bullet")
    HOLDOUT.mkdir(parents=True, exist_ok=True)
    d.save(HOLDOUT / "docx_contact_table.docx")
    HOLDOUT_TRUTH["docx_contact_table.docx"] = dict(
        contact={"name": "Farhan Qureshi", "email": "farhan.q.demo@example.com", "phone": "9811022334",
                 "linkedin": None, "github": "github.com/farhan-q-demo"},
        sections=["education", "experience", "projects", "skills", "certifications"],
        education=[
            {"institution": "Jamia Millia Islamia", "degree": "M.Tech", "end_year": 2026, "score": 8.6},
            {"institution": "Galgotias University", "degree": "B.Tech", "end_year": 2024, "score": 7.95},
        ],
        skills=["Python", "SQL", "PyTorch", "XGBoost", "Pandas", "Tableau", "Apache Spark"],
        projects=["Urdu OCR"],
        experience=[{"organization": "Paytm", "role": "Data Science Intern", "start": "2025-02"}],
        certifications=["TensorFlow Developer Certificate"],
        achievements=0,
    )


def make_holdout() -> None:
    for make in (holdout_tagline, holdout_right_sidebar, holdout_prose_cv, holdout_ece_month_range,
                 holdout_docx_contact_table):
        make()
    (HOLDOUT / "truth.json").write_text(json.dumps(HOLDOUT_TRUTH, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    print(f"Wrote {len(HOLDOUT_TRUTH)} holdout resumes to {HOLDOUT}")


# --- Second holdout set ---------------------------------------------------------------
# Written after the fixes prompted by the first holdout set, again without tuning on them.

HOLDOUT2 = OUT / "holdout2"
HOLDOUT2_TRUTH: dict[str, dict] = {}


def _save_holdout2(p: Pdf, name: str) -> None:
    HOLDOUT2.mkdir(parents=True, exist_ok=True)
    p.doc.subset_fonts()
    p.doc.save(HOLDOUT2 / name, garbage=3, deflate=True)
    p.doc.close()


def h2_modern_pdf() -> None:
    p = Pdf("helv", left=48, right=548)
    p.line("Tanvi Deshpande", size=22, bold=True, gap=2)
    p.line("Pune, Maharashtra  •  tanvi.deshpande.demo@example.com  •  +91 77090 31245", size=9)
    p.line("linkedin.com/in/tanvi-deshpande-demo  •  github.com/tanvi-d-demo", size=9)

    def heading(text: str) -> None:
        p.y += 9
        p.line(text, size=10.5, bold=True, gap=3)

    heading("SUMMARY")
    p.line("Final-year CSE student focused on backend systems and applied NLP.")
    heading("EXPERIENCE")
    p.line("Backend Engineering Intern — Persistent Systems", bold=True, right_text="Jan 2026 – Jun 2026")
    p.bullet("Rewrote the invoice export service in Go, cutting memory use by 55%")
    p.bullet("Added OpenTelemetry tracing to 9 microservices")
    p.line("NLP Research Intern — IISc Bangalore", bold=True, right_text="May 2025 – Jul 2025")
    p.bullet("Fine-tuned a Marathi BERT model for news classification, improving macro-F1 from 0.71 to 0.83")
    heading("PROJECTS")
    p.line("SahaYak — Marathi voice assistant", bold=True, right_text="Python, Whisper, FastAPI")
    p.bullet("Speech-to-intent pipeline for farmers' queries; piloted with 40 users in Satara district")
    p.line("Ledgerly — expense tracker", bold=True, right_text="Flutter, Firebase")
    p.bullet("Published on the Play Store with 2,500+ installs")
    heading("EDUCATION")
    p.line("Pune Institute of Computer Technology (PICT)", bold=True, right_text="2022 – 2026")
    p.line("B.E. Computer Engineering · CGPA 9.24/10")
    heading("SKILLS")
    p.line("Go · Python · Java · FastAPI · PostgreSQL · Kafka · Docker · Kubernetes · PyTorch · Hugging Face")
    heading("CERTIFICATIONS & AWARDS")
    p.bullet("Google Cloud Associate Cloud Engineer (2025)")
    p.bullet("Winner, Smart India Hackathon 2024 (Software edition)")
    _save_holdout2(p, "modern_pdf.pdf")
    HOLDOUT2_TRUTH["modern_pdf.pdf"] = dict(
        contact={"name": "Tanvi Deshpande", "email": "tanvi.deshpande.demo@example.com", "phone": "7709031245",
                 "linkedin": "linkedin.com/in/tanvi-deshpande-demo", "github": "github.com/tanvi-d-demo"},
        sections=["summary", "experience", "projects", "education", "skills", "certifications"],
        education=[{"institution": "Pune Institute of Computer Technology (PICT)", "degree": "B.E. Computer Engineering",
                    "end_year": 2026, "score": 9.24}],
        skills=["Go", "Python", "Java", "FastAPI", "PostgreSQL", "Apache Kafka", "Docker", "Kubernetes", "PyTorch",
                "Hugging Face"],
        projects=["SahaYak — Marathi voice assistant", "Ledgerly — expense tracker"],
        experience=[{"organization": "Persistent Systems", "role": "Backend Engineering Intern", "start": "2026-01"},
                    {"organization": "IISc Bangalore", "role": "NLP Research Intern", "start": "2025-05"}],
        certifications=["Google Cloud Associate Cloud Engineer"],
        achievements=0,
    )


def h2_civil_docx() -> None:
    import docx
    from docx.shared import Pt

    d = docx.Document()
    p = d.add_paragraph()
    r = p.add_run("SUBHAJIT PAUL")
    r.bold, r.font.size = True, Pt(18)
    d.add_paragraph("B.Tech Civil Engineering | Email: subhajit.paul.demo@example.com | Ph: 9733012345")
    for title, body in [
        ("CAREER OBJECTIVE", ["To begin my career as a site engineer in a reputed construction company."]),
    ]:
        h = d.add_paragraph(); rr = h.add_run(title); rr.bold = True
        for line in body:
            d.add_paragraph(line)
    h = d.add_paragraph(); rr = h.add_run("EDUCATIONAL QUALIFICATIONS"); rr.bold = True
    t = d.add_table(rows=4, cols=4)
    for i, row in enumerate([("Examination", "Institution", "Year of Passing", "Marks"),
                             ("B.Tech (Civil)", "Jalpaiguri Government Engineering College", "2025", "8.35 DGPA"),
                             ("Higher Secondary", "Siliguri Boys' High School", "2021", "84%"),
                             ("Madhyamik", "Siliguri Boys' High School", "2019", "88%")]):
        for j, v in enumerate(row):
            t.cell(i, j).text = v
    h = d.add_paragraph(); rr = h.add_run("SOFTWARE KNOWN"); rr.bold = True
    d.add_paragraph("AutoCAD, STAAD Pro, Revit, MS Excel, Primavera P6")
    h = d.add_paragraph(); rr = h.add_run("VOCATIONAL TRAINING"); rr.bold = True
    d.add_paragraph("Site Trainee at Larsen & Toubro Construction, Siliguri (June 2024 – July 2024)", style="List Bullet")
    d.add_paragraph("Supervised concrete pouring for a 4-storey hospital block and checked 120 bar bending schedules",
                    style="List Bullet")
    h = d.add_paragraph(); rr = h.add_run("FINAL YEAR PROJECT"); rr.bold = True
    d.add_paragraph("Title: Use of Fly Ash in Rigid Pavements")
    d.add_paragraph("Replaced 30% of cement with fly ash and tested 48 cubes for compressive strength.")
    HOLDOUT2.mkdir(parents=True, exist_ok=True)
    d.save(HOLDOUT2 / "civil_docx.docx")
    HOLDOUT2_TRUTH["civil_docx.docx"] = dict(
        contact={"name": "Subhajit Paul", "email": "subhajit.paul.demo@example.com", "phone": "9733012345",
                 "linkedin": None, "github": None},
        sections=["summary", "education", "skills", "experience", "projects"],
        education=[
            {"institution": "Jalpaiguri Government Engineering College", "degree": "B.Tech (Civil)", "end_year": 2025,
             "score": 8.35},
            {"institution": "Siliguri Boys' High School", "degree": "Higher Secondary", "end_year": 2021, "score": 84.0},
            {"institution": "Siliguri Boys' High School", "degree": "Madhyamik", "end_year": 2019, "score": 88.0},
        ],
        skills=["AutoCAD", "STAAD Pro", "Revit", "Excel", "Primavera"],
        projects=["Use of Fly Ash in Rigid Pavements"],
        experience=[{"organization": "Larsen & Toubro Construction", "role": "Site Trainee", "start": "2024-06"}],
        certifications=[], achievements=0,
    )


def h2_compact_latex() -> None:
    p = Pdf("times", left=36, right=559)
    p.line("Rahul Krishnan", size=20, bold=True, center=True, gap=2)
    p.line("rahul.k.demo@example.com | 9840011223 | linkedin.com/in/rahulk-demo | Chennai", size=9.5, center=True)

    def heading(text: str) -> None:
        p.y += 5
        p.line(text, size=11, bold=True, gap=1)
        p.rule()

    heading("Education")
    p.line("Anna University, College of Engineering Guindy", bold=True, right_text="Chennai, TN")
    p.line("B.E. in Mechanical Engineering, GPA: 8.1", italic=True, right_text="2021 -- 2025", right_italic=True)
    heading("Work Experience")
    p.line("Graduate Engineer Trainee", bold=True, right_text="Aug 2025 -- Present")
    p.line("Ashok Leyland", italic=True, right_text="Hosur, Tamil Nadu", right_italic=True)
    p.bullet("Led a kaizen on the axle line that saved Rs. 18 lakh a year in rework")
    p.line("Summer Intern", bold=True, right_text="May 2024 -- Jun 2024")
    p.line("Hyundai Motor India", italic=True, right_text="Chennai, TN", right_italic=True)
    p.bullet("Ran time-and-motion studies on 6 workstations")
    heading("Projects")
    p.line("Regenerative Braking for E-Rickshaws | MATLAB, Simulink", bold=True)
    p.bullet("Modelled energy recovery of 11% on urban drive cycles")
    heading("Technical Skills")
    p.line("Tools: SolidWorks, ANSYS, MATLAB, Simulink, Minitab")
    p.line("Methods: Six Sigma, Lean Manufacturing, GD&T")
    _save_holdout2(p, "compact_latex.pdf")
    HOLDOUT2_TRUTH["compact_latex.pdf"] = dict(
        contact={"name": "Rahul Krishnan", "email": "rahul.k.demo@example.com", "phone": "9840011223",
                 "linkedin": "linkedin.com/in/rahulk-demo", "github": None},
        sections=["education", "experience", "projects", "skills"],
        education=[{"institution": "Anna University, College of Engineering Guindy",
                    "degree": "B.E. in Mechanical Engineering", "end_year": 2025, "score": 8.1}],
        skills=["SolidWorks", "ANSYS", "MATLAB", "Simulink", "Minitab", "Six Sigma", "Lean Manufacturing", "GD&T"],
        projects=["Regenerative Braking for E-Rickshaws"],
        experience=[{"organization": "Ashok Leyland", "role": "Graduate Engineer Trainee", "start": "2025-08"},
                    {"organization": "Hyundai Motor India", "role": "Summer Intern", "start": "2024-05"}],
        certifications=[], achievements=0,
    )


def make_holdout2() -> None:
    for make in (h2_modern_pdf, h2_civil_docx, h2_compact_latex):
        make()
    (HOLDOUT2 / "truth.json").write_text(json.dumps(HOLDOUT2_TRUTH, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    print(f"Wrote {len(HOLDOUT2_TRUTH)} second-holdout resumes to {HOLDOUT2}")


def main() -> None:
    for make in (latex_classic, indian_table, sidebar_two_column, letter_spaced, inline_headings, mechanical,
                 commerce_mba, word_styled, word_plain, word_two_column):
        make()
    (OUT / "truth.json").write_text(json.dumps(TRUTH, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(TRUTH)} resumes and truth.json to {OUT}")
    make_holdout()
    make_holdout2()


if __name__ == "__main__":
    main()
