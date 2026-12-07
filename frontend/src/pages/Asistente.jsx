import { useEffect, useRef, useState } from 'react'

import { conversar } from '../api/agente.js'
import { anchoDeBarra, porcentaje } from '../busqueda.js'
import { IconoMicrofono, IconoNota } from '../components/Iconos.jsx'
import Microfono from '../components/Microfono.jsx'
import TrazaAgente from '../components/TrazaAgente.jsx'
import { useMemoria } from '../memoria.js'

// Atajos para la demostración: ninguno trae letra, la letra la escribe la persona.
const SUGERENCIAS = [
  '¿Tienen canciones de Shakira?',
  'Ayúdame a encontrar una canción que no me acuerdo',
  '¿Me pasas una receta de salteñas?',
]

const SALUDO = {
  de: 'agente',
  texto:
    'Hola. Cuéntame lo que recuerdes de la canción, como lo dirías a un amigo: un pedazo de la letra y, si lo sabes, el artista. Te digo cuál es y te dejo enlaces para escucharla.',
}

function Cancion({ cancion, enlaces }) {
  return (
    <div className="cancion-agente">
      <span className="caratula caratula-chica" aria-hidden="true">
        <IconoNota tamano={30} />
      </span>
      <div className="pila-chica">
        <b className="subtitulo subtitulo-chico">{cancion.titulo}</b>
        <span className="suave">{cancion.artista}</span>
        <div className="probabilidad">
          <span className="barra barra-chica">
            <span style={{ width: anchoDeBarra(cancion.probabilidad) }} />
          </span>
          <span className="nota">{porcentaje(cancion.probabilidad)} según el modelo Naive Bayes</span>
        </div>
        {enlaces && (
          <div className="hilera enlaces-escuchar">
            <a className="boton boton-chico" href={enlaces.youtube} target="_blank" rel="noopener noreferrer">
              Escuchar en YouTube ↗
            </a>
            <a className="boton boton-chico" href={enlaces.spotify} target="_blank" rel="noopener noreferrer">
              Buscar en Spotify ↗
            </a>
          </div>
        )}
      </div>
    </div>
  )
}

