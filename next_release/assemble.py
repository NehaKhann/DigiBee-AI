"""Build a separate runnable tree. Never write to the running application."""
from pathlib import Path
import shutil
import hashlib
import json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUTPUT=ROOT/".ui-review"/"studio-preview"


def assemble():
    originals=json.loads((HERE/"baseline.json").read_text())
    promoted={"app.py","campaign.py","composer.py","materials.py","storage.py","test_app.py","test_recipient.py","test_email_design.py","test_release.py","settings_ui.py","workflow_bridge.py"}
    for name,checksum in originals.items():
        if name in promoted:
            continue
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest().upper()!=checksum and (ROOT/name).read_bytes()!=(HERE/name).read_bytes():
            raise RuntimeError("Changed baseline. Reconcile before building: "+name)
    OUTPUT.mkdir(exist_ok=True,parents=True)
    for source in [*ROOT.glob("*.py"),*HERE.glob("*.py"),ROOT/"style.css",ROOT/"digibee-logo.png",ROOT/"locations.zip",ROOT/"requirements.txt"]:
        if source.name!="assemble.py":
            shutil.copyfile(source,OUTPUT/source.name)
    for source in ("actor",".streamlit"):
        shutil.copytree(ROOT/source,OUTPUT/source,dirs_exist_ok=True,ignore=shutil.ignore_patterns("__pycache__","secrets.toml"))
    shutil.copytree(HERE/"workflows",OUTPUT/"workflows",dirs_exist_ok=True)
    if "openpyxl==" not in (OUTPUT/"requirements.txt").read_text():
        with (OUTPUT/"requirements.txt").open("a") as stream:
            stream.write("\nopenpyxl==3.1.5\n")
    # Prevent dotenv parent discovery or accidental use of live provider keys.
    env=OUTPUT/".env"
    if not env.exists():
        env.write_text("GEMINI_API_KEY=\nAPIFY_TOKEN=\nFIRECRAWL_API_KEY=\n")
    print("Preview assembled")


if __name__=="__main__":
    assemble()
