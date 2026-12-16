from pathlib import Path
import pytest


@pytest.fixture
def sample_workspace(tmp_path, monkeypatch):
    """Create an isolated temporary paper workspace and chdir into it."""
    paper_dir = tmp_path / "papers" / "demo"
    paper_dir.mkdir(parents=True)

    tex_content = (
        "\\documentclass{article}\n"
        "\\begin{document}\n"
        "Hello \\textbf{world.\n"
        "\\end{document}\n"
    )
    (paper_dir / "main.tex").write_text(tex_content, encoding="utf-8")

    log_content = (
        "This is pdfTeX, Version 3.141592653\n"
        "! Emergency stop.\n"
        "l.3 Hello \\textbf{world.\n"
        "                         \n"
        "*** (job aborted, no legal \\end found)\n"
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
