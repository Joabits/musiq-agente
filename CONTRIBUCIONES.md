# Contribuciones

Cada integrante completa su sección con lo que hizo. Lo escrito aquí debe coincidir
con sus commits y pull requests en el historial de Git.

| Rol | Integrante | Usuario de GitHub |
|---|---|---|
| Frontend 1 | Daniel | Joabits |
| Frontend 2 | _pendiente_ | _pendiente_ |
| Backend 1 | Fernando Angulo | luisfernandoAngulo28 |
| Backend 2 | _pendiente_ | _pendiente_ |

## Frontend 1

Rama `frontend1-daniel`.

- **Aplicación:** base de React + Vite (rutas, cliente de la API, sesión y tema claro y
  oscuro); búsqueda por texto y por voz con la Web Speech API; resultado con candidatas y
  frase que coincide; botón «¿Era esta?»; carga de fragmentos por archivo y descarga de
  los resultados; nombre y logo de la app; diseño para todos los tamaños de pantalla.
- **NLP:**
- **Machine learning:**
- **Pull requests:** [#7](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/7)
- **Uso de IA:** asistido por Claude (Anthropic); los commits llevan
  `Co-Authored-By: Claude`.

## Frontend 2

- **Aplicación:**
- **NLP:**
- **Machine learning:**
- **Pull requests:**

## Backend 1

Rama `backend1-fernando-angulo` · detalle técnico en
[docs/informe_backend1.md](docs/informe_backend1.md).

- **Aplicación:** PostgreSQL 16 con Docker Compose; tablas de usuarios y búsquedas
  (SQLAlchemy); registro y login con bcrypt y JWT de 8 horas (`/api/auth/registro`,
  `/api/auth/login`, `/api/auth/yo`); historial con filtros y paginación y respuesta
  «¿Era esta?» (`/api/historial`, `PUT /api/historial/{id}/respuesta`); métrica de
  acierto con usuarios reales.
- **NLP:** normalización (`src/nlp/normalizacion.py`: minúsculas, URLs, números,
  puntuación, emojis, letras alargadas; tildes y ñ justificadas) y tokenización
  (`src/nlp/tokenizacion.py`) con casos difíciles del dominio.
- **Machine learning:** KNN con TF-IDF y distancia coseno, ajuste con validación
  cruzada, top-5 y frase más parecida; líneas base (siempre la misma canción y
  búsqueda literal); comparación y análisis de errores.
- **Pull requests:** [#2](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/2),
  [#4](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/4)
- **Uso de IA:** asistido por Claude (Anthropic); los commits llevan
  `Co-Authored-By: Claude`.

## Backend 2

- **Aplicación:**
- **NLP:**
- **Machine learning:**
- **Pull requests:**
