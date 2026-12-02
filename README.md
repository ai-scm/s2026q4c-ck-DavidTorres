# Integración de Keycloak con Docker, Federación Google OIDC y Aplicación Cliente en Flask

Implementación de un servidor de gestión de identidad y acceso (**Keycloak**) desplegado localmente mediante contenedores **Docker** con persistencia en disco, configurado con federación de identidad externa (**Google Identity Brokering**) y conectado a una aplicación web cliente en Python (**Flask + Authlib**) utilizando el protocolo **OpenID Connect (Authorization Code Flow)**.

---

## Tabla de Contenidos

1. [Arquitectura y Protocolos](#1-arquitectura-y-protocolos)
2. [Estructura del Repositorio](#2-estructura-del-repositorio)
3. [Requisitos Previos](#3-requisitos-previos)
4. [Despliegue de Keycloak con Docker y Persistencia](#4-despliegue-de-keycloak-con-docker-y-persistencia)
5. [Configuración de Realm, Roles, Usuarios y Cliente](#5-configuración-de-realm-roles-usuarios-y-cliente)
6. [Integración de Google como Identity Provider](#6-integración-de-google-como-identity-provider)
7. [Ejecución de la Aplicación Cliente](#7-ejecución-de-la-aplicación-cliente)
8. [Flujo de Autenticación Paso a Paso](#8-flujo-de-autenticación-paso-a-paso)

---

## 1. Arquitectura y Protocolos

El sistema desacopla la gestión de credenciales y sesiones de la lógica de negocio de la aplicación mediante estándares abiertos de seguridad:

| Componente | Tecnología / Estándar | Rol en la Arquitectura |
| :--- | :--- | :--- |
| **Authorization Server & Broker** | Keycloak (Docker) | Gestiona el realm `semillero-realm`, emite tokens firmados, administra roles y actúa como intermediario (*broker*) con Google. |
| **Identity Provider Externo** | Google Cloud OAuth 2.0 / OIDC | Valida la identidad del usuario mediante su cuenta de Google y entrega los *claims* de perfil a Keycloak. |
| **Cliente Confidencial** | Python 3 + Flask + Authlib | Aplicación web *server-side* (`dummy-app`) que inicia el flujo de login, intercambia el código de autorización por tokens y renderiza la sesión del usuario. |
| **Protocolos y Tokens** | OAuth 2.0, OpenID Connect, JWT | OAuth 2.0 delega la autorización; OIDC añade autenticación verificable mediante un **ID Token** en formato **JWT** (*JSON Web Token*). |

### Conceptos Clave Aplicados

* **Aislamiento mediante Realms:** El realm `master` se reserva exclusivamente para la administración global del servidor. Toda la configuración del proyecto opera dentro de un realm dedicado (`semillero-realm`) que encapsula sus propios usuarios, roles, clientes y proveedores de identidad.
* **Cliente Confidencial (*Authorization Code Flow*):** Al ejecutarse en un servidor backend capaz de proteger credenciales, `dummy-app` se registra con `Client authentication: On`, lo que exige presentar `client_id` y `client_secret` en una comunicación directa (*back-channel*) contra el *Token Endpoint* antes de recibir los tokens.
* **Identity Brokering:** Cuando un usuario selecciona iniciar sesión con Google, Keycloak redirige la autenticación hacia Google, recibe la respuesta verificada y aprovisiona/vincula automáticamente una cuenta local dentro de `semillero-realm`, emitiendo finalmente tokens propios y uniformes hacia `dummy-app`.

---

## 2. Estructura del Repositorio

```text
s2026q4c-ck-DavidTorres/
├── .gitignore                  # Excluye keycloak_data/, entornos virtuales y variables sensibles
├── README.md                   # Documentación completa de arquitectura, despliegue y uso
├── docs/
│   └── arquitectura-oidc.md    # Detalle técnico de protocolos OAuth 2.0, OIDC y JWT
└── app/
    ├── requirements.txt        # Dependencias Python (Flask, Authlib, Requests)
    └── app.py                  # Aplicación web cliente OIDC ("Hola Mundo, <usuario>")
```

---

## 3. Requisitos Previos

* **Docker** instalado y activo en el sistema operativo.
* **Python 3.10+** con soporte para entornos virtuales (`venv`).
* **Cuenta de Google** con acceso a [Google Cloud Console](https://console.cloud.google.com/) para crear credenciales OAuth 2.0.

---

## 4. Despliegue de Keycloak con Docker y Persistencia

En modo desarrollo (`start-dev`), Keycloak almacena su configuración en una base de datos embebida H2 ubicada en `/opt/keycloak/data` dentro del contenedor. Mapear ese directorio a una carpeta local (`./keycloak_data`) garantiza que los realms, clientes y usuarios sobrevivan al reinicio o recreación del contenedor.

### 4.1. Preparar volumen local con permisos adecuados (Linux)

El proceso interno de Keycloak dentro del contenedor se ejecuta con el usuario estándar no-root (`UID 1000`), por lo que es necesario otorgarle propiedad sobre el directorio montado:

```bash
mkdir -p keycloak_data
sudo chown -R 1000:1000 keycloak_data
```

### 4.2. Iniciar el contenedor

```bash
docker run -d \
  --name keycloak-local \
  -p 8080:8080 \
  -e KC_BOOTSTRAP_ADMIN_USERNAME=admin \
  -e KC_BOOTSTRAP_ADMIN_PASSWORD=admin \
  -v "$(pwd)/keycloak_data:/opt/keycloak/data" \
  quay.io/keycloak/keycloak:latest \
  start-dev
```

* **Consola de Administración:** `http://localhost:8080/admin` (usar `http://` explícitamente, ya que `start-dev` sirve tráfico sin TLS).
* **Credenciales iniciales:** Usuario `admin` / Contraseña `admin`.

---

## 5. Configuración de Realm, Roles, Usuarios y Cliente

### 5.1. Crear el Realm dedicado

1. En la consola de administración (`http://localhost:8080/admin`), abrir el selector superior izquierdo (**Manage realms**) y pulsar **Create realm**.
2. Asignar el nombre `semillero-realm` y guardar.

### 5.2. Crear Roles y Usuario de Prueba

1. Dentro de `semillero-realm`, ir a **Realm roles > Create role** y crear los roles `user` y `admin`.
2. Ir a **Users > Create new user**, registrar `usuario-prueba` con **Email verified** activado, establecer contraseña permanente en **Credentials** y asignar el rol `user` en **Role mapping**.

### 5.3. Registrar la Aplicación Cliente (`dummy-app`)

1. Ir a **Clients > Create client** dentro de `semillero-realm`.
2. Configurar los parámetros del cliente confidencial:
   * **Client type:** `OpenID Connect`
   * **Client ID:** `dummy-app`
   * **Client authentication:** `On`
   * **Authentication flow:** `Standard flow` (habilita *Authorization Code Flow*)
   * **Root URL:** `http://localhost:3000`
   * **Valid redirect URIs:** `http://localhost:3000/callback`
   * **Valid post logout redirect URIs:** `http://localhost:3000`
   * **Web origins:** `http://localhost:3000`
3. Guardar y copiar el valor generado en la pestaña **Credentials > Client Secret**.

---

## 6. Integración de Google como Identity Provider

### 6.1. Obtener el Callback Endpoint en Keycloak

1. En Keycloak (`semillero-realm`), ir a **Identity providers** y seleccionar **Google**.
2. Copiar la **Redirect URI** generada automáticamente:

```text
http://localhost:8080/realms/semillero-realm/broker/google/endpoint
```

### 6.2. Configurar Credenciales en Google Cloud Console

1. Crear o seleccionar un proyecto en [Google Cloud Console](https://console.cloud.google.com/).
2. En **APIs y servicios > Pantalla de consentimiento de OAuth**:
   * Elegir tipo **Externo**, completar el nombre de la aplicación y correos de contacto.
   * En la sección **Usuarios de prueba** (*Test users*), agregar las cuentas de Gmail autorizadas para probar el inicio de sesión en modo *Testing*.
3. En **APIs y servicios > Credenciales > + Crear credenciales > ID de cliente de OAuth**:
   * **Tipo de aplicación:** Aplicación web.
   * **URIs de redireccionamiento autorizados:** Pegar `http://localhost:8080/realms/semillero-realm/broker/google/endpoint`.
   * Copiar el **Client ID** y **Client Secret** generados por Google.

### 6.3. Vincular en Keycloak

Regresar a **Identity providers > Google** en Keycloak, pegar el **Client ID** y **Client Secret** obtenidos de Google Cloud y guardar la configuración.

---

## 7. Ejecución de la Aplicación Cliente

La aplicación ubicada en `app/app.py` utiliza **Authlib** para descubrir automáticamente los endpoints públicos del realm a través de `/.well-known/openid-configuration` y gestionar la sesión del usuario.

### 7.1. Instalación de dependencias

```bash
cd app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 7.2. Ejecución con variables de entorno

Para evitar exponer secretos en el código fuente, el `Client Secret` de `dummy-app` se inyecta mediante variable de entorno antes de arrancar el servidor:

```bash
export KEYCLOAK_CLIENT_SECRET='PEGA_AQUI_TU_CLIENT_SECRET_DE_KEYCLOAK'
python app.py
```

*(Nota: Utilizar comillas simples `'...'` al exportar evita que Bash interprete caracteres especiales dentro del secreto).*

### 7.3. Verificación

1. Abrir `http://localhost:3000` en el navegador.
2. Pulsar **Iniciar sesión con Keycloak**.
3. Seleccionar el botón **Google** (o ingresar con `usuario-prueba`).
4. Tras completar la autenticación, la aplicación muestra en pantalla el saludo personalizado **`Hola Mundo, <Nombre del Usuario>`**, junto con el correo electrónico y el identificador único `sub` extraídos del token OIDC.

---

## 8. Flujo de Autenticación Paso a Paso

```text
+-------------+          +------------------+          +------------------+          +-------------+
|   Usuario   |          |   Flask Client   |          |     Keycloak     |          |   Google    |
| (Navegador) |          | (localhost:3000) |          | (localhost:8080) |          |   (OAuth)   |
+------+------+          +--------+---------+          +--------+---------+          +------+------+
       |                          |                             |                           |
       | 1. GET /login            |                             |                           |
       |------------------------->|                             |                           |
       |                          | 2. Redirect /auth (OIDC)    |                           |
       |                          |---------------------------->|                           |
       |                          |                             | 3. Elige login con Google |
       |                          |                             |-------------------------->|
       | 4. Autenticación y consentimiento en Google            |                           |
       |<---------------------------------------------------------------------------------->|
       |                          |                             | 5. Callback + Tokens      |
       |                          |                             |<--------------------------|
       |                          | 6. Redirect /callback?code= |                           |
       |                          |<----------------------------|                           |
       |                          | 7. POST /token (code+secret)|                           |
       |                          |---------------------------->|                           |
       |                          | 8. ID Token + Access Token  |                           |
       |                          |<----------------------------|                           |
       | 9. Render "Hola Mundo"   |                             |                           |
       |<-------------------------|                             |                           |
```
