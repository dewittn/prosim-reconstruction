from playwright.sync_api import Page, expect


def copied(page: Page) -> str:
    return page.evaluate("navigator.clipboard.readText()")


def test_a_teacher_and_a_student(open_browser, trouble) -> None:
    teacher = open_browser().new_page()
    teacher.goto("/")
    teacher.get_by_role("link", name="Start a class").click()
    teacher.get_by_label("Class name").fill("Monday class")
    teacher.get_by_label("Students").fill("Ana Silva\nBen Okoro\nChi Park")
    teacher.get_by_role("button", name="Start the class").click()
    expect(teacher.locator("tbody tr")).to_have_count(3)
    teacher.get_by_role("button", name="Copy link for Ben Okoro").click()
    expect(teacher.get_by_role("status")).to_contain_text("Ben Okoro is copied")
    old_link = copied(teacher)
    each_link = []
    for name in ["Ana Silva", "Ben Okoro", "Chi Park"]:
        teacher.get_by_role("button", name=f"Copy link for {name}").click()
        expect(teacher.get_by_role("status")).to_contain_text(f"{name} is copied")
        each_link.append(f"{name}\t{copied(teacher)}")
    teacher.get_by_role("button", name="Copy all links").click()
    expect(teacher.get_by_role("status")).to_contain_text("Every name and link")
    assert copied(teacher).splitlines() == each_link
    assert len({line.split("/s/")[1] for line in each_link}) == 3

    student = open_browser().new_page()
    student.goto(old_link)
    expect(student.get_by_text("Welcome, Ben Okoro.")).to_be_visible()
    student.get_by_label("Company name").fill("Okoro Works")
    student.get_by_role("button", name="Use this name").click()
    expect(student.get_by_role("heading", level=1)).to_have_text("Okoro Works")
    student.get_by_role("link", name="Week 1 report").click()
    expect(student.locator("pre")).to_contain_text("[Cost Information]")

    teacher.reload()
    row = teacher.get_by_role("row", name="Ben Okoro")
    expect(row).to_contain_text("Okoro Works")
    expect(row).to_contain_text("Today")
    row.get_by_role("button", name="Replace link for Ben Okoro").click()
    dialog = teacher.get_by_role("dialog", name="Replace this link?")
    expect(dialog).to_contain_text("the old link stops working at once")
    dialog.get_by_role("button", name="Replace link").click()
    expect(row).to_contain_text("This link is new")
    row.get_by_role("button", name="Copy link for Ben Okoro").click()
    expect(teacher.get_by_role("status")).to_contain_text("Ben Okoro is copied")
    new_link = copied(teacher)
    assert new_link != old_link
    teacher.reload()
    expect(row).not_to_contain_text("This link is new")
    assert trouble == []

    refused = student.goto(old_link)
    assert refused.status == 404
    expect(
        student.get_by_role("heading", name="This link doesn't work")
    ).to_be_visible()
    assert len(trouble) == 2, trouble
    assert all("404" in each for each in trouble)
    trouble.clear()

    student.goto(new_link)
    expect(student.get_by_role("heading", level=1)).to_have_text("Okoro Works")


def send_plan(page: Page, week: int) -> None:
    page.get_by_role("link", name=f"Week {week} plan").click()
    page.get_by_label("Quality Planning").fill("800")
    page.get_by_label("Part machine 1 hours").fill("45")
    page.get_by_role("button", name=f"Run week {week}").click()
    expect(page.locator("pre")).to_have_accessible_name(f"Week {week} report")


def test_a_solo_game_from_start_to_finish(open_browser) -> None:
    browser = open_browser()
    page = browser.new_page()
    page.goto("/")
    page.get_by_role("link", name="Play alone").click()
    page.get_by_label("Company name").fill("Harbor Works")
    page.get_by_role("button", name="Start the game").click()
    expect(page.get_by_text("week 2 of 8")).to_be_visible()
    link = page.url
    for week in [2, 3, 4]:
        send_plan(page, week)
    browser.close()

    page = open_browser().new_page()
    page.goto(link)
    expect(page.get_by_text("week 5 of 8")).to_be_visible()
    for week in [5, 6, 7, 8]:
        send_plan(page, week)

    expect(page.get_by_text("finished after 8 weeks")).to_be_visible()
    expect(page.get_by_role("link", name="plan")).to_have_count(0)
    page.get_by_role("link", name="Final standings").click()
    expect(page.get_by_role("row", name="Harbor Works (you)")).to_be_visible()
    page.get_by_role("link", name="Reports").click()
    expect(page.locator("pre")).to_have_accessible_name("Week 8 report")
    for week in range(1, 8):
        page.get_by_label("Look back at week").select_option(str(week))
        expect(page.locator("pre")).to_have_accessible_name(f"Week {week} report")
        expect(page.locator("pre")).to_contain_text("[Performance Measures]")


STYLE_IN_USE = "look => document.styleSheets[2]?.href?.endsWith(`theme-${look}.css`)"


def test_the_old_looks_change_at_once(open_browser) -> None:
    page = open_browser().new_page()
    page.goto("/help")
    for look in ["industrial", "academic", "win95"]:
        page.get_by_label("Look").select_option(look)
        page.wait_for_function(STYLE_IN_USE, arg=look)
        expect(page.locator("body")).to_have_class(f"theme-{look}")
        page.reload()
        page.wait_for_function(STYLE_IN_USE, arg=look)
        expect(page.locator("body")).to_have_class(f"theme-{look}")
