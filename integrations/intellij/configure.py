"""Print a local IntelliJ External Tools descriptor. No IDE settings are changed."""

import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
node = shutil.which("node")
if not node:
    raise SystemExit("Node is required on PATH")
tree = ET.parse(HERE / "ReleaseIntelligence.xml")
reader = HERE.parent / "vscode/report.cjs"
for option in tree.findall("tool/exec/option"):
    value = option.attrib["value"]
    option.set(
        "value",
        value.replace("__NODE__", str(Path(node).resolve())).replace(
            "__READER__", str(reader)
        ),
    )
print(ET.tostring(tree.getroot(), encoding="unicode"))
