import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

import { predecir } from '../api/cliente.js'
import { estadoDeBusqueda, porcentaje } from '../busqueda.js'
import { IconoAtras, IconoBuscar } from '../components/Iconos.jsx'
import { useSesion } from '../sesion/SesionContext.jsx'

const EXPLICACION_PASOS = [
  {
    clave: 'original',
    numero: '1',
    titulo: 'Texto original',
    responsable: 'Entrada del usuario',
    detalle: 'El fragmento tal como se escribió o se transcribió desde el micrófono.',
    tipo: 'texto',
  },
  {
    clave: 'limpio',
    numero: '2',
    titulo: 'Limpieza de marcas de Genius',
    responsable: 'src/nlp/limpieza.py (Frontend 2)',
    detalle:
      'Elimina etiquetas de estructura como [Coro] o [Verso 1], marcas de repetición como (x2) o (bis) y encabezados o cierres de Genius.',
    tipo: 'texto',
  },
  {
    clave: 'normalizado',
    numero: '3',
    titulo: 'Normalización',
    responsable: 'src/nlp/normalizacion.py (Backend 1)',
    detalle:
      'Pasa a minúsculas, quita URLs, números, signos de puntuación y emojis, y colapsa letras alargadas (nocheee → noche) conservando tildes y la ñ.',
    tipo: 'texto',
  },
  {
    clave: 'tokens',
    numero: '4',
    titulo: 'Tokenización por palabras',
    responsable: 'src/nlp/tokenizacion.py (Backend 1)',
    detalle: 'Separa el texto normalizado en palabras válidas del español.',
    tipo: 'lista',
  },
  {
    clave: 'sin_stopwords',
    numero: '5',
    titulo: 'Filtrado de muletillas y stop words',
    responsable: 'src/nlp/filtrado.py (Backend 2)',
    detalle:
      'Quita interjecciones y muletillas musicales (yeah, oh, eh, mmm…) que se repiten en muchas canciones sin identificar ninguna.',
    tipo: 'lista',
  },
  {
    clave: 'raices',
    numero: '6',
    titulo: 'Reducción a raíces (lematización / stemming)',
    responsable: 'src/nlp/filtrado.py (Backend 2)',
    detalle:
      'Lleva cada palabra a su lema con spaCy (cantando → cantar) o su raíz con Snowball, para que distintas conjugaciones coincidan.',
    tipo: 'lista',
  },
  {
    clave: 'final',
    numero: '7',
    titulo: 'Texto final para el vectorizador TF-IDF',
    responsable: 'src/nlp/preprocessing.py → src/nlp/vectorizador.py',
    detalle:
      'Une las raíces y quita las tildes al final para que el vectorizador TF-IDF arme los n-gramas y el modelo calcule la canción más probable.',
    tipo: 'codigo',
  },
]

export default function Analizar() {
  const { state: busquedaInicial } = useLocation()
  const { usuario } = useSesion()

  const [busqueda, setBusqueda] = useState(busquedaInicial)
  const [textoPrueba, setTextoPrueba] = useState(
    busquedaInicial?.texto ?? '[Coro] Guardé tu risa en una caja azul (x2), yeah!',
  )
  const [analizando, setAnalizando] = useState(false)
  const [error, setError] = useState('')

  const pasos = busqueda?.resultado?.pasos
  const quitadas = pasos
    ? pasos.tokens.filter((t) => !pasos.sin_stopwords.includes(t))
    : []

  async function analizarFragmento(evento) {
    evento.preventDefault()
    if (analizando) return
    setAnalizando(true)
    setError('')
    try {
      const resultado = await predecir(textoPrueba, 'texto')
      setBusqueda(estadoDeBusqueda(textoPrueba.trim(), 'texto', resultado, usuario))
    } catch (e) {
      setError(e.message)
    } finally {
      setAnalizando(false)
    }
  }

  return (
    <div className="pila-grande">
      <div className="hilera-separada">
        {busqueda ? (
          <Link to="/resultado" state={busqueda} className="enlace">
            <IconoAtras />
            Volver al resultado
          </Link>
        ) : (
          <Link to="/" className="enlace">
            <IconoAtras />
            Volver a buscar
          </Link>
        )}
      </div>

      <header className="pila-chica">
        <span className="ceja">Pipeline de NLP paso a paso</span>
        <h1 className="titulo">Cómo se analizó tu fragmento</h1>
        <p className="entrada">
          El entrenamiento y la API aplican exactamente las mismas funciones de{' '}
          <code>TextPreprocessor</code> antes de transformar la letra en vectores TF-IDF.
        </p>
      </header>

      <section className="tarjeta pila" aria-label="Probar otro fragmento">
        <form className="pila" onSubmit={analizarFragmento}>
          <div className="pila-chica">
            <label htmlFor="texto-analizar" className="etiqueta">
              Prueba con etiquetas como [Coro], repeticiones (x2), letras alargadas o muletillas
            </label>
            <textarea
              id="texto-analizar"
              className="campo"
              rows="2"
              value={textoPrueba}
              onChange={(e) => setTextoPrueba(e.target.value)}
            />
          </div>
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          <div className="hilera">
            <button type="submit" className="boton-principal" disabled={analizando}>
              <IconoBuscar tamano={18} />
              {analizando ? 'Analizando…' : 'Analizar paso a paso'}
            </button>
            {busqueda?.resultado && (
              <span className="nota">
                Predicción: <b>{busqueda.resultado.titulo}</b> · {busqueda.resultado.artista} (
                {porcentaje(busqueda.resultado.probabilidad)})
              </span>
            )}
          </div>
        </form>
      </section>

      {pasos && (
        <div className="pila">
          {EXPLICACION_PASOS.map((etapa) => {
            const valor = pasos[etapa.clave]
            return (
              <section key={etapa.clave} className="tarjeta tarjeta-chica pila-chica">
                <div className="hilera-separada">
                  <span className="hilera">
                    <span className="paso-numero">{etapa.numero}</span>
                    <h2 className="subtitulo subtitulo-chico">{etapa.titulo}</h2>
                  </span>
                  <span className="nombre-archivo suave">{etapa.responsable}</span>
                </div>
                <p className="nota">{etapa.detalle}</p>

                {etapa.tipo === 'texto' && (
                  <div className="frase">
                    <p>{valor || <span className="suave">(vacío)</span>}</p>
                  </div>
                )}

                {etapa.tipo === 'codigo' && (
                  <div className="frase">
                    <p className="nombre-archivo">{valor || '(vacío)'}</p>
                  </div>
                )}

                {etapa.tipo === 'lista' && (
                  <div className="hilera">
                    {Array.isArray(valor) && valor.length > 0 ? (
                      valor.map((token, idx) => (
                        <span key={`${token}-${idx}`} className="token-chip">
                          {token}
                        </span>
                      ))
                    ) : (
                      <span className="suave">(sin tokens)</span>
                    )}
                    {etapa.clave === 'sin_stopwords' && quitadas.length > 0 && (
                      <span className="nota">
                        Filtradas: <b>{quitadas.join(', ')}</b>
                      </span>
                    )}
                  </div>
                )}
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
