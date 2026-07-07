# SPDX-License-Identifier: GPL-3.0-or-later
"""LM-Studio-Chat-Operatoren.

Der Request laeuft in einem Hintergrund-Thread; ein Modal-Timer pollt das
Ergebnis und schreibt es (im Haupt-Thread) in den Chat-Verlauf. So bleibt die
Blender-UI waehrend der Antwort responsiv.
"""

import threading

import bpy
from bpy.types import Operator

from ..core import chat as chatcore


def _chat(context):
    return context.window_manager.smart_unwrap_ki_chat


class SUKI_OT_chat_send(Operator):
    bl_idname = "suki.chat_send"
    bl_label = "Senden"
    bl_description = "Nachricht an den lokalen LM-Studio-Server senden"
    bl_options = {"REGISTER"}

    _timer = None
    _thread = None
    _box = None

    def execute(self, context):
        chat = _chat(context)
        text = (chat.prompt or "").strip()
        if not text:
            self.report({"WARNING"}, "Bitte zuerst eine Nachricht eingeben.")
            return {"CANCELLED"}
        if chat.is_busy:
            self.report({"WARNING"}, "Es laeuft bereits eine Anfrage.")
            return {"CANCELLED"}

        # Nutzer-Nachricht anhaengen.
        um = chat.messages.add()
        um.role = "user"
        um.content = text
        chat.active_index = len(chat.messages) - 1
        chat.prompt = ""
        chat.is_busy = True

        # Gespraechsverlauf im OpenAI-Format aufbauen.
        history = [{"role": "system", "content": chatcore.SYSTEM_PROMPT}]
        for m in chat.messages:
            if m.role in ("user", "assistant"):
                history.append({"role": m.role, "content": m.content})

        server = chat.server_url
        self._box = {"done": False, "text": None, "error": None}
        box = self._box

        def worker():
            try:
                box["text"] = chatcore.request_completion(server, history)
            except Exception as exc:  # noqa: BLE001 — an UI weiterreichen
                box["error"] = str(exc)
            finally:
                box["done"] = True

        self._thread = threading.Thread(target=worker, daemon=True)
        self._thread.start()

        wm = context.window_manager
        self._timer = wm.event_timer_add(0.2, window=context.window)
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "TIMER":
            if self._box and self._box["done"]:
                return self._finish(context)
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"}

    def _finish(self, context):
        chat = _chat(context)
        box = self._box or {}
        msg = chat.messages.add()
        if box.get("error"):
            msg.role = "system"
            msg.content = "Fehler: " + box["error"]
        else:
            msg.role = "assistant"
            msg.content = box.get("text") or "(leere Antwort)"
        chat.active_index = len(chat.messages) - 1
        chat.is_busy = False

        self._cleanup(context)
        for area in context.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()
        return {"FINISHED"}

    def _cleanup(self, context):
        if self._timer is not None:
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None
        self._thread = None
        self._box = None


class SUKI_OT_chat_clear(Operator):
    bl_idname = "suki.chat_clear"
    bl_label = "Verlauf leeren"
    bl_description = "Chatverlauf zuruecksetzen"
    bl_options = {"REGISTER"}

    def execute(self, context):
        _chat(context).messages.clear()
        return {"FINISHED"}


classes = (
    SUKI_OT_chat_send,
    SUKI_OT_chat_clear,
)
