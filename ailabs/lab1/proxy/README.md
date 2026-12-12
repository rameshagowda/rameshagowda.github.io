# Lab 1 local proxy

The Azure AI Gateway does not answer browser CORS preflight, so the Lab 1 page
cannot call it directly. This small proxy runs on your own machine only.

    az login
    export AIGW_RESPONSES_URL="https://<your-gateway-host>/default/models/openai/v1/responses"
    python3 ailab_proxy.py

- Listens on 127.0.0.1:8787 only. Accepts browser calls from rameshagowda.github.io and localhost:4000.
- Gets an Entra token from `az account get-access-token` and keeps it in memory. Nothing is written to disk.
- Your account needs the "AI Gateway Models User" role on the gateway.
- Use Chrome or Edge. Allow the "local network access" prompt if the browser shows one.
