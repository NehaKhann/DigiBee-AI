"""Run from the project root with the project Python interpreter."""
import os,sys,subprocess
from assemble import assemble,OUTPUT
assemble()
env=dict(os.environ,DIGIBEE_FIXTURE="isolated")
for name in list(env):
    if name.startswith(("FIRECRAWL","GEMINI","APIFY","DIGIBEE_SMTP","DIGIBEE_BRIDGE","OVERTURE")):
        env[name]=""
env["DIGIBEE_DB"]=":memory:"
def run(*args):
    subprocess.run([sys.executable,*args],cwd=OUTPUT,env=env,check=True)
run("-c","import playwright,openpyxl")
run("-c",'''import unittest,pathlib,sys
suite=unittest.defaultTestLoader.loadTestsFromNames([p.stem for p in pathlib.Path('.').glob('test_*.py')])
result=unittest.TextTestRunner().run(suite)
if not result.wasSuccessful():sys.exit(1)
pathlib.Path("qa-count.txt").write_text(str(result.testsRun))''')
run("-u","capture_review.py")
