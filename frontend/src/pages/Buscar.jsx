import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { predecir } from '../api/cliente.js'
import { estadoDeBusqueda } from '../busqueda.js'
import { IconoBuscar, IconoMicrofono, IconoSubir, IconoTexto } from '../components/Iconos.jsx'
import Microfono from '../components/Microfono.jsx'
import UltimasBusquedas from '../components/UltimasBusquedas.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'

function etiquetaDePalabras(texto) {
  const limpio = texto.trim()
  if (!limpio) return '0 palabras'
  const palabras = limpio.split(/\s+/).length
  return palabras === 1 ? '1 palabra' : `${palabras} palabras`
}

export default function Buscar() {
  const [modo, setModo] = useState('texto')
  const [texto, setTexto] = useState('')
  const [buscando, setBuscando] = useState(false)
  const [error, setError] = useState('')
  const { usuario } = useSesion()
  const navigate = useNavigate()

  // Las reglas del texto (vacío, 3 palabras, 1000 caracteres) las valida la API.
  async function buscar(fragmento, origen) {
    setBuscando(true)
    setError('')
    try {
      const resultado = await predecir(fragmento, origen)
      navigate('/resultado', {
        state: estadoDeBusqueda(fragmento.trim(), origen, resultado, usuario),
      })
    } catch (e) {
      setError(e.message)
      setBuscando(false)
    }
  }

  function cambiarModo(nuevo) {
    setModo(nuevo)
    setError('')
  }

  function alEnviar(evento) {
    evento.preventDefault()
    if (!buscando) buscar(texto, 'texto')
  }

  function alPresionarTecla(evento) {
    // Enter busca; Mayús + Enter baja de línea.
    if (evento.key === 'Enter' && !evento.shiftKey) alEnviar(evento)
  }

  return (
    <div className="columna-media pila-grande">
      <header className="pila-chica">
        <span className="ceja">Canciones en español</span>
        <h1 className="titulo titulo-portada">¿Qué canción es?</h1>
        <p className="entrada">
          Escribe o canta un pedazo de la letra y te decimos cómo se llama y quién la canta.
        </p>
      </header>

      <section className="tarjeta pila" aria-label="Buscar una canción">
        <div role="group" aria-label="Forma de buscar" className="segmentos">
          <button
            type="button"
            className="segmento"
            aria-pressed={modo === 'texto'}
            onClick={() => cambiarModo('texto')}
          >
            <IconoTexto />
            Escribir
          </button>
          <button
            type="button"
            className="segmento"
            aria-pressed={modo === 'voz'}
            onClick={() => cambiarModo('voz')}
          >
            <IconoMicrofono />
            Cantar o dictar
          </button>
        </div>

        {modo === 'texto' ? (
          <form className="pila" onSubmit={alEnviar}>
            <div className="pila-chica">
              <label htmlFor="fragmento" className="etiqueta">
                Fragmento de la letra
              </label>
              <textarea
                id="fragmento"
                className="campo"
                rows="4"
                placeholder="Por ejemplo: guardé tu risa en una caja azul"
                value={texto}
                onChange={(evento) => setTexto(evento.target.value)}
                onKeyDown={alPresionarTecla}
              />
              <div className="ayuda-campo">
                <span>Mínimo 3 palabras, máximo 1.000 caracteres</span>
                <span>{etiquetaDePalabras(texto)}</span>
              </div>
              {error && (
                <p role="alert" className="error">
                  {error}
                </p>
              )}
            </div>
            <div className="hilera">
              <button type="submit" className="boton-principal" disabled={buscando}>
                <IconoBuscar tamano={20} grosor={2.4} />
                {buscando ? 'Buscando…' : 'Buscar canción'}
              </button>
              <span className="nota">
                {usuario ? 'Se guardará en tu historial.' : 'No necesitas cuenta para buscar.'}
              </span>
            </div>
          </form>
        ) : (
          <Microfono
            buscando={buscando}
            errorBusqueda={error}
            alBuscar={(transcripcion) => buscar(transcripcion, 'voz')}
          />
        )}
      </section>

      <div className="dos-columnas">
        <UltimasBusquedas />
        <Link to="/archivo" className="tarjeta tarjeta-chica tarjeta-enlace">
          <span className="icono-en-caja">
            <IconoSubir tamano={22} />
          </span>
          <span className="subtitulo subtitulo-chico">¿Tienes varios fragmentos?</span>
          <span className="suave">Sube un .csv o .txt y búscalos todos a la vez.</span>
          <strong>Subir archivo →</strong>
        </Link>
      </div>
    </div>
  )
}
