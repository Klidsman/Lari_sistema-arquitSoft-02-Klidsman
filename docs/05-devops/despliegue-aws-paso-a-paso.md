# Receta paso a paso para desplegar Lari en AWS (con pruebas de carga k6)

Guía práctica tipo "receta de cocina" para desplegar este proyecto en **AWS** usando tu crédito de **$100 USD**, dejarlo funcionando con HTTPS y probarlo con **k6** sin gastar de más.

---

## Ingredientes (qué necesitas antes de empezar)

- [ ] Una cuenta de **AWS** con tus $100 USD de crédito.
- [ ] Tu computadora con **Git** y **PowerShell** (o terminal).
- [ ] *(Opcional)* Un dominio propio. Si no tienes uno, usaremos **`nip.io`** (gratis, sin registro) para que Caddy genere HTTPS automático.
- [ ] *(Opcional)* Tu script de **k6** listo en tu PC (o en una segunda instancia pequeña).

---

## Paso 1: Crear alerta de presupuesto (para cuidar tus $100)

1. Entra a la consola de AWS y busca **Billing and Cost Management** → **Budgets**.
2. Haz clic en **Create budget** → **Use a template (simplified)** → **Zero spend budget** o **Monthly cost budget**.
3. Pon un monto de alerta, por ejemplo **`20` USD**, y escribe tu correo.
4. Confirma. Así AWS te avisará si algo se queda encendido por error.

---

## Paso 2: Crear el servidor (EC2) en AWS

1. En la consola de AWS, busca **EC2** → **Instances** → **Launch instances**.
2. Configura estos campos exactamente así:
   - **Name**: `lari-app`
   - **Application and OS Images (AMI)**: elige **Ubuntu** → **Ubuntu Server 24.04 LTS (HVM)**.
   - **Instance type**: elige **`t3.medium`** (2 vCPU, 4 GB RAM). *Es ideal para aguantar Django + PostgreSQL + Redis + Celery durante pruebas de carga.*
   - **Key pair (login)**: haz clic en **Create new key pair**:
     - Nombre: `lari-key`
     - Tipo: `ED25519`
     - Formato: `.pem`
     - Descarga el archivo `lari-key.pem` y guárdalo en un lugar seguro (ej. `C:\Users\TU_USUARIO\.ssh\lari-key.pem`).
   - **Network settings** (Firewall / Security Group): marca las 3 casillas:
     - [x] **Allow SSH traffic from** → cambia `Anywhere` por **My IP** (más seguro).
     - [x] **Allow HTTPS traffic from the internet**
     - [x] **Allow HTTP traffic from the internet**
   - **Configure storage**: pon **`30` GiB** tipo **`gp3`**.
3. Haz clic en **Launch instance**.
4. Entra a **Instances**, selecciona `lari-app` y copia su **Public IPv4 address** (ej. `54.123.45.67`).

3.138.119.16

---

## Paso 3: Conectarte a la EC2 por SSH

Abre PowerShell en tu computadora y ejecuta (cambia la ruta de tu `.pem` y la IP):

```powershell
ssh -i "$env:USERPROFILE\.ssh\lari-key.pem" ubuntu@TU_IP_PUBLICA
```

La primera vez te preguntará `Are you sure you want to continue connecting?`. Escribe **`yes`** y presiona Enter.

> Si ves `ubuntu@ip-...:~$`, ¡ya estás dentro del servidor!
ssh -i "C:\Users\junio\Desktop\lari llaves\lari-key.pem" ubuntu@3.138.119.16
---

## Paso 4: Instalar Docker y Docker Compose en la EC2

Copia y pega este bloque completo en la terminal de la EC2:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y ca-certificates curl git

# Instalar Docker oficial
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```

**Importante:** cierra la sesión y vuelve a entrar para que el permiso de `docker` surta efecto:

```bash
exit
```

Vuelve a conectarte:

```powershell
ssh -i "$env:USERPROFILE\.ssh\lari-key.pem" ubuntu@TU_IP_PUBLICA
```

Verifica que Docker funciona:

```bash
docker --version
docker compose version
```

---

## Paso 5: Descargar el proyecto en la EC2

```bash
git clone URL_DE_TU_REPOSITORIO lari
cd lari
```
https://github.com/Klidsman/Lari_sistema-arquitSoft-02-Klidsman.git
*(Si tu repositorio es privado, puedes usar un Personal Access Token de GitHub al clonar o subir tu clave SSH).*

---

## Paso 6: Crear el archivo `.env` de producción

1. Genera una `SECRET_KEY` segura ejecutando:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

2. Copia el resultado y crea el archivo `.env`:

```bash
nano .env
```

3. Pega la siguiente plantilla (reemplaza `TU_IP_PUBLICA`, `TU_SECRET_KEY` y las contraseñas):

```env
# --- Django ---
DJANGO_SETTINGS_MODULE=config.settings.prod
SECRET_KEY=PEGA_AQUI_TU_SECRET_KEY
DEBUG=False

