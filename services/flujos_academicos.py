# services/flujos_academicos.py

from typing import List, Optional

from loguru import logger

from data import data_loader
from domain.models import Docente, SesionProgramada
from services.core_mailer import CoreMailer


class FlujosAcademicos:
    """Flujo de comunicación con docentes (F2: inicio de curso)."""

    TEMPLATE_NAME = "inicio_docentes"
    TEMPLATE_FILE = "inicio_docentes.html"

    def __init__(self, core: CoreMailer):
        self.core = core

    def enviar_inicio_docentes(self, id_objetivo: str) -> None:
        """Genera un borrador por docente con sus sesiones del curso `id_objetivo`."""
        id_objetivo = id_objetivo.strip()
        logger.info(f"Procesando Inicio de Curso para Docentes del ID: {id_objetivo}")

        sesiones_id = self._sesiones_del_curso(id_objetivo)
        if not sesiones_id:
            logger.error(f"No hay sesiones para el ID {id_objetivo}.")
            return

        try:
            template = self.core.jinja_env.get_template(self.TEMPLATE_FILE)
        except Exception:
            logger.exception("Plantilla de inicio de docentes no encontrada o con errores")
            return

        conf = self.core.get_template_config(self.TEMPLATE_NAME)
        adjuntos = self.core.resolve_attachments(
            conf.get("attachments", []),
            conf.get("attachments_path", ""),
        )
        adjuntos_inline = self.core.resolve_inline_image(conf)

        docentes_master = data_loader.load_docentes()
        for cod_docente in {s.codigo_banner for s in sesiones_id}:
            sesiones_docente = sorted(
                (s for s in sesiones_id if s.codigo_banner == cod_docente),
                key=lambda s: s.sesion,
            )
            info_docente = self._buscar_docente(docentes_master, cod_docente)
            nombre, email_dest = self._datos_destinatario(info_docente, sesiones_docente[0])

            html = self._render_html(template, sesiones_docente)
            if html is None:
                continue

            asunto = self._formatear_asunto(conf, sesiones_docente, id_objetivo, cod_docente)

            self.core.outlook.enviar(
                destinatario=email_dest,
                asunto=asunto,
                cuerpo_html=html,
                adjuntos=adjuntos,
                adjuntos_inline=adjuntos_inline,
            )
            logger.success(
                f"Correo preparado para el docente: {nombre} con {len(adjuntos)} adjuntos."
            )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _sesiones_del_curso(id_objetivo: str) -> List[SesionProgramada]:
        return [
            s for s in data_loader.load_programacion()
            if str(s.id).strip() == id_objetivo
        ]

    @staticmethod
    def _buscar_docente(docentes: List[Docente], codigo_banner: str) -> Optional[Docente]:
        return next((d for d in docentes if d.codigo_banner == codigo_banner), None)

    @staticmethod
    def _datos_destinatario(
        info: Optional[Docente],
        sesion: SesionProgramada,
    ) -> tuple[str, str]:
        """Devuelve (nombre, email). Loguea warnings si falta info."""
        if info is None:
            logger.warning(
                f"Docente {sesion.docente} no encontrado en maestro. "
                "Se generará el borrador sin destinatario."
            )
            return sesion.docente, ""

        email = info.email_upn or info.email_personal or ""
        if not email:
            logger.warning(
                f"Docente {info.nombre_docente} sin correo registrado. "
                "Se generará el borrador sin destinatario."
            )
        return info.nombre_docente, email

    def _render_html(
        self,
        template,
        sesiones: List[SesionProgramada],
    ) -> Optional[str]:
        try:
            return template.render(
                sesiones=[s.dict_plantilla for s in sesiones],
                **self.core.content_vars,
            )
        except Exception:
            logger.exception("Error renderizando plantilla de inicio docentes")
            return None

    @staticmethod
    def _formatear_asunto(
        conf: dict,
        sesiones: List[SesionProgramada],
        id_objetivo: str,
        cod_docente: str,
    ) -> str:
        plantilla = conf.get("subject", "Inicio de Curso: {curso}")
        primera = sesiones[0]
        try:
            return plantilla.format(
                fecha_inicio=primera.fecha_formateada,
                curso=primera.curso,
                id=id_objetivo,
                codigo_banner=cod_docente,
                nrc=primera.nrc,
            )
        except Exception:
            logger.warning("Error al formatear asunto; usando fallback.")
            return f"Inicio de Curso: {primera.curso}"
