"""Fixed regression evaluation and safe candidate checks."""
from __future__ import annotations
import subprocess,sys,tempfile
from pathlib import Path

def run_tests(root:str|Path=".")->dict[str,object]:
    result=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],
        cwd=str(root),capture_output=True,text=True,timeout=120)
    return {"passed":result.returncode==0,"returncode":result.returncode,
            "stdout":result.stdout[-10000:],"stderr":result.stderr[-10000:]}

def validate_candidate(candidate:str|Path,root:str|Path=".")->dict[str,object]:
    base=Path(root).resolve(); path=Path(candidate).resolve()
    if base not in path.parents or not path.is_file() or path.suffix!=".py":
        raise ValueError("Candidate must be a Python file inside project root.")
    # Isolated interpreter, no project imports; compilation does not execute candidate code.
    with tempfile.TemporaryDirectory(prefix="shamlan-check-") as tmp:
        result=subprocess.run([sys.executable,"-I","-m","py_compile","-q",str(path)],
            cwd=tmp,capture_output=True,text=True,timeout=30)
    return {"passed":result.returncode==0,"stderr":result.stderr,
            "action":"validation only; no deployment or core-file modification"}
