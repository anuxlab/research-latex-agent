import pytest


@pytest.fixture
def sample_workspace(tmp_path, monkeypatch):
    """Create an isolated temporary paper workspace and chdir into it."""
    paper_dir = tmp_path / "papers" / "demo"
    paper_dir.mkdir(parents=True)

    tex_content = (
        "\\documentclass{article}\n"
        "\\begin{document}\n"
        "\\section{Introduction}\n"
        "Hello \\textbf{world.\n"
        "\\bibliographystyle{plain}\n"
        "\\bibliography{references}\n"
        "\\end{document}\n"
    )
    (paper_dir / "main.tex").write_text(tex_content, encoding="utf-8")

    log_content = (
        "This is pdfTeX, Version 3.141592653\n"
        "Runaway argument?\n"
        "{world. \\par \\bibliographystyle \\ETC.\n"
        "! File ended while scanning use of \\textbf .\n"
        "<*> main.tex\n"
        "!  ==> Fatal error occurred, no output PDF file produced!\n"
    )
    (paper_dir / "main.log").write_text(log_content, encoding="utf-8")

    bib_content = (
        "@inproceedings{he2016deep,\n"
        "  title={Deep Residual Learning for Image Recognition},\n"
        "  author={He, Kaiming},\n"
        "  year={2016},\n"
        "  doi={10.1109/CVPR.2016.90}\n"
        "}\n\n"
        "@article{vaswani2017,\n"
        "  title={Attention is All You Need},\n"
        "  author={Vaswani, Ashish},\n"
        "  year={2017}\n"
        "}\n"
    )
    (paper_dir / "references.bib").write_text(bib_content, encoding="utf-8")

    monkeypatch.chdir(tmp_path)
    return tmp_path
