// Lo que cada pantalla tiene que conservar al ir a otra y volver: la conversación del asistente,
// el fragmento a medio escribir, el último resultado, el archivo procesado, los filtros.
//
// Vive fuera de los componentes, así que una respuesta que llega cuando la persona ya cambió de
// pantalla igual queda guardada. Con `guardar` también va a sessionStorage: sobrevive a recargar
// la página y se borra al cerrar la pestaña o al salir de la cuenta.

import { useCallback, useSyncExternalStore } from 'react'

const PREFIJO = 'musiq:'
const valores = new Map()
const iniciales = new Map()
const oyentes = new Map()

function leerGuardado(clave, inicial) {
  try {
    const guardado = sessionStorage.getItem(PREFIJO + clave)
    return guardado === null ? inicial : JSON.parse(guardado)
  } catch {
    return inicial
  }
}

function avisar(clave) {
  oyentes.get(clave)?.forEach((oyente) => oyente())
}

export function useMemoria(clave, inicial, { guardar = true } = {}) {
  if (!valores.has(clave)) {
    iniciales.set(clave, inicial)
    valores.set(clave, guardar ? leerGuardado(clave, inicial) : inicial)
  }

  const suscribir = useCallback(
    (oyente) => {
      if (!oyentes.has(clave)) oyentes.set(clave, new Set())
      oyentes.get(clave).add(oyente)
      return () => oyentes.get(clave).delete(oyente)
    },
    [clave],
  )
  const valor = useSyncExternalStore(suscribir, () => valores.get(clave))

  const cambiar = useCallback(
    (nuevo) => {
      const anterior = valores.get(clave)
      const siguiente = typeof nuevo === 'function' ? nuevo(anterior) : nuevo
      if (Object.is(siguiente, anterior)) return
      valores.set(clave, siguiente)
      if (guardar) {
        try {
          sessionStorage.setItem(PREFIJO + clave, JSON.stringify(siguiente))
        } catch {
          // Sin espacio o sin sessionStorage: se conserva igual mientras la pestaña esté abierta.
        }
      }
      avisar(clave)
    },
    [clave, guardar],
  )

  return [valor, cambiar]
}

// Al salir de la cuenta: quien entre después en esta pestaña no ve lo de la persona anterior.
export function olvidarTodo() {
  try {
    Object.keys(sessionStorage)
      .filter((clave) => clave.startsWith(PREFIJO))
      .forEach((clave) => sessionStorage.removeItem(clave))
  } catch {
    // Sin sessionStorage no hay nada guardado.
  }
  for (const clave of valores.keys()) {
    valores.set(clave, iniciales.get(clave))
    avisar(clave)
  }
}
