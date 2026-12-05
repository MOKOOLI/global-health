from etl.alerts import _extract_han_links, _parse_dt, _parse_han_notice


def test_extract_han_links_accepts_only_official_notice_paths():
    html = """
    <a href="/han/php/notices/han00534.html">Latest notice</a>
    <a href="https://www.cdc.gov/han/php/notices/han00533.html">Prior notice</a>
    <a href="https://example.com/han/php/notices/han00599.html">External</a>
    <a href="/han/php/about/index.html">About HAN</a>
    """
    assert _extract_han_links(html) == [
        "https://www.cdc.gov/han/php/notices/han00534.html",
        "https://www.cdc.gov/han/php/notices/han00533.html",
    ]


def test_parse_han_notice_extracts_title_date_and_summary():
    html = """
    <html><head><title>Fallback title | HAN | CDC</title></head><body>
      <h1>Ongoing Measles Transmission in the United States</h1>
      <h2>At a glance</h2><ul><li>December 04, 2026</li><li>CDCHAN-00534</li></ul>
      <h2>Summary</h2><p>CDC is issuing this Health Advisory about measles.</p>
      <h2>Background</h2><p>Longer background text.</p>
    </body></html>
    """
    title, published, summary = _parse_han_notice(html)
    assert title == "Ongoing Measles Transmission in the United States"
    assert published.isoformat() == "2026-12-04T00:00:00"
    assert summary == "CDC is issuing this Health Advisory about measles."


def test_parse_dt_handles_cdc_display_date():
    assert _parse_dt("December 04, 2026").isoformat() == "2026-12-04T00:00:00"
