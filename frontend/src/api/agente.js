// Cliente del agente (servicio aparte, puerto 8001). Si hay sesión, manda el mismo token
// que el buscador para que la búsqueda quede en el historial.
import { leerToken } from './cliente.js'

const AGENTE_URL = import.meta.env.VITE_AGENTE_URL ?? 'http://localhost:8001'

export async function conversar(mensaje, pendiente) {
  const token = leerToken()
  const cabeceras = { 'Content-Type': 'application/json' }
  if (token) cabeceras.Authorization = `Bearer ${token}`

  let respuesta
  try {
    respuesta = await fetch(`${AGENTE_URL}/api/agente`, {
      method: 'POST',
      headers: cabeceras,
      body: JSON.stringify({ mensaje, pendiente }),
    })
  } catch {
    throw new Error('No se pudo conectar con el asistente. Revisa que esté levantado (puerto 8001).')
  }
  const cuerpo = await respuesta.json().catch(() => null)
  if (respuesta.ok) return cuerpo
  if (respuesta.status === 422) throw new Error('Escribe un mensaje de hasta 1.000 caracteres.')
  // Límite de mensajes del agente publicado: el servidor dice cuánto esperar.
  if (respuesta.status === 429) {
    throw new Error(cuerpo?.detail ?? 'Enviaste muchos mensajes seguidos. Espera un momento.')
  }
  throw new Error('El asistente rechazó el pedido.')
}
