# LaTeX Pipeline Build Record

- **Paper:** `papers/sample-paper`
- **Mode:** `generate_paper` | **Model:** `qwen2.5-coder:3b`
- **Workflow Run:** https://github.com/anuxlab/research-latex-agent/actions/runs/49778752158

| Stage | Outcome | PDF Recorded | Error Log |
| :--- | :--- | :--- | :--- |
| **Initial Compile** | `failure` | _None (failed)_ | `build-records/initial/initial_errors.txt` |
| **LangGraph Agent** | `success` | — | `build-records/agent_report.md` |
| **Final Compile** | `failure` | _None (failed)_ | `build-records/final/final_errors.txt` |

## Initial Errors
```text
Runaway argument?
{This bold sentence is intentionally broken for testing. \par \bibliographystyl
e \ETC.
! File ended while scanning use of \textbf .
<inserted text> 
                \par 
<*> main.tex
            
---
!  ==> Fatal error occurred, no output PDF file produced!
```

## Final Errors
```text
No fatal LaTeX errors found in log.
```
