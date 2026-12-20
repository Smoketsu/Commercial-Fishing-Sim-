"""Run at the repository root with Python 3.10+ and dotnet 8. No company files required."""
import subprocess,sys,pathlib
root=pathlib.Path(__file__).resolve().parent
repo=root.parent.parent
out=repo/'Docs'/'Operations'
def run(*args,**kwargs):return subprocess.run(args,cwd=root,check=True,**kwargs)
if not (root/'deps'/'Set.cs').exists():run(sys.executable,'stage.py')
run(sys.executable,'baseline/run.py')
run(sys.executable,'baseline/report.py')
run('dotnet','run','-c','Release','--project',repo/'Tools'/'Checks')
run('dotnet','build','-c','Release',repo/'Tools'/'Economy')
data=run('dotnet','run','--no-build','-c','Release','--project',repo/'Tools'/'Economy',capture_output=True,text=True)
assert data.stdout.splitlines()==(repo/'Docs'/'Payday-Economy.csv').read_text().splitlines()
run('dotnet','run','-c','Release')
run('dotnet','run','-c','Release','--no-build','--',out)
run(sys.executable,'study.py')
run(sys.executable,'verify.py')
run(sys.executable,'report.py')