function Candidatas({ candidatas }) {
  return (
    <div className="pila-chica">
      <span className="ceja ceja-suave">Las más parecidas, sin seguridad</span>
      <ol className="candidatas">
        {candidatas.map((c, i) => (
          <li key={`${c.titulo} ${c.artista}`} className="candidata">
            <span className="candidata-numero">{i + 1}</span>
            <span>
              <b>{c.titulo}</b> · {c.artista}
            </span>
            <span className="barra barra-chica">
              <span style={{ width: anchoDeBarra(c.probabilidad) }} />
            </span>
            <span className="candidata-valor">{porcentaje(c.probabilidad)}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}

function Catalogo({ catalogo }) {
  if (!catalogo.total) return null
  return (
    <ul className="lista-agente">
      {catalogo.canciones.map((c) => (
        <li key={`${c.titulo} ${c.artista}`}>
          <b>{c.titulo}</b> · <span className="suave">{c.artista}</span>
        </li>
      ))}
      {catalogo.total > catalogo.canciones.length && (
        <li className="suave">y {catalogo.total - catalogo.canciones.length} más</li>
      )}
    </ul>
  )
}

function Mensaje({ mensaje }) {
  if (mensaje.de === 'persona') {
    return <li className="burbuja burbuja-persona">{mensaje.texto}</li>
  }
  const datos = mensaje.datos
  const clase = datos?.tipo === 'error' ? 'burbuja burbuja-agente burbuja-error' : 'burbuja burbuja-agente'
  return (
    <li className={clase}>
      <p className="parrafo">{mensaje.texto}</p>
      {datos?.cancion && <Cancion cancion={datos.cancion} enlaces={datos.enlaces} />}
      {datos?.tipo === 'pedir_informacion' && datos.candidatas && (
        <Candidatas candidatas={datos.candidatas} />
      )}
      {datos?.catalogo && <Catalogo catalogo={datos.catalogo} />}
      {datos?.traza && <TrazaAgente traza={datos.traza} />}
    </li>
  )
}

export default function Asistente() {
  // En memoria: al ir a otra pantalla y volver, la conversación sigue donde quedó, y una
  // respuesta que llega mientras tanto no se pierde.
  const [mensajes, setMensajes] = useMemoria('asistente-mensajes', [SALUDO])
  const [texto, setTexto] = useMemoria('asistente-texto', '')
  const [pendiente, setPendiente] = useMemoria('asistente-pendiente', null)
  const [enviando, setEnviando] = useMemoria('asistente-enviando', false, { guardar: false })
  const [error, setError] = useMemoria('asistente-error', '', { guardar: false })
  const [dictar, setDictar] = useState(false)
  const [escuchando, setEscuchando] = useState(false)
  const chat = useRef(null)

  // Baja la conversación al último mensaje sin mover el resto de la página.
  useEffect(() => {
    const lista = chat.current
    if (lista) lista.scrollTop = lista.scrollHeight
  }, [mensajes, enviando])

  async function enviar(contenido) {
    const limpio = contenido.trim()
    if (!limpio || enviando) return
    setMensajes((anteriores) => [...anteriores, { de: 'persona', texto: limpio }])
    setTexto('')
    setError('')
    setEnviando(true)
    try {
      const datos = await conversar(limpio, pendiente)
      setPendiente(datos.pendiente)
      setMensajes((anteriores) => [...anteriores, { de: 'agente', texto: datos.respuesta, datos }])
    } catch (e) {
      setError(e.message)
    } finally {
      setEnviando(false)
    }
  }

  function alEnviar(evento) {
    evento.preventDefault()
    if (!escuchando) enviar(texto)
  }

  function empezarDeNuevo() {
    setMensajes([SALUDO])
    setPendiente(null)
    setError('')
  }

  function alPresionarTecla(evento) {
    if (evento.key === 'Enter' && !evento.shiftKey) alEnviar(evento)
  }

  return (
    <div className="columna-media pila-grande">
      <header className="pila-chica">
        <span className="ceja">Agente · Router y especialistas + Prompt chaining</span>
        <h1 className="titulo">Asistente</h1>
        <p className="entrada">
          Escribe como hablas. El asistente separa la letra de lo demás, se la pasa al modelo del
          buscador y decide si ya sabe cuál es o si te pide otra línea.
        </p>
      </header>

      <section className="tarjeta pila" aria-label="Conversación con el asistente">
        <ol ref={chat} className="chat" aria-live="polite">
          {mensajes.map((mensaje, i) => (
            <Mensaje key={i} mensaje={mensaje} />
          ))}
          {enviando && <li className="burbuja burbuja-agente suave">Pensando…</li>}
        </ol>

        {pendiente && (
          <div className="hilera recordando">
            <span className="pill pill-neutra">Recuerdo lo que escribiste: «{pendiente}»</span>
            <button type="button" className="enlace" onClick={() => setPendiente(null)}>
              Olvidar
            </button>
          </div>
        )}

        {dictar && (
          <Microfono
            texto={texto}
            escuchando={escuchando}
            alCambiarEscucha={setEscuchando}
            alTranscribir={setTexto}
          />
        )}

        <form className="pila-chica" onSubmit={alEnviar}>
          <label htmlFor="mensaje-agente" className="oculto">
            Mensaje para el asistente
          </label>
          <textarea
            id="mensaje-agente"
            className="campo"
            rows="2"
            maxLength={1000}
            placeholder="Por ejemplo: hay una canción que dice … y creo que era de …"
            value={texto}
            onChange={(evento) => setTexto(evento.target.value)}
            onKeyDown={alPresionarTecla}
            readOnly={escuchando}
          />
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          <div className="hilera">
            <button type="submit" className="boton-principal" disabled={enviando || escuchando || !texto.trim()}>
              {enviando ? 'Enviando…' : 'Enviar'}
            </button>
            <button
              type="button"
              className="boton"
              aria-pressed={dictar}
              onClick={() => setDictar((antes) => !antes)}
              disabled={escuchando}
            >
              <IconoMicrofono tamano={20} />
              {dictar ? 'Ocultar micrófono' : 'Dictar'}
            </button>
            {mensajes.length > 1 && (
              <button
                type="button"
                className="boton"
                onClick={empezarDeNuevo}
                disabled={enviando || escuchando}
              >
                Nueva conversación
              </button>
            )}
          </div>
        </form>

        <div className="hilera">
          {SUGERENCIAS.map((sugerencia) => (
            <button
              key={sugerencia}
              type="button"
              className="chip"
              onClick={() => enviar(sugerencia)}
              disabled={enviando}
            >
              {sugerencia}
            </button>
          ))}
        </div>
      </section>
    </div>
  )
}
