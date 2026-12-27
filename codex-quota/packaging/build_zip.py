"""Build allowlisted, reproducible local Codex marketplace ZIP; no install or networking."""
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT / "codex-quota.zip"
PLUGIN = ["plugin.json", "mcp.json", ".codex-plugin/plugin.json", ".mcp.json",
          "quota_monitor.py", "skills/codex-quota/SKILL.md"]
FILES = [(p, "plugins/codex-quota/" + p) for p in PLUGIN]
FILES += [("README.md", "README.md"), ("packaging/marketplace.json", ".agents/plugins/marketplace.json")]
with zipfile.ZipFile(OUT, "w") as archive:
    for source, target in FILES:
        info = zipfile.ZipInfo(target, (2026,1,1,0,0,0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        archive.writestr(info, (ROOT / source).read_bytes())
print(OUT)
