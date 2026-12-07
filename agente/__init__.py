"""Agente de Musiq: Router y especialistas + Prompt chaining sobre el servicio de predicción.

Es un servicio aparte (puerto 8001). Usa la API del primer parcial (puerto 8000) como
herramienta: nunca importa el modelo, lo consulta por HTTP como lo haría cualquier cliente.
"""
