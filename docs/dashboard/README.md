# Hosted dashboard viewers

`charts/index.html` and `map/index.html` are the crc-viz dashboard page with no data
inside. They read the whole dashboard from the link (`#<data>`, raw-deflate JSON,
base64url) that every question pipeline puts in `reply_final.md`, so two published
pages serve every skill. A link carries at most 100 map locations and 100 points per
distribution (`LINK_MAP_LIMIT`, `LINK_SERIES_POINTS` in `tools/build_dashboard_page.py`);
the dashboard file written by the pipeline keeps everything. The delivery step can also
store the link's data on the live-link Worker (`short_link` in
`tools/deliver_dashboard.py`) for 90 days and print a short
`https://data.riskthinking.ai/crc-link/<id>` URL instead, because a chat cannot copy a long
link exactly. That URL redirects to the viewer with the same `#data`, so the viewer is
unchanged. The skills ask the person first ("To make a short link to the dashboard page I
need to send this dashboard's data to CRC's link service. Allow it?"). If they decline,
do not answer, the Worker is unreachable or its short URL does not redirect to the same
link, the answer carries the full link with a note that a long link may be cut or contain
errors when copied and that the dashboard file that comes with every answer opens the same
dashboard. Every pipeline requires `--short-link yes|no` (the skill asks first, the pipeline
refuses to run without an answer); `no` keeps the full link. `CRC_DOCS_NO_SHORTEN=1` also
skips the Worker and `CRC_DOCS_LINK_API` uses another one.

Every answer ends with a run stamp, `Run <date> · crc-docs <ref> @ <commit>`: `<ref>` is
`CRC_DOCS_REF` (a branch, tag or commit; `main` by default) and `<commit>` is what that ref
pointed to when the run started, so a test of a branch can show which version it ran.

Every skill's links are shorter still: most of a dashboard is wording that never changes,
so each page carries a reference spec per skill (`tools/link_templates.json`), compressed:
the charts page those of how hot, how hard it rains and the farm (about 600 characters
instead of 2,500), the map page those of sites and company (about 1,000 for a dozen sites
and about 3,000 for 100 company locations, instead of 7,000 and 8,000; the locations still
travel in the link). A link (`<template>.<id>.<data>`) continues
that template's compressed stream, so its data can point back into the template text and
only spells out what is new; the page feeds the template's bytes to the browser's own
decompressor first, so no library is needed. The id says which version of the template a
link continues: a page with another version shows a "reload" message instead of drawing
the wrong thing. After changing a skill's dashboard wording or layout, run both:

    uv run python tools/build_link_templates.py   # from the pipelines' example runs
    uv run python tools/build_viewers.py

A stale template only makes links longer. Rebuild the pages after updating `assets/crc-viz`
with the second command. Publish the rebuilt pages before (or with) the pipelines that
make template links: an older page cannot read them.

Published with GitHub Pages from the `/docs` folder, like `docs/map`.
