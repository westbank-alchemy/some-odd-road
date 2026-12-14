# The Standing Order — generator (approved v8)

From the repository root, use Python 3.11 or newer. Install dependencies once:

    python3 -m pip install -r tools/newsletter/requirements.txt

Generate the Palm Friday preview:

    python3 tools/newsletter/generate.py _newsletter/002.toml

Open or download `_newsletter/output/standing-order-002-preview.html` and view in Chrome. All image data is embedded in the HTML. The existing repo font `assets/fonts/special-elite-400.woff2` is used for future story labels. The first issue reuses the exact approved label; the footer and masthead are fixed image assets embedded in the template. No font files are distributed here.

For the next issue, copy `_newsletter/002.toml` to `_newsletter/003.toml` and edit its fields. The story number, country, year, title, hero path, hero alt text, personal message, excerpt and URL are the only inputs. Use `*italics*` and blank lines between excerpt paragraphs. The final hero may be JPEG or WebP; do not use an unstamped photo. The generator does not crop or restamp the image.

Once the true story permalink is known, fill `story_url`, then run:

    python3 tools/newsletter/generate.py _newsletter/002.toml --final

This requires a non-homepage HTTPS link on someoddroad.com. Check that the link actually opens the published story. Preview outputs with a missing link point to the homepage; do not send them.

Gmail: the HTML is a browser preview, not proof that Gmail can preserve embedded data URLs, custom image labels, or CSS when pasted. Test a copy to yourself and inspect desktop and mobile before sending. Do not send to the subscriber list until the image/link test passes. If Gmail strips images, use inline image upload or a MIME-based delivery workflow after testing. No subscriber data belongs in this repository.

Issue configuration and output are under `_newsletter/`, normally excluded from Jekyll's generated site. Confirm your Jekyll configuration does not explicitly include this folder. Keep unpublished issue files local; do not commit/push until ready. The generator does not send mail or modify the website.

## Hosted-image option and Gmail copying

Run `python3 tools/newsletter/generate.py _newsletter/002.toml --hosted` to generate a hosted preview. Add `--final` after confirming the published story URL. The hosted output uses public HTTPS image URLs instead of data URLs and writes the nine image assets into `assets/newsletter/`. The images must be published on the live site before opening or copying the hosted HTML. Publishing these assets makes them public, including the hero photograph, even if the story itself is unpublished. Do not publish unpublished material without approval. Stage only `assets/newsletter/` for this test; do not commit drafts, issue configuration, generated HTML or subscriber records. Retain older image assets so previous emails keep working.

Open the generated HTML in Chrome, then click **Copy newsletter for Gmail** and paste into a fresh compose window. The copy button excludes the browser wrapper. Send a test to yourself, verify desktop and mobile, all images and links, and inspect the inbox for attachment indicators. Gmail may still re-embed remote images; this mode is not proof that indicators will disappear. The embedded-image mode remains available by omitting `--hosted`.

## Automatic image optimization

Hosted mode automatically compresses the hero JPEG (initially up to 1200px, quality 80, progressive), optimizes PNGs, and reduces the masthead to a 256-color palette without resizing it. It targets strictly less than 350,000 bytes of referenced image data (not the entire assets folder, HTML or network overhead). If needed it tries smaller JPEG settings from the original. If still over budget it stops before writing hosted assets. Original story photos are untouched. Optimized image content is hashed after compression to prevent stale URLs; keep earlier assets for delivered emails. The private embedded preview is unchanged.

Generate unpublished previews without --hosted. On publication day, set the real story URL and run with --final --hosted, publish the story and its newsletter image assets, verify the links and images, then use the Gmail API workflow below. Never publish unpublished images for advance tests; use already published story assets instead.


## Gmail API delivery (preferred; tested layout)

The generator now automatically exports `standing-order-NNN-preview-gmail-code.txt` in `_newsletter/output/` when run with `--hosted`. With `--final --hosted` it exports `standing-order-NNN-final-gmail-code.txt`. This is the entire content of `Newsletter.gs` in your private Google Apps Script project. It includes `newsletterHtml()`, `newsletterSubject()` and `newsletterIsFinal()`; it contains no recipient list, credentials or sending code. The HTML retains the tested light-only color scheme and centered 600px layout, and excludes browser-only buttons and scripts. Gmail iOS may retain its own white margin. The HTML preview is still available for inspection.

1. Before publication day, generate and inspect a private embedded preview without `--hosted`.
2. On release day, verify the real story URL and run `python3 tools/newsletter/generate.py _newsletter/NNN.toml --final --hosted` (replace NNN with the issue number).
3. Publish the story and its referenced hosted images. Confirm that the actual final story and all image URLs work. Keep previous hosted images available for old emails.
4. Download the generated final Gmail code file, open it in a text editor, and copy all its contents into `Newsletter.gs` in the private Apps Script project. Save. Keep `Code.gs` separate. The original API test sender may use a hard-coded subject; update it to `newsletterSubject()` or replace the subject manually for each edition. The sending function must use `newsletterHtml()` without background replacements.
5. Run the test function with your own email as the only recipient; check desktop, mobile, dark mode, and links. A preview code export is for self-tests only, never for subscriber delivery. Only send to consenting subscribers after confirming the final issue. Do not expose subscriber addresses to one another; keep the list out of GitHub. Sending remains a manual action under your private account; this generator never sends email.

The old browser copy workflow remains available as a fallback, but it may strip the dark-mode metadata. The API route preserves the header used in the successful test. The `newsletterIsFinal()` flag identifies generation with `--final`; it does not itself verify that the story URL is live or grant permission to send.
