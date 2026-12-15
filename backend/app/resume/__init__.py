"""The resume intelligence engine (modules 3 and 4 of the project guide).

It is a plain Python package with no web or database code, so every step can be
tested on its own. The steps follow DFD process 3.0 (Resume Processing):

    extract.py   3.1 validate the PDF, 3.3 pull out text and layout (PyMuPDF)
    sections.py  3.4 find headings such as "Education" or "Projects"
    entities.py  3.5 pick out contact details, institutions, dates, projects, ...
    skills.py    3.6 map each skill to one canonical name ("JS" -> "JavaScript")
    parser.py    3.7 put it all together into one structured, editable result
    scoring.py   4.0 the indicative Resume Quality and ATS-style scores

The API routes that use it are in app/api/routes/resumes.py.
"""
