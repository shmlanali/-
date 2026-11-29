# Deploy SHAMLAN AI on Wispbyte

SHAMLAN AI is a Python web application. Wispbyte supports Python app containers, a configurable startup command, environment variables, and GitHub deployment where enabled.

## 1. Runtime

Create/select a **Python** server. Do not select a Minecraft, Discord-only, or database image. Connect this repository:

`https://github.com/shmlanali/-`

Pull/deploy the `main` branch.

## 2. Startup command

Set the startup command to:

```bash
python -m pip install --upgrade pip && python -m pip install -e . && SHAMLAN_WEB_HOST=0.0.0.0 SHAMLAN_WEB_PORT=${SERVER_PORT:-8080} shamlan-web
```

If the panel provides a different allocated port variable, use the exact port shown in the server's networking/startup settings for `SHAMLAN_WEB_PORT`.

## 3. Required environment variables

Set these in **Startup → Environment Variables**:

- `SHAMLAN_WEB_HOST=0.0.0.0`
- `SHAMLAN_WEB_PORT` = the server's allocated application port
- `SHAMLAN_WEB_TOKEN` = a long, random secret (at least 32 random characters)

Do not commit the token to GitHub or share it in chat. The hosted browser UI asks for this token on its first API request and keeps it only for the current browser session. API requests are protected by bearer-token authentication.

## 4. Start and verify

Start the server and inspect Console/Logs. Open the public application address and enter the token when prompted. The server must listen on the allocated port and on `0.0.0.0`.

## Important model/runtime limits

The application code and SQLite memory can run on a Python container, but model weights are not included in this Git repository. SHAMLAN needs a separately running compatible inference server (for example, Ollama) or a configured remote model endpoint to generate AI responses. A Wispbyte Python container is not automatically a GPU/model inference service. Do not expect an 8 GB RAM allocation unless that amount is actually shown in this server's resource panel. Wispbyte's published free tier currently lists 512 MB RAM and 1 GB disk; paid allocations depend on the selected plan.

Never expose the app without setting `SHAMLAN_WEB_TOKEN`.
