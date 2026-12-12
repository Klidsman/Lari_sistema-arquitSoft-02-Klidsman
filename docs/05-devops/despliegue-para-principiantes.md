# Cómo desplegar Lari en un servidor (guía para principiantes)

Esta guía te lleva de cero a un sistema funcionando en internet con HTTPS, correo y respaldos.
Está escrita para quien nunca ha desplegado una aplicación. Cada paso dice **qué hacer**, **dónde
hacerlo** y **cómo saber que salió bien**.

> **Antes de empezar:** los precios y los planes gratuitos de los servicios cambian con el
> tiempo. Revisa siempre la página oficial de cada uno antes de contratar.

---

## 1. Qué vas a necesitar

| Qué | Para qué | Costo orientativo |
|---|---|---|
| Un **servidor virtual (VPS)** con Ubuntu 24.04 | Donde corre Lari | Entre unos 5 y 15 USD al mes |
| Un **dominio**, por ejemplo `lari.tu-dominio.com` | Para que la gente entre con una dirección | Unos 10 a 15 USD al año |
| Una cuenta en **Resend** (u otro proveedor de correo) | Para enviar correos | Tiene plan gratuito limitado |
| Un **destino de respaldos** (Backblaze B2, Cloudflare R2 o Google Drive) | Copia de seguridad fuera del servidor | Suele ser barato o gratuito al inicio |
| Tu computadora con **Git** y un programa para conectarte por SSH | Para entrar al servidor | Gratis |
| *(Opcional)* Una cuenta en **Sentry** | Avisos cuando la aplicación falla | Tiene plan gratuito |

### Requisitos mínimos del servidor

- **2 CPU**, **2 GB de RAM** (recomendado 4 GB), **40 GB de disco**.
- Sistema operativo **Ubuntu 24.04 LTS**.
- Una dirección IP pública.

Para unos 30 usuarios, 2 GB de RAM son suficientes.

### Dónde contratar el servidor

Son ejemplos de proveedores que ofrecen este tipo de servidor. Elige uno y compara precios:

- **Hetzner Cloud** (buen precio, centros de datos en Europa)
- **DigitalOcean** (interfaz sencilla, buena documentación)
- **Vultr** o **Contabo** (alternativas de precio similar)

Al crear el servidor:

1. Elige **Ubuntu 24.04**.
2. Elige el plan de **2 GB de RAM** o más.
3. Sube tu **clave SSH pública** (si no tienes una, mira la sección 2). Si el proveedor
   solo permite contraseña, usa una contraseña larga y guárdala.
4. Anota la **IP pública** que te asigna.

---

## 2. Conectarte al servidor por primera vez

### 2.1 Crear una clave SSH (en tu computadora)

Abre una terminal (PowerShell en Windows, Terminal en macOS o Linux) y ejecuta:

```bash
ssh-keygen -t ed25519 -C "tu-correo@ejemplo.com"
```

Acepta la ubicación por defecto y, si quieres, pon una contraseña. Se crean dos archivos:
`id_ed25519` (**privado, nunca lo compartas**) y `id_ed25519.pub` (público, este es el que
subes al proveedor).

Para ver la clave pública:

```bash
cat ~/.ssh/id_ed25519.pub
```

### 2.2 Entrar al servidor

```bash
ssh root@IP_DEL_SERVIDOR
```

La primera vez pregunta si confías en el servidor: escribe `yes`. Si ves el aviso de Ubuntu,
ya estás dentro.

### 2.3 Crear un usuario normal y cerrar el acceso directo como root

Usar `root` para todo es un riesgo. Crea un usuario propio:

```bash
adduser lari
usermod -aG sudo lari
rsync --archive --chown=lari:lari ~/.ssh /home/lari
```

Sal (`exit`) y entra con el nuevo usuario:

```bash
ssh lari@IP_DEL_SERVIDOR
```

Desde ahora, para comandos de administración usa `sudo` delante.

---

## 3. Preparar el servidor

### 3.1 Actualizar el sistema

```bash
sudo apt update && sudo apt upgrade -y
```

### 3.2 Abrir solo los puertos necesarios (firewall)

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

Confirma con `y`. Solo quedan abiertos SSH, HTTP y HTTPS. La base de datos y Redis **no
deben** quedar accesibles desde internet; Docker Compose ya las deja en la red interna.

### 3.3 Instalar Docker

Lari corre con **Docker Compose**, que levanta todos sus servicios juntos. Instálalo con:

```bash
sudo apt install -y ca-certificates curl git openssl
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker lari
```

Cierra la sesión SSH y vuelve a entrar para que el cambio de grupo tenga efecto. Luego
comprueba:

```bash
docker --version
docker compose version
```

Ambos deben mostrar una versión.

### 3.4 Instalar rclone (para enviar los respaldos fuera del servidor)

```bash
curl https://rclone.org/install.sh | sudo bash
```

