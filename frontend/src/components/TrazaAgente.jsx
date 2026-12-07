// «Cómo lo decidió»: la ruta del enrutador y cada paso de la cadena, tal como queda en el
// registro del agente. Es lo que se muestra en la defensa.

const NOMBRES = {
  enrutador: 'Enrutador',
  eslabon_1_extraer: 'Eslabón 1 · extraer el verso',
  eslabon_2_decidir: 'Eslabón 2 · decidir',
  identificar_cancion: 'identificar_cancion → /api/predict',
  buscar_catalogo: 'buscar_catalogo → /api/catalogo',
  enlaces_para_escuchar: 'enlaces_para_escuchar',
  verso_literal: 'El verso está en el mensaje',
  minimo_palabras: 'Al menos 3 palabras',
  hay_letra: 'Hay letra en el mensaje',
  candidata_valida: 'La canción es una candidata',
  politica: 'Política de enlaces',
}

const ETIQUETAS = {
  llm: 'Modelo',
  herramienta: 'Herramienta',
  verificacion: 'Código',
}

function resumen(paso) {
  if (paso.tipo === 'llm') {
    const { modelo, tokens_entrada: entrada, tokens_salida: salida, ms, extra } = paso.uso
    const respaldo = extra?.respaldo_de ? ` (respaldo: ${extra.respaldo_de} dio ${extra.motivo})` : ''
    return `${modelo}${respaldo} · ${entrada} + ${salida} tokens · ${ms} ms`
  }
  if (paso.tipo === 'verificacion') return paso.detalle
  if (paso.error) return paso.error
  const r = paso.resultado
  if (paso.nombre === 'identificar_cancion') {
    const confianza = r.confianza_baja ? 'confianza baja' : 'confianza alta'
    return `«${r.titulo}» · ${r.artista} · ${Math.round(r.probabilidad * 100)} % · ${confianza}`
  }
  if (paso.nombre === 'buscar_catalogo') return `${r.total} de ${r.total_catalogo} canciones`
  return 'YouTube y Spotify'
}

function detalle(paso) {
  if (paso.tipo === 'llm') return paso.salida
  if (paso.tipo === 'herramienta') return { argumentos: paso.argumentos }
  return null
}

export default function TrazaAgente({ traza }) {
  if (!traza?.pasos) return null
  const { ruta, pasos, errores, llamadas_llm: llm, llamadas_herramientas: herramientas } = traza

  return (
    <details className="traza">
      <summary>
        Cómo lo decidió
        {ruta && (
          <span className="pill pill-neutra">
            ruta: {ruta.flujo} · {Math.round(ruta.confianza * 100)} %
          </span>
        )}
        <span className="suave">
          {llm} {llm === 1 ? 'llamada' : 'llamadas'} al modelo · {herramientas}{' '}
          {herramientas === 1 ? 'herramienta' : 'herramientas'} · {traza.duracion_ms} ms
        </span>
      </summary>
      <ol className="pasos-traza">
        {pasos.map((paso, i) => {
          const fallo = paso.error || paso.ok === false
          const extra = detalle(paso)
          return (
            <li key={i} className={fallo ? 'paso-traza paso-traza-fallo' : 'paso-traza'}>
              <span className={`pill ${fallo ? 'pill-aviso' : 'pill-ok'}`}>
                {ETIQUETAS[paso.tipo]}
              </span>
              <div className="pila-chica">
                <b>{NOMBRES[paso.nombre] ?? paso.nombre}</b>
                <span className="suave">{resumen(paso)}</span>
                {extra && <code className="json-traza">{JSON.stringify(extra)}</code>}
              </div>
            </li>
          )
        })}
      </ol>
      {errores.length > 0 && (
        <p className="error">
          {errores.map((e) => `${e.donde}: ${e.mensaje}`).join(' · ')}
        </p>
      )}
      <p className="nota">Registro: agente/registros/agente.jsonl · id {traza.id}</p>
    </details>
  )
}
