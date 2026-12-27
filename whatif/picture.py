"""Draw the possible lives of a saved investigation as one web page. No LLM: every line is a world the engine computed."""
import json
from pathlib import Path

from .engine import Program, picture

PAGE = Path(__file__).with_name("picture.html")


def page(o: dict) -> str:
    data = {k: o.get(k) for k in ("claim", "label", "p_claim", "low", "high", "depends_most_on", "explanation", "not_known", "dialogue")}
    data["programs"] = [picture(Program.model_validate(p)) | {"p_claim": o["results"][m]["p_claim"], "influence": o["results"][m]["influence"][:5]}
                        for m, p in o["programs"].items()]
    data["evidence"] = [{"name": k, "url": e["url"], "quote": e["quote"], "meaning": e["meaning"]} for k, e in o["evidence"].items()]
    # "<" is escaped so that no quote from the web can close the script tag
    return PAGE.read_text().replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))


def draw(o: dict, path: Path) -> Path:
    path.write_text(page(o))
    return path