Configúralo con tu destino de respaldos (ver la sección 6.3).

---

## 4. Configurar el dominio (DNS)

Para que `lari.tu-dominio.com` apunte a tu servidor, entra al panel donde compraste el dominio
(o a Cloudflare, si lo usas como DNS) y crea un registro:

| Tipo | Nombre | Valor |
|---|---|---|
| `A` | `lari` | IP pública del servidor |

Si usas Cloudflare, desactiva el proxy (nube **naranja** → **gris**, solo DNS). Caddy necesita
hablar directamente con el servidor para obtener el certificado HTTPS.

Comprueba desde tu computadora (puede tardar unos minutos):

```bash
nslookup lari.tu-dominio.com
```

Debe devolver la IP de tu servidor. **No continúes hasta que lo haga.**

---

## 5. Obtener el código y configurarlo

### 5.1 Descargar el proyecto

```bash
cd /home/lari
git clone URL_DEL_REPOSITORIO lari
cd lari
```

Reemplaza `URL_DEL_REPOSITORIO` por la dirección de tu repositorio de Git.

### 5.2 Crear el archivo de configuración

```bash
cp .env.ejemplo .env
nano .env
```

`nano` es un editor sencillo: escribe, guarda con `Ctrl+O` y sal con `Ctrl+X`.

Completa estas variables. Cada una tiene un significado:

| Variable | Qué poner | Ejemplo |
|---|---|---|
| `SECRET_KEY` | Una clave secreta larga (ver abajo) | `x7Kq...` |
| `ALLOWED_HOSTS` | Tu dominio | `lari.tu-dominio.com` |
| `CSRF_TRUSTED_ORIGINS` | Tu dominio con `https://` | `https://lari.tu-dominio.com` |
| `BASE_URL` | Tu dominio con `https://` (aparece en los enlaces de correo) | `https://lari.tu-dominio.com` |
| `LARI_DOMINIO` | Tu dominio sin `https://` (Caddy lo usa para el certificado) | `lari.tu-dominio.com` |
| `POSTGRES_PASSWORD` | Una contraseña larga para la base de datos | (generada) |
| `EMAIL_HOST_PASSWORD` | La clave SMTP de tu proveedor de correo | (de Resend) |
| `DEFAULT_FROM_EMAIL` | Un correo de tu dominio verificado | `no-reply@tu-dominio.com` |
| `RESPALDO_CLAVE_FILE` | Ruta a la clave de cifrado de respaldos (ver 6.2) | `/etc/lari/respaldo.clave` |
| `RCLONE_DESTINO` | Destino remoto de respaldos (ver 6.3) | `remoto:lari-respaldos` |

