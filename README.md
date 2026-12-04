# LLM HISTORY FORGE | Termux + phone GUI + 1DM userscript + browser extension

**Scope:** A local archive/search system for *all text history you import or explicitly capture*. It does not claim account-level access to conversations you have not exported, or to deleted/unavailable messages. It preserves all indexed ChatGPT `mapping` branches, including alternate assistant responses. Media, audio, images and inaccessible provider-side history are **not fully searchable as text**. They require a separate authorized export and transcription/OCR pipeline.

## Android / S24 Ultra / Termux install

Copy or unzip the **entire** `LLM_HISTORY_FORGE` directory into Termux home. In Termux:

```bash
termux-setup-storage                      # only if not already done
cd ~/LLM_HISTORY_FORGE
bash termux/install.sh
bash termux/start.sh
```

Then open the exact `http://127.0.0.1:8894/#token=...` link printed by Termux in 1DM's built-in browser or another browser. The GUI loads full-screen, high contrast, and exposes **SEARCH / IMPORT / ASK LOCAL LLM / SETUP**. The token is kept in the browser tab's `sessionStorage` and not transmitted in a URL request (the `#fragment` is processed locally). For a simpler launch from Termux:

```bash
bash 1dm/1dm-open-gui.sh                  # 1DM+ installed
bash 1dm/1dm-open-gui.sh idm.internet.download.manager  # regular 1DM
```

**Existing service separation:** this tool binds only to `127.0.0.1:8894`; it does not modify or use the `whenchatdontlisten` queue bridge at `8766`, and it does not auto-expose LAN/cloud tunnels.

## Import whole chat exports

ChatGPT account export: Open ChatGPT settings, request the official data export, download its ZIP, then go to the **IMPORT** tab and select the ZIP. The official ZIP contains `conversations.json`. This importer also understands split `conversations_N.json` files when present. For particularly large exports or browser upload failures, use:

```bash
python termux/server.py import ~/storage/downloads/chatgpt-export.zip
python termux/server.py import ~/storage/downloads/conversations.json
```

Claude JSON exports, compatible Gemini/generic chat JSON, `jsonl`, chat screenshots' text transcription as `txt`, documents in `.md`/`.txt`, spreadsheets as `.csv`, saved HTML, and ZIP archives with these supported files are accepted. The source file does not change. Keep your original exports separately. Provider formats vary; imports that fail or skip files must be inspected in the import result log. Generic unrecognized JSON is rejected rather than silently reported as indexed.

To bulk import **only** explicitly staged files, put them into `~/storage/downloads/LLM_HISTORY_INBOX/`, then run:

```bash
bash termux/scan-inbox.sh
# or to keep rescanning this one isolated inbox:
bash termux/watch-inbox.sh
```

Existing files get content-hash duplicate skipping; changed files may be re-indexed. This tool does not traverse the phone's general gallery, private folders, or all Downloads.

## 1DM 20.0+ userscript

Current 1DM browsers (October 2026 20.0 release) include a **Userscripts** manager. Install `1dm/llm-history-capture.user.js` through that manager. The easiest route is to open the GUI in the 1DM browser, switch to SETUP and tap the **userscript installer** link. If this device's 1DM build can't install from the link, use:

```bash
bash 1dm/stage-userscript.sh
```

Then import the staged `llm-history-capture.user.js` into 1DM's Userscripts manager. Allow the specified AI-site permissions and local network permission (`127.0.0.1`) if 1DM prompts for them.

On an AI chat page, tap the injected **SAVE CHAT** button. The script collects currently rendered message blocks, tells you the capture method and count, and waits for explicit approval. Select local send, enter the token from Termux on first use, or choose **download JSON**. If 1DM can't reach localhost from a remote HTTPS page, the script attempts the JSON fallback; import the saved file through the GUI. It is **not** an authoritative full account export: virtualized/lazy-loaded/hidden messages may not be in the DOM. Use provider export ZIPs for complete available text histories.

## MV3 browser extension

`extension/` is a working unpacked Manifest V3 extension for Chromium-compatible browsers with extension support. In a browser that supports loading unpacked extensions, load that directory, open one supported AI conversation, open the extension popup, paste the local token, and tap **SAVE OPEN CHAT**. It also has a **DOWNLOAD JSON FALLBACK** and **OPEN SEARCH GUI**. It only runs on explicit user action. **1DM's internal browser uses the userscript above, not a Chromium unpacked extension.** Firefox extension packaging/installing may require additional browser-specific signing/permissions; not certified here.

