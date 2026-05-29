# services/flujos_reportes.py

from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from loguru import logger

from data import data_loader
from services.core_mailer import CoreMailer


SOPORTE_FILTRO = "DIEGO"


class FlujosReportes:
    """Flujos de reportería administrativa (F3: informe semanal)."""

    TEMPLATE_NAME = "informe_semanal"
    TEMPLATE_FILE = "informe_semanal.html"

    def __init__(self, core: CoreMailer):
        self.core = core

    def enviar_informe_semanal(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> None:
        """Genera el borrador del informe semanal para el coordinador."""
        logger.info("Generando Informe Semanal de Supervisión...")

        rango = self._resolver_rango(start_date, end_date)
        if rango is None:
            return
        lunes, domingo = rango

        sesiones_semana = self._filtrar_sesiones(lunes, domingo)
        if not sesiones_semana:
            logger.warning("No hay sesiones registradas para esta semana.")
            return

        stats = self._calcular_estadisticas(sesiones_semana)
        categorias_lista, max_categoria = self._agrupar_por_categoria(sesiones_semana)

        conf = self.core.get_template_config(self.TEMPLATE_NAME)
        destinatario = conf.get("fixed_recipient", "william.cruzado@upn.edu.pe")

        try:
            template = self.core.jinja_env.get_template(self.TEMPLATE_FILE)
            html = template.render(
                total_programadas=stats["total"],
                total_dictadas=stats["dictadas"],
                total_reprogramadas=stats["reprogramadas"],
                reprogramadas_lista=stats["reprogramadas_lista"],
                todas_sesiones=sesiones_semana,
                categorias_lista=categorias_lista,
                max_categoria=max_categoria,
            )
        except Exception:
            logger.exception("Error crítico al renderizar el informe semanal")
            return

        asunto = conf.get("subject", "Reporte semanal supervisión").format(
            fecha_lunes=lunes.strftime("%d/%m"),
            fecha_domingo=domingo.strftime("%d/%m"),
        )

        self.core.outlook.enviar(destinatario=destinatario, asunto=asunto, cuerpo_html=html)
        logger.success(
            f"Informe semanal enviado a {destinatario} con {stats['total']} sesiones analizadas."
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _resolver_rango(
        start_date: Optional[str],
        end_date: Optional[str],
    ) -> Optional[Tuple[datetime, datetime]]:
        if start_date and end_date:
            try:
                lunes = datetime.strptime(start_date, "%Y-%m-%d")
                domingo = datetime.strptime(end_date, "%Y-%m-%d")
            except ValueError:
                logger.error(
                    f"Formato de fecha inválido (YYYY-MM-DD). "
                    f"Recibido: '{start_date}', '{end_date}'"
                )
                return None
            if lunes > domingo:
                logger.error("La fecha de inicio no puede ser posterior a la de fin.")
                return None
            return lunes, domingo

        hoy = datetime.now()
        lunes = hoy - timedelta(days=hoy.weekday())
        return lunes, lunes + timedelta(days=6)

    @staticmethod
    def _filtrar_sesiones(lunes: datetime, domingo: datetime) -> List[dict]:
        inicio_iso = lunes.strftime("%Y-%m-%d")
        fin_iso = domingo.strftime("%Y-%m-%d")
        sesiones = []
        for s in data_loader.load_programacion():
            fecha_str = str(s.fechas).split(" ")[0]
            soporte = str(s.soporte or "").strip().upper()
            if inicio_iso <= fecha_str <= fin_iso and soporte == SOPORTE_FILTRO:
                sesiones.append(s.dict_plantilla)
        sesiones.sort(key=lambda x: x["fecha_iso"])
        return sesiones

    @staticmethod
    def _calcular_estadisticas(sesiones: List[dict]) -> dict:
        reprogramadas = [s for s in sesiones if s["estado"] == "REPROGRAMADA"]
        return {
            "total": len(sesiones),
            "dictadas": sum(1 for s in sesiones if s["estado"] == "DICTADA"),
            "reprogramadas": len(reprogramadas),
            "reprogramadas_lista": reprogramadas,
        }

    @staticmethod
    def _agrupar_por_categoria(sesiones: List[dict]) -> Tuple[List[dict], int]:
        """Apila dictadas + reprogramadas por categoría de programa."""
        por_cat: dict[str, dict] = {}
        for s in sesiones:
            cat = s.get("categoria_programa")
            if not cat:
                continue
            entry = por_cat.setdefault(cat, {"nombre": cat, "dictadas": 0, "reprogramadas": 0})
            if s["estado"] == "DICTADA":
                entry["dictadas"] += 1
            elif s["estado"] == "REPROGRAMADA":
                entry["reprogramadas"] += 1

        lista = sorted(
            por_cat.values(),
            key=lambda c: c["dictadas"] + c["reprogramadas"],
            reverse=True,
        )
        maximo = max(
            (c["dictadas"] + c["reprogramadas"] for c in lista),
            default=1,
        )
        return lista, maximo
