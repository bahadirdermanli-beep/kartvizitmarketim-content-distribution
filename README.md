# KartvizitMarketim Content Distribution

Ethical content repurposing and distribution workflow for KartvizitMarketim. This project creates platform-specific drafts from source articles; it does not auto-post spam or mass backlink submissions.

## Workflow
- Runs daily and manually on GitHub Actions.
- Reads source URLs from `sources.txt` (one URL per line).
- Produces original draft bundles in `output/` (Markdown and JSON).
- Drafts are reviewed before publishing. Platform posting is manual unless an official API integration is configured.

## Setup
1. Edit `sources.txt` and add KartvizitMarketim blog/product/category URLs.
2. Actions runs daily at 07:00 UTC and can also be run manually.
3. Download the `content-drafts` artifact from the Actions run.

No credentials or secrets are required for the initial version.
