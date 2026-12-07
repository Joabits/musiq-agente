"""El agente completo: validar -> enrutar -> especialista -> registrar.

Límites por mensaje: 3 llamadas al modelo de lenguaje (enrutador, eslabón 1, eslabón 2) y
2 herramientas (identificar_cancion y enlaces_para_escuchar). Los cuenta la Traza.
"""

from __future__ import annotations

import time

from agente.cadena import CadenaIdentificar, salida
from agente.enrutador import Enrutador
from agente.herramientas import CATALOGO, ErrorServicio, ServicioMusiq
from agente.llm import ErrorModelo, ModeloLenguaje
from agente.registro import Registro, TopeAlcanzado, Traza

MAX_LLAMADAS_LLM = 3
MAX_HERRAMIENTAS = 2
MAX_CARACTERES = 1000

RESPUESTA_ACLARAR = (
    "Para encontrar la canción necesito un pedazo de la letra: escríbeme al menos 3 palabras "
    "o díctalas con el micrófono."
)
RESPUESTA_NO_ENTENDI = (
    "No entendí bien qué necesitas. ¿Quieres saber qué canción es (escríbeme un pedazo de la "
    "letra) o buscar un artista en el catálogo?"
)
RESPUESTA_FUERA_DE_ALCANCE = (
    "Solo puedo ayudarte a reconocer canciones en español por un pedazo de su letra o decirte "
    "qué canciones hay en Musiq. No escribo ni completo letras de canciones."
)
RESPUESTA_CATALOGO_SIN_CONSULTA = "¿Qué artista o canción quieres buscar en el catálogo?"
RESPUESTA_MODELO_CAIDO = (
    "El asistente no está disponible ahora porque falló el modelo de lenguaje. Mientras tanto "
    "puedes usar el buscador de la página Buscar."
)
RESPUESTA_CATALOGO_CAIDO = (
    "El servicio de Musiq no está respondiendo, así que ahora no puedo revisar el catálogo. "
    "Intenta de nuevo en unos minutos."
)


class Agente:
    def __init__(
        self,
        modelo: ModeloLenguaje,
        servicio: ServicioMusiq,
        registro: Registro | None = None,
        umbral_ruta: float = 0.6,
    ) -> None:
        self.enrutador = Enrutador(modelo, umbral_ruta)
        self.cadena = CadenaIdentificar(modelo, servicio)
        self.servicio = servicio
        self.registro = registro

    def atender(self, mensaje: str, pendiente: str | None = None, token: str | None = None) -> dict:
        mensaje = mensaje.strip()
        pendiente = (pendiente or "").strip() or None
        traza = Traza(mensaje, MAX_LLAMADAS_LLM, MAX_HERRAMIENTAS)
        try:
            resultado = self._atender(mensaje, pendiente, token, traza)
        except ErrorModelo as e:
            traza.error("modelo_de_lenguaje", str(e))
            resultado = salida("error", RESPUESTA_MODELO_CAIDO, pendiente=pendiente)
        except TopeAlcanzado as e:
            traza.error("limites", str(e))
            resultado = salida("error", "No pude terminar dentro del límite de pasos.")
        resultado["traza"] = traza.como_dict()
        if self.registro:
            self.registro.guardar(traza, resultado)
        return resultado

    def _atender(
        self, mensaje: str, pendiente: str | None, token: str | None, traza: Traza
    ) -> dict:
        # --- Router: una llamada al modelo rápido elige el flujo. ---
        traza.gastar_llm()
        ruta, uso = self.enrutador.clasificar(mensaje, hay_pendiente=pendiente is not None)
        traza.llm("enrutador", uso, ruta.model_dump())
        confiable = self.enrutador.es_confiable(ruta)
        traza.ruta = {
            **ruta.model_dump(),
            "umbral": self.enrutador.umbral,
            "flujo": ruta.intencion if confiable else "aclarar",
        }
        if not confiable:
            return salida("pedir_informacion", RESPUESTA_NO_ENTENDI, pendiente=pendiente)

        # --- Especialistas ---
        if ruta.intencion == "identificar":
            return self.cadena.ejecutar(mensaje, pendiente, token, traza)
        if ruta.intencion == "catalogo":
            return self._catalogo(ruta.consulta, traza)
        if ruta.intencion == "aclarar":
            return salida("pedir_informacion", RESPUESTA_ACLARAR, pendiente=pendiente)
        return salida("fuera_de_alcance", RESPUESTA_FUERA_DE_ALCANCE)

    def _catalogo(self, consulta: str | None, traza: Traza) -> dict:
        if not consulta or not consulta.strip():
            return salida("pedir_informacion", RESPUESTA_CATALOGO_SIN_CONSULTA)
        traza.gastar_herramienta()
        inicio = time.perf_counter()
        try:
            resultado = self.servicio.buscar_catalogo(consulta)
        except ErrorServicio as e:
            ms = int((time.perf_counter() - inicio) * 1000)
            traza.herramienta(CATALOGO.nombre, {"consulta": consulta}, None, ms, str(e))
            traza.error(CATALOGO.nombre, str(e))
            return salida("error", RESPUESTA_CATALOGO_CAIDO)
        ms = int((time.perf_counter() - inicio) * 1000)
        traza.herramienta(CATALOGO.nombre, {"consulta": consulta}, resultado, ms)
        return salida("catalogo", _texto_catalogo(resultado), catalogo=resultado)


def _texto_catalogo(resultado: dict) -> str:
    consulta, total = resultado["consulta"], resultado["total"]
    if total == 0:
        return (
            f"No encontré «{consulta}» en el catálogo de Musiq ({resultado['total_catalogo']} "
            "canciones), así que no la podría reconocer."
        )
    nombres = [f"«{c['titulo']}» de {c['artista']}" for c in resultado["canciones"][:3]]
    resto = total - len(nombres)
    lista = ", ".join(nombres) + (f" y {resto} más" if resto > 0 else "")
    canciones = "canción" if total == 1 else "canciones"
    return f"Sí, encontré {total} {canciones} para «{consulta}» en el catálogo: {lista}."
