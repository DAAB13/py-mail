# services/core_mailer.py

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import toml
from jinja2 import Environment, FileSystemLoader
from loguru import logger

from mail.outlook import OutlookMail


CONFIG_PATH = Path("config/config.toml")


class CoreMailer:
    """Motor base: configuración, plantillas y conexión con Outlook."""

    def __init__(self, templates_dir: str = "templates"):
        self.jinja_env = Environment(loader=FileSystemLoader(templates_dir))
        self.outlook = OutlookMail()
        self.config = self._load_config()

    @staticmethod
    def _load_config() -> dict:
        if not CONFIG_PATH.exists():
            logger.warning(f"No se encontró {CONFIG_PATH}. Se usará configuración por defecto.")
            return {}
        try:
            cfg = toml.load(CONFIG_PATH)
            logger.info("Configuración cargada desde config.toml")
            return cfg
        except Exception:
            logger.exception(f"Error crítico al parsear {CONFIG_PATH}")
            return {}

    def get_template_config(self, template_name: str) -> Dict:
        """Configuración específica de una plantilla."""
        return self.config.get("templates", {}).get(template_name, {})

    @property
    def content_vars(self) -> Dict:
        """Variables de contenido inyectadas en todas las plantillas."""
        return self.config.get("content_vars", {})

    def resolve_attachments(self, filenames: List[str], env_var_name: str) -> List[str]:
        """Convierte nombres de archivos en rutas absolutas usando una variable de entorno."""
        base_path = os.getenv(env_var_name, "")
        if not base_path:
            if filenames:
                logger.warning(f"La variable de entorno {env_var_name} no está definida.")
            return []

        rutas = []
        for name in filenames:
            ruta = Path(base_path) / name
            if ruta.exists():
                rutas.append(str(ruta.absolute()))
            else:
                logger.error(f"Adjunto no encontrado en {env_var_name}: {ruta}")
        return rutas

    def resolve_inline_image(self, conf: Dict) -> Optional[List[Tuple[str, str]]]:
        """Resuelve la imagen inline declarada en la config de la plantilla.

        Devuelve [(cid, ruta_absoluta)] lista para `OutlookMail.enviar`, o None
        si la imagen no se encuentra (en cuyo caso se loguea un warning).
        """
        nombre = conf.get("inline_image")
        if not nombre:
            return None

        cid = conf.get("inline_cid", "inline")
        env_var = conf.get("attachments_path", "")
        base_path = os.getenv(env_var, "") if env_var else ""
        if not base_path:
            logger.warning(
                f"Variable {env_var!r} no definida; no se embebe la imagen inline '{nombre}'."
            )
            return None

        ruta = Path(base_path) / nombre
        if not ruta.exists():
            logger.warning(f"Imagen inline no encontrada: {ruta}.")
            return None

        return [(cid, str(ruta.absolute()))]
