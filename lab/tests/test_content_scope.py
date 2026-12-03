"""Check the self-contained teaching package for Lab 19."""
from html.parser import HTMLParser
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[2]
DAY = 19
SCENE_ID = 'changed-chunks'


def teaching_files():
    paths = [ROOT / "README.md", ROOT / "lab/results/README.md", ROOT / "lab/src/README.md"]
    paths += [p for p in (ROOT / "docs").rglob("*") if p.is_file() and p.suffix in {".md", ".html", ".sql", ".json", ".yaml", ".yml"}]
    # Audit the supplied template, not reports subsequently authored/renamed by learners.
    template = ROOT / "report/individual/MSSV_HoTen.md"
    if template.exists():
        paths.append(template)
    paths += list((ROOT / "lab/supporter").rglob("*.md"))
    paths += list((ROOT / "lab/supporter/validation").glob("*.json"))
    return paths


def test_package_materials_only_use_its_own_lesson_identity():
    pattern = re.compile(r"(?<!\w)(?:day|lab|n)[\s_-]*(\d{2})(?!\d)", re.I)
    for path in teaching_files():
        identities = set(pattern.findall(path.read_text(encoding="utf-8")))
        assert identities <= {str(DAY)}, f"Unrelated lesson identity in {path.relative_to(ROOT)}: {identities}"
    for path in (ROOT / "lab/src").glob("*.ipynb"):
        notebook = json.loads(path.read_text(encoding="utf-8"))
        for cell in notebook["cells"]:
            if cell["cell_type"] == "markdown":
                assert set(pattern.findall("".join(cell["source"]))) <= {str(DAY)}


def test_results_require_only_the_assigned_lab_deliverables():
    text = (ROOT / "lab/results/README.md").read_text(encoding="utf-8")
    assert f"Lab {DAY}" in text
    assert "run_manifest.json" in text
    assert "pytest-stretch.txt" in text
    assert "snapshot" in text


class ResourceParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.resources = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag in {"script", "img", "video", "audio", "source"} and attrs.get("src"):
            self.resources.append(attrs["src"])
        if tag == "link" and attrs.get("href"):
            self.resources.append(attrs["href"])


def test_guide_code_uses_elements_defined_by_its_own_scene():
    html = (ROOT / "docs/guide/index.html").read_text(encoding="utf-8")
    parser = ResourceParser()
    parser.feed(html)
    script = (ROOT / "docs/guide/app.js").read_text(encoding="utf-8")
    literal_ids = set(re.findall(r'getElementById\(\s*["\']([^"\']+)["\']\s*\)', script))
    assert literal_ids <= parser.ids, f"Script references elements absent from this guide: {literal_ids - parser.ids}"
    assert SCENE_ID in parser.ids and SCENE_ID in script


def test_document_links_and_rendering_assets_stay_inside_this_repository():
    html_path = ROOT / "docs/guide/index.html"
    parser = ResourceParser()
    parser.feed(html_path.read_text(encoding="utf-8"))
    for resource in parser.resources:
        assert not resource.startswith(("http:", "https:", "//")), resource
        target = (html_path.parent / resource).resolve()
        assert target.is_relative_to(ROOT) and target.is_file(), resource
    for source in teaching_files():
        if source.suffix != ".md":
            continue
        for href in re.findall(r'\]\(([^)]+)\)', source.read_text(encoding="utf-8")):
            if href.startswith(("http:", "https:", "mailto:", "#")):
                continue
            target = (source.parent / href.split("#")[0]).resolve()
            assert target.is_relative_to(ROOT) and target.exists(), (source, href)


def test_dependencies_and_test_configuration_belong_to_this_lab():
    requirements = (ROOT / "lab/config/requirements.txt").read_text(encoding="utf-8")
    packages = {re.split(r"[<>=!~\[]", line.strip())[0].lower() for line in requirements.splitlines() if line.strip() and not line.lstrip().startswith("#")}
    assert packages == {'pytest', 'numpy'}
    configuration = (ROOT / "lab/config/pytest.ini").read_text(encoding="utf-8")
    fixtures = (ROOT / "lab/tests/conftest.py").read_text(encoding="utf-8")
    assert "stretch: Lakehouse" in configuration
    assert "stretch: Lakehouse" in fixtures
