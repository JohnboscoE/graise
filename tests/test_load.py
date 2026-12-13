from graise.load import load, passages


def test_dev_split_matches_the_published_counts():
    questions, pages = load("dev")
    assert len(questions) == 3087
    assert len(pages) == 748
    assert sum(not q.answerable for q in questions) == 413


def test_passages_name_their_page_and_have_unique_ids():
    _, pages = load("dev")
    items = passages(pages)
    assert len({p.id for p in items}) == len(items) == 19968
    page = pages["/wiki/Ian_Gibson_(politician)"]
    assert page.name == "Ian Gibson (politician)"
    assert all(p.text.startswith(page.name) for p in items if p.page_id == page.id)
