# Hosted dashboard viewers

`charts/index.html` and `map/index.html` are the crc-viz dashboard page with no data
inside. They read the whole dashboard from the link (`#<data>`, raw-deflate JSON,
base64url) that every question pipeline prints as `Live dashboard:`, so two published
pages serve every skill. Rebuild them after updating `assets/crc-viz`:

    uv run python tools/build_viewers.py

Published with GitHub Pages from the `/docs` folder, like `docs/map`.
