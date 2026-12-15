"""Step 3.6: normalise skills to one canonical name each.

Students write the same skill in many ways: "JS", "Javascript", "javascript (ES6)".
The dictionary below lists each skill once, with its category and the other
spellings we accept. Add new skills here; the parser picks them up automatically.

This is the starting skill taxonomy (D9). Skills that are not in the dictionary are
still kept (the student may know something we have not listed), but with a lower
confidence so the review screen can point them out.
"""

import re
from functools import lru_cache

# canonical name: (category, [other spellings, lower case])
SKILLS: dict[str, tuple[str, list[str]]] = {
    # Programming languages
    "Python": ("language", ["python3", "python 3"]),
    "Java": ("language", ["core java", "java se"]),
    "C": ("language", ["c language", "c programming"]),
    "C++": ("language", ["cpp", "c plus plus"]),
    "C#": ("language", ["c sharp", "csharp"]),
    "JavaScript": ("language", ["js", "javascript es6", "es6", "java script"]),
    "TypeScript": ("language", ["ts"]),
    "Go": ("language", ["golang"]),
    "Kotlin": ("language", []),
    "Swift": ("language", []),
    "R": ("language", ["r programming"]),
    "PHP": ("language", []),
    "Ruby": ("language", []),
    "Rust": ("language", []),
    "MATLAB": ("language", []),
    "SQL": ("language", ["structured query language"]),
    "Bash": ("language", ["shell scripting", "shell", "bash scripting"]),
    "HTML": ("web", ["html5"]),
    "CSS": ("web", ["css3"]),
    # Frameworks and libraries
    "React": ("framework", ["react.js", "reactjs", "react js"]),
    "Next.js": ("framework", ["nextjs", "next js"]),
    "Angular": ("framework", ["angularjs", "angular.js"]),
    "Vue.js": ("framework", ["vue", "vuejs"]),
    "Node.js": ("framework", ["node", "nodejs", "node js"]),
    "Express.js": ("framework", ["express", "expressjs"]),
    "Django": ("framework", []),
    "Flask": ("framework", []),
    "FastAPI": ("framework", ["fast api"]),
    "Spring Boot": ("framework", ["springboot", "spring"]),
    "Tailwind CSS": ("framework", ["tailwind", "tailwindcss"]),
    "Bootstrap": ("framework", []),
    "Flutter": ("framework", []),
    "React Native": ("framework", []),
    "Android": ("framework", ["android development"]),
    "jQuery": ("framework", []),
    # Data science and AI
    "NumPy": ("data", ["numpy"]),
    "Pandas": ("data", []),
    "Matplotlib": ("data", []),
    "Scikit-learn": ("data", ["sklearn", "scikit learn"]),
    "TensorFlow": ("data", ["tensor flow"]),
    "PyTorch": ("data", ["torch"]),
    "Keras": ("data", []),
    "OpenCV": ("data", ["open cv"]),
    "Machine Learning": ("data", ["ml"]),
    "Deep Learning": ("data", ["dl"]),
    "Natural Language Processing": ("data", ["nlp"]),
    "Computer Vision": ("data", []),
    "Data Analysis": ("data", ["data analytics"]),
    "Power BI": ("data", ["powerbi"]),
    "Tableau": ("data", []),
    "Excel": ("data", ["ms excel", "microsoft excel", "advanced excel"]),
    "spaCy": ("data", ["spacy"]),
    # Databases
    "MySQL": ("database", ["my sql"]),
    "PostgreSQL": ("database", ["postgres", "postgre sql"]),
    "MongoDB": ("database", ["mongo"]),
    "SQLite": ("database", []),
    "Oracle Database": ("database", ["oracle", "oracle db"]),
    "Redis": ("database", []),
    "Firebase": ("database", []),
    # Cloud and tools
    "Git": ("tool", []),
    "GitHub": ("tool", ["github actions"]),
    "Docker": ("tool", []),
    "Kubernetes": ("tool", ["k8s"]),
    "Linux": ("tool", ["ubuntu", "unix"]),
    "AWS": ("cloud", ["amazon web services"]),
    "Microsoft Azure": ("cloud", ["azure"]),
    "Google Cloud": ("cloud", ["gcp", "google cloud platform"]),
    "REST APIs": ("concept", ["rest", "rest api", "restful apis", "restful api", "rest apis"]),
    "GraphQL": ("concept", []),
    "Postman": ("tool", []),
    "Jira": ("tool", []),
    "Figma": ("tool", []),
    "VS Code": ("tool", ["visual studio code", "vscode"]),
    "Jupyter": ("tool", ["jupyter notebook"]),
    "Arduino": ("tool", []),
    "Raspberry Pi": ("tool", []),
    "AutoCAD": ("tool", []),
    # Computer science fundamentals
    "Data Structures and Algorithms": ("concept", ["dsa", "data structures", "algorithms", "data structures & algorithms"]),
    "Object-Oriented Programming": ("concept", ["oop", "oops", "object oriented programming"]),
    "Database Management Systems": ("concept", ["dbms"]),
    "Operating Systems": ("concept", ["os"]),
    "Computer Networks": ("concept", ["cn", "networking"]),
    "Cybersecurity": ("concept", ["cyber security", "network security"]),
    "Agile": ("concept", ["scrum"]),
    # Soft skills (kept, but they count less in scoring)
    "Communication": ("soft", ["communication skills"]),
    "Teamwork": ("soft", ["team work", "team player"]),
    "Leadership": ("soft", []),
    "Problem Solving": ("soft", ["problem-solving"]),
}

# Short aliases that are also ordinary words (e.g. "os", "ml", "go", "r") are only
# trusted inside the skills section, never when found elsewhere in the text.
AMBIGUOUS = {"c", "r", "go", "os", "ml", "dl", "cn", "ts", "js", "node", "shell", "rest", "spring",
             "vue", "oracle", "torch", "mongo", "excel", "networking", "android", "swift", "ruby", "rust"}


@lru_cache
def alias_table() -> dict[str, str]:
    """Every accepted spelling (lower case) -> canonical name."""
    table: dict[str, str] = {}
    for canonical, (_, aliases) in SKILLS.items():
        table[canonical.lower()] = canonical
        for alias in aliases:
            table[alias.lower()] = canonical
    return table


def category_of(canonical: str) -> str | None:
    entry = SKILLS.get(canonical)
    return entry[0] if entry else None


def normalise_skill(raw: str) -> tuple[str, bool]:
    """Return (name to store, True if it is a known skill).

    "reactjs" -> ("React", True);  "Prolog" -> ("Prolog", False)
    """
    cleaned = " ".join(raw.strip(" .;:-*•").split())
    key = cleaned.lower()
    table = alias_table()
    if key in table:
        return table[key], True
    # Drop version numbers or notes in brackets: "Python (3.11)" -> "python"
    simplified = re.sub(r"\(.*?\)|\b\d+(\.\d+)*\b", "", key).strip(" .-")
    if simplified in table:
        return table[simplified], True
    return cleaned, False
