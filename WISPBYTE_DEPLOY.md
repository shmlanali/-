# Deploy SHAMLAN AI on Wispbyte

SHAMLAN AI is a Python application. Select a **Python** server and deploy this repository's `main` branch:

`https://github.com/shmlanali/-`

## Startup command

The current Wispbyte startup template runs `python /home/container/server.py`. This repository now includes that entry point. Keep the startup command as:

```bash
/usr/local/bin/python /home/container/server.py
```

The entry point imports the package directly from `src/`, binds to `0.0.0.0`, and defaults to port `9974`. It also honors `SHAMLAN_WEB_HOST` and `SHAMLAN_WEB_PORT` if Wispbyte requires those variables.

The project uses Python's standard library for its web server; FastAPI and Uvicorn are not required by this entry point.

## Required environment variable

In Wispbyte's **Startup / Environment Variables** panel, set:

- `SHAMLAN_WEB_TOKEN` = a long, random secret of at least 32 random characters.

Do not commit this token to GitHub or share it in chat. The hosted browser UI asks for the token on its first API request and keeps it only for the current browser session. Remote API requests are protected by bearer-token authentication.

If Wispbyte exposes the allocated port as a required environment variable, set `SHAMLAN_WEB_PORT` to the exact allocated port shown in the panel. Otherwise the entry point defaults to `9974`.

## Verify

After deploying the latest `main` commit, restart the server and inspect Console. A successful startup prints:

`SHAMLAN AI web: http://0.0.0.0:9974`

Then open the server's public address and enter the token when prompted.

## Model runtime limitation

The Python web app and SQLite memory can run in this container, but model weights are not included in this Git repository. To generate AI responses, SHAMLAN needs a separately running compatible inference server (for example, Ollama) or a configured remote model endpoint. A Python hosting container does not automatically provide a GPU or an AI model.
