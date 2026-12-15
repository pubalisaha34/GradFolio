"""Create the sample resume PDFs used by the tests and for trying the upload screen.

Run from the backend folder:

    python -m scripts.make_sample_resumes

The PDFs are written to tests/samples/. They are already in the repository, so you
only need this script if you change the text below. Every person, college and
company in them is made up.

    strong_single_column.pdf  a complete, well-structured resume (scores high)
    sparse_resume.pdf         a thin resume with missing sections (scores low)
    two_column.pdf            a sidebar layout that ATS software often reads badly
    scanned_image.pdf         a picture of a page with no text layer (rejected on upload)
    word_style_resume.pdf     laid out like a resume exported from Word: bullet glyphs and
                              right-aligned "05/25 - 06/25" dates are separate pieces of text,
                              the company and the role are on separate lines
"""

from pathlib import Path

import pymupdf

OUT = Path(__file__).resolve().parent.parent / "tests" / "samples"

# Built-in PDF fonts, so no font files are needed.
REGULAR, BOLD = "helv", "hebo"


class Writer:
    """Writes lines top to bottom on A4 pages, starting a new page when one is full."""

    def __init__(self, x: float = 50, width: float = 495) -> None:
        self.doc = pymupdf.open()
        self.x, self.width = x, width
        self.page = self.doc.new_page(width=595, height=842)  # A4 in points
        self.y = 60.0

    def line(self, text: str, size: float = 10.5, bold: bool = False, gap: float = 4, x: float | None = None) -> None:
        if self.y > 790:
            self.page = self.doc.new_page(width=595, height=842)
            self.y = 60.0
        self.y += size
        self.page.insert_text((x if x is not None else self.x, self.y), text, fontsize=size,
                              fontname=BOLD if bold else REGULAR)
        self.y += gap

    def heading(self, text: str) -> None:
        self.y += 8
        self.line(text.upper(), size=12, bold=True, gap=6)

    def bullet(self, text: str) -> None:
        self.line(f"• {text}", x=self.x + 10)

    def save(self, name: str) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        self.doc.save(OUT / name)
        self.doc.close()


def strong_resume() -> None:
    w = Writer()
    w.line("Ananya Roy", size=20, bold=True, gap=6)
    w.line("ananya.roy@example.com | +91 98765 43210 | linkedin.com/in/ananya-roy-demo | github.com/ananya-demo")
    w.line("Kolkata, West Bengal")

    w.heading("Summary")
    w.line("Final-year Information Technology student who builds web applications and machine learning tools.")

    w.heading("Education")
    w.line("Netaji Subhash Engineering College, Kolkata", bold=True)
    w.line("B.Tech in Information Technology | 2023 - 2027 | CGPA: 8.62/10")
    w.line("Sunrise Public School, Kolkata", bold=True)
    w.line("Class XII (CBSE) | 2023 | 91.4%")

    w.heading("Technical Skills")
    w.line("Languages: Python, Java, JavaScript, SQL, C++")
    w.line("Frameworks: React, Node.js, FastAPI, Flask, Tailwind CSS")
    w.line("Tools: Git, Docker, PostgreSQL, MongoDB, Linux, Postman")
    w.line("Core: Data Structures and Algorithms, OOP, DBMS, Operating Systems")

    w.heading("Projects")
    w.line("Smart Attendance System | Python, OpenCV, Flask", bold=True)
    w.bullet("Built a face-recognition attendance app used by 3 classes of 180 students.")
    w.bullet("Reduced roll-call time by 70% and exported weekly reports to Excel.")
    w.line("Campus Marketplace | React, Node.js, MongoDB", bold=True)
    w.bullet("Developed a web app for students to buy and sell used books; 400+ listings in 2 months.")
    w.bullet("Designed REST APIs with JWT login and deployed them with Docker.")
    w.line("Movie Recommender", bold=True)
    w.bullet("Implemented a content-based recommender with Scikit-learn and Pandas on 5,000 movies.")
    w.bullet("Tech stack: Python, Scikit-learn, Pandas")

    w.heading("Experience")
    w.line("Web Development Intern, Brightpath Software Pvt Ltd | Jun 2025 - Aug 2025", bold=True)
    w.bullet("Created 12 reusable React components for the client dashboard.")
    w.bullet("Improved page load time by 35% by adding caching to the API.")
    w.line("Research Intern, Data Lab, Netaji Subhash Engineering College | Dec 2024 - Feb 2025", bold=True)
    w.bullet("Analysed 20,000 tweets with spaCy and presented results to the department.")

    w.heading("Certifications")
    w.bullet("Machine Learning Specialization - Coursera | Mar 2025")
    w.bullet("Programming in Java - NPTEL | Oct 2024")
    w.bullet("AWS Cloud Practitioner Essentials (Amazon Web Services) | Jan 2025")

    w.heading("Achievements")
    w.bullet("Finalist, Smart India Hackathon 2025 (top 5 of 120 teams).")
    w.bullet("Led a team of 6 as Technical Lead of the college coding club; organised 4 workshops.")
    w.save("strong_single_column.pdf")


