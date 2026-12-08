# Hosted dashboard viewers

`charts/index.html` and `map/index.html` are the crc-viz dashboard page with no data
inside. They read the whole dashboard from the link (`#<data>`, raw-deflate JSON,
base64url) that every question pipeline puts in `reply_final.md`, so two published
pages serve every skill. A link carries at most 100 map locations and 100 points per
distribution (`LINK_MAP_LIMIT`, `LINK_SERIES_POINTS` in `tools/build_dashboard_page.py`);
the dashboard file written by the pipeline keeps everything. The delivery step also
stores the link's data on the live-link Worker (`short_link` in
`tools/deliver_dashboard.py`) for 90 days and prints a short
`https://data.riskthinking.ai/crc-link/<id>` URL instead, because a chat cannot copy a long
link exactly. That URL redirects to the viewer with the same `#data`, so the viewer is
unchanged. Set `CRC_DOCS_NO_SHORTEN=1` to keep the long link or `CRC_DOCS_LINK_API` to use
another Worker; if the Worker is unreachable, or its short URL does not redirect to the
same link, the long link is used. Rebuild them after updating `assets/crc-viz`:

    uv run python tools/build_viewers.py

Published with GitHub Pages from the `/docs` folder, like `docs/map`.