# Usamos nip.io para tener dominio automático con HTTPS sin comprar dominio
LARI_DOMINIO=TU_IP_PUBLICA.nip.io
ALLOWED_HOSTS=TU_IP_PUBLICA.nip.io,TU_IP_PUBLICA,localhost
CSRF_TRUSTED_ORIGINS=https://TU_IP_PUBLICA.nip.io
BASE_URL=https://TU_IP_PUBLICA.nip.io

# --- Base de datos PostgreSQL ---
POSTGRES_DB=lari
POSTGRES_USER=lari_user
POSTGRES_PASSWORD=PonUnaContrasenaSegura123!
DATABASE_URL=postgres://lari_user:PonUnaContrasenaSegura123!@db:5432/lari

# --- Redis y Celery ---
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0
REDIS_NOTIFICACIONES_URL=redis://redis:6379/0

# --- Correo ---
# Para pruebas de carga con k6 usa console para no gastar cuota de Resend:
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=no-reply@lari.local

# Si luego quieres correo real con Resend, cambia por:
# EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
# EMAIL_HOST=smtp.resend.com
# EMAIL_PORT=587
# EMAIL_HOST_USER=resend
# EMAIL_HOST_PASSWORD=re_TU_API_KEY_DE_RESEND
# EMAIL_USE_TLS=True
```

4. Guarda y sal de `nano`: presiona **`Ctrl + O`**, luego **`Enter`**, y luego **`Ctrl + X`**.

---

## Paso 7: Levantar toda la aplicación

Ejecuta:

```bash
docker compose up -d --build
```

Espera 1–2 minutos mientras construye la imagen y descarga PostgreSQL, Redis y Caddy. Verifica que todos los contenedores estén `Up`:

```bash
docker compose ps
```

---

## Paso 8: Inicializar base de datos, estáticos y cuenta admin

Ejecuta estos 3 comandos en orden:

```bash
# 1. Crear tablas y políticas RLS en PostgreSQL
docker compose exec web python manage.py migrate

# 2. Copiar CSS/JS/SVG para que Caddy los sirva en /static/
docker compose exec web python manage.py collectstatic --noinput

# 3. Crear el administrador inicial de la plataforma
docker compose exec web python manage.py crear_admin_plataforma
```

Sigue las instrucciones en pantalla para ingresar el correo y la contraseña del administrador.

---

## Paso 9: Verificar que funciona en el navegador

Abre tu navegador y entra a:

```text
https://TU_IP_PUBLICA.nip.io
```

Verás el candado HTTPS activo (generado automáticamente por Caddy) y la pantalla de inicio de sesión de **Lari**.

Si algo falla, revisa los logs:

```bash
docker compose logs -f web
docker compose logs -f caddy
```

---

## Paso 10: Ejecutar pruebas de carga con k6

> **Regla de oro:** nunca ejecutes `k6` dentro de la misma EC2 donde corre Lari, o falsearás los resultados.

1. **Opción rápida:** corre `k6` desde tu propia computadora apuntando a `https://TU_IP_PUBLICA.nip.io`:
   ```powershell
   k6 run tu_script.js
   ```
2. **Opción profesional (sin depender de tu Wi-Fi):** crea una segunda EC2 `t3.micro` en la misma región de AWS, instala `k6` ahí y lanza la prueba contra `https://TU_IP_PUBLICA.nip.io`.
3. Mientras corre `k6`, puedes mirar el consumo de CPU/RAM en vivo dentro de `lari-app` con:
   ```bash
   docker stats
   ```

---

## Paso 11: Al terminar tus prácticas (¡muy importante!)

Para no gastar tus $100 USD cuando no estés usando el sistema:

1. Ve a **EC2** → **Instances**.
2. Selecciona `lari-app` (y la de `k6` si creaste una).
3. Haz clic en **Instance state** → **Stop instance** (NO *Terminate*, porque *Stop* conserva tu disco, datos y configuración).
4. Cuando quieras volver a usarla, dale a **Start instance** (ojo: si no asignaste una *Elastic IP*, la IP pública cambiará y deberás actualizar `TU_IP_PUBLICA` en el `.env` y reiniciar con `docker compose up -d`).
