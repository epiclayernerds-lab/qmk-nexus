# SPDX-License-Identifier: GPL-3.0-or-later
"""LM-Studio-Anbindung (OpenAI-kompatibel).

Reine Standardbibliothek (urllib) — keine Zusatz-Abhaengigkeiten. Der eigentliche
Request laeuft in einem Hintergrund-Thread (siehe operators/chat.py), damit die
Blender-UI nicht blockiert. Dieses Modul darf daher KEINE bpy-Aufrufe enthalten.
"""

import json
import urllib.error
import urllib.request

SYSTEM_PROMPT = (
    "Du bist ein hilfsbereiter, praeziser deutschsprachiger Assistent fuer das "
    "Blender-5-Add-on 'Smart-Unwrap KI'. Du hilfst beim High-to-Low-Poly "
    "UV-Unwrapping, bei Cage-Baking, Shrinkwrap und der GPU-Schutzkette. "
    "Antworte knapp, konkret und auf Deutsch."
)


def request_completion(server_url: str, messages: list[dict], *, timeout: float = 90.0) -> str:
    """Sendet eine Chat-Completion an den LM-Studio-Server und liefert den Text.

    :param server_url: Basis-URL, z. B. http://localhost:1234/v1
    :param messages:   OpenAI-Format [{"role": ..., "content": ...}, ...]
    :raises RuntimeError: bei Netzwerk-/Protokollfehlern (fuer den Aufrufer lesbar).
    """
    url = server_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": "local-model",
        "messages": messages,
        "temperature": 0.5,
        "stream": False,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Keine Verbindung zu {url} — laeuft der LM-Studio-Server? ({exc.reason})"
        )
    except (ValueError, KeyError) as exc:
        raise RuntimeError(f"Ungueltige Antwort vom Server: {exc}")

    try:
        return body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Antwort ohne 'choices[0].message.content'.")