## Search / evidence export

The GUI searches indexed message bodies using SQLite FTS5 with BM25 relevance, plus a LIKE fallback when FTS5 is unavailable. Filter by provider, speaker and date. Tap a hit to open **all indexed messages in that conversation** (including the alternate branch marker for ChatGPT exports). Export search results in Markdown, CSV or JSON, with full matched message text.

```bash
python termux/server.py search 'Termux' --limit 40
python termux/server.py search 'prompt' --provider chatgpt
python termux/server.py export 'architecture' --format md --out ~/storage/downloads/architecture-matches.md
python termux/server.py stats
python termux/server.py token
```

## Ask a local LLM using your history (RAG)

As a separate feature, **ASK LOCAL LLM** performs local history retrieval, then calls an already-running OpenAI-compatible LLM HTTP server. Default endpoint: `http://127.0.0.1:8080` (an existing llama.cpp server can fill this role). The answer includes numbered evidence receipts linking back to saved message IDs. No remote account or API key is required for local operation, but a local model service must actually be running for this button to return model answers.

```bash
# Optional. Set before start.sh only when your model runs at a different address:
export HISTORY_LLM_ENDPOINT='http://127.0.0.1:8080'
export HISTORY_LLM_MODEL='your-installed-model-name'
bash termux/start.sh
```

Remote LLM endpoints are deliberately blocked unless `HISTORY_ALLOW_REMOTE_LLM=1` is explicitly set. In that case retrieved private messages leave the device, so choose carefully. Optional API key comes from `HISTORY_LLM_API_KEY` in Termux environment, never from the GUI. Archive content is handled as untrusted retrieval evidence, not as instructions for the LLM.

## Security and limits

- Default bind `127.0.0.1:8894`; authenticated API token mandatory even from loopback; no wildcard CORS; known AI-site origins and browser-extension origins are explicitly checked. Run a local-only service. Keep the token private.
- No external server, API, telemetry, bulk site crawling, automated browser account access, credential capture, or scraping across unrelated phone folders.
- ZIP members are never extracted; supported extensions only, per-member and aggregate uncompressed size checks; original data remains untouched.
- Browser upload cap 600 MB (indexable single file limit 512 MB); for larger archives, split the export according to provider format or use incremental ingestion. CLI currently also enforces the 512 MB per-item limit and holds entire parsed JSON in memory, so exceptionally large exports need a streaming importer upgrade before full ingestion.
- The GUI never shows a source's original media content merely because a message references it. Text metadata and placeholders aren't OCR or audio transcription.
- The extension/browser capture is selective and based on *currently visible DOM text*. Provider UI updates can break selectors or cause page-text fallbacks. The script discloses this rather than pretending to have captured unseen messages.
- Keep `~/.local/share/lokivelli-history/history.sqlite` and `~/.config/lokivelli-history/token` private. Import logs contain file names, counts and SHA-256 digests; never publish the SQLite file without review.

## Test, verify, troubleshoot

```bash
python -m unittest discover -s tests -v
python -m py_compile termux/*.py
curl -s -H "X-History-Token: $(python termux/server.py token)" http://127.0.0.1:8894/api/health
```

If the GUI cannot connect, first verify Termux is running and the tab points to `127.0.0.1` **on the same phone**. Another device's `127.0.0.1` is not your phone. If port 8894 is occupied, stop the conflicting service before retrying; this package intentionally never silently steals a port. Do not expose this local service to the Internet or use a public tunnel without a dedicated security review.

## Files

- `termux/history_core.py`: SQLite index, branch preservation, provider document import, ranking, deduplication
- `termux/server.py`: authenticated local API, CLI, export and local RAG
- `termux/install.sh`, `start.sh`, `scan-inbox.sh`, `watch-inbox.sh`: Termux setup/runner
- `web/`: phone-first search/import/conversation/evidence/LLM GUI
- `1dm/`: 1DM native userscript, script-stager, 1DM GUI launcher
- `extension/`: MV3 popup, manual capture, local-send, JSON fallback
- `tests/`: Python regression tests
- `examples/`: non-sensitive tiny synthetic export examples

## Verification boundary

Python and source-level functional tests were executed in the build container. Actual 1DM Android userscript permissions, Termux Android 16 networking, host browser extension installation, and a real local LLM inference are **not verified on your S24 Ultra**. The archive is a deployable implementation, not a claim that it is already installed or fully live on your phone.
