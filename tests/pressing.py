from dataclasses import dataclass, field
from html.parser import HTMLParser

About = dict[str, str]


@dataclass
class Form:
    about: About
    fields: dict[str, str] = field(default_factory=dict)


@dataclass
class Button:
    about: About
    form: Form | None
    words: str = ""


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.forms: list[Form] = []
        self.buttons: list[Button] = []
        self.form: Form | None = None
        self.button: Button | None = None
        self.menu = self.box = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        about = {name: value or "" for name, value in attrs}
        name = about.get("name", "")
        if tag == "form":
            self.form = Form(about)
            self.forms.append(self.form)
        elif tag == "button":
            self.button = Button(about, self.form)
            self.buttons.append(self.button)
        elif tag == "textarea":
            self.box = name
            self._keep(name, "")
        elif tag == "select":
            self.menu = name
        elif tag == "option" and "selected" in about:
            self._keep(self.menu, about.get("value", ""))
        elif tag == "input":
            is_picked = about.get("type") not in ("radio", "checkbox")
            if is_picked or "checked" in about:
                self._keep(name, about.get("value", ""))

    def handle_data(self, data: str) -> None:
        if self.button:
            self.button.words += data
        if self.box and self.form:
            self.form.fields[self.box] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self.form = None
        elif tag == "button":
            self.button = None
        elif tag == "textarea":
            self.box = ""

    def _keep(self, name: str, value: str) -> None:
        if name and self.form:
            self.form.fields[name] = value


def press(client, address: str, words: str, form_id: str = "", **typed: str):
    page = _Page()
    page.feed(client.get(address).text)
    [button] = [
        each
        for each in page.buttons
        if each.words.strip() == words
        and (not form_id or (each.form and each.form.about.get("id") == form_id))
    ]
    form = button.form
    if owner := button.about.get("form"):
        [form] = [each for each in page.forms if each.about.get("id") == owner]
    assert form is not None
    assert form.about["method"] == "post"
    assert set(typed) <= set(form.fields), sorted(form.fields)
    sent = {**form.fields, **typed}
    if name := button.about.get("name"):
        sent[name] = button.about["value"]
    goes_to = button.about.get("formaction") or form.about.get("action") or address
    if "data-language" in button.about:
        assert goes_to == button.about["data-language"]
    return client.post(goes_to, data=sent)
