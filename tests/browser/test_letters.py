import re
from pathlib import Path

from playwright.sync_api import Page, expect

import web
from tests.browser.floors import change, new_plant, open_floor
from web.games.models import Plant

STATIC = Path(web.__file__).parent / "static"
A_FACE = re.compile(r"@font-face \{(.*?)\}", re.DOTALL)
A_FILE = re.compile(r'url\("\.\./fonts/(.+?)\.woff2"\)')
POLISH = "Zażółć gęślą jaźń ŁŚĆĄ"
PLAIN = "Zazolc gesla jazn LSCA"
WRITE_IN_EVERY_FONT = """([polish, plain]) => {
  const faces = new Set([...document.fonts].map(
    ({ family, weight }) => `${weight} 30px/28px ${family}`));
  for (const words of [polish, plain]) {
    for (const font of faces) {
      const line = document.createElement("p");
      line.dataset.letters = words === polish ? "polish" : "plain";
      line.style.font = font;
      line.textContent = words;
      document.body.append(line);
    }
  }
  return document.fonts.ready.then(() => faces.size);
}"""
HEIGHTS = """letters => [...document.querySelectorAll(`[data-letters=${letters}]`)]
  .map(each => each.getBoundingClientRect().height)"""


def fonts_used(page: Page, place: str) -> list[list[dict]]:
    client = page.context.new_cdp_session(page)
    client.send("DOM.enable")
    client.send("CSS.enable")
    root = client.send("DOM.getDocument")["root"]["nodeId"]
    asked = {"nodeId": root, "selector": place}
    return [
        client.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
        for node in client.send("DOM.querySelectorAll", asked)["nodeIds"]
    ]


def test_every_font_has_its_file_of_further_letters() -> None:
    for style in (STATIC / "css").glob("*.css"):
        faces = A_FACE.findall(style.read_text(encoding="utf-8"))
        files = {file for face in faces for file in A_FILE.findall(face)}
        for file in files:
            assert (STATIC / "fonts" / f"{file}.woff2").exists(), file
            assert file.endswith("-ext") or f"{file}-ext" in files, (style.name, file)
        assert all(("-ext" in face) == ("unicode-range" in face) for face in faces)


def test_letters_beyond_english_look_like_the_rest(open_browser) -> None:
    key = new_plant(1)
    page = open_floor(open_browser, key)
    further: list[str] = []
    page.on("request", lambda asked: further.append(asked.url))
    page.reload()
    page.evaluate("document.fonts.ready.then(() => true)")
    assert not [url for url in further if "-ext" in url]

    def rename(db, plant: Plant) -> None:
        plant.company_name = POLISH

    change(key, rename)
    page.reload()
    look_at_every_font(page, ".roof span")
    page.get_by_role("button", name="Classic").click()
    expect(page.get_by_label("Quality Planning")).to_be_visible()
    look_at_every_font(page)


def look_at_every_font(page: Page, *places: str) -> None:
    count = page.evaluate(WRITE_IN_EVERY_FONT, [POLISH, PLAIN])
    assert count >= 4
    for place in ["[data-letters=polish]", *places]:
        used = fonts_used(page, place)
        assert used
        for fonts in used:
            assert all(font["isCustomFont"] for font in fonts), fonts
            assert len({font["familyName"] for font in fonts}) == 1, fonts
    assert page.evaluate(HEIGHTS, "polish") == page.evaluate(HEIGHTS, "plain")
