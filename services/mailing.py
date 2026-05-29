# services/mailing.py

from typing import Optional

from services.core_mailer import CoreMailer
from services.flujos_academicos import FlujosAcademicos
from services.flujos_reportes import FlujosReportes


class MailingService:
    """Fachada del sistema de mensajería."""

    def __init__(self, templates_dir: str = "templates"):
        self.core = CoreMailer(templates_dir)
        self.flujos_academicos = FlujosAcademicos(self.core)
        self.flujos_reportes = FlujosReportes(self.core)

    def enviar_inicio_docentes(self, id_objetivo: str) -> None:
        self.flujos_academicos.enviar_inicio_docentes(id_objetivo)

    def enviar_informe_semanal(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> None:
        self.flujos_reportes.enviar_informe_semanal(start_date, end_date)
