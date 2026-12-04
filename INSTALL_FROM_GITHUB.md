# Install directly from this GitHub repository

This repository contains the complete LLM HISTORY FORGE v1.0 source (Termux server, local GUI, 1DM userscript, MV3 extension and regression tests).

In Termux on Android:

```bash
pkg install -y git python
termux-setup-storage
cd ~
git clone https://github.com/lokivelli316/4llmaskingallemquestions.git LLM_HISTORY_FORGE
cd ~/LLM_HISTORY_FORGE
bash termux/install.sh
bash termux/start.sh
```

Open the exact authenticated GUI address shown by `start.sh` in 1DM or another local browser. Expected loopback host and port: `127.0.0.1:8894`.

For the native 1DM userscript, see `1dm/llm-history-capture.user.js` and the README's 1DM section. The `extension/` folder is the separate unpacked Manifest V3 browser-extension variant for compatible browsers.

To verify the Python test suite:

```bash
cd ~/LLM_HISTORY_FORGE
python -m unittest discover -s tests -v
```

**Scope boundary:** Searches all imported or explicitly captured text history, not hidden or unexported provider-side messages. Local model inference requires an already-running compatible model server, default `127.0.0.1:8080`. The source tests were performed outside Android; real 1DM/Termux device integration remains to be verified. Do not commit SQLite databases, account exports or capture tokens to this public repository.
