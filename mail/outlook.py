# mail/outlook.py

from typing import Optional, List, Tuple

import pythoncom
import win32com.client as win32
from loguru import logger


# Propiedades MAPI para marcar un adjunto como inline (referenciable por CID).
PR_ATTACH_CONTENT_ID = "http://schemas.microsoft.com/mapi/proptag/0x3712001F"
PR_ATTACHMENT_HIDDEN = "http://schemas.microsoft.com/mapi/proptag/0x7FFE000B"

OL_MAIL_ITEM = 0  # Outlook olItemType para correos


class OutlookMail:
    """Cliente Outlook (Classic). Cada envío crea su propia conexión COM,
    lo que permite usarlo desde hilos diferentes sin compartir estado."""

    def enviar(
        self,
        destinatario: str,
        asunto: str,
        cuerpo_html: str,
        adjuntos: Optional[List[str]] = None,
        cc: Optional[str] = None,
        bcc: Optional[str] = None,
        adjuntos_inline: Optional[List[Tuple[str, str]]] = None,
    ) -> bool:
        """Crea el correo, guarda el borrador y lo muestra en Outlook.

        `adjuntos_inline` es una lista de tuplas (cid, ruta). Cada imagen se
        adjunta como inline-hidden y puede referenciarse desde el HTML con
        `<img src="cid:{cid}">`.
        """
        try:
            pythoncom.CoInitialize()
            app = win32.Dispatch("Outlook.Application")

            mail = app.CreateItem(OL_MAIL_ITEM)
            mail.To = destinatario
            if cc:
                mail.CC = cc
            if bcc:
                mail.BCC = bcc
            mail.Subject = asunto
            mail.HTMLBody = cuerpo_html

            for ruta in adjuntos or []:
                mail.Attachments.Add(ruta)

            for cid, ruta in adjuntos_inline or []:
                self._adjuntar_inline(mail, cid, ruta)

            mail.Save()
            mail.Display()

            logger.success(f"Borrador guardado y mostrado para: {destinatario}")
            return True
        except Exception:
            logger.exception(
                "Error crítico en la operación de Outlook (posible hilo o desconexión)"
            )
            return False

    @staticmethod
    def _adjuntar_inline(mail, cid: str, ruta: str) -> None:
        """Adjunta una imagen como inline-hidden referenciable por CID."""
        try:
            attachment = mail.Attachments.Add(ruta)
            pa = attachment.PropertyAccessor
            pa.SetProperty(PR_ATTACH_CONTENT_ID, cid)
            pa.SetProperty(PR_ATTACHMENT_HIDDEN, True)
        except Exception:
            logger.exception(
                f"No se pudo embeber inline el adjunto '{ruta}' con CID '{cid}'"
            )