def sparse_resume() -> None:
    w = Writer()
    w.line("Rahul Das", size=16, bold=True)
    w.line("rahul.das.demo@example.com")
    w.heading("Objective")
    w.line("I am a hard working student and I want a job in a good company where I can learn")
    w.line("and grow my skills. I am a quick learner and I can work in a team.")
    w.heading("Education")
    w.line("B.Tech, Computer Science and Engineering, Eastfield Institute of Technology, 2027")
    w.heading("Skills")
    w.line("C, Python, MS Office, Communication")
    w.heading("Hobbies")
    w.line("Cricket, music, travelling")
    w.save("sparse_resume.pdf")


def two_column_resume() -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    sidebar = [
        ("Priya Sharma", 16, True), ("priya.sharma@example.com", 9, False), ("+91 91234 56789", 9, False),
        ("", 9, False), ("SKILLS", 11, True), ("Python, Java, SQL", 9, False), ("React, Django", 9, False),
        ("Git, Docker", 9, False), ("", 9, False), ("CERTIFICATIONS", 11, True),
        ("Python for Everybody - Coursera", 9, False), ("Cloud Basics - Google", 9, False),
        ("", 9, False), ("LANGUAGES", 11, True), ("English, Hindi, Bengali", 9, False),
    ]
    y = 60.0
    for text, size, bold in sidebar:
        y += size + 6
        if text:
            page.insert_text((30, y), text, fontsize=size, fontname=BOLD if bold else REGULAR)
    main = [
        ("EDUCATION", 11, True),
        ("Riverbank College of Engineering, Durgapur", 10, True),
        ("B.Tech in Computer Science and Engineering, 2023 - 2027, CGPA 8.1", 9, False),
        ("", 9, False), ("PROJECTS", 11, True),
        ("Library Management System | Django, SQLite", 10, True),
        ("• Built a web portal for issuing and returning library books for students.", 9, False),
        ("• Added search, fines and an admin dashboard for the librarian at college.", 9, False),
        ("Expense Tracker | React, Firebase", 10, True),
        ("• Developed a mobile-friendly expense tracker with monthly charts and budgets.", 9, False),
        ("", 9, False), ("EXPERIENCE", 11, True),
        ("Software Intern, Northwind Solutions | May 2025 - Jul 2025", 10, True),
        ("• Wrote unit tests for the billing module and fixed bugs reported by customers.", 9, False),
        ("• Worked with the team on a REST API used by the company's mobile application.", 9, False),
    ]
    y = 60.0
    for text, size, bold in main:
        y += size + 6
        if text:
            page.insert_text((230, y), text, fontsize=size, fontname=BOLD if bold else REGULAR)
    OUT.mkdir(parents=True, exist_ok=True)
    doc.save(OUT / "two_column.pdf")
    doc.close()


