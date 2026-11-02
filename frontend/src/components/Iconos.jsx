// Íconos en línea: heredan el color del texto y no necesitan otra librería.

function Icono({ tamano = 18, grosor = 2, children }) {
  return (
    <svg
      width={tamano}
      height={tamano}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={grosor}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  )
}

export function Logo() {
  return (
    <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
      <rect x="1" y="1" width="28" height="28" rx="8" fill="#0088FF" />
      <path
        d="M9 17v-4M13 21V9M17 19v-8M21 16v-2"
        stroke="#FFFFFF"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
    </svg>
  )
}

export const IconoMicrofono = (props) => (
  <Icono {...props}>
    <rect x="9" y="3" width="6" height="11" rx="3" />
    <path d="M5 11a7 7 0 0 0 14 0" />
    <path d="M12 18v3" />
  </Icono>
)

export const IconoTexto = (props) => (
  <Icono {...props}>
    <path d="M4 6h16M4 12h10M4 18h13" />
  </Icono>
)

export const IconoBuscar = (props) => (
  <Icono {...props}>
    <circle cx="11" cy="11" r="7" />
    <path d="M20 20l-4-4" />
  </Icono>
)

export const IconoSubir = (props) => (
  <Icono {...props}>
    <path d="M12 16V4M7 9l5-5 5 5" />
    <path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
  </Icono>
)

export const IconoBajar = (props) => (
  <Icono {...props}>
    <path d="M12 4v12M7 11l5 5 5-5" />
    <path d="M4 20h16" />
  </Icono>
)

export const IconoArchivo = (props) => (
  <Icono {...props}>
    <path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z" />
    <path d="M14 3v5h5" />
  </Icono>
)

export const IconoCheck = (props) => (
  <Icono grosor={2.6} {...props}>
    <path d="M5 12l5 5 9-10" />
  </Icono>
)

export const IconoEquis = (props) => (
  <Icono grosor={2.6} {...props}>
    <path d="M6 6l12 12M18 6L6 18" />
  </Icono>
)

export const IconoAtras = (props) => (
  <Icono grosor={2.2} {...props}>
    <path d="M15 6l-6 6 6 6" />
  </Icono>
)

export const IconoAlerta = (props) => (
  <Icono {...props}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v6M12 16.5v.5" />
  </Icono>
)

export const IconoNota = (props) => (
  <Icono grosor={1.6} {...props}>
    <path d="M9 18V5l11-2v13" />
    <circle cx="6" cy="18" r="3" />
    <circle cx="17" cy="16" r="3" />
  </Icono>
)

export const IconoSol = (props) => (
  <Icono {...props}>
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
  </Icono>
)

export const IconoLuna = (props) => (
  <Icono {...props}>
    <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />
  </Icono>
)

export function IconoParar({ tamano = 40 }) {
  return (
    <svg width={tamano} height={tamano} viewBox="0 0 24 24" aria-hidden="true">
      <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />
    </svg>
  )
}
