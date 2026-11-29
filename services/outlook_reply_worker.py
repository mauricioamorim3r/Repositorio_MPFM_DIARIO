"""Worker isolado (COM) que responde ao e-mail do Outlook que trouxe um ZIP DD-MM.zip.

Uso: python outlook_reply_worker.py '{"zip_name": "23-10.zip", "mode": "draft|send", "body": "..."}'
Imprime uma linha JSON com o resultado. 'draft' salva a resposta em Rascunhos; 'send' envia.
"""

import json
import sys
from datetime import datetime, timedelta


def main() -> dict:
    payload = json.loads(sys.argv[1])
    zip_name = payload["zip_name"]
    mode = payload.get("mode", "draft")
    day, month = (int(p) for p in zip_name[:5].split("-"))
    year = datetime.now().year
    center = datetime(year, month, day)
    if center > datetime.now() + timedelta(days=1):
        center = datetime(year - 1, month, day)

    import win32com.client

    inbox = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI").GetDefaultFolder(6)
    start = (center - timedelta(days=1)).strftime("%m/%d/%Y %H:%M")
    end = (center + timedelta(days=3)).strftime("%m/%d/%Y %H:%M")
    candidates = inbox.Items.Restrict(f"[ReceivedTime] >= '{start}' AND [ReceivedTime] < '{end}'")
    match = None
    for item in candidates:
        try:
            if any(a.FileName == zip_name for a in item.Attachments):
                match = item
                break
        except Exception:
            continue
    if match is None:
        return {"ok": False, "error": f"E-mail com o anexo {zip_name} não encontrado na Caixa de Entrada."}

    reply = match.Reply()
    reply.Body = payload["body"] + (reply.Body or "")
    recipients = reply.To
    if mode == "send":
        reply.Send()
    else:
        reply.Save()
    return {"ok": True, "mode": mode, "subject": match.Subject, "to": recipients}


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
