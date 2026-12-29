# Cómo garantizar alertas exactamente cada hora (sin depender del `schedule` de GitHub)

GitHub Actions trata los eventos `schedule` (`cron`) como **best-effort**: en horas pico puede retrasarlos 30+ minutos u omitirlos. Por eso:

1. Ya agregamos **doble disparo redundante** (`:05` y `:35` UTC) en [`.github/workflows/paper_trading.yml`](.github/workflows/paper_trading.yml) con **antiduplicados por hora** (`--dedup-hourly`), así que si GitHub omite el `:05`, entra el `:35` sin enviarte mensajes repetidos.
2. Si quieres **puntualidad exacta al minuto `:00` cada hora**, usa un cron externo gratuito (por ejemplo **[cron-job.org](https://cron-job.org)**) que dispare el `workflow_dispatch` de GitHub:

### Configuración rápida en cron-job.org (gratis)
1. Crea un **Fine-grained Personal Access Token** en GitHub (**Settings → Developer settings → Personal access tokens → Fine-grained tokens**):
   - Repository access: **Only select repositories → `lombanafernando807-source/24horas`**
   - Permissions: **Actions → Read and write**
2. En **cron-job.org**, crea un job **cada hora** (`Every hour at minute 0`):
   - **URL:** `https://api.github.com/repos/lombanafernando807-source/24horas/actions/workflows/paper_trading.yml/dispatches`
   - **Method:** `POST`
   - **Headers:**
     - `Accept: application/vnd.github+json`
     - `Authorization: Bearer TU_TOKEN_DE_GITHUB`
     - `Content-Type: application/json`
     - `User-Agent: 24horas-cron`
   - **Body (JSON):** `{"ref":"main"}`
3. Guarda y activa el job. GitHub ejecuta `workflow_dispatch` en **segundos** (sin los retrasos del `schedule`).
