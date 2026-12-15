"""Download the sentence-embedding model ahead of time (optional).

    python -m scripts.download_model

Job matching loads all-MiniLM-L6-v2 (about 90 MB) the first time it is needed, so
without this the first job list after a fresh install takes a little longer. Running
this once makes the first request fast. It needs `pip install -r requirements-ml.txt`.
"""

from app.matching import semantic


def main() -> None:
    method = semantic.active_method()  # loads (and downloads, if needed) the model
    if method == semantic.TRANSFORMER:
        print("Model ready:", semantic.method_label(method))
        print("Example: similarity of 'built a REST service in Flask' and 'backend API development' =",
              round(semantic.similarity("built a REST service in Flask", "backend API development"), 3))
    else:
        print("The model could not be loaded (see the warning above); matching will use the word-overlap fallback.")


if __name__ == "__main__":
    main()
