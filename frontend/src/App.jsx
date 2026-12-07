import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { SECCION_BUSCAR } from './busqueda.js'
import Encabezado from './components/Encabezado.jsx'
import { useMemoria } from './memoria.js'
import Analizar from './pages/Analizar.jsx'
import Archivo from './pages/Archivo.jsx'
import Asistente from './pages/Asistente.jsx'
import Buscar from './pages/Buscar.jsx'
import Historial from './pages/Historial.jsx'
import Ingreso from './pages/Ingreso.jsx'
import Metricas from './pages/Metricas.jsx'
import Resultado from './pages/Resultado.jsx'

export default function App() {
  const location = useLocation()
  const { pathname } = location
  const [, setUltimaBusqueda] = useMemoria('buscar-ultima', { ruta: '/', estado: null })

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  // Dónde quedó la sección Buscar (el campo, el resultado o el análisis), para volver ahí
  // desde el menú. También se actualiza cuando la persona responde «¿Era esta?».
  useEffect(() => {
    if (!SECCION_BUSCAR.includes(location.pathname)) return
    const ruta = location.state ? location.pathname : '/'
    setUltimaBusqueda({ ruta, estado: location.state ?? null })
  }, [location, setUltimaBusqueda])

  return (
    <>
      <Encabezado />
      <main className="contenido">
        <Routes>
          <Route path="/" element={<Buscar />} />
          <Route path="/resultado" element={<Resultado />} />
          <Route path="/analizar" element={<Analizar />} />
          <Route path="/asistente" element={<Asistente />} />
          <Route path="/archivo" element={<Archivo />} />
          <Route path="/historial" element={<Historial />} />
          <Route path="/metricas" element={<Metricas />} />
          <Route path="/ingreso" element={<Ingreso />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  )
}