def word_style_resume() -> None:
    """Mimics a real student resume exported from Word (all details made up).

    Word writes the "●" bullet and a right-aligned date as separate text pieces,
    which the parser must join back onto the right line.
    """
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)  # US Letter, like many Word templates
    y = 30.0

    def text(x: float, s: str, size: float = 10, bold: bool = False, font: str | None = None) -> None:
        page.insert_text((x, y), s, fontsize=size, fontname=font or (BOLD if bold else REGULAR))

    def centred_heading(s: str) -> None:
        nonlocal y
        y += 20
        width = pymupdf.get_text_length(s, fontname=REGULAR, fontsize=12)
        text((612 - width) / 2, s, size=12)
        y += 4

    def row(left: str, right: str | None = None, bold: bool = False) -> None:
        nonlocal y
        y += 12
        text(36, left, bold=bold)
        if right:
            text(522, right)

    def bullet(*lines: str) -> None:
        nonlocal y
        y += 12
        text(36, "●", size=9.8, font="tibo")  # the glyph is its own piece, as Word writes it
        text(57, lines[0])
        for more in lines[1:]:  # wrapped lines of the same point
            y += 11
            text(57, more)

    text(250, "MEERA KAPOOR", size=14, bold=True)
    y += 16
    text(40, "meera.kapoor@example.com | +919812345678 | https://www.linkedin.com/in/meera-demo/ | https://github.com/meera-demo")

    centred_heading("EDUCATION")
    row("RIVERSIDE INSTITUTE OF TECHNOLOGY (DEMO UNIVERSITY)", "Pune, MH", bold=True)
    row("Bachelor of Technology in Computer Science | GPA: 8.12 / 10.0", "07/23 - 06/27")

    centred_heading("TECHNICAL SKILLS")
    bullet("Languages: Python, Java, C, SQL, Shell Scripting (Bash)")
    bullet("Frameworks & Web: Django, React.js, LAMP Stack (Linux, Apache, MySQL, PHP)")
    bullet("Cloud & DevOps: AWS (EC2, S3, CloudWatch), Docker")

    centred_heading("EXPERIENCE")
    row("NORTHSTAR LABS - DEMO.AI, BENGALURU, INDIA (REMOTE)", "05/26 - 08/26")
    row("Machine Learning Fellowship (Vision Systems)", bold=True)
    bullet("Built an image-labelling pipeline in Python that cut manual tagging time by 40% for a team",
           "of six annotators.")
    bullet("Evaluated three object-detection models and documented the trade-offs for the product team.")
    row("BLUEWAVE TELECOM, PUNE, INDIA", "05/25 - 07/25", bold=True)
    row("Summer intern", bold=True)
    bullet("Developed a network-status dashboard using Python, Flask and PostgreSQL with REST APIs,",
           "tracking availability for 1,200 sites.")
    bullet("Automated hourly log ingestion with validation and error handling, replacing a manual process.")

    centred_heading("ACADEMIC PROJECTS")
    row("CAMPUS PARKING PREDICTOR | PYTHON, SCIKIT-LEARN, PANDAS | Prof. Demo Guide", bold=True)
    bullet("Trained a regression model on 18 months of gate data to predict free parking slots per hour,",
           "reaching 89% accuracy on a held-out month.")
    bullet("Designed a small Flask API and a web page so students can check availability before leaving.")
    row("OPENWIKI - OFFLINE ENCYCLOPEDIA READER (OPEN-SOURCE CONTRIBUTION)", bold=True)
    bullet("Contributed a search index written in C++ that made article lookup 5 times faster on",
           "low-end Android phones.")

    centred_heading("ACHIEVEMENTS")
    bullet("Smart India Hackathon: Developed a flood-alert app with SMS fallback, reaching the national round.")
    doc.save(OUT / "word_style_resume.pdf")
    doc.close()


def scanned_resume() -> None:
    """A page that is only a picture: render a resume to an image and put the image in a new PDF."""
    source = pymupdf.open(OUT / "sparse_resume.pdf")
    pixmap = source[0].get_pixmap(dpi=60)
    source.close()
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=pixmap.tobytes("png"))
    doc.save(OUT / "scanned_image.pdf", deflate=True)
    doc.close()


if __name__ == "__main__":
    strong_resume()
    sparse_resume()
    two_column_resume()
    scanned_resume()
    word_style_resume()
    print(f"Sample resumes written to {OUT}")
