import { useEffect, useRef, useState } from 'react'

import { IconoBuscar, IconoMicrofono, IconoParar } from './Iconos.jsx'

// Fijo en vez del idioma del navegador: Chrome en Latinoamérica reporta «es-419», que
// no todos los servicios de reconocimiento aceptan.
const IDIOMA = 'es-ES'

const MENSAJES_DE_ERROR = {
  'not-allowed': 'El navegador no dio permiso para usar el micrófono.',
  'service-not-allowed': 'El navegador no dio permiso para usar el micrófono.',
  'audio-capture': 'No se encontró ningún micrófono.',
  'no-speech': 'No se escuchó nada. Intenta de nuevo, más cerca del micrófono.',
  network: 'No se pudo transcribir: el reconocimiento de voz necesita internet.',
}

const ALTOS_DE_LA_ONDA = [18, 34, 50, 26, 42, 22, 46, 30, 16, 38, 24]

export default function Microfono({ buscando, errorBusqueda, alBuscar }) {
  const [escuchando, setEscuchando] = useState(false)
  const [transcripcion, setTranscripcion] = useState('')
  const [error, setError] = useState('')
  const reconocedor = useRef(null)

  const Reconocimiento = window.SpeechRecognition ?? window.webkitSpeechRecognition

  useEffect(() => () => reconocedor.current?.abort(), [])

  function empezar() {
    const nuevo = new Reconocimiento()
    nuevo.lang = IDIOMA
    nuevo.continuous = true
    nuevo.interimResults = true
    nuevo.onresult = (evento) => {
      const partes = Array.from(evento.results, (resultado) => resultado[0].transcript)
      setTranscripcion(partes.join('').trim())
    }
    nuevo.onerror = (evento) => {
      if (evento.error === 'aborted') return
      setError(MENSAJES_DE_ERROR[evento.error] ?? 'No se pudo transcribir la voz.')
    }
    nuevo.onend = () => setEscuchando(false)

    reconocedor.current = nuevo
    setTranscripcion('')
    setError('')
    setEscuchando(true)
    nuevo.start()
  }

  if (!Reconocimiento) {
    return (
      <p className="error">
        Este navegador no puede transcribir la voz. Usa Chrome o Edge, o escribe el fragmento.
      </p>
    )
  }

  return (
    <>
      <div className="microfono">
        {escuchando ? (
          <>
            <button
              type="button"
              className="boton-microfono boton-microfono-activo"
              onClick={() => reconocedor.current.stop()}
              aria-label="Dejar de escuchar"
            >
              <IconoParar />
            </button>
            <div className="onda" aria-hidden="true">
              {ALTOS_DE_LA_ONDA.map((alto, i) => (
                <span key={i} style={{ '--alto': `${alto / 16}rem` }} />
              ))}
            </div>
            <p role="status" className="microfono-estado">
              Escuchando… toca de nuevo para terminar
            </p>
          </>
        ) : (
          <>
            <button
              type="button"
              className="boton-microfono"
              onClick={empezar}
              aria-label="Empezar a escuchar"
            >
              <IconoMicrofono tamano={48} />
            </button>
            <p className="microfono-estado">Toca el micrófono y canta o dicta un pedazo</p>
          </>
        )}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <p className="nota">
          Funciona en Chrome y Edge, con internet. Usa tu voz: con la canción sonando de fondo, la
          transcripción sale mal.
        </p>
      </div>

      {transcripcion && (
        <div className="pila">
          <div className="pila-chica">
            <label htmlFor="transcripcion" className="etiqueta">
              Lo que entendimos (puedes corregirlo)
            </label>
            <textarea
              id="transcripcion"
              className="campo"
              rows="3"
              value={transcripcion}
              onChange={(evento) => setTranscripcion(evento.target.value)}
              readOnly={escuchando}
            />
            {errorBusqueda && (
              <p role="alert" className="error">
                {errorBusqueda}
              </p>
            )}
          </div>
          {!escuchando && (
            <div className="hilera">
              <button
                type="button"
                className="boton-principal"
                onClick={() => alBuscar(transcripcion)}
                disabled={buscando}
              >
                <IconoBuscar tamano={20} grosor={2.4} />
                {buscando ? 'Buscando…' : 'Buscar canción'}
              </button>
              <button type="button" className="boton" onClick={empezar}>
                Volver a grabar
              </button>
            </div>
          )}
        </div>
      )}
    </>
  )
}
