# Actual screenshots pending

No PNGs are included: Playwright is installed in the build environment but its Chromium executable is unavailable. Camera, model dependencies, and labeled test data are also unavailable. No mockups or fabricated detections are provided.

On your machine install Playwright and Chromium, start the app, then run:

    python -m pip install playwright
    python -m playwright install chromium
    python scripts/capture_screenshots.py

Use a licensed local animal image/video, then manually capture the populated results, active live monitoring, tracking/counting and model confusion matrix (after evaluation). The script captures navigation pages in their current real state; image results are ephemeral in the Image Detection view and must be captured manually after running inference. Do not claim accuracy on empty or example screenshots.