Genera la clave secreta y la contraseña de la base de datos con:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
```

Cada comando imprime un valor distinto; cópialos en el `.env`.

**Reglas importantes:**

- El archivo `.env` **nunca** se sube a Git ni se comparte por correo o chat.
- Guarda una copia de `SECRET_KEY` y `POSTGRES_PASSWORD` en un gestor de contraseñas. Si
  pierdes `POSTGRES_PASSWORD` después de crear la base, no podrás entrar a ella.

---

## 6. Configurar el correo, los respaldos y el monitoreo

### 6.1 Correo (Resend)

1. Crea una cuenta en **resend.com** y verifica tu dominio. Te pedirá crear registros DNS
   (SPF, DKIM y DMARC). Agrégalos en el panel de tu dominio, igual que en la sección 4.
2. Espera a que Resend marque el dominio como verificado.
3. Crea una **API key** y copia el valor en `EMAIL_HOST_PASSWORD`.
4. En el `.env` deja:

   ```
   EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
   EMAIL_HOST=smtp.resend.com
   EMAIL_PORT=587
   EMAIL_HOST_USER=resend
   ```

Sin el dominio verificado, los correos no llegan a la bandeja de entrada.

### 6.2 Clave de cifrado de los respaldos

Los respaldos se cifran. **Si pierdes esta clave, no podrás abrir ningún respaldo.**

```bash
sudo mkdir -p /etc/lari
python3 -c "import secrets; print(secrets.token_urlsafe(48))" | sudo tee /etc/lari/respaldo.clave > /dev/null
sudo chown lari:lari /etc/lari/respaldo.clave
sudo chmod 600 /etc/lari/respaldo.clave
```

El archivo debe pertenecer a `lari`, porque el script de respaldo lo lee con tu usuario.

Guarda una **copia de esa clave fuera del servidor** (en tu gestor de contraseñas).

### 6.3 Destino de respaldos (rclone)

Elige un proveedor. Por ejemplo, **Backblaze B2**: crea un bucket y una clave de aplicación, y
luego configura rclone:

```bash
rclone config
```

Sigue el asistente: `n` (nuevo remoto), nombre `remoto`, tipo del proveedor elegido y las
credenciales. Para comprobar:

```bash
rclone lsd remoto:
```

Debe listar tus buckets sin errores. Después pon en el `.env`:

```
RCLONE_DESTINO=remoto:lari-respaldos
```

### 6.4 Monitoreo de errores (Sentry, opcional)

Si quieres recibir avisos de errores, crea un proyecto en **sentry.io** y copia el DSN en
`SENTRY_DSN`. Si lo dejas vacío, Sentry no se activa y la aplicación funciona igual.

---

## 7. Desplegar

Desde la carpeta del proyecto:

```bash
cd /home/lari/lari
chmod +x scripts/*.sh
./scripts/desplegar.sh
```

El script hace, en orden:

1. Respalda la base de datos, si ya existe (en el primer despliegue se salta).
2. Construye la imagen de la aplicación.
3. Levanta la base de datos y Redis.
4. Aplica las migraciones (cambios en la base de datos).
5. Levanta el resto de servicios y espera a que la aplicación responda.

Al final debe decir **`Despliegue completado.`**

### 7.1 Crear la primera cuenta administradora

Después del primer despliegue:

```bash
docker compose exec web python manage.py crear_admin_plataforma --email tu-correo@ejemplo.com
```

El comando imprime una dirección `/invitacion/.../`. **Cópiala completa** y ábrela en el
navegador como `https://lari.tu-dominio.com/invitacion/...`. Ahí defines tu contraseña. El
enlace caduca a las 72 horas y se usa una sola vez.

### 7.2 Comprobar que todo funciona

```bash
curl -s https://lari.tu-dominio.com/healthz/
```

Debe responder algo como:

```json
{"estado": "ok", "componentes": {"base_datos": true, "redis": true}}
```

Después abre `https://lari.tu-dominio.com` en tu navegador. Debe aparecer el candado de HTTPS.

Prueba también el correo:

```bash
docker compose exec web python manage.py enviar_correo_prueba --destinatario tu-correo@ejemplo.com
```

---

## 8. Actualizar la aplicación

Cuando haya una versión nueva:

```bash
cd /home/lari/lari
git pull
./scripts/desplegar.sh
```

Recuerda que, en una actualización, el script **respalda antes de migrar**. Por eso necesitas
tener configuradas las variables `RESPALDO_CLAVE_FILE` y `RCLONE_DESTINO` (secciones 6.2 y 6.3).

---

## 9. Respaldos diarios

Los respaldos no se hacen solos: hay que programarlos. Como usuario `lari`, abre el programador:

```bash
crontab -e
```

Añade esta línea y guarda:

```cron
0 2 * * * cd /home/lari/lari && ./scripts/respaldo.sh >> /home/lari/respaldo.log 2>&1
```

Esto respalda todos los días a las 02:00. Para ver el resultado: `tail /home/lari/respaldo.log`.

**Haz una restauración de prueba al menos una vez.** Un respaldo que nunca se ha restaurado
no sabes si sirve. El procedimiento está en `docs/restauracion.md`.

---

## 10. Problemas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| El navegador dice que la conexión no es segura | El DNS aún no apunta al servidor, o el puerto 80/443 está cerrado | Revisa la sección 4 y `sudo ufw status` |
| `web` no queda `healthy` | Error en el `.env` o en la base de datos | `docker compose logs web` |
| `desplegar.sh` falla con "Define RESPALDO_CLAVE_FILE" | Faltan variables de respaldo en actualizaciones | Completa la sección 6.2 y 6.3 |
| `/healthz/` responde 503 | Base de datos o Redis caídos | `docker compose ps` y `docker compose logs db redis` |
| Los correos no llegan | Dominio sin verificar en Resend, o `EMAIL_HOST_PASSWORD` incorrecta | Revisa la sección 6.1 y `enviar_correo_prueba` |
| No recuerdo la contraseña de la base | No hay recuperación automática | Usa `POSTGRES_PASSWORD` del `.env` guardado en tu gestor |

Para ver el estado de todos los servicios:

```bash
docker compose ps
```

Para ver los registros de cualquier servicio:

```bash
docker compose logs -f web
```

(`Ctrl+C` para salir.)

---

## 11. Glosario rápido

- **VPS**: un servidor virtual que alquilas por mes.
- **SSH**: forma segura de conectarte a un servidor desde tu computadora.
- **DNS**: el sistema que convierte `lari.tu-dominio.com` en la IP del servidor.
- **HTTPS**: la versión segura de HTTP; el candado del navegador.
- **Docker / Compose**: programas que empaquetan y levantan los servicios de Lari.
- **Migración**: un cambio en la estructura de la base de datos, aplicado en orden.
- **Respaldo (backup)**: una copia de la base de datos y de los archivos, guardada fuera del servidor.
- **Restauración**: volver a poner esa copia en marcha; es la prueba de que el respaldo sirve.
